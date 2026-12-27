# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Two notes before the entries:

1. **Naming history.** This project was renamed three times in October 2026,
   before its first public release: OmniIngestion → Chainmark → AnchorDoc →
   Provendoc. Because no release ever shipped under the old names, the
   legacy configuration sections (`[anchordoc]`, `[chainmark]`, `[omni]`)
   are simply unrecognized — no deprecation aliases are carried. The git
   history was normalized to English Conventional Commits in October 2026
   (a local history rewrite); commit hashes cited in older internal records
   refer to the pre-rewrite history and are historical only.
2. **Benchmark claims discipline.** Competitive comparisons are run under
   preregistered protocols with symmetric reporting — defeats and null
   results are reported alongside wins, and the current external caliber is
   frozen in the claims-freeze register. This changelog therefore records
   *that* benchmark rounds exist and what tooling landed, without quoting
   win/loss numbers; outcomes live in the frozen round reports.

## [Unreleased]

## [0.2.0] - 2026-12-27

> 说明 / Note: 0.1.0 / 0.1.1 是对外发布线（2026-11-16，code-only 首发）；
> 0.4.0 / 0.5.0 是重构前的内部版本号。本版为对外发布线的第一次功能性版本，
> 自 0.1.x 起的全部变更都汇总于此（含下方 11-13 → 12-17 的审计与修复批次）。

### Added — LLM-as-retriever 两轮块请求协议（vector-free retrieval）

- `BlockRequestSession`（`core/retrieval/block_request.py`）：
  transport-agnostic 的两轮状态机。round 1 只发送合成内容索引
  （`build_content_index`）+ 问题；模型回复要读的 block id；
  round 2 只发送这些被点名的块（原文逐字，id 前缀可引用）。
- 选块解析的诚实规则：支持 `[3]` / `[125-245]` 区间与纯数字行；
  越界 id 进 `rejected_ids` 而不是静默改写；无法解析的回复置
  `parse_error` 并返回空列表（由调用方决定是否重问）。
- `coverage` 暴露「选中 / 全量」字符比——模型要全部也是合法结果，
  不隐藏。SDK 入口：`provendoc.sdk.retrieval.indexed_retrieval(data, question)`。
- 实测（2026-12 内部 A/B）：超大文档问题集上 4/4 对，全文件直传
  0/4，上下文约为全量的 29%。
- 配套：`export` 的 content index 合成（任意文档可生成）、
  size-bounded markdown 分段；测试 `tests/retrieval/test_block_request.py`。

### Fixed — 2026-11-13 five-angle review remediation batch

- Dependency honesty: `pandas` is no longer a core dependency. Both
  import sites (`parsers/csv_parser.py`, `parsers/pandas_backend.py`)
  already guard it with honest fallback messages; the hard declaration
  contradicted the code and the README's "no heavy deps" claim. It
  now lives in the `spreadsheet` extra (compatibility engine) and in
  `all`.
- REST API opt-in authentication: setting `PROVENDOC_API_KEY` (or
  passing `create_app(api_key=...)`) gates every `/api/v1/*` request
  behind a matching `X-API-Key` header (401 on miss, constant-time
  comparison via hmac.compare_digest); `/health` and `/ui/` stay
  open. Unset keeps the zero-config local behavior. Previously the
  file-upload + durable-job REST API had no auth path at all while
  being advertised for remote deployment.
- CI: new `deps-audit` job runs pip-audit over the `.[all,dev]`
  install surface, so known CVEs in optional binary backends
  (PyMuPDF, torch/mineru) are machine-gated instead of relying on
  installers to watch upstream advisories.
- README/SECURITY wording de-hyped: the invisible-carrier census is
  labeled detect-and-disclose (observation only, no interception or
  sanitization, disposition is downstream policy), replacing the
  overclaiming "injection-surface hardening" framing.
- Repo hygiene: `_adv_tmp/` (261 files, 19.1 MB of one-shot probes,
  batch logs, and debug RTFs) deleted per R12.
- New `tools/perf_smoke.py` for single-process parse+chunk smoke
  numbers (explicitly not a claims_freeze benchmark). First reading
  on the dev machine: ~76 ms/file steady-state on ~10 KB samples,
  first CSV parse pays ~1.3 s lazy init, and 1.5 MB JSON dumps took
  5-13 s per file — a real perf finding, deliberately not fixed in
  this batch.
- Hygiene errata + mechanism: `_adv_tmp/` resurfaced on 2026-11-14
  as the in-flight p11 medical-report batch's local work zone
  (probe scripts, census payloads, and root-batch logs relocated
  into it). R12 disposition unchanged — batch-close deletes it.
  To stop recurrence depending on memory, `tools/local_gate.py`
  gains a `hygiene:root` stage that fails on root-level one-shot
  artifacts (`_*.log`, `_probe_*.py`, `_diag_*`, `_scan_*`,
  `full_*`) and on empty resurrected `runs/`/`jobs/` shells.

### Changed — prereg narrative alignment + lock v7 backfill (2026-11-14)

- Narrative alignment: CONTRIBUTING's blanket "preregistration
  discipline" (every behavior change needs a prereg document first)
  contradicted the constitution (specs/CONSTITUTION.md §1/§4):
  preregistration applies only where seeing numbers would tempt
  changing rules — measurement/evaluation rounds. CONTRIBUTING and
  the README evaluation bullets now say what the machine actually
  enforces: exactly one live protocol version, SHA-locked by
  `evalkit/prereg_lock.py`; superseded rounds are read-only dead
  archives with zero ceremony; ordinary behavior changes follow the
  minimal process.
- Lock backfill: prereg lock v6 was silently drifted — the privacy
  anonymization batch (dc8f9048) edited the locked
  `specs/external_opponent_eval_design_v1.md` without a manifest
  bump, leaving `--check` red on HEAD. Lock v7 re-freezes current
  state with the drift origin recorded in its manifest note; v6
  stays as history; the judging layer changed zero bytes, so no
  corpus re-run is required.

### Changed — dotfile parser monolith split (2026-11-14)

