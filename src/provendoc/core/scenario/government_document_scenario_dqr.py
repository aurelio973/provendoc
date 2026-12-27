r"""Government-document scenario → DQR payload projection (v1).

The government_document scenario chain is a LEDGER, not a repair —
like the tech_standard / email chains, a Chinese administrative
document's extraction pain is structure location, so v1 records
line-level coordinates for the structural conventions of the 公文
family and stamps them on
``document.metadata["government_document_scenario"]``:

* G1 条文层级 (article-level hierarchy) — the 章/条 machinery of
  regulation bodies: 章 headings (``第一章 总则`` …), 条 article
  lines (``第X条`` with or without the legislative gist bracket
  ``第X条【条旨】``), and 「一、」 cn-section heads, each with its
  line number, verbatim numeral token, parsed ordinal and bounded
  text; per-type census counts, gist-bracket census, the first/last
  article line span, and the uncapped totals;
  ``article_sequence_anomalies`` — article ordinals breaking the
  strictly-increasing order (修订对照表 line loss, quoted runs,
  duplicate numbering) recorded as MARKERS, never verdicts;
* G2 公文块 (document furniture blocks) — gazette numbers
  (``〔20xx〕第X号``), main-recipient lines
  (``各省、自治区、直辖市…：``), preamble opening formulas
  (``现将有关事项通知如下`` …), drafting-statement heading lines
  (``起草说明`` / ``关于《…》的说明``), consultative-draft
  annotations (``（…征求意见稿）``) and effective/annulment
  clauses (``自…起施行``), each located verbatim with line
  coordinates and bounded text.

G0 — independence from the identification layer: the 公文 marker
table in ``domain_signals`` (article_gist_bracket, gazette_number,
main_recipient_line, …) is a CALIBRATION-FROZEN asset whose shapes
are vote-optimized; this ledger implements its own locator regexes
with full ledger semantics (the email/tech_standard precedent —
the two layers own their own correctness, and the marker family
stays calibration-locked regardless of this chain).

Production-text rule (the p8 lesson, ledger #208): markers are
calibrated on PRODUCTION text — DocxParser's heading-recovery
layer emits heading lines with a markdown ``# `` prefix, so every
line-start-anchored locator carries the same
``(?:#{1,6}[ \t]+)?`` heading tolerance. Line numbers refer to
``original_text`` lines (1-based) — no second coordinate space.

Contract discipline (mirrors invoice/academic/email/tech chains):

* verbatim projection — every located line number and bounded
  text is present; nothing summarized away;
* line numbers refer to ``original_text`` lines (1-based) — no
  salvage, no line_map, no second coordinate space;
* DQR surfaces the payload VERBATIM and never folds it into the
  four dimension scores;
* attach-only — document text fields are never touched.

Honest boundaries:

* the article ledger is SHAPE-BASED: any line starting 第X条 is
  recorded — regulation bodies, drafting statements QUOTING
  articles, and explainer runs all look the same line by line
  (the identification layer owns the competition decision, the
  quoted-region layer owns quoting — this ledger only locates);
* articles swallowed by the table pipeline (修订草案对照表 rows
  whose leading 条号 never survives to narrative text) are honest
  misses — the ledger never guesses what the text does not say;
* the gist bracket is bounded at 40 chars; longer brackets are
  truncated to the bound (capped stats flag never fires for the
  bracket itself);
* numeral tokens beyond the parsed range (千/万 forms) are
  recorded verbatim without an ordinal and never enter the
  sequence comparison;
* ``article_sequence_anomalies`` are markers, not verdicts — the
  flagged line may be a quoted run, a table casualty, or the
  first real article after one;
* main-recipient ledger is limited to the canonical
  ``各省、自治区、直辖市`` opening; other addressee forms
  (``各市（州）人民政府：`` …) are honest misses;
* the gazette ledger requires the ``〔20xx〕`` brack form like
  the frozen marker — plain ``第123号`` serial prose is an
  honest miss (declared boundary, not a regression);
* cn-section heads are recorded only in the marker's own shape
  (``一、…`` lines without clause-ending punctuation) — sections
  running to full sentences are honest misses;
* preamble formulas are the same non-特此公告 opening set as the
  frozen marker; the closing 特此公告 belongs to the
  announcement family and is deliberately NOT located here (one
  piece of evidence does not double-book into two families);
* no article-aware chunking in v1 — the ledger locates 条文
  only; chunk integration is a v2 candidate
  (representation_profile stays the declared ``narrative_default``
  label);
* the resolver's label decision is upstream (frameworks registry
  dispatch); this module is the pure projection primitive.

Dispatch (frameworks registry): the chain is registered under
``government_document_scenario`` in ``core/scenario/frameworks.py``
and invoked by ``attach_scenario_chain`` after the L2 resolver
labels the text ``government_document``.
"""

