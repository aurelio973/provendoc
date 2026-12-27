"""Standalone export functions — optional persistence utilities.

Design philosophy:
    SDK interfaces (parse/chunk/evaluate/auto_pipeline) return
    IngestionResult objects only. They never create files.

    These functions exist for users who *choose* to persist
    results to disk. They are not called by any SDK interface.

    The exporters are shared with the runtime (single source — no
    second render/export implementation):
        - markdown -> core/exporters/markdown_exporter.py (pure presentation)
        - raw      -> core/exporters/raw_document_exporter.py (raw snapshot)
        - invoice  -> core/exporters/invoice_exporter.py (invoice
                      scenario field framework)
    Contract: JSON is the runtime truth, markdown is only a render
    artifact; when you need chunk metadata (unit id / source span /
    heading path) use export_json — no machine annotations are
    stuffed into markdown.

Usage:
    from provendoc.sdk.export import (
        export_markdown, export_json, export_raw_document, export_invoice,
        export_markdown_segments,
    )

    result = oi.chunk("file.txt")

    # Only if you want to save:
    export_markdown(result, "output.md")
    export_json(result, "output.json")
    export_raw_document(result.document, "raw.json")
    export_markdown_segments(result, "output")  # oversized-export mitigation

    # Invoice scenario field framework (Chinese keys, human-readable;
    # reads document.metadata only, never re-parses):
    export_invoice(result, "invoice.json")

Accepts:
    - IngestionResult (uses .representations["semantic"].content)
    - List[RepresentationUnit] (direct chunk list)
    - RepresentationResult (uses .content)
    - Document (for export_raw_document only)
"""

from pathlib import Path
from typing import List

from provendoc.base.models.document import Document
from provendoc.base.models.ingestion_result import IngestionResult
from provendoc.base.models.representation_result import RepresentationResult
from provendoc.base.models.representation_unit import RepresentationUnit
from provendoc.core.exporters.atomic_write import atomic_write_json, atomic_write_text
from provendoc.core.exporters.invoice_exporter import InvoiceExporter
from provendoc.core.exporters.content_index import build_content_index
from provendoc.core.exporters.markdown_exporter import MarkdownExporter
from provendoc.core.exporters.markdown_segmenter import segment_markdown
from provendoc.core.exporters.raw_document_exporter import RawDocumentExporter
from provendoc.core.foundation.serialization import safe_serialize


def _extract_units(data) -> List[RepresentationUnit]:
    """Extract RepresentationUnit list from various input types."""
    if isinstance(data, IngestionResult):
        semantic = data.representations.get("semantic")
        if semantic is None:
            return []
        return _extract_units(semantic)
    if isinstance(data, RepresentationResult):
        return _extract_units(data.content)
    if isinstance(data, list):
        return data
    if hasattr(data, "base"):
        return data.base
    if hasattr(data, "all_units"):
        return data.all_units()
    return []


def export_markdown(data, path: str) -> None:
    """Export RepresentationUnit list or IngestionResult to a markdown file.

    Reuses the runtime MarkdownExporter: headings render at each
    unit's own heading level; no "# Chunk N" sequence headings, no
    META machine annotations. Markdown is presentation only —
    structured facts are authoritative via export_json.

    Args:
        data: IngestionResult, RepresentationResult, or List[RepresentationUnit]
        path: output file path
    """
    units = _extract_units(data)
    MarkdownExporter().export(units, path)

# Empirical default (2026-12 小美助手 AB campaign): exports up to
# 150,000 chars were answered completely and correctly, a 178,813-byte
# prefix already misbehaved (silent no-answer / opening-facts loss);
# 120,000 leaves a safety margin against platform-side drift.
DEFAULT_SEGMENT_MAX_CHARS = 120_000