- dotfile_json_yaml_parser.py (2,625 lines, the largest file in
  src/) split into four layered modules with zero behavior drift:
  dotfile_semantics.py (shared primitives — identity maps, severity
  tables, rule-entry parsing, YAML token view, reference
  registration, glob classification), dotfile_tool_profiles.py
  (ESLint/Babel profile builders + loader-divergence disclosure),
  dotfile_discovery.py (discovery tables, legacy merge, target
  matching, effective rules, package.json embedded-config
  registration), and the original module keeping the parser class,
  failure document and markdown rendering plus back-compat
  re-exports (`as`-form explicit re-exports) so every external
  import path (16 test files, json_parser) is unchanged. Max module
  size drops to 799 lines. Code was moved verbatim by an
  AST-slicing script, not retyped; the one unavoidable seam —
  discovery calling the parser class — became a guarded lazy
  import matching json_parser's existing pattern.

### Fixed — tooling robustness: budget console encoding + temp-dir leak gate (2026-11-14)

- `tools/mypy_budget.py` printed its Chinese summary through the
  console's legacy encoding on Windows GBK consoles, crashing with
  UnicodeEncodeError and exit 1 while the budget itself passed —
  a fake red. Streams are now reconfigured with
  `errors="replace"` (same guard as prereg_lock), so the exit code
  reflects the budget only. Its TemporaryDirectory also gains a
  `mypy_budget_` prefix: a hard kill skips the context-manager
  cleanup and leaks a temp dir at repo root (one such leak,
  `tmpfjj4ie8t/`, was found in the wild), and the prefix makes the
  leak identifiable.
- `tools/local_gate.py` `hygiene:root` now also fails on leaked
  temp directories at repo root (mkdtemp-style `tmp*` names and
  `mypy_budget_*`), closing the gate blind spot that let the
  leaked dir sit unnoticed.

### Changed — four-domain dimension taxonomy refactor: three-question comprehensive dimensions (dimension_taxonomy_refactor_prereg_v1)

- Table / event / code scored dimensions collapsed from named
  sub-check dimensions (six / six / five) to comprehensive
  three-question dimensions — unit_coherence, relation_continuity,
  provenance_fidelity (table & event keep all three at uniform 1/3;
  code surfaces the two applicable at 0.5/0.5, provenance fidelity
  being structurally satisfied by chunk=source and reported as
  evidence only); config keeps its existing three dimensions
  (mapping registered in the prereg, zero code change). Profile
  versions bumped: table_quality_v2.0, event_quality_v2.0,
  code_quality_v3. Admission basis: 916-file spreadsheet corpus
  shows four sub-check dimensions constant 1.0 and code three
  dims r=+1.000 — sub-check granularity carried no ranking
  information, so the honest taxonomy is the three questions.
- Sub-check raw scores demoted to an evidence layer: exposed under
  original names in `observations` (config carries its established
  `observation_policy` marker from the v1.2/v1.3 precedent; the
  three refactored domains expose bare `name: float | None`
  entries per prereg §2.4) for annotation reference and issue
  attribution only. `QualityBackedInvariant._dim_value`
  resolves profile→observations fallback and issue propagation
  matches dimension or subcheck keys, so the invariant track and
  gate severity semantics are unchanged — verified by a 3168-file
  v1/v2 full-corpus comparison with zero drift on
  invariant_ledger_status / redline_count / gate_status /
  error_count across all four domains.
- Registered behavior drifts: no-formula spreadsheet cap 5/6 → 2/3
  (dimension count changed, cap = (n-1)/n semantics preserved);
  all-N/A dimensions now surface domain-level status
  `not_applicable` with quality_score=None (honest absence, not
  zero) while the evaluator-layer structural overall remains 0.0 —
  the two-layer distinction is deliberate. Annotation package
  regenerated as `four_domain_quality_v2` (96 samples = 20+4 per
  domain, sub-format stratified, 4 embedded duplicates per domain;
  unscorable files separated and reported instead of crashing the
  builder — 84 spreadsheet no-data files are listed, not scored).
- Tests synced per the prereg §4 preauthorized list (17 files
  total — 10 landed with the initial commit, 7 including the
  scoring-sensitivity contract A/B/E locks and the invariant.py
  dual-key issue propagation landed in a follow-up completeness
  commit after an audit found them stranded in the working tree;
  mechanical renames + recalculated caps with rounding tolerance);
  prereg batch 241/241 green; broader targeted suites 85/85,
  35/35, 54/54. Full-regression residuals (doc_freshness count,
  security_log_hygiene `_build_metadata`) belong to parallel WIP
  changes outside this batch's pathspec and were re-attributed
  with evidence; the toml linear-timing failure was re-verified
  green once the annotation build released the CPU.

### Changed — representation registry single source of truth + stamp sequence runner + degradation facts (pipeline_consolidation_prereg_v1)

- The suffix→representation-class mapping existed as four hand-synced
  surfaces (universal_parser lazy dict, sdk client `_REPR_MAP`,
  client `_get_representation` if-chain, strategy_optimizer
  `_REPR_MAP`) that had measurably drifted. All four now delegate to
  the new `core/pipeline/representation_registry.py`
  (`get_representation_class` / `create_representation` /
  `representation_factory`; `accepts_strategy` capability carried per
  spec, factory adapts callables so the strategy contract is uniform).
  Behavior changes registered: B1 cargo.lock / .envrc coverage
  completed in the two surfaces that lacked them; B2 optional-
  dependency passthrough preserved; B3 code-family suffixes resolve
  through the same registry (single `CODE_FAMILY_SPEC` + lazy
  `code_family_suffixes()`); B4 unknown suffixes return `None` at all
  three entry points.
- The cross-cutting stamp sequence (ingestion_status →
  engineering_keys → content_completeness → input_integrity →
  sensitive_candidates → dual_naming → content_sources →
  [config_validation] → security_defaults → [scenario]) was
  hand-copied at four sites (two entry points × normal/mismatch).
  New `core/pipeline/pipeline_stamps.run_stamp_sequence` is the
  single frozen sequence; per-site differences are explicit
  `StampContext` flags (client has no configuration policy source →
  skips config_validation; mismatch path has no scenario).
