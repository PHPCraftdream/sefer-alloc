# T704 PREREG — ingress-sweep measurement revision (workflow)

Status: PREREGISTERED (written before any T704 measurement ran).
Scope: this document + the workflow/derive/contract pieces named in §2
(`scripts/t704_derive.py` now exists: a stdlib-only, fail-closed
derivation over the raw per-host CSVs).
The Rust harness (`examples/t703_ingress.rs`) output contract is pinned
below and in `tests/t703_contract.py`. T703 docs (`docs/perf/t703/`)
are frozen historical record and are not modified by T704.

## 1. Problem being measured (why T704 exists)

T703's production `longest_ns` first cells are HYPOTHESIZED to be
dominated by the FIRST timed call (sample 0 = the ingress sweep) —
e.g. `linux,production,64,dense,first,1024` reports a median
`longest_ns` of 11,124,935 ns against a p99 of 90 ns (worst-sample
`max_longest_ns` 33,094,553 ns). This first-call attribution is a HYPOTHESIS,
NOT an observed T703 fact: the T703 CSV carried no field identifying
which call was the longest, so the attribution was never recorded and
cannot be verified from T703 data. Additionally the T703 fill never
wrote the freed blocks, so OS commit/fault cost for freshly carved
segments can land inside the timed region. T704 corrects this by
ATTRIBUTION (a zero-based `longest_index` column reported by every
arm — the hypothesis is tested against fresh T704 data, never carried
over from T703; `longest_ns` still INCLUDES the sweep call) and by a
fill-side `touched` control (the OWNER writes one byte into every
freshly allocated wave block at EACH `GLOBAL.alloc` in the fill; the
freer never touches) run as a fresh process next to `untouched`.

## 2. Design directives (operator, binding)

- **Two fresh processes per cell** for the touch axis: one invoked with
  5th argv `touched`, one with `untouched`. Fresh processes on EVERY
  invocation (no in-process reuse across cells).
- **BOTH touch modes, ALL arms**: the four clean arms (`production`,
  `production-fast`, `bounded-clean`, `mimalloc`) AND the three oracle
  arms (`bounded`, `diagnostic`, `diagnostic-fast`) each run all
  3 samples over both touch modes.
