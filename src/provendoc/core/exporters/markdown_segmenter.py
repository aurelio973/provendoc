"""Size-bounded markdown segmentation — split an oversized export
at safe semantic boundaries.

Motivation (empirical): LLM upload/chat platforms handle very large
single files unreliably — in the 2026-12 小美助手 AB campaign, a
190KB / 181,629-char export either silently produced no answer or
lost the document's opening facts, while the same export truncated
to 150,000 chars answered everything correctly, and a 178KB prefix
already misbehaved. Segmenting an oversized export into
platform-safe parts is the mitigation.

Contract:
    - ``segment_markdown(text, max_chars)`` is a pure function over
      the *rendered markdown text* (MarkdownExporter.to_markdown
      output): the concatenation of the returned segments (joined
      with a single "\\n") is byte-identical to the input —
      segmentation never rewrites, drops, or duplicates content.
    - Split points are, in order of preference:
        1. heading lines (outside code fences) — every heading line
           starts a new candidate block;
        2. blank lines (paragraph boundaries) outside code fences
           inside an oversized heading-block;
        3. line boundaries inside an oversized paragraph (a fence
           spanning more than max_chars without an outside blank
           line can only be cut or kept whole — content bytes are
           preserved either way, rendering-wise the parts inherit
           the unbalanced fence);
        4. an oversized single line is kept whole (splitting it
           would corrupt content — honest boundary, same philosophy
           as the archive-expander member rule).
    - Every segment that could respect the bound does respect it:
      ``len(segment) <= max_chars`` holds unless a single heading
      block / paragraph / line overflows it alone.
    - Empty input returns ``[]``; ``max_chars < 1`` raises
      ValueError (honest failure — no silent clamping).

This module holds no I/O: naming, manifests, and atomic writes live
in the SDK wrapper (provendoc.sdk.export.export_markdown_segments) —
single responsibility, trivially unit-testable properties.

Reconstruction invariant: every split level yields *consecutive
line groups* of the original text, so re-joining any two adjacent
groups with exactly one "\\n" restores the original bytes; the
greedy packer relies on this and adds no other glue.
"""

from __future__ import annotations

import re

# rendered headings: "#" to "######", followed by a space (the
# exporter always renders "{'#' * level} heading").
_HEADING_LINE_RE = re.compile(r"^#{1,6} ")

# exported bodies may contain "# comment" lines inside code fences;
# fence toggling uses the same 0-3-space rule as
# MarkdownExporter._FENCE_RUN_RE.
_FENCE_TOGGLE_RE = re.compile(r"^ {0,3}(?:```|~~~)")


def _split_heading_blocks(text: str) -> list[str]:
    """Split into consecutive line groups, each starting at an
    out-of-fence heading line; a preamble before the first heading
    is its own group."""
    groups: list[list[str]] = []
    current: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        if _FENCE_TOGGLE_RE.match(line):
            in_fence = not in_fence
        if (
            not in_fence
            and _HEADING_LINE_RE.match(line)
            and current
            and any(ln.strip() for ln in current)
        ):
            groups.append(current)
            current = []
        current.append(line)
    if current:
        groups.append(current)
    return ["\n".join(g) for g in groups]


def _split_paragraphs(block: str) -> list[str]:
    """Split a block on blank-line boundaries into consecutive line
    groups (the blank separator line opens the following group).

    Fence-aware: a fenced code block containing blank lines is one
    logical block — blank lines inside a fence never close a
    paragraph, so a bound-respecting split never strands an
    unbalanced fence across parts.
    """
    groups: list[list[str]] = []
    current: list[str] = []
    in_fence = False
    for line in block.split("\n"):
        if _FENCE_TOGGLE_RE.match(line):
            in_fence = not in_fence
        if (
            not in_fence
            and line.strip() == ""
            and any(ln.strip() for ln in current)
        ):
            groups.append(current)
            current = []
        current.append(line)
    if current:
        groups.append(current)
    return ["\n".join(g) for g in groups]


def _split_lines(block: str, max_chars: int) -> list[str]:
    """Greedily group the lines of an oversized paragraph into
    consecutive line groups under the size bound. A single line
    longer than the bound is emitted whole (honest oversize)."""
    lines = block.split("\n")
    if len(lines) <= 1:
        return [block]
    groups: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        joined = len("\n".join(current)) + len(line) + (
            1 if current else 0
        )
        if current and joined > max_chars:
            groups.append(current)
            current = []
        current.append(line)
    if current:
        groups.append(current)
    return ["\n".join(g) for g in groups]


def _pack(segments: list[str], piece: str, max_chars: int) -> None:
    """Greedy packing: append ``piece`` to the last segment while
    the one-newline glue keeps it under the bound; otherwise start
    a new segment."""
    if segments and len(segments[-1]) + 1 + len(piece) <= max_chars:
        segments[-1] = segments[-1] + "\n" + piece
    else:
        segments.append(piece)


def segment_markdown(text: str, max_chars: int) -> list[str]:
    """Segment rendered markdown into parts of at most ``max_chars``
    characters (except unsplittable single blocks/paragraphs/lines).

    Purity: ``"\\n".join(segment_markdown(t, m)) == t`` always.
    """
    if max_chars < 1:
        raise ValueError(f"max_chars must be >= 1, got {max_chars}")
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    segments: list[str] = []
    for block in _split_heading_blocks(text):
        if len(block) <= max_chars:
            _pack(segments, block, max_chars)
            continue
        # oversized heading-block -> paragraph boundaries
        for para in _split_paragraphs(block):
            if len(para) <= max_chars:
                _pack(segments, para, max_chars)
                continue
            # oversized paragraph -> line boundaries
            for line_group in _split_lines(para, max_chars):
                _pack(segments, line_group, max_chars)
    return segments