- Stamp modules previously swallowed `except Exception` silently, so
  failure and honest absence were indistinguishable on the output
  face. New additive fact code `metadata["pipeline_degraded"]` via
  `record_degradation` — key absent = no degradation; key present =
  enumerable events (cap 20 + truncated flag). Registered at both
  defense lines: in-module catch sites and the runner's
  `_stamp_step` fallback.
- Root cleanup: five stale scratch artifacts removed; `_quarantine/`
  retained. Lock-step maintenance comments for the retired mapping
  surfaces rewritten to name the registry. 21 new tests
  (`test_representation_registry.py`, `test_pipeline_stamps.py`),
  18 existing test files rewired to registry/stamp assertions;
  ruff/mypy clean on touched files.

### Changed — uniform baseline weights for all four scored domains (uniform_baseline_calibration_prereg_v1)

- Canonical `WEIGHTS` are now uniform 1/n across every scored domain:
  table six dimensions 1/6, event six dimensions 1/6, code five
  dimensions 0.2, config three dimensions 1/3. Profile versions
  bumped (table_quality_v1.2, event_quality_v1.1, config_quality_v1.4,
  code_quality_v2); config explicitly no longer preserves the v1.1
  canonical ratios. Admission-evidence basis: ±50% weight perturbation
  leaves sample ranking intact (Spearman ≥ 0.9978), so ordering is
  weight-insensitive and a zero-information uniform prior is the honest
  baseline until corpus evidence justifies otherwise. Behavior drifts
  registered: N/A dimension cost uniformly 1/n; no-formula spreadsheet
  cap 0.90 → 5/6. Sensitivity contract A rewritten as asymmetric
  ±0.1 perturbation (equal-weight swap is now a zero perturbation);
  new contract E locks the uniform baseline (all-equal weights +
  sum≈1) — future deviation requires corpus evidence + new prereg +
  user sign-off. 13 test files synced, 434 passed.

### Changed — dead parameter removal + constant hoisting (dead_param_cleanup_prereg_v1)

- Removed the unreachable 0.35 floor on code `ast_integrity`
  (algebraically neutral: the branch it guarded is provably dead);
  hoisted `NO_FORMULA_OVERALL_CAP`, formula weights, and three config
  dimension constants to named module constants; contract C extended
  to a full-range staircase lock (n∈[0,200], `0.95 − min(0.45, 0.05n)`).
  367 targeted tests passed.

### Added — scoring sensitivity contract (scoring_sensitivity_prereg_v1)

- New `tests/test_scoring_sensitivity.py`: parameter changes must move
  scores (contract A: weight perturbation preserves structure; B: score
  follows dimension deltas; C: chunk-count scaling law; D: version
  string propagation; E added later by the uniform-baseline batch).
  13 cases green.

### Added — scoring calibration corpus (scoring_calibration_corpus_prereg_v1)

- New mutation kit (`tests/calibration/mutators.py`,
  representation-layer mutations only: drop / shrink / strip-metadata)
  plus per-domain calibration fixtures; contract test
  `tests/test_scoring_calibration.py` asserts every scored dimension
  can produce a strict open-interval (0,1) middle score and that it
  propagates to overall — falsifying the binary-only assumption for
  six dimensions that previously only ever scored 0.0/1.0 on the
  single-class corpus. Evaluator source untouched.

### Fixed — optimizer facade domain guard + run-layer filter (optimizer_code_bypass_prereg_v1)

- `StrategyOptimizer.optimize()` no longer silently mis-parses
  unsupported suffixes as plain text (TxtParser fallback): corpus
  evidence (2026-10-25) showed `optimize()` on `.py` files emitted
  confident-looking wrong-domain recommendations (code parsed as
  text, plain_text profile, e.g. best_score 0.78 on a Flask app).
  Suffixes outside `_PARSER_MAP` (txt / markdown-family / yaml /
  yml / toml) now return an honest `not_applicable` result —
  early_exit-shaped contract, no exception — which also covers
  structured suffixes (`.csv`, `.json`) and narrative-family
  suffixes whose parser is not wired into the facade (`.docx`,
  `.pdf`, …). Whitelisted suffixes: zero behavior change.
- `run_strategy_optimization` filters non-narrative files before
  sampling (defense in depth: `provendoc_run` feeds unfiltered file
  sets into this path, so run artifacts no longer depend on the
  facade guard alone) and reports a `skipped_non_narrative` count;
  an all-filtered run now returns an honest empty summary instead
  of a bare `{}`.
- `code_heavy` profile stays manual opt-in by evidence: top-6
  code-heavy markdown docs scored identically under markdown() and
  code_heavy() profiles (markdown's controlled space already
  includes structural_block), so auto-routing would change nothing
  while halving the candidate space; docstring carries the note.

### Added — code-domain engineering facts (parser-level alignment with txt)

- Code domain now carries the four parser-level engineering keys the
  txt domain has had since 2026-09-29 (`code_engineering_facts_prereg_v1`,
  corpus-evidenced, all additive / silent-degradation / zero behavior
  change, wired once in `BaseCodeParser.parse` for 30+ languages):
  document-level `parse_status` three-state derivation (ok/empty →
  complete, recovered/degraded → partial, failed → failed, frozen
  reason order); `decode_errors` with a new `utf8_corrupt_suspected`
  observation tier — corpus evidence showed 18/20 corrupt-byte files
  silently masked by exotic single-byte codecs (cp775/mac_iceland/…)
  that decode anything without failing, so a strict-UTF-8 probe
  registers the first error offset as suspicion only (legitimate
  multibyte encodings like gb18030 decode cleanly and are never
  flagged); two-view `output_views` (code cleaner never rewrites code,
  so no third display view is claimed); reproducible `parse_config`
  snapshot (parser/language/encoding/tolerant + stable config_hash).

### Added — parsers & representations

- PDF: text-layer six-state panel (`pdf_parsing_user_spec_v1`); evidence
  layers for annotations, page geometry, and watermark/carrier detection;
  one shared table-finder pass across evidence extractors (perf).
- Legacy Word: `.doc`/`.dot` CFB parsing via the `[MS-DOCMD]` piece table;
  diagram, footnote, and security evidence channels in DOCX.