from __future__ import annotations

import re
from typing import Any

SCENARIO_METADATA_KEY = "government_document_scenario"

_MAX_CHAPTERS = 60
_MAX_ARTICLES = 400
_MAX_CN_SECTIONS = 150
_MAX_BLOCK_SAMPLES = 10
_MAX_EFFECTIVE_SAMPLES = 20
_MAX_TEXT_CHARS = 80

_CN_DIGITS = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9,
}

# G1 — 条文层级 locators. All line-start-anchored shapes carry
# the production-text heading-prefix tolerance (the p8 lesson:
# DocxParser emits heading lines with a ``# `` prefix).
_CHAPTER_RE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?"
    r"第(?P<num>[一二三四五六七八九十百零]{1,8})章[ \t]*(?P<title>\S.*)?$"
)
_ARTICLE_RE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?"
    r"第(?P<num>[一二三四五六七八九十百零]{1,8})条"
    r"(?:(?P<gbracket>[【\[](?P<gist>[^】\]]{0,40})[】\]]))?"
    r"[ \t]*(?P<rest>\S.*)?$"
)
_CN_SECTION_RE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?"
    r"(?P<num>[一二三四五六七八九十百]{1,4})、(?P<title>[^，。\n]{0,40})$"
)

# G2 — 公文块 locators. Deliberately mirrored shapes of the
# frozen marker family (own regexes, ledger semantics — G0).
_GAZETTE_RE = re.compile(r"〔20[0-2]\d〕[ \t]*第?[0-9]{0,4}[ \t]*号")
_MAIN_RECIPIENT_RE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?各省、自治区、直辖市[^。\n]{0,80}："
)
_PREAMBLE_RE = re.compile(
    r"现将有关事项通知如下|现就有关事项公告如下|现公告如下|现印发给你们"
)
_DRAFTING_STATEMENT_RE = re.compile(
    r"(^[^\n]{0,40}(?:起草|修订|制定)说明[ \t]*$)"
    r"|(^[ \t]*(?:#{1,6}[ \t]+)?关于《[^》\n]{1,60}》[^\n]{0,20}的说明[ \t]*$)"
)
_CONSULTATIVE_DRAFT_RE = re.compile(
    r"（[^（）]{0,12}(?:征求意见稿|送审稿)）"
)
_EFFECTIVE_CLAUSE_RE = re.compile(
    r"自[^，。\n]{0,30}?起(?:施行|执行|试行|废止)|自发布之日起实施"
)


def _cn_numeral_to_int(token: str) -> int | None:
    """Parse a bounded Chinese numeral (一 … 九百九十九) to its int.

    Linear accumulation: ``第一百零八条`` → 108, ``三十`` → 30,
    ``十二`` → 12. Anything unparsable returns None — recorded
    verbatim, never guessed.
    """
    section = 0
    digit: int | None = None
    for ch in token:
        if ch in _CN_DIGITS:
            digit = _CN_DIGITS[ch]
        elif ch == "十":
            section += (digit or 1) * 10
            digit = None
        elif ch == "百":
            section += (digit or 1) * 100
            digit = None
        elif ch == "零":
            continue
        else:
            return None
    if digit is None and section == 0:
        return None
    return section + (digit or 0)


