# Contributing to Provendoc

Thanks for your interest in improving Provendoc. This document is the
fast path from clone to a merged PR. It mirrors the gates CI actually runs —
if it passes locally, it passes in review.

## Project principles (read first)

* **Evidence-first**: every behavioral claim (benchmark number, coverage
  statement, doc count) must be reproducible from the repo. Documentation
  numbers are reconciled by machine (`tests/test_doc_freshness.py`), not by
  trust.
* **Honest failure**: parsers never fake success or failure. Broken input
  parses best-effort with its text preserved (`parse_failed` is reserved for
  genuinely unrecoverable cases), and warnings/registers record what was
  observed — never silently dropped.
* **Single source of truth**: domain routing lives in
  `src/provendoc/core/domain/domain_registry.py` and nowhere else.
  Naming/spec decisions live in `docs/internal/zh/rse_naming_spec_v1.md`
  (internal docs reside in the sibling `../Provendoc-docs/` checkout
  since 2026-10-06 — see "Where things live" below).
* **Frozen-claims discipline (evaluation rounds only)**:
  preregistration applies where seeing numbers would tempt changing
  rules — measurement and evaluation rounds freeze their judging
  contract before any run (`evalkit/rules/` + the SHA lock chain in
  `evalkit/locks/`; exactly one live protocol version, superseded
  rounds are read-only dead archives, zero ceremony). Ordinary
  behavior changes need no prereg: follow the minimal process in
  `specs/CONSTITUTION.md` §4. `evalkit/prereg_lock.py` fails loudly
  if locked rules are moved or edited.

## Development setup

Python **3.10+** (`requires-python = ">=3.10"`); CI verifies 3.10, 3.12
and 3.13 on ubuntu-latest and windows-latest. Local development typically
uses the repo's `.venv` (3.13). Use the interpreter that actually has the
project installed — the suite uses 3.10+ syntax and `tools/mypy_budget.py`
needs `tomllib` (3.11+).

```bash
git clone <your-fork>
cd Provendoc
python -m venv .venv && .venv/Scripts/activate   # or source .venv/bin/activate
pip install -e ".[dev]"                            # or: pip install -e . pytest ruff mypy
```

## Quality gates (all must pass)

```bash
pytest                    # full suite; pyproject adds src/ to sys.path
ruff check .              # lint incl. docstring gate for src/
mypy                      # type gate: new errors are rejected (see budget below)
python tools/mypy_budget.py --check   # per-module error budget ratchet
```

The mypy budget is **not** zero today. `tools/mypy_error_baseline.json`
currently declares no per-module allowance (`"modules": {}`), so every
module that still has errors shows up as over budget — 16 modules at the
time of writing. The ratchet only moves down (「棘轮只减不增」): a module
may never grow past its recorded count, and clearing one means
regenerating the file with `python tools/mypy_budget.py --write`.
If the two mypy stages disagree on your machine, trust
`tools/mypy_budget.py --check`: it is the one CI gates on.

Or run the lint/type stages in one shot with the local gate script:

```bash
python tools/local_gate.py               # ruff → mypy budget (fail-fast)
python tools/local_gate.py --with-tests  # the above plus the full pytest suite
```

This covers the same gate CI runs. One intentional difference: the local
script stops at the mypy-budget stage and does not run the standalone
`mypy` job, so a green local run guarantees the budget but not the raw
`mypy` job — when you touch typing, run `mypy` yourself as well.

* Coverage is enforced with `fail_under = 84`.
* `tests/narrative/test_doc_freshness.py` reconciles counts claimed in
  `docs/internal/zh/architecture.md` (test-file count, code-suffix
  count) against the actual tree — **if you add or remove a test file,
  sync that document in the same commit**. The test resolves internal
  docs via `PROVENDOC_INTERNAL_DOCS`, in-repo `docs/internal`, then the
  sibling `../Provendoc-docs/internal`, and skips when none exist.
* Ruff's docstring gate applies to `src/`; keep public functions documented.

## Test corpus discipline

* Handcrafted fixtures under `tests/datasets/<fmt>/handcrafted/` are
  **enumerated by filename in the tests** (see
  `tests/test_handcrafted_dirty_textlike.py`), not globbed. A new fixture is
  only covered once you register it in the consuming test.
* Do not let fixture directories balloon: one or two files per edge class.
  Real-world corpora live under `real_public/` subdirectories; synthetic
  scale tests belong in `benchmarks/`, not `tests/datasets/`.
* Corpus files are **byte-sensitive** and protected by `.gitattributes`
  (`tests/datasets/** -text`). Git will not rewrite their line endings —
  and neither should your editor. Never "normalize" a fixture.

## Making changes

1. Open an issue (or comment on one) describing the intended behavior
   change. If it changes observable behavior, expect to extend the
   focused tests for it; if it changes an evaluation's judging rules,
   expect a new prereg version and a full re-run instead of editing a
   locked round.
2. Implement behind the existing contracts: five routing domains
   (narrative / structured_config / spreadsheet / code / record_stream),
   the three-text contract (`source_text` / `original_text` / `text`),
   RSE envelope key `"rse"` with `RSE_VERSION = "rse_v2"`.
3. Add focused tests. Register new fixtures. Sync `architecture.md` counts
   if you added test files.
4. Run the full gate set above plus the domain tests touching your change.
5. Commit with **English Conventional Commits**
   (`feat(txt): ...`, `fix(code): ...`, `docs(internal): ...`,
   `refactor(rse): ...`). Keep commits business-scoped: never mix
  unrelated batches into one commit.

## Licensing notes

Provendoc is MIT. Optional extras that pull in AGPL-licensed
libraries (e.g. the `pdf` extra → PyMuPDF) are strictly opt-in
(`pip install "provendoc[pdf]"`); the core and the default
dependency set stay MIT-only. Do not add AGPL libraries to the default
dependency path.

## Where things live

* `../Provendoc-docs/internal/zh/README.md` — index to the internal
  engineering docs (specification, prereg, registers, archives).
  Chinese. Since 2026-10-06 the internal docs live in the sibling
  `Provendoc-docs/` directory, outside this repository; doc paths cited
  as `docs/internal/...` in code comments and tests resolve there.
* `docs/zh/` and `docs/en/` — user-facing documentation.
* `benchmarks/competitive/README.md` — competitive evaluation evidence and
  how numbers were produced.
* `../Provendoc-docs/internal/zh/problems.md` — the problem ledger
  (eight parts): numbered entries recording issue → investigation →
  resolution.