- Presentation family: unified `presentation_nodes` tree for PPTX; CFB
  evidence tier for legacy binary PowerPoint (`.ppt`); Escher shape-level
  location, notes channel, and hyperlink registry; OMML formula fact
  channel; media/OLE/chart/SmartArt facts; standalone ODP parser with the
  same unified node tree.
- reStructuredText: structure-preserving parsing in four batches — static
  structure layer with three-state status, deep-evidence keys
  (prereg v2, D1–D6), project-mode key finalization with `conf.py` static
  facts, and structure-preserving Sphinx-project dirty-tree corpora.
- RTF: family v2 — structure evidence with parsed tables, image assets,
  dirty corpus, coverage keys, and `.rtx` sniff routing.
- TXT: fragment defense (tiny-unit coalescing, orphan lead-in merging into
  code chunks), fixed-width-table recovery candidacy, and engineering-gap
  closure per prereg.
- Event formats: log-format family recognition, JSONL envelope
  fingerprinting, recovered-event source line spans.
- Tables: runtime limits wired into legacy Excel backends and Parquet;
  unified `ExcelParser` family via subclass hooks.
- Object-level *unresolved registries* (honest-failure records) rolled out
  across all domains: txt, jsonl, config, code, docx/pdf, pptx, epub,
  spreadsheet, and more.

### Added — security

- Document ingestion security register v1: top-10 first batch (magic-number
  gate, zip-bomb defense), invisible-carrier census wired into bypassing
  parsers, log-plane hygiene, security corpus registry, and fuzz
  differential testing.
