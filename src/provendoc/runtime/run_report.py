"""Run-level consolidated report — runs/{run_id}/reports/run_report.md.

Positioning:
    - index.html is the interactive observatory; run_report.md is the
      **run-level consolidated report** — a full plain-text fact
      snapshot of one run, from collection (archive expansion
      included) through parsing, evaluation, and optimization
      advice: diffable, archivable, and paste-ready for PRs and
      weekly reports.
    - All data comes from the in-memory RunSummary (produced when
      execute() finishes); single-file artifacts are never re-read,
      guaranteeing the same accounting as summary.json.

Content skeleton:
    1. Run metadata (id / time / mode / dataset / elapsed)
    2. Overview stats (success / failure / quality)
    3. Domain distribution + corpus stratification
    4. Archive expansion facts (per-archive member/skip counts +
       per-archive member-parse aggregation)
    5. Failed-file list + failure-mode distribution
    6. Quality aggregation + optimization advice (advisory)
    7. Artifact index
"""
from pathlib import Path
from typing import Any, Dict, List

# Defensive truncation: the report is a snapshot, not a dataset —
# over-long lists fold into counts
_FAILED_FILES_LIMIT = 20
_ARCHIVE_FAILED_LIMIT = 10
_FAILURE_MODES_LIMIT = 15

_DOMAIN_ORDER = [
    "narrative", "structured_config", "spreadsheet", "code",
    "event", "table", "binary", "unknown",
]


def _esc(text: Any) -> str:
    """Escape a markdown table cell (pipes and newlines)."""
    return str(text if text is not None else "").replace("|", "\\|").replace("\n", " ")


def _pct(part: int, whole: int) -> str:
    if whole <= 0:
        return "0.0%"
    return f"{part / whole * 100:.1f}%"


