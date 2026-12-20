# P610 slot package (`docs/perf/p610/`)

Task #521 (parent #502). Manual-only, DOCS-TREE ONLY slot implementing the
preregistered proposal of
`docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md` SS4: one CI job, one
VM, five arms, six scenarios, serial ABBA blocks, dual memory rule against
BOTH `sys` and `mi`. Nothing here is measured or dispatched; `results/` does
not exist until an owner dispatches the slot.

## Files

- `p610_slot.yml` - the slot workflow (copy verbatim to a one-shot branch's
  `.github/workflows/g1-leafpool-paired.yml` and `workflow_dispatch`; never
  merge the copy).
- `p610_slot_tools.py` - validate / reduce / `--selftest` (stdlib only;
  `python -B -I`). The estimator (GM of per-round block-mean log ratios with
  a 95% Student-t df=6 interval) and the dual memory rule (breach iff median
  ratio > 1.10 AND median delta > 64 MiB, exact rational comparison) are
  IMPORTED VERBATIM from the frozen `docs/perf/p608/p608_slot_tools.py`
  (P583 form). `docs/perf/p609/` is NOT on this branch's base (the P609 slot
  branch was not merged), so nothing imports from it.
- `fixtures/` - synthetic selftest journals (see `fixtures/README.md`).

## Arms and configurations (design SS4.1, exact values)

| arm | configuration (judge-side constants, `examples/g1_wild_judge/p610_stack.rs`) |
|---|---|
| `sefer` | the production default (features `production`; the judge's `SEFER` static, unchanged) |
| `sefer_lean_pool` | default Large config + `SmallSegmentPoolConfig` with `adaptive_pool_segments(4)` / `adaptive_pool_byte_cap(16 MiB)` (baseline pool 4 segments / 16 MiB unchanged); public builders only |
| `sefer_lean_large` | the EXACT baseline cache/pool chain + ONLY `budget_bytes(64 MiB) = headroom_bytes(64 MiB)` (the P381 recipe, `README.md:298-305`) |
| `sys` | Rust `System` (memory-rule comparator, design SS4.4) |
| `mi` | mimalloc 0.1.52 (the owner-chosen memory gate) |

No allocator code (`src/**`, `crates/**`), no feature, no default and no
Cargo.toml change is involved: both lean arms are compile-time constants
through the public `SeferAlloc::with_config` surface (the P381
`sefer_cache*` pattern).

## Preregistered build deviation (frozen before data)

The slot builds
`cargo build --release --example g1_wild_judge --features production,internals,bench-internals`
instead of P608's pure `production`. Justification: design SS4.3 makes the
per-arm R26-4 (requested/resolved readback, `config_conflicts_total()`
delta == 0) and R30-8 (mechanism counters) oracles MANDATORY for a lean arm
("a lean arm lacking any of these is not usable as evidence"), and those
readbacks are compiled only under `internals + bench-internals`
(`src/global/sefer_alloc/diag.rs`; design SS4.6 itself notes the counters
"already exist behind `bench-internals`"). `production`'s composition
(`Cargo.toml:561`) and its runtime behavior are unchanged - the two extra
features gate diagnostic surfaces only. The identity features string is
therefore exactly `production internals bench-internals` and the compact-on
payload-start 8192 B oracle still applies to every sefer-family record.

## Grid (frozen before data)

6 scenarios (`growmix regrow large wild phase grow1k`; the optional `grow64`
control of design SS3.6 is excluded to bound grid cost) x 7 rounds x 2
comparators x 3 ABBA arm blocks x 4 records = **1008 records**. Per round the
comparator order alternates ((mi,sys) even rounds, (sys,mi) odd); per
comparator the three arm blocks run in fixed order
`(sefer, sefer_lean_pool, sefer_lean_large)`, each block being
`(arm, comp, comp, arm)` with positions numbered 1..12 within the
round+comparator group so the per-block arm/comparator pairing is exact.
Per-arm-per-comparator cardinality is 14 records per scenario, exactly the
P583/P608 ABBA form the estimator expects (df=6).

## Oracles (design SS4.3; enforced fail-closed by the tools)

- R26-4 (config): every lean record must carry `p610_stack` with the
  REQUESTED constants, the RESOLVED readback (`pool_cap_segments` == 4 and
  `adaptive_pool_ceiling_segments` == 4 for `sefer_lean_pool`;
  `saved_budget_bytes` == `headroom_bytes` == 67108864 for
  `sefer_lean_large`), and `config_conflicts_delta` == 0. The judge itself
  dies exit 2 before any JSON on any readback mismatch
  (`examples/g1_wild_judge/p610_stack.rs`).
- R30-8 (mechanism): `p381_large_cache_hits_delta` > 0 for
  `sefer_lean_large` in `large`/`wild` (P601 precedent; `phase` may
  legitimately be cache-quiet), plus per-record
  `seg_reserved_delta`/`seg_released_delta`/`small_pool_reuses_delta`
  mechanism counters.
- Identity: features string exactly `production internals bench-internals`;
  the Cargo.toml `production` bundle carries `compact-segment-prefix`; the
  compact-on payload start 8192 B on every sefer-family record.

## Raw-file contract (P730 fix, run 50568494291 VOID)

The judge built with `production internals bench-internals` (production
pulls in `alloc-decommit`) prints several dozen `RESULT key=value`
diagnostic lines on stdout BEFORE the JSON record
(`examples/g1_wild_judge/result_lines.rs`; the gate in `enabled.rs` is
feature-only, so EVERY arm prints them — this is why the first dispatch
failed its one-line raw check on the very first record, run
50568494291, carrier tag `archive/p729-p610-slot-run1-20261220`, VOID
before any measurement). The raw-file contract is: zero or more preamble
lines, each EXACTLY `RESULT <key>=<value>`, then EXACTLY ONE final line
carrying the JSON record. `p610_slot_tools.py` enforces this fail-closed
(`parse_raw`): empty file, any other preamble shape, a JSON line that is
not the last one, a missing trailing newline, a CR byte, duplicate JSON
keys and NaN/Infinity are all rejections. The collection step in
`p610_slot.yml` calls `p610_slot_tools.py absorb` per record, which writes
ONLY the JSON record (with `round`/`block`/`position` attached) to
`journal.jsonl`; the raw file itself is kept as evidence.
`p610_slot_shell_emul.py` (also via `p610_slot_tools.py --emul`, which resolves the emulator by path and therefore works under `python -B -I`) runs the
REAL yml collection block against synthetic judge outputs of all five arms
in a temp sandbox and proves validate/reduce/identity/grid pass end to end.

## Decision criteria (design SS4.4, frozen before data)

A lean arm CLOSES `sys` in a scenario iff the dual rule does not breach vs
sys. Outcome per lean arm: **A** = closes sys in all five breaching
scenarios AND no mi breach in any measured scenario AND the time guard (GM
vs mi upper <= 1.10) holds in each breaching scenario; **B** = closes sys in
at least one breaching scenario (the reduction lists which; per-scenario
flag recommendation); **C** = closes in none (the design SS3.7 gap 1/2 flag
proposals become the follow-up implementation task). Time columns are
INFORMATIONAL ONLY, with the estimator caveat the design itself records
(SS5: the t-interval estimator is the slot's, not the owner's pairwise
wording). **No outcome authorizes a default change** (design SS4.4).
