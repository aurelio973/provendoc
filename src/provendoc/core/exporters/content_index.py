"""Synthesized content index — a navigable block directory built from
representation units, for any document.

Motivation: LLM answer quality over long documents improves when a
navigable map precedes the content (attention position effects —
"lost in the middle") and when a model can *name the blocks it needs*
(LLM-as-retriever, two-round protocol). But charts, textbooks and
emails rarely carry a real table of contents — the index must be
synthesized from what the pipeline already produced, not from the
document's cooperation.

Contract:
    - ``build_content_index(units)`` is a pure function over
      ``RepresentationUnit`` sequence order: every position appears
      in exactly one index line, and the ``[id]`` / ``[a-b]`` numbers
      are 1-based unit positions (ids are the addressing scheme the
      model uses to request blocks in round two). Empty unit slots
      get an ``(empty)`` line so ids stay aligned.
    - Consecutive units sharing a heading compress into one line with
      an id range; headingless units each get their own typed preview
      line. Structure-bearing docs compress into a heading tree;
      structureless docs degrade to a page-number style list — the
      mechanism never depends on the document having a table of
      contents.
    - No I/O here; ``provendoc.sdk.export.export_index`` wraps with
      an atomic write. Previews never leak more than ``preview_chars``
      characters of unit text.
"""

from __future__ import annotations

from typing import Sequence

from provendoc.base.models.representation_unit import RepresentationUnit


def _preview(text: str, preview_chars: int) -> str:
    flat = " ".join(text.split())
    if len(flat) > preview_chars:
        flat = flat[: preview_chars - 1] + "…"
    return flat


def _type_badge(unit: RepresentationUnit) -> str:
    kind = unit.unit_type.value
    return kind if kind not in ("narrative", "unknown") else "text"


def build_content_index(
    units: Sequence[RepresentationUnit],
    *,
    preview_chars: int = 40,
) -> str:
    """Build the synthetic block index (plain lines, markdown-safe).

    Args:
        units: representation units in document order.
        preview_chars: preview budget per headingless unit line.

    Returns:
        Index text whose entries address units by 1-based position::

            [1-2] ## SCHRÖDINGER BRIDGES ON LIE GROUP MANIFOLDS
            [3] (table) 表头预览…
            [4] ## Abstract
    """
    if not units:
        return ""
    if preview_chars < 4:
        raise ValueError(
            f"preview_chars must be >= 4, got {preview_chars}"
        )

    lines: list[str] = []
    run_start: int | None = None
    run_heading = ""
    run_level = 0

    def flush_run(end: int) -> None:
        nonlocal run_start, run_heading, run_level
        if run_start is None:
            return
        if run_start == end:
            ids = f"[{run_start}]"
        else:
            ids = f"[{run_start}-{end}]"
        bold = "#" * run_level if run_level > 0 else "#"
        lines.append(f"{ids} {bold} {run_heading.strip()}")
        run_start = None
        run_heading = ""
        run_level = 0

    for i, unit in enumerate(units, start=1):
        heading = (unit.heading or "").strip()
        level = unit.get_heading_level()
        text = unit.text.strip()

        if not heading and not text:
            flush_run(i - 1)
            # honest empty slot: keeps ids aligned with positions
            lines.append(f"[{i}] (empty)")
            continue

        if heading:
            if (
                run_start is not None
                and heading == run_heading
                and level == run_level
            ):
                continue  # extends the current heading run
            flush_run(i - 1)
            run_start = i
            run_heading = heading
            run_level = level
            continue

        # headingless units are their own index entries — no grouping,
        # otherwise a structureless document would compress into a
        # single useless line
        flush_run(i - 1)
        lines.append(
            f"[{i}] ({_type_badge(unit)}) "
            f"{_preview(text if text else heading, preview_chars)}"
        )
    flush_run(len(units))
    return "\n".join(lines)