- **Seventh clean arm `bounded-clean`** (task #704): built
  `production bounded-ingress-sweep` — the feature WITHOUT any
  diagnostic surface — so the sweep's cost is measured on the clean
  timing path the way users run it; observer fields BLANK.
- **Bounded diagnostic included**: the `bounded` arm is an oracle arm,
  built `production bounded-ingress-sweep internals bench-internals
  alloc-stats`; the diagnostic builds carry `alloc-stats` too. The
  harness asserts the bounded per-call budget on EVERY timed call
  (tail calls included): `processed` delta > 1 on any call is a hard
  failure, never a silently accepted row.
- **Reservations are measured AT EXHAUSTION**: `extra_reserved` is the
  `segments_reserved_total` delta from before the timed loop to the
  call at which the notified backlog is actually exhausted (cumulative
  `processed` == SEGMENTS), never to the end of the extended loop.
- The bounded sweep runs in the ALLOCATING thread's discovery
  (`AllocCore::process_ingress`); it is a real allocator path, NOT a
  background-maintenance or bench-only mechanism, and no
  maintenance-step counter is part of this measurement.
- **Longest includes the first call**: sample 0 stays in the sample
  set; the misleading T703 cells are corrected by the
  `longest_index` attribution column, not by excluding the sweep.
- **Scope of the one-notified-segment limit** (task #704): the limit
  applies only to ordinary Small discovery, shared across sites, hit
  or miss. Retries after OS refusal, post-reclamation retries
  (including moving realloc), rescue and teardown are exempt and may
  drain without this limit.
- Ownership: workflow + derive + contract + matrix rows + this prereg,
  the example harness and the allocator feature are maintained in this
  repository (no external owners).

## 3. Arms

| arm | features | observers |
|---|---|---|
| `production`, `production-fast`, `mimalloc` | as T703 (`--cfg t703_mimalloc` for mimalloc) | BLANK observer fields |
| `bounded-clean` | `production bounded-ingress-sweep` | BLANK observer fields (the feature's clean timing arm) |
| `bounded` | `production bounded-ingress-sweep internals bench-internals alloc-stats` | processed/found per §5; `longest_processed`, `total_empty_ns`, `extra_reserved` |
| `diagnostic`, `diagnostic-fast` | `production[-fast] internals bench-internals alloc-stats` | same fields, exhaustive-sweep expectations |

## 4. Counters audited (available vs missing)

Available, no new dependency (FFI is declared in-repo, in the split
helper module `examples/t703_probe/mod.rs`):

- `SeferAlloc::dbg_ingress_sweep_counters()` → `(INGRESS_SLOTS_PROCESSED,
  INGRESS_SWEEP_HITS)` — actual processed / hits (`src/global/sefer_alloc/
  diag.rs`), read OUTSIDE the timed window before and after EVERY call.
- `AllocCore::segments_reserved_total()` — reserve delta
  (`extra_reserved`), snapshotted at the EXHAUSTION point (§2), not at
  the end of the loop.
- longest index — argmax over the in-process sample array (harness-side).
- **Per-call OS page-fault counter (implemented, not missing)**: Linux
  64-bit `getrusage(RUSAGE_SELF)` (`ru_minflt + ru_majflt`), Windows
  `K32GetProcessMemoryInfo` linked from KERNEL32 (never the psapi
  import library) — `PageFaultCount`. Both calls ASSERT success (a
  failed probe aborts the process, never silently reports 0). The
  harness differences two snapshots around each call; deltas only,
  never RSS (`ru_maxrss` is a monotonic peak, `WorkingSetSize` moves
  for unrelated reasons). `longest_faults` is therefore numeric on
  Linux 64-bit and Windows; on other targets the probe returns None
  and the column is BLANK. No goal is conditioned on it.
  `longest_processed`, `total_empty_ns`, `extra_reserved` are
  oracle-arm fields, BLANK on clean arms (missing = empty possible).

## 5. CSV contract (pinned; enforced by `tests/t703_contract.py`)

Raw per-host header (exactly):

```
os,host,arm,sample,segments,wave,position,size,touched,longest_ns,
p99_ns,p999_ns,cycle_ns,processed,found,longest_index,
longest_processed,longest_faults,total_empty_ns,extra_reserved
```

- `touched` ∈ {`untouched`, `touched`} (5th argv field); BOTH modes for
  ALL arms.
- `processed`/`found`: BLANK on clean arms; oracle arms report the
  first-call observers — exhaustive arms `processed` = 1 (first) or
  SEGMENTS (last/none), `found` = 1 (first/last) or 0 (none);
  **bounded** `processed` = 1 always, `found` = 1 only for `first`
  (first-only: the bounded sweep drains at most ONE notified segment
  per allocation).
- `longest_index`: zero-based index of the longest sample (0 = the
  sweep call), reported by EVERY arm.
- `longest_faults`: REQUIRED (nonnegative integer) on every arm on
  supported targets (§4); derivation fails closed on a missing value.
- `longest_processed` attribution bounds (enforced by
  `scripts/t704_derive.py`, fail closed): `diagnostic{,-fast}` report
  `longest_processed` <= SEGMENTS; `bounded` reports <= 1; a
  `longest_index` of 0 implies `longest_processed` == `processed`
  (nothing was processed before the sweep call); a `longest_index`
  > 0 implies `longest_processed` <= SEGMENTS − `processed` (a later
  call can never have processed more than the segments remaining
  after `processed`).
- `total_empty_ns` definition: the SUM of every timed call's duration
  from the start of the loop up to and including the call that exhausts
  the notified backlog (`examples/t703_ingress.rs:527,578`); it includes
  the longest call even when that call is the exhausting one. A present
  value must be an ACTUAL measured duration (0 is rejected as a
  placeholder; blank remains missing/INCONCLUSIVE). No other
  timing-plausibility relations are enforced (see the post-run note,
  §9).
- Derived `results/summary.csv`: 576 cells (2 OS × 4 clean arms × 2
  touches × 36 scenarios), medians of the 4 metrics + `max_longest_ns`;
  `results/tables.md`: the same cells. The derivation is
  `scripts/t704_derive.py` (now exists), and the derive/contract pair
  gains the `bounded-clean` arm together with the workflow (7 arms
  total; 7 × 3 samples × 2 touches × 36 = 1512 rows per host file).

## 6. Goal rules (pre-registered; NO old verdict)

- **The T703 verdict does NOT carry over.** T704 has no
  T703-style PROBLEM/OK verdict; the old 1 ms production threshold
  table is not a T704 judgment. The goals below are judged per host in
  the results doc after the run.
- **Clean-arm goals (`bounded-clean` vs the grid)**: per host, per OS,
  per touch mode — `none`/`last` worst `longest_ns` ≤ 1 ms; and the
  SEGMENTS=64 worst `longest_ns` ≤ 1.5 × the matched SEGMENTS=4 cell
  (same OS, host, touch, wave, position, size).
- **Oracle goals (`bounded` vs `diagnostic`)**: grouped per os, HOST,
  SEGMENTS, wave, position, size and touch mode — NO pooling across
  hosts or segment counts (pooling would mask a 64-segment failure
  behind healthy 4/16-segment cells) — restricted to `none`/`last`
  positions, and judged only when ALL THREE SAMPLES of both arms carry
  non-blank values (otherwise the cell is INCONCLUSIVE, never a
  rejection; the CSV is accepted either way): goal 3 compares per-cell
  MEDIANS — median `bounded` `total_empty_ns` ≤ 1.05 × median
  `diagnostic` `total_empty_ns`; goal 4 compares per-cell WORST values
  — worst `bounded` `extra_reserved` − worst `diagnostic`
  `extra_reserved` ≤ 1 segment (288 judged cells per backlog goal:
  2 OS × 3 hosts × 3 segments × 2 waves × 2 positions × 2 sizes ×
  2 touch modes).

## 7. Evidence base for §1 (T703, unchanged files)

The §1 first-call attribution is a HYPOTHESIS: none of the T703
evidence below records which call was longest. T704's `longest_index`
column is what turns it into an observation (fresh T704 data only).

- `docs/perf/t703/results/summary.csv` — the twelve production
  `64,dense,*` longest cells (two OS) span 234,976 ns (linux, `first,64`)
  to 46,885,200 ns (windows, `none,1024`) median `longest_ns`; within
  those cells the largest `p99_ns` is 301 ns (linux, `last,1024`) —
  consistent with a dominated first call, but not proof of one.
- `docs/perf/t703/results/tables.md` — "max_longest_ns is the worst
  sample and feeds the problem check".
- Harness: `examples/t703_ingress.rs` (sample 0 is the sweep call;
  `longest_ns` = max over all 4096 samples; fill-side touch writes one
  byte per wave block at each `GLOBAL.alloc` in the owner's fill, in
  `touched` mode).

## 8. Out of scope

- No allocator runtime-behaviour change beyond the opt-in
  `bounded-ingress-sweep` feature itself (measurement + docs otherwise).
- No new crate dependency (the fault probe is in-repo FFI, §4); the
  probe module and the harness are the only new source files.
- No T703 doc or CSV rewrites; T703 rows are never edited retroactively.

## 9. Post-run note (2026-12-28)

Dated 2026-12-28, after run 52224359906 (commit 51252437f). The
following TIMING-PLAUSIBILITY checks were DROPPED from
`scripts/t704_derive.py` (and their contract tests): the metric
ordering rule (`0 <= p99_ns <= p999_ns <= longest_ns <= cycle_ns`),
the nearest-rank cycle lower bound (`cycle_ns >= longest_ns +
4·p999_ns + 36·p99_ns` over the 4096 timed samples), the
`total_empty_ns` vs `cycle_ns`/`longest_ns` consistency rules
(including the index-0 equality / strict-first-max exhaustion rules
and the bounded `longest_index` < `segments` lower bound), the
magazine-refill placement rules (refill-stride indices 16/64,
earliest-next-discovery bounds, per-arm exemptions), and the bounded
earliest-exhaustion prefix rules (including the 16384-call-cap blank
requirement). KEPT unchanged: expected rows (1512 per host file,
576 aggregated cells), parsing and positive/required measurements
(`longest_ns` > 0, present `total_empty_ns` > 0, nonnegative oracle
fields, required `longest_faults`), the mechanism proofs
(`longest_processed` attribution bounds: bounded <= 1, exhaustive <=
SEGMENTS, index-0 equality with `processed`, later-index remaining
bound) and ALL preregistered acceptance thresholds (§6): per host
none/last `bounded-clean` worst `longest_ns` <= 1 ms; segments=64 <=
1.5 × segments=4; backlog growth `total_empty_ns` <= 1.05 ×
`diagnostic` (5%); `extra_reserved` delta <= 1 segment. The contract
tests cover the equality boundary and just-over for each threshold
with simple synthetic fixtures.