- Oversize-structure runtime limits (register #7) for Excel/CSV/DOCX/PPTX
  and Parquet; per-format carrier coverage matrix frozen.
- Invisible-character registries extended (e.g. `U+E0001` LANGUAGE TAG).

### Added — evaluation & observability

- RSE (representation structure evaluation) surface, renamed from the
  retired CQI vocabulary per `rse_naming_spec` (envelope key,
  `RSE_VERSION`, module rename, terminology sweep).
- Three-layer RE evaluation envelope (quality/gate/capability); proposed
  profile schema freeze with a seeded recommendation engine.
- DQR four-dimension discrimination tests (preregistered); warning
  two-source tiered aggregation view (`tiering_v1`).
- Runtime report payload sampling, version manifest stamping
  (parser/chunker version + configuration fingerprint), atomic writes,
  and batch lifecycle logging.

### Added — platform

- REST API with durable batch jobs, worker pool, and the `/ui` tuning
  console; OpenAPI docstrings for all endpoints.
- LangChain and LlamaIndex adapters shipped from the `src` package with
  independent CI jobs; SDK split into focused delegate modules.
- CI: mypy gate with an error-budget ratchet (later cleared to zero),
  Windows runner, coverage reporting, Python 3.13 in the matrix, and an
  84% coverage fail-under gate.
- Competitive benchmark suite, retrieval-e2e (Natural Questions) suite
  with QA-level validation and guardrails, and associated evaluation
  tooling. Reliability rounds v2–v11 ran under preregistered protocols
  with symmetric reporting; the external claims caliber is frozen in the
  claims-freeze register (v4). QA-level downstream validation returned a
  preregistered null result, archived as-is.

### Added — scenario layer (invoice first)

- L2 scenario recognition: `core/scenario/resolver.py` resolves the
  frozen `domain_signals` evidence families into a single scenario
  label (`metadata["scenario"]` with basis / runner_up / resolution
  trace; zero new detection), injected uniformly in `UniversalParser`.
- Invoice scenario chain (prereg A–E): dirty-text salvage with a
  merged original-coordinate ledger and line map, dual-family anchor
  fields (Chinese / Western), multi-witness arbitration,
  uppercase-vs-lowercase amount cross-checks, line-item extraction
  with arithmetic invariants, and line-boundary-only chunking with
  coverage/integrity invariants; the full ledger is stamped on
  `metadata["invoice_scenario"]` and surfaced verbatim (never
  scored) in the DQR.
- PDF invoice KIE rewritten around anchor evidence (two template
  families, honest nulls; the fake-number tier removed), emitting
  `metadata["invoice_fields"]` and structured `ocr_unresolved`.
- SDK export: `export_invoice` — the Chinese-key invoice field
  framework per `specs/invoice_export_prereg_v1` (frozen
  2026-10-13), pure presentation layer with honest stubs.

### Added — domain investment policy v1 (scenario-era resourcing)

- `specs/domain_investment_policy_v1.md` (frozen 2026-10-14):
  with the scenario direction established, investment concentrates
  on `narrative` (core — the sole domain carrying scenario
  development); `structured_config` / `spreadsheet` / `code` /
  `record_stream` enter maintenance mode (frozen — existing
  parsers / RSE / tests keep running, defects keep getting fixed,
  no new suffixes, no new features).
- `DomainInfo.investment` field added to the domain registry and
  surfaced via `GET /api/v1/domains`. Deliberately separate from
  `status`, which still governs runtime suffix selection — frozen
  domains keep `status="active"` so `get_all_supported_suffixes
  (active_only=True)` output is unchanged (thinning, not
  amputation).

### Added — scenario layer v2 (nine families, six labels, framework registry)

- Implemented ahead of the prereg freeze per an explicit user
  decision on 2026-10-14 ("build all of it, add email and
  announcement, wire it up, don't wait for the freeze"); recorded
  in `specs/scenario_framework_prereg_v1.md` (renamed from the
  draft name at the 2026-10-25 freeze-backfill) — the spec
  remains DRAFT and will be reconciled against the landed code at
  freeze time.
- `domain_signals` v2: two new evidence families — `email`
  (header_from / to / subject / date / message_id / quoted_reply;
  message_id is a strong kind) and `announcement` (closing_formula
  like 特此公告 — strong, heading, issuance fields, document number,
  formal opening, forwarded notice). Both marker sets are honestly
  noted as **not yet corpus-calibrated** (the original seven stay
  frozen from the 4,533-file calibration); backfill planned in the
  next corpus cycle. Extractor bumped to `domain_signals_v2`.
- Scenario resolver v2: eligible families extended to five (plus
  fallback), label set now `academic_paper` / `invoice` /
  `tech_standard` / `email` / `announcement` / `general_prose`.
  Extractor bumped to `scenario_resolver_v2`.
- New scenario framework registry (`core/scenario/frameworks.py`):
  pure `FRAMEWORKS` dict mapping each label to parser / cleaning /
  representation / RSE-invariant profiles plus a scenario-chain
  mount; single dispatch entry `attach_scenario_chain` replaces
  the hardcoded invoice-only `if` in `universal_parser`. Two
  independent gates preserved — framework fallback (unknown label
  → general_prose framework) and label fallback (watchlist
  mislabels can only land in the generic framework).
- New academic-paper scenario chain: a structural-facts ledger on
  `metadata["academic_paper_scenario"]` — pure localization of
  abstract / keywords / References lines, citations, formulas, and
  numbered headings over `original_text` (list items capped at
  200/200/100 with a `capped` flag). Zero repair, zero rewriting,
  no salvage, no text mutation; coordinates point back into the
  original text and stay auditable.
- New audit dimensions `scenario_quality` (label presence,
  evidence-trace presence, fallback rate, dangerous runner-up
  margins, label distribution; extractor `scenario_quality_v1`)
  and `scenario_invariants` (per-chain ledger invariants:
  invoice_v1 — every line item inside a chunk's line range;
  academic_paper_v1 — ledger coordinates within 1..total_lines).
  Observation only, no thresholds, so scenarios cannot be
  tuned-to-the-audit. The DQR now passes both scenario ledgers
  (`invoice_scenario` / `academic_paper_scenario`) through
  verbatim and unscored.
- 29 new tests in `tests/test_scenario_layer_v2.py`; version
  assertions updated in the affected existing test files
  (`domain_signals_v1→v2`, `scenario_resolver_v1→v2`).

### Added — business_records blind-test follow-up (anchor OCR noise + image scenario wiring)

- Western invoice anchors gained OCR camera-scan noise tolerance
  (`western_invoice_anchor_ocrnoise_prereg_v1`, evidence: 8-doc
  business_records test blind run): separators accept space-before-punct and
  up to two punct runs (`Invoice no . : 99-SF2058`), amounts
  tolerate whitespace around the decimal dot (`543 .00`, recorded
  as-is), and a new `invoice_number_colon_spaced` pattern captures
  split-token values (`INVOICE : A 14708`) — mutually exclusive with
  the colon form by a mandatory space, full-word prose prefixes
  rejected. Chinese patterns untouched.
- Image parser exit-4 now stamps `metadata["domain_signals"]` from
  the OCR text (same convention as the seven narrative parsers),
  closing an intent-vs-implementation gap where the module contract
  promised the scenario chain would activate but the SDK router
  never saw the evidence: on rerun, a camera-scanned Chinese VAT
  invoice (research-restricted camera-scan sample) activated the invoice
  scenario end-to-end and
  extracted two fields where it previously produced no label at all.
  Failure exits (1/2/3) deliberately do not stamp (absence is not
  failure).
- Recorded finding, no change: image OCR `_effective_dpi` is not
  the bottleneck for photograph-quality scans (118 dpi render
  already exceeds native resolution); the mojibake root cause is
  image quality needing preprocessing (binarization/deskew),
  deferred to a future batch.
- Regression: 301 tests across invoice/scenario/domain-signals/
  image-route suites pass; 12-doc rerun shows 3 family flips to
  western with fields extracted, zero regressions on the two honest
  non-invoice rejections, and two heavily damaged scans kept at the
  honest default family rather than loosening value-shape gates.

### Added — OCR probe on research-restricted scans (null result) + 38-image readability census

- Probe batch (`invoice_ocr_preprocess_probe_2026-10-16.md`, renamed
  2026-10-28 per `specs/corpus_privacy_prereg_v1.md`) tested
  whether zero-dependency preprocessing could rescue the mojibake
  camera scans: grayscale, percentile contrast stretch, Otsu
  binarization, downscale (tesseract estimates 633 dpi effective —
  glyph oversizing), and PSM modes. **All null for Chinese text**
  (Arabic numerals read consistently, Han glyphs never recover) —
  root cause is perspective/lighting, requiring OpenCV-grade
  quad-warp, which stays a future batch behind an explicit optional-
  dependency decision. Null result recorded, no code change.
- Full 38-image census of the camera-scan invoice corpus through the SDK pipeline:
  **10 active** (invoice scenario end-to-end, 0–3 KIE fields each),
  **21 partial** (Chinese anchor words recognized but the frozen
  calibrated invoice markers miss OCR-injected spaces inside
  keywords — a Chinese-marker noise-tolerance topic that must not
  touch the 4,533-file-calibrated marker layer without
  recalibration), **7 dead** (perspective-damaged, the OpenCV
  batch's target). Census JSON archived with the batch reports;
  per-tier acceptance criteria written into the probe spec for the
  future perspective-correction batch.

### Added — image OCR CJK newline join (camera-scan invoice batch 1, preregistered)

- Pre-implementation attribution on the 21 partial images
  (`_partial21_attribution.json`) **disproved the original
  "OCR-injected spaces inside keywords" hypothesis**: space-tolerant
  marker variants never hit, so the frozen
  4,533-file-calibrated `_INVOICE_MARKERS` layer stays untouched.
  The real dominant noise is line-frame word splitting — the OCR
  layout breaks keywords across lines (`纳税\n人识别号` ×4,
  `价税\n合计` ×1) while the characters stay correct.
- `ImageParser` exit-4 now joins single newlines whose neighbors are
  both CJK (`_cjk_newline_join`: lookaround regex over unified Han
  classes) before text lands in `domain_signals` stamping and
  `Document.text` — characters are never rewritten, only the newline
  is removed; ASCII/Latin text and paragraph boundaries (`\n\n`)
  are structurally untouched; the `image_ocr` channel keeps raw OCR
  char counts.
- Preregistered acceptance fully met
  (`image_ocr_cjk_newline_join_prereg_v1` §4): full 38-image census
  rerun lands exactly at active 13 / partial 18 / dead 7 with the
  three predicted flips only (b200/b5/b9), zero regressions on the
  prior 10 actives (tier/label/fields), `cjk_chars` identical on all
  38 (zero character rewrites corpus-wide), KIE fields net +13 with
  zero losses; scenario-anchor safety probed across all actives —
  none destroyed, two retained (line-index shift only), one newly
  matched (b9, a positive side effect). Honest nulls kept: 12
  marker-less partials stay as-is for the OpenCV perspective batch,
  b199/b29 keep partial (quorum still short), wrong-glyph forms
  recorded as-is.
- 5 new tests (join unit ×3, exit-4 end-to-end ×1, census parity
  ×1); 306 tests pass with zero existing assertions changed.

### Added — image OCR perspective rescue (camera-scan invoice batch 2, preregistered)

- Optional dependency decision landed: `opencv-python` (Apache 2.0) is
  available via the new `image-ocr` extra and arrives transitively with
  `pdf-layout`; the rescue path is try-import gated
  (`_import_rescue_modules` returns None when cv2 is absent), so the
  minimal `pdf` extra install runs unchanged — the rescue is a gain
  path, not a routing prerequisite, and its absence is audited in debug
  logs.
- `ImageParser` exit-4 now attempts a perspective rescue only when the
  first-pass text stamps zero present domain families: the raw bytes are
  decoded by cv2, a maximal convex quadrilateral is detected (grayscale
  → blur → Canny → dilate → RETR_LIST, 20%-99% frame area), and a
  variant ladder (warp, then warp+CLAHE clip 2.0 8×8 against lighting
  gradients) is re-OCR'd through the same tessdata chain; a variant is
  kept only under strict improvement (total voting kinds across
  families strictly greater than the first pass), and b18-style no-gain
  cases keep the original text. Images with no detected quad are
  archived as-is (`quad_found: false`, text untouched); `sha256` stays
  the original file bytes throughout.
- All rescue facts land in `metadata["image_ocr"]["perspective_rescue"]`
  (triggered / quad_found / variants with per-variant voting kinds /
  kept / kept_variant / original first-pass OCR channel facts) — a
  side-channel record; the four-exit OCR contract is unchanged, and
  the frozen `_INVOICE_MARKERS` layer was never touched.
- Preregistered acceptance fully met
  (`image_ocr_perspective_rescue_prereg_v1` §4): census v3 lands at
  **active 15 / partial 18 / dead 5** with exactly the three predicted
  flips (b1 dead→active via warp+CLAHE 0→2 kinds; b6 dead→partial via
  warp 0→1; b33 partial→active via warp 1→2), b18 triggered but
  kept-original, the 13 prior actives structurally unreachable, and the
  remaining 34 images identical to v2 on every census caliber. Honest
  notes archived: 21 triggered images have no detectable quad
  (geometrically unsolvable, left as-is), and flipped-image KIE fields
  are recomputed from the rescue OCR text (b6 net-loses issue_date,
  b1 net-gains buyer).
- 11 new tests in `tests/test_image_route_unresolved.py` (fixture
  contract, synthetic-quad positive/negative, degenerate-warp guard,
  family-present non-trigger tripwire, cv2-absent skip, no-quad
  fact-archiving, strict-improvement keep, no-gain keep-original, and
  two real-image end-to-end pins); targeted run 11/11 green, full-suite
  regression 21362 passed with zero failures (clean single-process run).

### Added — email scenario chain (preregistered, dual-track corpus)

- New email scenario chain (`specs/email_scenario_prereg_v1`): a
  structural-facts ledger on `metadata["email_scenario"]`
  (extractor `email_scenario_v1`), mounted via the framework registry
  for `LABEL_EMAIL` and dispatched through the shared
  `attach_scenario_chain` entry. Pure localization over
  `original_text`, same discipline as the academic-paper chain —
  zero repair, zero rewriting, attach-only, coordinates auditable.
  E0 independence holds by construction: the ledger's own
  localization regexes never reuse the frozen, still
  corpus-calibration-pending `domain_signals` email markers.
- Ledger facts (E1–E5): 13 header fields with first-occurrence line,
  truncated value, and folded-continuation counts; header/body
  boundary (first blank line, `None` when absent); quote blocks as
  `>`-prefix runs with max depth and attribution hats (`On … wrote:`,
  bare `Name wrote:` per D1, `在 … 写道：`, `From:/Sent:` forward
  pairs — quoted attribution lines never become hats); RFC 3676
  `-- ` signature blocks; attachment lines from
  `Content-Disposition` with folded `filename=`/`name=` params;
  the mbox-style `From sender date` separator line recorded as its
  own fact, never misread as a header field. Honest boundaries:
  no MIME content decoding, no thread-tree reconstruction, no
  spam/phishing classification; trailing-newline artifacts are
  exempted from boundary and signature detection; CRLF stripped
  before matching with line coordinates unchanged.
- Atomic chunking reuses the invoice-chunking invariants: header,
  quote, and signature blocks are never split; oversized protected
  regions (real `Received`/MIME header runs beyond 1200 chars) stay
  whole and are counted in stats as honest oversize facts.
- Dual-track evaluation per the prereg: track A — 9 handmade
  fixtures at `tests/datasets/eml/handmade/` driving 17 TDD tests;
  track B (English) — 50 real public-domain emails
  (rspamd/rspamd-test-corpus, upstream SpamAssassin Public Mail
  Corpus; source, license, citation, and the no-delivery usage
  restriction recorded in `manifest.json`) ingested at
  `tests/datasets/eml/real_public/`, selected by a nine-bucket
  quota over a full-corpus 1,000-file feature census. Full-batch
  ledger run: 50/50 with boundary/From/Subject/Message-ID all
  hit, 5 attachments (including a folded-filename catch), chunk
  invariants 50/50 covered. Per-file eyeball audit archived at
  `specs/email_realcorpus_audit_2026-10-18/`. Same-day privacy
  disclosure: the corpus is real mail with real personal data;
  upstream (Apache) declares public domain, so disclosed for
  provenance completeness rather than as a redistribution
  blocker (manifest `privacy` field + audit README addendum).
- Track B (Chinese, same day — closing the zero-Chinese gap of
  the English batch): 22 mails from the TREC 2006 spam track
  Chinese corpus trec06c (CCERT; 64,620 mails = 42,854 spam /
  21,766 ham; Waterloo official URL deceased, gitcode mirror;
  license UNCERTAIN — mirror's MIT template covers packaging
  only — recorded honestly with TREC/CCERT citation). Full
  64,620-mail census: bodies 95.7% plain 8-bit GB2312,
  Subjects 99.8% `=?gb2312?B?…?=` encoded-words. Ingested at
  `tests/datasets/eml/trec06c_zh/` via strict-gb18030→UTF-8
  whole-file conversion (line structure and ASCII segments
  byte-identical, base64/QP bodies and Subject encoded-words
  kept verbatim; 3 dirty-encoded files flagged
  `decode_replaced` with source sha256 in `manifest.json`).
  Eight-bucket quota (ham-zh-attrib 4, ham-fwd-hdr 5,
  ham-ewsubj-plain 2, ham-multipart 2, ham-plain-small 1,
  spam-attachment 5, spam-multipart-cjk 2, spam-plain-cjk 1).
  Ledger run 22/22: boundaries all hit, mbox separator honestly
  null everywhere (raw SMTP dump), 5 virus-bounce attachments
  (incl. the folded-filename catch spam_067_031 L91-92), chunk
  invariants 22/22 covered, zero misrecords. Audit archived at
  `specs/email_trec06c_audit_2026-10-18/`. Privacy & integrity
  disclosures added same day: the 22 mails contain unredacted
  real personal data (deliberate attach-only consequence;
  local-audit-only, no redistribution, scrub-or-exclude before
  any public release) and per-file source hashes anchor the
  local clone only (non-authoritative mirror, no upstream
  cross-check possible) — recorded in the manifest
  (`privacy`/`integrity_limitations` fields) and the audit
  README; a dated corpus-ethics addendum was attached to the
  frozen preprint draft (§3 note, 2026-10-18).
- Decision rows D1–D7 backfilled into the prereg: name_wrote hat
  adopted with a no-quoted-prefix guard (D1); `--]` prefix an
  honest non-record (D2); English attribution census 8/50 (D3);
  Chinese prose-`写道` zero-misrecord proof — 17/64,620 census
  hits all narrative prose, 0 reply hats, 0 ledger hits on the
  5 prose samples (D4); the real Chinese forward hats are
  BBS-style `【 以下文字转载自 … 讨论区 】` and NetEase-style
  fullwidth-colon blocks — honest misses deferred to v2 (D5);
  boundary-parameter-without-marker-lines CCERT truncations
  honestly empty (D6); official label noise (000/054, 008/187
  ham-shaped yet labeled spam) recorded never adjudicated (D7).
- 17 new tests in `tests/test_email_scenario_dqr.py`; targeted
  scenario-layer regression 154 passed.

### Added — scenario chunking representation wiring (preregistered)

- New adapter `ScenarioNarrativeRepresentation`
  (`core/representations/narrative/scenario_narrative_representation.py`):
  pure carry-over of scenario-ledger chunks into `RepresentationResult`
  — the chunking truth stays in the scenario chains themselves
  (invoice line-boundary `line_boundary_v1` / academic-paper
  heading-aware `heading_aware_v1`); zero recomputation, zero text
  rewriting.
- `sdk/client.py chunk()` gained a step-3 scenario dispatch through the
  framework registry: documents stamped with a non-empty scenario
  ledger (`invoice_scenario` / `academic_paper_scenario`) are chunked
  by their scenario chain, everything else is byte-identical to the
  generic pipeline (no `scenario_chunking` key). The dispatch never
  raises — a frozen machine-readable reason vocabulary
  (`chain_not_registered` / `ledger_absent` / `ledger_zero_chunks` /
  `ledger_empty_chunk_texts`, module self-guard
  `adapter_internal_error`, client catch-all `dispatch_unexpected_error`)
  records every honest fallback in `metadata["scenario_chunking"]`.
  The scenario path sets version-manifest `configuration_hash` to None
  — the effective configuration is the ledger params, recorded
  verbatim (including `skipped_empty_chunks` for ledgers with
  empty-text chunks).
- 15 new tests (`tests/test_scenario_chunk_wiring.py`). Real-corpus
  acceptance per `specs/scenario_wiring_annotation_rebuild_prereg_v1`
  §9: 38 research-restricted camera-scan OCR images end-to-end with ≥5 invoice covers, arxiv
  tex ≥8KB papers covered as academic_paper (<8KB abstract shells
  honestly stay `general_prose`), general prose byte-identical; full
  regression 21,397 passed / 0 failed.

### Added — scenario vs structured comparison tooling

- `benchmarks/scenario_comparison/run_dqr_vs_structured.py`: one
  evaluate() per document harvesting three parallel layers — L1 DQR
  on `original_text`, L2 scenario-ledger fact summaries (same
  document, zero re-OCR), L3 generic-path NarrativeQuality — with an
  `assert_no_mixing` recursive guard refusing cross-layer scoring
  keys; the summary is Counter aggregation only, no new scores.
- First full-corpus run (68 docs = 38 research-restricted camera scans + 20 arxiv tex + 10
  general controls, 7:48): scenario chunking covered 29 /
  no-scenario 39 / fallback 0; L1 DQR advisory overall mean 0.811
  while the generic invariant_composite mean is 0.578 — the gap
  concentrates in structure utilization, which motivated the
  annotation-sample controls below. The control bucket works: 3 rfc
  docs label tech_standard with no false hits on general prose.
- 8 new tests (`tests/test_dqr_vs_structured_report.py`); the report
  JSON is archived under `benchmarks/results/scenario_dqr_comparison/`.

### Added — narrative human-evaluation annotation sample v3

- `scripts/build_scenario_annotation_sample.py`: builds the
  human-evaluation sample from the same 68-doc corpus as the
  comparison tool (byte-identical import), one evaluate() per doc,
  three-sided raw material (scenario stamp / ledger evidence /
  scenario vs generic chunks), crc32-parity blind side assignment
  (`ab_key` only in data rows), fixed-seed shuffle with min-pair
  distance 15, and duplicate embedding that reuses already-evaluated
  rows.
- Deliverables under
  `benchmarks/results/human_evaluations/narrative_doc_eval_v3/`:
  74-row sample (68 originals + 2 duplicates per bucket), CSV export,
  a self-contained annotator HTML (A/B tabs, alternating color-block
  source location, chunk-map jump), and the frozen `protocol.md`
  (criteria, metric formulas, blinding/unblinding, consistency
  self-check).
- 6 new frozen tests (`tests/test_scenario_annotation_sample.py`);
  full regression 21,569 passed / 6 failed with every red attributed
  (doc_freshness moving target, parallel-session WIP, load-sensitive
  timing) — none attributable to this batch. Human annotator smoke
  (opening the HTML) deliberately left manual.

### Added — test-datasets manifest audit v3 zero-out

- Full-corpus datasets audit under preregistered discipline: a
  reverse-reference check of 626 candidate files against 1,628
  consumer files, and a v3 auditor recognizing `auxiliary_assets`,
  per-case `assets` dicts, and manifest-level license records, plus
  documented fixture exemption layers — 105 manifests scanned,
  **P0 = P1 = P2 = 0** (baseline: 225 issues).
- 191 zero-reference files quarantined by move-not-delete
  (`_quarantine/2026-10-18_ann4/` with README evidence chain and a
  restore map), all untracked. Runtime-vs-history reclassification:
  20 markdown dirty residues proved to be live corpus members
  (rglob structural loaders) and were backfilled into their manifest
  (30→50 cases, legacy-residue id suffixes); yaml/json dirty residues
  proved history-only and were quarantined.
- Manifest upgrades: `arxiv_formulas` migrated from a bare list to
  corpus schema v2 (id set invariant, `pdf/` path prefix, per-file
  sha256, quality report + license as auxiliary assets); annotated-forms (EN/ZH)
  / business-records (research) license records embedded in `source.license_record` with
  their verification chains; Sphinx project tree contexts (97 + 185)
  and rtf run stats registered as auxiliary assets (cases
  deep-equal HEAD); the camera-scan OCR corpus got its first manifest
  (38 cases, honest "unverified (preexisting local corpus)" license);
  `imdb_shards_dirty` derived (30 cases, 10 sources × 3 variants,
  fixed seed).
- `derive_dirty` in
  `scripts/download_real_public_universal_corpus.py` gained an
  idempotency guard: an existing dirty manifest skips the derivation,
  preventing `_2`/`_3` name-collision residue regeneration.
- Verification: HEAD-vs-current manifest matrix all green
  (cases-identical / append-only whitelists / id invariants), per-file
  sha256 rechecks green, targeted smoke 210 passed (rst dirty frozen
  anchors + rst parser + pdf formulas + camera-scan OCR end-to-end).

### Changed

- Project renamed OmniIngestion → Chainmark → AnchorDoc → Provendoc
  (pre-release, so legacy `[anchordoc]`/`[chainmark]`/`[omni]`
  configuration sections are unrecognized rather than deprecated);
  legacy-name fossils in live code purged (tempfile prefixes,
  localStorage keys with a one-line legacy-key migration, internal
  variable names, corpus tool ids).
- CI trigger branches corrected to the branches that actually exist
  (`master`, `rename/provendoc-v1`) — the previous `main`/`develop`
  configuration could never fire.
- Large modules split for maintainability (`omni_run.py` 2538→1364 lines,
  `narrative_cqi.py` into a package, `client.py` into delegates,
  `strategy_optimizer` into mixins).
- Dependency licensing audited (oss-readiness audit); MIT license file
  added; AGPL/LGPL dependencies isolated behind opt-in extras.
- Repository hygiene & compliance pass: internal-system identifiers
  sanitized out of engineering records; one-time MinerU smoke artifacts
  removed from `specs/` (conclusions remain in the frozen report);
  CI trigger branches trimmed to existing branches (`main`/`master`);
  local absolute paths removed from a frozen result file; root README
  rewritten bilingual (zh + en); SECURITY.md and CODE_OF_CONDUCT.md
  added; internal docs consolidated — project TODOs now live in a
  single `docs/internal/zh/TODO.md`, naming/provenance records in a
  single `docs/internal/zh/provenance.md` (superseded originals moved
  to `docs/internal/zh/archive/`).

### Removed

- HTML/PDF recovery pipelines and `binary_domain` remnants pulled back;
  RTF/ODT parsers removed at v0.5.x (RTF later re-landed as the v2 family
  above); dead code removed after full-repo audits.

### Fixed

- Reliability audit closure: fence atomicity and declared-cap
  introspection defects (fix1/fix2) with regression tests; fix round
  equivalence verified bit-identical (120/120).
- Structure guards: pipe-table row guard for setext recovery, RFC 2616
  residual boundary header-block elimination, TOC/byline heading guards,
  page-furniture merging, neighbor-form guards for fallback-family wrap
  residues, txt structure guards (rounds 1–3).
- No-argument `evaluate()` now reproduces the frozen baseline exactly.
- PPTX relationship ordering (declared order, AlternateContent, notes);
  OMML non-Nd digits emitted as `mtext` instead of crashing; PDF
  pageless-block skips and optional-value guards in reconstruction.

## [0.5.0] - 2026-09-12

First full-domain release. Headline: parser expansion from the TXT core to
16 new universal parsers (including PPTX container parsing with a 348-case
real-public corpus, binary formats DICOM/FITS/ROS bag with Parquet
headers-only mode, and code-domain parsing via tree-sitter); a
machine-checked, domain-first format taxonomy; a REST service with batch
jobs; event-domain and code-domain quality evaluators; the review ledger;
retrieval-e2e benchmarking suite; and LangChain/LlamaIndex outbound
adapters.

## [0.4.0] - 2026-09-01

Initial structured release: TXT ingestion pipeline with structure-aware
parsing, cleaning policy layers, chunking with heading provenance and
document/chunk identity, and the first evaluation surface.