def generate_run_report(run_dir: Path, summary, elapsed_total: float) -> Path:
    """Generate the run-level consolidated report; returns the reports/run_report.md path.

    Args:
        run_dir: this run's directory (runs/{run_id}).
        summary: RunSummary (in-memory object, carries files and archive_expansion).
        elapsed_total: total wall time of execute() (seconds).
    """
    lines: List[str] = []
    cfg = summary.config

    # ── 1. Run metadata ────────────────────────────────────
    lines.append("# Provendoc Run Report")
    lines.append("")
    lines.append(f"- **Run ID**: `{summary.run_id}`")
    lines.append(f"- **Time**: {summary.timestamp}")
    lines.append(f"- **Mode**: {cfg.runtime_mode.upper()}")
    lines.append(f"- **Policy**: {cfg.policy_name}")
    lines.append(f"- **Dataset**: `{cfg.dataset_dir}`")
    if getattr(cfg, "description", ""):
        lines.append(f"- **Description**: {cfg.description}")
    lines.append(f"- **Elapsed**: {elapsed_total:.1f}s")
    lines.append("")

    # ── 2. Overview stats ──────────────────────────────────
    s = summary
    lines.append("## Overview")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | --- |")
    lines.append(f"| Total files | {s.total_files} |")
    lines.append(f"| Success | {s.success_files} ({_pct(s.success_files, s.total_files)}) |")
    lines.append(f"| Failed | {s.failed_files} ({_pct(s.failed_files, s.total_files)}) |")
    if s.avg_quality_overall:
        lines.append(f"| Avg quality score | {s.avg_quality_overall:.3f} |")
    if s.avg_quality_confidence:
        lines.append(f"| Avg confidence | {s.avg_quality_confidence:.3f} |")
    filt = s.quality_filtered or {}
    filt_overall = filt.get("overall")
    if filt_overall is not None:
        lines.append(
            f"| Filtered quality score (meaningful only) | {filt_overall:.3f}"
            f" ({filt.get('meaningful_count', 0)} meaningful) |"
        )
    lines.append("")

    # ── 3. Domain distribution + corpus stratification ─────
    domain_stats: Dict[str, Dict[str, int]] = {}
    for f in s.files:
        entry = domain_stats.setdefault(
            f.domain, {"total": 0, "success": 0, "failed": 0},
        )
        entry["total"] += 1
        entry["success" if f.success else "failed"] += 1
    if domain_stats:
        lines.append("### Domain distribution")
        lines.append("")
        lines.append("| Domain | Files | Success | Failed | Success rate |")
        lines.append("| --- | --- | --- | --- | --- |")
        for domain in sorted(
            domain_stats,
            key=lambda d: (_DOMAIN_ORDER.index(d) if d in _DOMAIN_ORDER else 99, d),
        ):
            st = domain_stats[domain]
            lines.append(
                f"| {_esc(domain)} | {st['total']} | {st['success']} | "
                f"{st['failed']} | {_pct(st['success'], st['total'])} |"
            )
        lines.append("")

    tier_snapshot = s.corpus_tier_snapshot or {}
    tiers = tier_snapshot.get("tiers") or {}
    if tiers:
        lines.append("### Corpus stratification")
        lines.append("")
        lines.append("| Tier | Count | Share |")
        lines.append("| --- | --- | --- |")
        for tier, info in sorted(
            tiers.items(), key=lambda kv: -kv[1].get("count", 0),
        ):
            lines.append(
                f"| {_esc(tier)} | {info.get('count', 0)} | {info.get('pct', 0):.1f}% |"
            )
        lines.append("")

    # ── 4. Archive expansion (collection-stage facts) ──────
    ae = s.archive_expansion or {}
    archives = ae.get("archives") or []
    lines.append("## Archive expansion (collection stage)")
    lines.append("")
    if not archives:
        lines.append("No archive inputs in this run.")
        lines.append("")
    else:
        lines.append(
            f"{len(archives)} archives → extracted "
            f"{ae.get('extracted_members', 0)} member files into the domain "
            f"parsers ({ae.get('depth_stops', 0)} depth stops)."
        )
        lines.append("")
        lines.append("| Archive | Format | Members | Extracted | Skipped (unsupported/oversize/unsafe/duplicate) | Notes |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for a in archives:
            skipped = a.get("skipped") or {}
            skip_cell = "/".join(
                str(skipped.get(k, 0))
                for k in ("unsupported", "oversize", "unsafe", "duplicate")
            )
            notes = "; ".join(a.get("notes") or [])
            lines.append(
                f"| `{_esc(a.get('archive', '?'))}` | {_esc(a.get('format'))} "
                f"| {a.get('members', 0)} | {a.get('extracted', 0)} "
                f"| {skip_cell} | {_esc(notes) or '—'} |"
            )
        lines.append("")

        # Per-archive member-parse aggregation (merged output: members
        # parse as usual, results grouped for presentation)
        member_prefix = {
            a.get("archive", ""): a for a in archives
        }
        per_archive: Dict[str, Dict[str, Any]] = {
            name: {"ok": 0, "failed": 0, "domains": {}, "errors": []}
            for name in member_prefix
        }
        for f in s.files:
            rel = str(f.relative_path).replace("\\", "/")
            for name in member_prefix:
                if name and rel.startswith(name + "/"):
                    bucket = per_archive[name]
                    if f.success:
                        bucket["ok"] += 1
                    else:
                        bucket["failed"] += 1
                        if len(bucket["errors"]) < _ARCHIVE_FAILED_LIMIT:
                            bucket["errors"].append((rel, f.error))
                    bucket["domains"][f.domain] = (
                        bucket["domains"].get(f.domain, 0) + 1
                    )
                    break
        lines.append("### Member parse results (merged output)")
        lines.append("")
        for name, bucket in per_archive.items():
            parsed = bucket["ok"] + bucket["failed"]
            domain_cell = ", ".join(
                f"{d} {c}" for d, c in sorted(bucket["domains"].items())
            ) or "—"
            lines.append(
                f"- **`{_esc(name)}`**: {parsed} members parsed — "
                f"✅ {bucket['ok']} / ❌ {bucket['failed']} ({domain_cell})"
            )
            for rel, err in bucket["errors"]:
                lines.append(f"  - `{_esc(rel)}`: {_esc(err)}")
        lines.append("")

    # ── 5. Failed files + failure modes ────────────────────
    failed_files = [f for f in s.files if not f.success]
    lines.append("## Failures & warnings")
    lines.append("")
    if failed_files:
        shown = failed_files[:_FAILED_FILES_LIMIT]
        lines.append(f"{len(failed_files)} failed files (showing first {len(shown)}):")
        lines.append("")
        lines.append("| File | Error |")
        lines.append("| --- | --- |")
        for f in shown:
            lines.append(f"| `{_esc(f.relative_path)}` | {_esc(f.error)} |")
        if len(failed_files) > len(shown):
            lines.append("")
            lines.append(f"… {len(failed_files) - len(shown)} more omitted.")
        lines.append("")
    else:
        lines.append("All files parsed successfully; no failures.")
        lines.append("")

    mode_dist: Dict[str, Dict[str, int]] = {}
    for f in s.files:
        seen = set()
        for mode in (f.failure_modes or []):
            entry = mode_dist.setdefault(mode, {"files": 0, "count": 0})
            entry["count"] += 1
            if mode not in seen:
                entry["files"] += 1
                seen.add(mode)
    if mode_dist:
        lines.append("### Failure-mode distribution")
        lines.append("")
        lines.append("| Mode | Files affected | Total occurrences |")
        lines.append("| --- | --- | --- |")
        ranked = sorted(mode_dist.items(), key=lambda kv: -kv[1]["files"])
        for mode, entry in ranked[:_FAILURE_MODES_LIMIT]:
            lines.append(f"| {_esc(mode)} | {entry['files']} | {entry['count']} |")
        if len(ranked) > _FAILURE_MODES_LIMIT:
            lines.append("")
            lines.append(
                f"… {len(ranked) - _FAILURE_MODES_LIMIT} more modes omitted."
            )
        lines.append("")

    # ── 6. Quality aggregation + optimization advice ───────
    dims = s.quality_filtered_dimensions or {}
    if dims:
        lines.append("## Quality dimension aggregation (filtered)")
        lines.append("")
        lines.append("| Dimension | Mean |")
        lines.append("| --- | --- |")
        for dim, val in sorted(dims.items()):
            lines.append(f"| {_esc(dim)} | {val:.3f} |")
        lines.append("")

    opt = s.optimization_summary or {}
    rec = opt.get("global_recommendation") or {}
    if rec:
        lines.append("## Optimization advice (advisory, adopted between runs)")
        lines.append("")
        lines.append(
            f"- boundary_mode: **{rec.get('boundary_mode') or 'n/a'}**"
            f" (votes {rec.get('boundary_votes') or {}})"
        )
        lines.append(f"- scale_median: **{rec.get('scale_median') or 'n/a'}**")
        per_cat = opt.get("per_category") or {}
        if per_cat:
            lines.append(
                f"- covers {len(per_cat)} categories"
                f" (sampled {opt.get('sampled_files', 0)} files)"
            )
        if opt.get("errors"):
            lines.append(f"- ⚠️ {len(opt['errors'])} files failed the search")
        lines.append("")

    # ── 7. Artifact index ──────────────────────────────────
    lines.append("## Artifact index")
    lines.append("")
    lines.append(f"Run directory: `{Path(run_dir).resolve()}`")
    lines.append("")
    lines.append("| Artifact | Path |")
    lines.append("| --- | --- |")
    lines.append("| Interactive observatory (main entry) | `reports/index.html` |")
    lines.append("| Aggregated summary | `summary.json` |")
    lines.append("| Parse snapshot (raw + DQR) | `raw/` |")
    lines.append("| Structured output (three granularities) | `representation/` |")
    lines.append("| Presentation-layer markdown | `markdown/` |")
    lines.append("| Unified evaluation (quality + failure modes) | `evaluation/` |")
    lines.append("| Strategy-search conclusion | `optimization/optimization_summary.json` |")
    lines.append("| RuntimeProfiler aggregation | `optimization/profile_summary.json` |")
    lines.append("| Run-level trace (when debug enabled) | `debug/run_trace.json` |")
    lines.append("")

    report_path = Path(run_dir) / "reports" / "run_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path