def export_markdown_segments(
    data,
    path: str,
    max_chars: int = DEFAULT_SEGMENT_MAX_CHARS,
    with_manifest: bool = True,
) -> List[str]:
    """Export an oversized markdown export as platform-safe segment
    files, split at heading/paragraph/line boundaries.

    Motivation: single-file upload platforms degrade on very large
    documents (empirically: a 181,629-char export silently failed on
    小美助手, both models). Segmenting the same content into
    size-bounded parts restores reliable answering.

    Output (in the directory of ``path``):
        - fits within max_chars: a single file at ``path`` itself;
        - otherwise: ``{stem}_part01.md``, ``{stem}_part02.md``, ...
          plus ``{stem}_manifest.md`` (中文索引：分段、字符数、起始标题)
          unless with_manifest=False. Upload all parts together.

    Guarantee: concatenating the parts (in order, newline-glued) is
    byte-identical to the single-file markdown export — no content
    rewritten, dropped, or duplicated (see
    core/exporters/markdown_segmenter.py). A part may exceed
    max_chars only when a single heading block/paragraph/line is
    itself over the bound (honest oversize, never mid-line split).

    Args:
        data: IngestionResult, RepresentationResult, or
              List[RepresentationUnit] (same input as export_markdown)
        path: base output path; the ``.md`` suffix (if any) is used
              for the single-file case, the stem for part naming.
        max_chars: per-part character bound (default 120,000).
        with_manifest: write the manifest index (multi-part case).

    Returns:
        list of written part file paths (manifest not included).
    """
    units = _extract_units(data)
    markdown = MarkdownExporter().to_markdown(units)
    segments = segment_markdown(markdown, max_chars)

    base = Path(path)
    if len(segments) <= 1:
        out = base if base.suffix == ".md" else base.with_suffix(".md")
        atomic_write_text(str(out), segments[0] if segments else "")
        return [str(out)]

    width = max(2, len(str(len(segments))))
    part_paths: list[str] = []
    rows = []
    for i, seg in enumerate(segments, start=1):
        out = base.parent / f"{base.stem}_part{i:0{width}d}.md"
        atomic_write_text(str(out), seg)
        part_paths.append(str(out))
        first_heading = next(
            (
                ln
                for ln in seg.splitlines()
                if ln.startswith("#")
            ),
            "（无标题，继续上文）",
        )
        rows.append(
            f"| {out.name} | {len(seg):,} | {first_heading} |"
        )

    if with_manifest:
        manifest = [
            f"# 分段导出索引 —— {base.stem}",
            "",
            f"- 分段数：{len(segments)}，每段上限：{max_chars:,} 字符",
            "- 按顺序拼接所有分段（含换行）与单文件导出逐字节一致",
            "",
            "| 分段 | 字符数 | 起始标题 |",
            "|---|---|---|",
            *rows,
            "",
        ]
        atomic_write_text(
            str(base.parent / f"{base.stem}_manifest.md"),
            "\n".join(manifest),
        )

    return part_paths


def export_index(data, path: str, preview_chars: int = 40) -> str:
    """Export the synthesized content index (block directory) of a
    representation to a file.

    The index is built from what the pipeline produced, not from the
    document carrying a table of contents: consecutive units sharing
    a heading compress to one ``[a-b] #heading`` line; headingless
    units each get a typed preview line ``[i] (table) …``. The ids
    are 1-based unit positions — the addressing scheme for
    LLM-as-retriever protocols (send the index first, the model
    names the blocks it needs, deliver only those).

    Args:
        data: IngestionResult, RepresentationResult, or
              List[RepresentationUnit] (same input as export_markdown)
        path: output file path.
        preview_chars: preview budget per headingless unit line.

    Returns:
        The index text (also written to ``path``).
    """
    units = _extract_units(data)
    index = build_content_index(units, preview_chars=preview_chars)
    atomic_write_text(str(path), index)
    return index


def export_json(data, path: str) -> None:
    """Export any serializable object to a JSON file.

    Uses safe_serialize to handle dataclasses, Enums, datetimes,
    circular references, etc.

    Args:
        data: any object (IngestionResult, RepresentationResult,
              List[RepresentationUnit], Document, dict, list, etc.)
        path: output file path
    """
    serialized = safe_serialize(data)
    # atomic write: temp + os.replace — an interrupted process never
    # leaves a truncated JSON file.
    atomic_write_json(path, serialized)


def export_raw_document(document: Document, path: str) -> None:
    """Export a Document to a raw JSON file.

    Reuses the runtime RawDocumentExporter (the exact implementation
    behind the runs/{run_id}/raw dumps): file info, encoding verdict
    fields, sha256, original_text (pre-cleaning snapshot),
    text_statistics, diagnostics, semantic_signals.

    Args:
        document: Document object
        path: output file path
    """
    RawDocumentExporter().export(document, path)


def export_invoice(data, path: str) -> None:
    """Export the invoice scenario field framework to a JSON file.

    Reuses core/exporters/invoice_exporter.py's InvoiceExporter:
    a Chinese-keyed human-readable framework (scenario / invoice /
    verification / unextracted fields / notes), one file per
    invoice.

    Pure presentation: reads only existing document.metadata keys
    (invoice_fields / scenario / ocr_unresolved) — no recomputation,
    no backfilling, no second-guessing; null fields only record
    their reason (honest boundary). When metadata carries no
    invoice_fields, an honest stub is written (scenario recorded,
    all fields null, note explains the absence) instead of raising.

    Args:
        data: IngestionResult, Document, or metadata dict
        path: output file path (atomic write)
    """
    InvoiceExporter().export(data, path)
