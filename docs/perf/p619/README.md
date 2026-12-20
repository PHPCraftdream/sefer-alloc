# P619 slot package (`docs/perf/p619/`)

Task #538, results phase task #541 (parent card 168). Manual-only,
DOCS-TREE ONLY slot implementing
the preregistered measurement slot of
`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md` §3 for the
implemented opt-in flag `LargeCacheConfig::decommit_cached_payload`
(default OFF at implementation landing, task #536). The slot was dispatched
by the owner and ran three times (SS8(a) procedure); the results package
lives in `results/` (see `results/README.md`). No default changes on any
outcome without the owner (design §6).

## Files

- `p619_slot.yml` - the slot workflow (copy verbatim to a one-shot branch's
  `.github/workflows/g1-leafpool-paired.yml` and `workflow_dispatch`; never
  merge the copy). Inputs: `runner` (default `ubuntu-latest`) and `seed`
  (the preregistered grid requires seed 1, scale 1). ONE job, ONE host.
- `p619_slot_tools.py` - validate / reduce / absorb / `--emul` /
  `--selftest` (stdlib only; `python -B -I`). The time estimator (GM of
  per-round block-mean log ratios with a 95% Student-t df=6 interval), the
  dual memory rule (ratio > 1.10 AND delta > 64 MiB), the P613
  substantiality rule (>= 10% AND >= 16 MiB, exact rational), the
  exact-rational median helpers and the fail-closed raw-file parser
  (`parse_raw`/`absorb`) are IMPORTED VERBATIM from the frozen
  `docs/perf/p613/p613_slot_tools.py` and
  `docs/perf/p610/p610_slot_tools.py` (which import the frozen P608
  tools). The P619-specific layer is NEW: the on/off paired time estimate
  with its UPPER-bound decision edge, the outcome letters Z' > D > A/B/C,
  the SS8(a) control-anchor procedure, the diagnostic-repeat grid and the
  `p619_slot.yml` contract check.
- `p619_slot_shell_emul.py` - runs the REAL yml collection AND
  diagnostic-repeat blocks against synthetic judge outputs of all six arms
  in a temp sandbox (cargo-free stub; `python -B -I` works because `--emul`
  loads the emulator by path).
- `fixtures/` - synthetic selftest journals (see `fixtures/README.md`).
- `p619_pack_results.py` - packs the three unpacked CI artifact dirs into
  the deterministic `results/` tar.gz + excerpts + `manifest.sha256.json`
  (results phase; run only by the packaging task; never executes a binary).
- `p619_results_digest.py` - results digest (results phase): reads the
  COMMITTED `results/` tar.gz BY DEFAULT (unpacks into a temp dir, so
  `--check` works from a clean clone; optional `--run1/--rep1/--rep2` read
  unpacked dirs), asserts each run's re-rendered summary byte-identical to
  its archived `p619_reduced_summary.txt`, and writes the GENERATED blocks
  into `results/p619_results_digest.md` AND into the report
  `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS.md` between its
  markers, plus the companion CSV. `--check` verifies digest + report + CSV;
  `--selftest` runs synthetic checks (temp only; cases 8–9 exercise the
  comparator-column and prose-constant checks, the latter COUNT-based over
  the committed report, which is only READ, never written). Imports the FROZEN
  `p619_slot_tools.py` by path - never copies or re-implements it.
- `results/` - archive + manifest + excerpts + digest md + README (see
  `results/README.md` for the storage-policy disclosure and open owner
  question).

Two tool scripts for the results phase is a P619-LOCAL split, NOT a
precedent: unlike P613 and P615, whose packing lives INSIDE their digest
scripts (`--pack` in `p613_results_digest.py` and
`p615_results_digest.py`), here packing is a separate
`p619_pack_results.py` solely because the digest file is near the
1000-line package limit (P613/P615 fold packing in and stay within it;
this package's directory consequently has 8 entries vs their 7 — the "7"
is correct only WITHOUT the separate packer). The packer builds the
archive + manifest from unpacked CI artifacts only and enforces the
compressed-archive size guard fail-closed; the digest reads the committed
archive and generates every number.

## Arms and configurations (design §3.1)

| arm | configuration (single source of truth: `examples/g1_wild_judge/p619_stack.rs`) |
|---|---|
| `sefer` | the baseline `sefer` chain, flag OFF (the implementation default — this arm IS the off-arm) |
| `sefer_control` | `sefer`, relabelled (P607/P615 control-anchor idiom; `arm::select_arm` maps the label to `Arm::Sefer`, so the allocator/config/paths are the EXACT `sefer` ones; the record carries the CLI label `sefer_control`) |
| `sefer_decommit_on` | the baseline chain + ONLY `.decommit_cached_payload(true)` (THE candidate; new arm `Arm::SeferDecommitOn`) |
| `sefer_cache_off` | the EXACT P613 boundary arm (`budget_bytes(0)`, `Arm::SeferCacheOff` reused UNTOUCHED — config, static, oracle and dispatch all stay in `p613_stack.rs`), registered here as a within-run boundary block only, NOT a P613 re-run |
| `mi` | direct mimalloc (the owner's time gate) |
| `sys` | Rust `System` (the memory dual-rule comparator) |

No allocator code (`src/**`, `crates/**`), no feature, no default, no
`Cargo.toml` and no `.github/**` change is involved; the judge code is one
new file-module (`p619_stack.rs`) plus registration lines in
`arm.rs`/`dispatch.rs`/`enabled.rs`/`p429_diag.rs`.

## Preregistered build deviation (frozen before data; P610/P613 precedent)

`cargo build --release --example g1_wild_judge --features
production,internals,bench-internals` instead of P608's pure `production`:
the R26-4 readbacks and the R30-8 counters are compiled only under
`internals + bench-internals`. `production`'s composition (`Cargo.toml:561`)
is unchanged; the identity features string is exactly
`production internals bench-internals` and the compact-on payload-start
8192 B oracle applies to every sefer-family record.

## Grid (frozen before data)

6 scenarios (`growmix regrow large wild phase grow1k`) x 7 rounds x 2
comparators x 4 ABBA arm blocks x 4 records = **1344 clean records**. Per
round the comparator order alternates ((mi,sys) even rounds, (sys,mi)
odd); per comparator the four arm blocks run in the fixed order `(sefer,
sefer_control, sefer_decommit_on, sefer_cache_off)`, each block `(arm,
comp, comp, arm)` with BLOCK-LOCAL positions 1..4 (`order.txt` carries
the comparator, round, block-local position and the ABBA BLOCK arm).
Plus **n=5 diagnostic repeats** per (sefer-family arm, scenario) =
6 x 4 x 5 = **120 diagnostic records** (`diag.jsonl` / `diag_order.txt`)
for counter mass and fault counts; the clean timing series is the
7-round ABBA series and is NEVER extended, diagnostic records are not
timing evidence (design §3.2).

## Oracles (design §3.5; enforced fail-closed by the judge AND the tools)

- R26-4 (config): every sefer-family record must carry `p619_stack` with
  the REQUESTED `decommit_cached_payload` flag (read from the same config
  object the arm's static uses — single source of truth: true only for
  `sefer_decommit_on`), the RESOLVED flag from
  `dbg_current_large_cache_runtime_config().decommit_cached_payload` (must
  equal the requested one: on-arm true, off-arms false), and
  `config_conflicts_delta == 0`. Process/thread identity boundary: one
  scenario per process, subprocess-isolated static per arm, main thread
  only, first-config-wins binds the heap to THIS arm's config.
- R30-8 (mechanism): `LARGE_PAYLOAD_DECOMMITS` delta (via
  `SeferAlloc::dbg_large_payload_decommit_count`) > 0 on
  `sefer_decommit_on` in the scenarios with Large deposits (`large`,
  `wild`, `phase`) when the compile-time platform gate
  `Reservation::decommit_reclaims_and_zeroes()` is true (on a query-false
  platform the counter stays 0 and the gate is recorded as false, never
  silently waived), == 0 in `growmix`/`regrow`/`grow1k` (no Large deposits
  — that IS the expected activation reading there), and == 0 on every OFF
  arm (`sefer`/`sefer_control`/`sefer_cache_off`). `P381_LARGE_CACHE_HITS`
  delta is recorded per arm and must be > 0 on the ON arm in `large` and
  `wild` (the hit-side re-fault cost must be exercised; `phase` is
  recorded without gating, the P610 precedent). The judge dies exit 2
  BEFORE any JSON on any violation; the tools mark the run void (letter
  Z').
- Reads happen strictly AFTER the timer (`finish`); `begin` only snapshots
  process-wide baselines before the first allocator call.

## Decision criteria (design §3.3-§3.4, frozen BEFORE data)

- **Time, on/off:** per scenario the paired 95% interval of
  `sefer_decommit_on`/`sefer` (GM of per-round block-mean log ratios,
  Student-t df=6): UPPER <= 1.10 = "not worse"; UPPER <= 0.90 =
  improvement. The UPPER bound is the conservative decision edge; a point
  <= 1.10 with upper > 1.10 is printed as "indicative, below the bar".
- **Time, vs mi (owner goal):** upper of `sefer_decommit_on`/`mi` <= 1.10
  per scenario.
- **Memory:** (a) the flag's own win - `sefer_decommit_on` vs `sefer`
  median peak reduction >= 10% AND >= 16 MiB (both comparator block pairs;
  exact rational); (b) the default-safety dual rule vs BOTH `mi` and `sys`
  - breach iff median ratio > 1.10 AND delta > 64 MiB; the ON arm must
  not CREATE a breach anywhere the off-arm had none.
- **Control anchor:** `sefer_control`/`sefer` CI in [0.98, 1.02]
  (SS8(a)): if outside, re-dispatch THIS SAME slot definition up to two
  additional repeats; after two failures the TIME axis is UNKNOWN, every
  time guard is treated as unsatisfied (outcome A cannot fire) and the
  memory rule decides B vs C.
- **Outcome letters with precedence Z' > D > A/B/C:**
  - **Z'** - slot invalid (any oracle/identity/collection-contract
    failure): records are not evidence, nothing is decided.
  - **D** - in-run contradiction with this run's own `sefer_cache_off`
    boundary: (a) the ON arm's median peak sits BELOW the boundary's by
    more than the 0.05% noise band (its reduction exceeds the boundary's
    own reduction) or (b) in `large`/`wild` the boundary fails to reduce
    the median peak vs `sefer` beyond the noise band (direction contradicts
    the P613 package). Never judged against P613's old run/host numbers.
  - **C** - no substantial memory win anywhere: flip cancelled, the flag
    ships as documented opt-in; decided BEFORE A/B and regardless of any
    time-guard violation.
  - **A** - substantial memory win in >= 2 of the six scenarios AND every
    time guard passes (on/off upper <= 1.10 in all six, `arm/mi` upper <=
    1.10 in all six, no new dual-rule breach vs mi or sys, control anchor
    trusted): default ON justified subject to the owner's final sign-off.
  - **B** - substantial memory win in >= 1 scenario but not A (exactly
    one scenario, or any time-guard violation, or time UNKNOWN): report
    plainly, decision returns to the owner, no silent default-ON.
- Diagnostics (`diag.jsonl`, 120 records) repeat the clean workload of the
  same scenario+arm five times (same seed 1, scale 1; the tools assert the
  ops/checksum identity) and are mechanism/counter evidence only, never
  timing evidence.

## Run

```
python -B -I docs/perf/p619/p619_slot_tools.py --selftest
python -B -I docs/perf/p619/p619_slot_tools.py --emul
```

Dispatching: copy `p619_slot.yml` to a disposable one-shot workflow
branch and run it manually (owner action). Stdlib-only Python; the tool
never executes the judge; every deviation exits non-zero before any
verdict is printed.
