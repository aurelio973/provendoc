"""LLM-as-retriever block-request protocol (two-round, vector-free).

Motivation (empirical, 2026-12 internal A/B campaign):
uploading a whole oversized document fails silently on chat
platforms, and single-round attention tricks (TOC prefixing) do not
help; meanwhile feeding pipeline blocks directly works but requires
a retriever. The retriever can be the model itself, *if* the blocks
are addressable: a tiny synthesized index first, the model names the
block ids it needs, then only those blocks are delivered.

Design — transport-agnostic state machine. This module never talks
to a model or a platform: the caller owns the chat transport and
drives the rounds::

    session = BlockRequestSession(units, question)
    send(session.request_message())            # round 1: index only
    ids = session.select(model_reply)          # parse "Q1: [125-245]"
    send(session.delivery_message())           # round 2: named blocks

Honesty rules:
    - select() parses bracketed ids ("[3]", "[125-245]") and bare
      ranges on numeric-only lines; out-of-range ids are dropped and
      recorded in ``rejected_ids`` — never silently rewritten.
    - a reply without any parsable id sets ``parse_error`` and
      returns an empty list: the caller decides to re-ask.
    - delivery never rewrites block content; ids appear as "[i]"
      prefixes so the model can cite provenance.
    - if the selection covers an unexpectedly large share of the
      document, nothing is hidden: ``coverage`` exposes the ratio
      (the model asking for everything is a legitimate outcome).
"""

from __future__ import annotations

import re
from typing import List, Sequence

from provendoc.base.models.representation_unit import RepresentationUnit
from provendoc.core.exporters.content_index import build_content_index

_BRACKET_ID_RE = re.compile(r"\[\s*(\d{1,5})(?:\s*[-–—~]\s*(\d{1,5}))?\s*\]")
# a line that is nothing but ids/separators/punctuation ("1, 3-5, 7")
_NUMERIC_LINE_RE = re.compile(r"^[\d\s,，、/.\[\]\-–—~()（）:：]+$")
_BARE_TOKEN_RE = re.compile(r"(\d{1,5})(?:[-–—~](\d{1,5}))?")

_REQUEST_TEMPLATE = (
    "下面是一份文档的结构化内容索引，每行开头的 [数字] 是分块编号："
    "带 # 的是各级标题（下挂该标题对应的正文块），(类型) 行是表格/文本等块的预览。\n\n"
    "第一步：请告诉我，要正确回答最后的问题，你需要哪些分块？"
    "列出分块编号（可以直接给范围如 [1-3]），不要解释。\n\n"
    "索引：\n{index}\n\n"
    "问题（现在先不回答，只需要列分块编号）：\n{question}"
)

_DELIVERY_TEMPLATE = (
    "以下是你要的分块内容（编号同索引）。请只依据这些分块回答最后的问题，"
    "每题用一两句话作答，能引用原文的请引用原文；分块里找不到依据的直接回答"
    "“文档中无法找到”，不要凭常识补充。\n\n"
    "{blocks}\n\n"
    "问题：\n{question}"
)


class BlockRequestSession:
    """One question set against one representation, two rounds."""

    def __init__(
        self,
        units: Sequence[RepresentationUnit],
        question: str,
        *,
        preview_chars: int = 40,
    ) -> None:
        """Build the session and synthesize the round-1 content index."""
        if not units:
            raise ValueError("units cannot be empty")
        if not question.strip():
            raise ValueError("question cannot be empty")
        self.units: List[RepresentationUnit] = list(units)
        self.question = question.strip()
        self.index = build_content_index(
            self.units, preview_chars=preview_chars
        )
        self.selected_ids: List[int] = []
        self.rejected_ids: List[int] = []
        self.parse_error: str | None = None

    # ---- round 1 ----

    def request_message(self) -> str:
        """Round-1 message: the index plus the question; the model
        replies with the block ids it needs."""
        return _REQUEST_TEMPLATE.format(
            index=self.index, question=self.question
        )

    # ---- parsing ----

    def select(self, reply: str) -> List[int]:
        """Parse the model's id reply into a sorted unique id list.

        Bracketed ids ("[3]", "[1-22]", "[125-245]") are accepted
        anywhere; bare numbers/ranges only on lines that contain
        nothing but numbers and separators (avoids eating prose
        numbering like "第 1 题" or "1." inside explanations).
        Ids outside [1, len(units)] are dropped into rejected_ids.
        """
        self.selected_ids = []
        self.rejected_ids = []
        self.parse_error = None
        found: set[int] = set()

        for m in _BRACKET_ID_RE.finditer(reply):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else start
            if end < start:
                start, end = end, start
            found.update(range(start, end + 1))

        if not found:
            for line in reply.splitlines():
                stripped = line.strip()
                if not stripped or not _NUMERIC_LINE_RE.match(stripped):
                    continue
                for tok in re.split(r"[,，、/\s]+", stripped):
                    m = _BARE_TOKEN_RE.fullmatch(tok)
                    if not m:
                        continue
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else start
                    if end < start:
                        start, end = end, start
                    found.update(range(start, end + 1))

        if not found:
            self.parse_error = (
                "reply contained no parsable block id "
                "(expected '[3]' / '[1-22]' style)"
            )
            return []

        limit = len(self.units)
        for i in sorted(found):
            if 1 <= i <= limit:
                self.selected_ids.append(i)
            else:
                self.rejected_ids.append(i)
        return self.selected_ids

    # ---- round 2 ----

    @property
    def selected_chars(self) -> int:
        """Character count of the currently selected blocks."""
        return sum(
            len(u.text)
            for u in (self.units[i - 1] for i in self.selected_ids)
        )

    @property
    def total_chars(self) -> int:
        """Character count of all blocks in the session."""
        return sum(len(u.text) for u in self.units)

    @property
    def coverage(self) -> float:
        """Selected body chars / total body chars (0..1)."""
        total = self.total_chars
        return self.selected_chars / total if total else 0.0

    def delivery_message(self) -> str:
        """Round-2 message: the selected blocks (id-prefixed, text
        verbatim) plus the question."""
        if not self.selected_ids:
            raise ValueError(
                "no blocks selected — call select() with the model's "
                "reply first (or check .parse_error)"
            )
        blocks = [f"[{i}] {self.units[i - 1].text.strip()}"
                  for i in self.selected_ids]
        return _DELIVERY_TEMPLATE.format(
            blocks="\n\n".join(blocks), question=self.question
        )
