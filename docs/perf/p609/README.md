# P609 slot package (task #516; design task #506)

Manual-only preregistration slot implementing
`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md` ("Proposed slot",
"Implementation checklist"): the realloc x2 warm sefer-vs-mi gap, diagnosed
through the REAL installed `#[global_allocator]`, 4 arms x 3 timing
scenarios, preregistered BEFORE any data. Nothing here has been dispatched; the run happened from the one-shot carrier
`p726-p609-slot-run1-20261219` and its results are packaged in `results/`
(task #516; report `../P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md`).

## Layout

- `p609_slot.yml` - the disposable workflow (docs-tree only; NEVER merge a
  copy into `.github/workflows`). One job per scenario
  (`realloc_x2_warm` primary; `realloc_x2_cold`, `realloc_x1p25` controls;
  `phase` is deliberately NOT rerun), one host per job, hosts never pooled,
  80 paired reps per arm, per-rep seed `rep * 7 + 3`, rotating arm order.
- `p609_slot_tools.py` - validate / reduce / census / identity /
  gen-fixtures / `--selftest` (stdlib only; imports the FROZEN
  `docs/perf/p454/p454_slot_tools.py` for the strict JSON parser, key-set
  helpers, Student-t machinery and paired ratio intervals - reused, never
  copied; the only local numeric port is the DERIVATION of the chain step
  count and the Large-step census, see the module docstring).
- `fixtures/` - synthetic selftest fixtures, "synthetic, not data".
- `../P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md` - the design; the C1-C5
  criteria constants and the O1-O3 oracles are frozen there and mirrored in
  `p609_slot.yml` + `p609_slot_tools.py`.

## Arms (4, all through the installed `#[global_allocator]`)

| arm | binary | config |
|---|---|---|
| `sefer` | `p609_global_allocator_sefer` | shipped defaults |
| `sefer_rmmin1` | `p609_global_allocator_sefer_rmmin1` | `huge_page_realloc_min_bytes(1 MiB)` (P454 lever) |
| `sefer_hpbmin1` | `p609_global_allocator_sefer_hpbmin1` | `huge_page_block_min_bytes(1 MiB)` ONLY (H1 discriminator) |
| `mi` | `p454_global_allocator_mimalloc` (FROZEN P454 binary, reused) | mimalloc default |

The three Sefer arms share
`examples/p609_global_allocator_shared/sefer_judge.rs` - a MINIMAL copy of
the frozen `examples/p454_global_allocator_shared/sefer_judge.rs`
(`7ff60d886`); the ONLY differences are listed in its header: (a) the
`sefer_hpbmin1` arm, (b) the parameterized requested `min_bytes` (R26-4
triple holds for the hpbmin1 config), (c) the post-timed-region
`anon_huge_pages_kib` reader of `/proc/self/smaps_rollup` (null on
failure, never a fabricated zero), (d) deliberately NO large-cache-hit
field (the public process-wide accessor is compiled out without
`alloc-stats`; the design's hit-vs-fresh inference happens in the tools
from advice attempts + move counts). The workload is the FROZEN
`examples/p454_global_allocator_shared/workload.rs`, reused via `#[path]`,
never copied. Both schemas (`p609-global-allocator-record` for the Sefer
arms, the frozen `p454-global-allocator-record` for `mi`) are validated by
the tools; only common fields are compared across arms.

## Commands

```bash
# selftest (no cargo, no measurements; must stay green):
python -B -I -X utf8 docs/perf/p609/p609_slot_tools.py --selftest
# regenerate the synthetic fixtures (NEVER into a results dir):
python -B -I -X utf8 docs/perf/p609/p609_slot_tools.py gen-fixtures docs/perf/p609/fixtures
# parse check of the slot yml (PyYAML locally; CI has no yaml dependency):
python -B -I -X utf8 -c "import yaml;yaml.safe_load(open('docs/perf/p609/p609_slot.yml',encoding='utf-8'))"
```

Build string (identical for all four binaries, recorded in `machine.txt`):
`cargo build --release --example <arm> --features "production internals
bench-internals"`.

## Dispatching (owner, manual)

1. On a ONE-SHOT branch, copy `p609_slot.yml` over a workflow file
   (e.g. `.github/workflows/p609-dispatch.yml`) and push the branch.
2. `gh workflow run p609-dispatch.yml -f scenario realloc_x2_warm` - then,
   as separate one-host jobs on the same runner class,
   `realloc_x2_cold` and `realloc_x1p25`. Never pool hosts; never compare
   absolute times across jobs; ratios within one job only.
3. Download the artifacts; then, per job:
   `python -B -I -X utf8 docs/perf/p609/p609_slot_tools.py validate <dir>/raw.jsonl <scenario> timing 80`
   and
   `... reduce <dir>/raw.jsonl <scenario> timing 80 <cold_census_median>`
   (the cold census median comes from the cold job's summary table; it
   enables the C2 readout on the warm job), plus
   `... identity <dir>` (post-dispatch VOID oracle).
4. The warm job's summary carries the C1-C5 decision table with priority
   (C1 > C2 > C3 > C4, else the C5 residual). Numbers and flags only; the
   owner decides. NO default change is authorized by ANY outcome; both THP
   knobs stay opt-in (P454 owner decision).

## Do-not-repeat boundaries (design)

No rerun of P454's exact 3-arm question as such; no `phase`; no smaps or
counter sampling inside the timed region; no cross-host or cross-job time
comparison; mimalloc internals stay unknown (public knowledge only).
