# P626 slot package — G1 standing production-vs-mimalloc, CPU-class-stratified oracle slot

Package for the **P626** slot preregistered in `docs/perf/P626_G1_STANDING_CPU_CLASS_DESIGN.md`. This package is tooling, synthetic fixtures (**NOT measured data**, never citable) and a manual-only workflow; it performs **no dispatch, no measurement and no runtime execution** and changes **no default, no runtime behaviour and no Cargo configuration**. No P626 results exist.

## Files

- `docs/perf/p626/p626_slot_tools.py` — machine class, collect, validate, reduce, identity, selftest; machine-readable job reduction.
- `docs/perf/p626/p626_cells.py` — cell validity, first-three-by-run-id selection, class-mixing guard, stop state; selftest.
- `docs/perf/p626/p626_pack_results.py` — deterministic packer/verifier/loader (one tar.gz per job, manifest); selftest.
- `docs/perf/p626/p626_results_digest.py` — digest over a packed results dir; selftest.
- `docs/perf/p626/p626_coverage_plan.py` — coverage model and coverage plan over a packed results dir; selftest.
- `docs/perf/p626/p626_slot_shell_emul.py` — cargo-free emulator of the workflow's shell blocks (temp sandbox only).
- `docs/perf/p626/p626_slot_fixtures.py` — synthetic fixture generator.
- `docs/perf/p626/fixtures/README.md` — synthetic fixtures documentation (NOT data).
- `docs/perf/p626/fixtures/cases/` — synthetic oracle/validation case jobs (NOT data).
- `docs/perf/p626/fixtures/results/` — synthetic packed results package (NOT data).
- `.github/workflows/p626_slot.yml` — manual `workflow_dispatch` only slot workflow.

## Commands

Stdlib only; run with `python -B -I -X utf8` from the repository root:

```
python -B -I -X utf8 docs/perf/p626/p626_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p626/p626_slot_tools.py machine PATH
python -B -I -X utf8 docs/perf/p626/p626_slot_tools.py collect --dir DIR
python -B -I -X utf8 docs/perf/p626/p626_slot_tools.py validate --dir DIR
python -B -I -X utf8 docs/perf/p626/p626_slot_tools.py reduce --dir DIR
python -B -I -X utf8 docs/perf/p626/p626_slot_tools.py identity --dir DIR
python -B -I -X utf8 docs/perf/p626/p626_cells.py --selftest
python -B -I -X utf8 docs/perf/p626/p626_pack_results.py --selftest
python -B -I -X utf8 docs/perf/p626/p626_pack_results.py --check --results docs/perf/p626/fixtures/results
python -B -I -X utf8 docs/perf/p626/p626_pack_results.py build --art-root DIR --tasks-json FILE --out-dir DIR
python -B -I -X utf8 docs/perf/p626/p626_results_digest.py --selftest
python -B -I -X utf8 docs/perf/p626/p626_results_digest.py --results DIR
python -B -I -X utf8 docs/perf/p626/p626_results_digest.py --write-report FILE
python -B -I -X utf8 docs/perf/p626/p626_results_digest.py --check-report FILE
python -B -I -X utf8 docs/perf/p626/p626_coverage_plan.py --selftest
python -B -I -X utf8 docs/perf/p626/p626_coverage_plan.py --model
python -B -I -X utf8 docs/perf/p626/p626_coverage_plan.py --results DIR [--dispatches N]
python -B -I -X utf8 docs/perf/p626/p626_slot_shell_emul.py
python -B -I -X utf8 docs/perf/p626/p626_slot_fixtures.py gen-fixtures docs/perf/p626/fixtures/cases
python -B -I -X utf8 docs/perf/p626/p626_slot_fixtures.py gen-results docs/perf/p626/fixtures/results
```

## Results

`results/` holds the 49 packed jobs, `layout/` the raw records of the two code-layout runs and `p626_layout_digest.py` their tables. The report is `docs/perf/P626_G1_STANDING_CPU_CLASS_RESULTS.md`.

## Storage

One deterministic tar.gz per job; the manifest `manifest.sha256.json` is bounded per dispatch; the per-file uncompressed policy applies; the built `bin/` is dropped before upload (its sha256 is kept in `binary.sha256`); artifacts are retained 30 days. The full results package layout is described in the design §10.

## Explicit scope statement

Manual dispatch only; no measurement happens here; no outcome changes any default, threshold, Cargo feature or THP knob; the synthetic fixtures are NOT measured data.