def build_government_document_payload(original_text: str) -> dict[str, Any]:
    """Deterministic structure-fact ledger (v1).

    Pure function; no I/O; never raises on empty text (an empty
    ledger with zero stats is a legal, honest outcome).
    """
    lines = original_text.split("\n")
    # CRLF tolerance: matching happens on \r-stripped lines, while
    # line numbers (the ledger's coordinates) are unaffected
    stripped = [
        line[:-1] if line.endswith("\r") else line for line in lines
    ]

    # --- G1: 条文层级 -----------------------------------------------
    chapters: list[dict[str, Any]] = []
    articles: list[dict[str, Any]] = []
    cn_sections: list[dict[str, Any]] = []
    for idx, line in enumerate(stripped):
        m = _CHAPTER_RE.match(line)
        if m is not None:
            num = m.group("num")
            title = m.group("title") or ""
            chapters.append({
                "line": idx + 1,
                "number": num,
                "ordinal": _cn_numeral_to_int(num),
                "title": title.strip()[:_MAX_TEXT_CHARS],
            })
            continue
        m = _ARTICLE_RE.match(line)
        if m is not None:
            num = m.group("num")
            gist = m.group("gist")
            rest = m.group("rest") or ""
            articles.append({
                "line": idx + 1,
                "number": num,
                "ordinal": _cn_numeral_to_int(num),
                "gist": gist,
                "text": rest.strip()[:_MAX_TEXT_CHARS],
            })
            continue
        m = _CN_SECTION_RE.match(line)
        if m is not None:
            num = m.group("num")
            cn_sections.append({
                "line": idx + 1,
                "number": num,
                "ordinal": _cn_numeral_to_int(num),
                "title": m.group("title")[:_MAX_TEXT_CHARS],
            })

    gist_count = sum(1 for a in articles if a["gist"] is not None)

    # article sequence anomalies: ordinals breaking the
    # strictly-increasing order. Markers, not verdicts — the
    # flagged line may be a quoted run, a table casualty, or the
    # first real article after one.
    sequence_anomalies: list[dict[str, Any]] = []
    prev_ordinal: int | None = None
    for article in articles:
        ordinal = article["ordinal"]
        if (
            ordinal is not None
            and prev_ordinal is not None
            and ordinal <= prev_ordinal
        ):
            sequence_anomalies.append({
                "line": article["line"],
                "number": article["number"],
            })
        if ordinal is not None:
            prev_ordinal = ordinal

    # --- G2: 公文块 ---------------------------------------------------
    gazette_numbers: list[dict[str, Any]] = []
    main_recipient_lines: list[dict[str, Any]] = []
    preamble_lines: list[dict[str, Any]] = []
    drafting_headings: list[dict[str, Any]] = []
    consultative_drafts: list[dict[str, Any]] = []
    effective_count = 0
    effective_samples: list[dict[str, Any]] = []
    for idx, line in enumerate(stripped):
        for m in _GAZETTE_RE.finditer(line):
            gazette_numbers.append({
                "line": idx + 1,
                "text": m.group(0),
            })
        if _MAIN_RECIPIENT_RE.match(line) is not None:
            main_recipient_lines.append({
                "line": idx + 1,
                "text": line.strip()[:_MAX_TEXT_CHARS],
            })
        for m in _PREAMBLE_RE.finditer(line):
            preamble_lines.append({
                "line": idx + 1,
                "text": line.strip()[:_MAX_TEXT_CHARS],
            })
        if _DRAFTING_STATEMENT_RE.match(line) is not None:
            drafting_headings.append({
                "line": idx + 1,
                "text": line.strip()[:_MAX_TEXT_CHARS],
            })
        for m in _CONSULTATIVE_DRAFT_RE.finditer(line):
            consultative_drafts.append({
                "line": idx + 1,
                "text": m.group(0),
            })
        found = len(_EFFECTIVE_CLAUSE_RE.findall(line))
        if found:
            effective_count += found
            for _ in range(found):
                if len(effective_samples) < _MAX_EFFECTIVE_SAMPLES:
                    effective_samples.append({
                        "line": idx + 1,
                        "text": line.strip()[:_MAX_TEXT_CHARS],
                    })

    return {
        "extractor": "government_document_scenario_v1",
        "total_lines": len(lines),
        "chapters": chapters[:_MAX_CHAPTERS],
        "chapter_count": len(chapters),
        "articles": articles[:_MAX_ARTICLES],
        "article_count": len(articles),
        "article_gist_count": gist_count,
        "article_first_line": (
            articles[0]["line"] if articles else None
        ),
        "article_last_line": (
            articles[-1]["line"] if articles else None
        ),
        "cn_sections": cn_sections[:_MAX_CN_SECTIONS],
        "cn_section_count": len(cn_sections),
        "article_sequence_anomalies": sequence_anomalies,
        "article_sequence_anomaly_count": len(sequence_anomalies),
        "gazette_numbers": gazette_numbers[:_MAX_BLOCK_SAMPLES],
        "gazette_number_count": len(gazette_numbers),
        "main_recipient_lines": main_recipient_lines[:_MAX_BLOCK_SAMPLES],
        "main_recipient_count": len(main_recipient_lines),
        "preamble_lines": preamble_lines[:_MAX_BLOCK_SAMPLES],
        "preamble_count": len(preamble_lines),
        "drafting_statement_headings": drafting_headings[:_MAX_BLOCK_SAMPLES],
        "drafting_statement_count": len(drafting_headings),
        "consultative_drafts": consultative_drafts[:_MAX_BLOCK_SAMPLES],
        "consultative_draft_count": len(consultative_drafts),
        "effective_clause_count": effective_count,
        "effective_clause_samples": effective_samples,
        "stats": {
            "chapters_capped": len(chapters) > _MAX_CHAPTERS,
            "articles_capped": len(articles) > _MAX_ARTICLES,
            "cn_sections_capped": len(cn_sections) > _MAX_CN_SECTIONS,
            "gazette_capped": len(gazette_numbers) > _MAX_BLOCK_SAMPLES,
            "main_recipient_capped": (
                len(main_recipient_lines) > _MAX_BLOCK_SAMPLES
            ),
            "preamble_capped": len(preamble_lines) > _MAX_BLOCK_SAMPLES,
            "drafting_capped": len(drafting_headings) > _MAX_BLOCK_SAMPLES,
            "consultative_capped": (
                len(consultative_drafts) > _MAX_BLOCK_SAMPLES
            ),
            "effective_samples_capped": (
                len(effective_samples) >= _MAX_EFFECTIVE_SAMPLES
            ),
        },
        # honest boundary, machine-readable
        "note": (
            "structure-fact ledger: 章/条/cn-section lines are "
            "SHAPE-BASED records (any line starting 第X条/第X章/一、 "
            "is located — quoted runs and explainer samples included; "
            "the identification layer owns the competition decision); "
            "articles carry the verbatim numeral token, parsed ordinal "
            "and optional gist bracket (第X条【条旨】); article lines "
            "swallowed by the table pipeline (修订对照表) are honest "
            "misses; article_sequence_anomalies are markers, not "
            "verdicts; main-recipient ledger covers only the canonical "
            "各省、自治区、直辖市 opening; gazette requires the 〔20xx〕 "
            "brack form; preamble carries the non-特此公告 opening set "
            "(the closing formula belongs to the announcement family); "
            "numerals beyond the parsed 百-range are recorded without "
            "ordinals and never enter the sequence comparison; no "
            "article-aware chunking in v1; unknown shapes are honest "
            "misses, never guesses"
        ),
    }


def attach_government_document_scenario(document: Any) -> None:
    """Stamp the ledger on ``metadata[SCENARIO_METADATA_KEY]``.

    Attach-only: mutates ``document.metadata`` in place, mirroring
    the runtime stamping pattern; document text fields are never
    touched.
    """
    original_text = getattr(document, "original_text", "") or ""
    document.metadata[SCENARIO_METADATA_KEY] = (
        build_government_document_payload(original_text)
    )


__all__ = [
    "SCENARIO_METADATA_KEY",
    "attach_government_document_scenario",
    "build_government_document_payload",
]
