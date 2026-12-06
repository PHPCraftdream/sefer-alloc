# #310 — Large realloc copy / mremap prototype: design-only brief (NO-GO)

Status: **design-only, verdict NO-GO on an mremap prototype now.**
Scope: research document only. No product code, tests, `Cargo.toml`, data
files, or README changes. This file stands alone; no tests, builds, or
programs were run to produce it.

Evidence tiers used throughout:
- **Measured** — numbers observed in accepted P308 runs and reviewed source.
- **Calculated** — derived arithmetically from measured constants (spans ×
  step counts, path counters); no new measurement was performed.
- **Hypothesis** — plausible but unverified; explicitly gated on data before
  any implementation.

## 1. Problem statement

Large allocations that grow across repeated `realloc` calls traverse the
Large path many times. Each step that cannot extend in place becomes a
"move-leg": alloc new span → copy payload → free old span. The question posed
by #310 is whether an `mremap`-style remapping prototype could eliminate these
copies. The premise motivating the prototype — "mimalloc never copies on
large realloc" — is **refuted for ordinary moved realloc** per source review
(§3). Current verdict: **NO-GO**; invest in a measurement CI stage (§9, §11)
before any implementation work.

## 2. Current Large path behavior and the LRC control flow

- Production feature set does **not** include `exact-span-large` or
  `large-reserved-capacity` (measured feature matrix).
- Large OPT-G growth check: payload offset + new size must fit within
  `span_usable`, otherwise the step moves.
- The allocator copies `min(old, new)` at every move:
  `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs:433-485`;
  foreign leg `:648-668`.
- Production rounding is 4 MiB (SEGMENT granularity, measured config).
- R34-23 chain 64 B → 4 MiB ×2 (accepted measured trace,
  `docs/perf/R34_23_REALLOC_AND_VEC_GATE.md:64-145,191-229,240-258`):
  **3 Large in-place growth steps** and **13 move-leg steps**; the direct-gate
  median was ≈210.1 µs (Sefer) vs ≈444.2 µs (mimalloc), with a 2 MiB copy on
  the final step (header-offset effect, calculated).
- `large-reserved-capacity` (LRC) requires `exact-span-large`, uses the
  existing factor-4 implementation, and is disabled under `numa-aware`. The
  R34-23 A/B with LRC reported **the same 3 in-place / 13 declines and a
  slower median** (893 µs vs 261 µs). LRC is not a shortcut to fewer copies
  and must **not be promoted** without a fresh A/B.

Actual helper control flow (from source, not an "over-eager" characterization):
OPT-G first checks whether the required end fits within the **committed**
`span_usable`. Only when that fit fails may the LRC helper run, and it commits
`[span_usable, new_span_usable)` only when the request fits within
`reserved_capacity`. If even that commit is not possible, the request falls
back to the normal move leg. The only risk is a mis-placed helper call, in
which case the subsequent move-leg still allocs/copies/frees anyway, wasting a
commit — guarded by the exact `required_end <= reserved_capacity` check above.

**Decision:** keep LRC as a study subject only; do not implement anything new
around it in this task.

## 3. External evidence: mimalloc

- The mimalloc Rust wrapper routes aligned realloc to `mi_realloc_aligned`
  (`mimalloc-0.1.52/src/lib.rs:65-66`).
- In the reviewed cached source (v2/v3):
  - ordinary moved realloc: growth beyond `_mi_usable_size` performs
    `alloc` + `memcpy(min(size, newsize))` + `free` — **it copies**
    (`libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:332-368`,
    `.../v3/src/alloc.c:361-405`; corresponding lines exist in v2);
  - **no `mremap` appears anywhere in the reviewed source**;
  - for small growth, internal usable capacity can allow returning the same
    pointer without a move; no MI activation oracle exists in the P308 raw
    data.
- Consequence: "mimalloc never copies on large realloc" is refuted for the
  ordinary moved-realloc case. Beating mimalloc here would require building a
  mechanism mimalloc demonstrably does not use.

## 4. Internal vmem capabilities and mremap risks

- `aligned-vmem` exposes reserve / commit / decommit / release only. There is
  **no remap** primitive.
- An `mremap` prototype would introduce:
  1. a **new Linux FFI / kernel boundary** (`mremap(2)` with
     `MREMAP_MAYMOVE`);
  2. coupling to the **4 MiB segment key / base address and registered
     routing stability** — a moved mapping invalidates address-keyed
     bookkeeping;
  3. **payload header alignment/offset** concerns (the same effect that
     causes the 2 MiB copy in the R34-23 transition, §2);
  4. **THP charge / observation-ledger interactions** with release and cache
     reuse.
- **Windows**: remapping would require a distinct backing / section-object
  model (`VirtualAlloc2` + section mapping) — a platform redesign, not a
  shim. Windows remains a **fallback with NO-GO status**; no cross-platform
  parity is claimed or promised.

## 5. P308 standing results (measured)

Report `docs/perf/P308_NONG1_STANDING.md`, run 47604837498; the gate source is
the R34 example. 9 paired ABBA/BAAB replications, production alloc-stats
internals; realloc additionally runs `--samples 1`. The report carries an
explicit instrumentation caveat. Official paired geometric-mean copied ratios
(Sefer/mimalloc) with 95% CI:

| pattern          | ratio        | CI              |
|------------------|--------------|-----------------|
| x2 4MiB          | copied 4.414 | [4.193; 4.647]  |
| x1.25            | copied 3.825 | [3.308; 4.423]  |
| x1.5             | copied 1.965 | [1.812; 2.132]  |
| oscillation      | copied 1.532 | [1.386; 1.693]  |
| neighbour        | copied 0.036 | [0.029; 0.045]  |

Note: 1.532 is the **copied** oscillation ratio; the untouched value of that
cell is 1.478 [1.306; 1.672] (below).

Accepted second-host untouched ratios (`<cell>/untouched`, 95% CI from
`p308_report.csv`): x2 4MiB 0.716 [0.638; 0.803], x2 1MiB 0.195 [0.146;
0.260], x1.25 0.331 [0.287; 0.383], x1.5 0.185 [0.159; 0.215], oscillation
(`shrink_grow_osc/untouched`) 1.478 [1.306; 1.672], neighbour
(`neighbour_pressure/untouched`) 0.00072 [0.00061; 0.00085]. These are present
as committed report/CSV rows.

First-host (Intel) values: the committed report gives only the four **copied**
cells — 2.048, 2.834, 1.357, 1.077 (no CI) — plus neighbour 0.011 copied /
≈0.000 untouched. The first-host **untouched** values for the geometric and
oscillation cells are **not present as separate committed P308 report/CSV
rows**; the values supplied as task input are x2 4MiB .384, x2 1MiB .150,
x1.5 .107, x1.25 .343, neighbour copied .011 / untouched ≈0. No first-host
oscillation untouched value is established; if not provided, it is unknown.
These inputs are not independent per-cell source rows in the committed report.

Pattern shapes (`examples/r34_23_realloc_direct_gate.rs:73-151`): x1.25 — cap
32, final size ≈ 96,256 B (**does not reach 1 MiB**); x1.5 — 24 steps, final
≈ 1.106 MiB. Four geometric patterns + oscillation + neighbour = **6
patterns**. The canary is only volatile 8-byte tags at offsets 0 and size−8
(`:174-204,211-255`); the timer covers realloc plus canary read/write
(`t0 :224`, operations `:228,:235-245`). **The full payload is never
initialized**; `untouched` means "no canary", and is NOT proof that the
allocator's memcpy did not run.

## 6. Raw artifact: structure, rusage aggregates, path counters

Raw `docs/perf/p308/data/nong1/raw-realloc.jsonl.gz`: 36 run records, 18 per
allocator arm (two child launches per arm per replication). The driver
`docs/perf/p308/p308_driver.py` uses `os.wait4` once per child and records
whole-process `rusage {utime_s, stime_s, minflt, maxrss_kb}` plus stdout; each
child runs `--samples 1` and emits all 12 cell SAMPLE lines (pattern ×
payload) after warmups. Consequently the wait4 values include process start,
warmups, and all 12 cells; they are **not per-cell** and cannot be attributed
to a copied cell. The report itself warns that wait4-peak RSS is contaminated
by the Python driver (≈22 MiB) and is not useful.

Whole-child rusage medians over the 18 launches per arm (measured):
- Sefer: user .001845 s, system .003909 s, minor faults 1827 (1825–1829),
  maxrss 21948 KiB;
- mimalloc: user .0019415 s, system .0038835 s, minflt 115 (113–117),
  maxrss 21948 KiB.

The ≈1712 minor-fault difference belongs to the entire child; one must not
claim from these aggregates that Sefer is generally slower in user time or
CPU. No per-cell rusage or stdout fault deltas exist in P308.

Per-rep averaging of the two same-arm launches, then median over 9
replications, gives descriptive copied medians (calculated from raw;
descriptive only — the official paired GM ratios of §5 are primary):

| pattern   | Sefer, ns  | Mi, ns    | delta, ns   |
|-----------|-----------|-----------|-------------|
| x2 4MiB   | 1,299,277 | 294,747.5 | 1,004,529.5 |
| x1.25     | 137,638   | 35,973    | 101,665     |
| x1.5      | 259,412   | 139,246   | 120,166     |
| osc       | 69,956    | 44,002    | 25,954      |

Path oracle: raw stdout CELL records contain Sefer path counters and memory
snapshots, but the reducer validates only cell times. Sefer medians
(in-place/decline), invariant per replication: x2 4MiB 3 Large / 13 declines;
x1.25 0 / 32; x1.5 3 / 21; oscillation 5 / 15; neighbour 8 / 0.
`inplace_small` is always 0. Mimalloc all-zeros means only the absence of an
AllocCore oracle, **not** zero moves. No moved-byte, new-Large-reservation, or
cache-hit counters exist in the raw output. CELL has before/after process-probe
RSS/commit but no faults/CPU; rusage is process-level only.

Accounting diagnostic: each fastpath result/decline increments one Relaxed
`AtomicU64` under alloc-stats
(`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:467-525`);
16 calls observed for x2, 32 for x1.25, 24 for x1.5, 20 for oscillation. This
is ONE feature build (`production,alloc-stats,internals`); copied and
untouched cells show identical Sefer path counters for the same sequence. No
paired feature builds were run in P308, so the timing impact of the
instrumentation is not bounded above.

## 7. Calculated Sefer copy bytes; neighbour cell

The copy site uses `min(old, new)`; the calculation assumes each decline
copies the prior size. These are **calculated totals, not byte-counter
observations**:

- **x2 4MiB:** 12 earlier moves total 262,080 B (geometric old sizes
  64 B..128 KiB, including the 128 KiB crossover, not double-counted); the
  final Large move at old 2 MiB adds 2,097,152 B. Total **2,359,232 B
  (2.25 MiB)**; consistent with 13 declines = 12 earlier + final.
- **x1.25:** 32 declines summing old sizes = **384,352 B** (≈0.367 MiB); the
  cap-32 chain ends at ≈96,256 B and never reaches 1 MiB.
- **x1.5:** 21 declines summing the first 21 old sizes = **655,216 B**
  (≈0.625 MiB); 3 trailing Large growths are in-place.
- **oscillation:** the initial chain of 14 reallocs has 12 declines totalling
  262,080 B through the 128 KiB→256 KiB crossover; 3 shrink moves copy 512 KiB
  each = 1,572,864 B; the 3 grow-back calls are in-place. Total
  **1,834,944 B (≈1.75 MiB)**.

Mimalloc's moved bytes are **unknown**; its standard moved growth also copies,
so no identical-bytes claim is possible.

As an order-of-magnitude proxy only (no causal attribution, and the "Mi copies
cost zero" assumption is false): if the whole delta were Sefer copy cost,
x2 gives 1.005 ms / 2.25 MiB ≈ 2.34 GB/s, x1.25 ≈ 3.8 GB/s, x1.5 ≈ 5.45 GB/s.

**Neighbour cell** (`examples/r34_23_realloc_direct_gate.rs:135-151,303-361`):
32 neighbours of 64 B are allocated before the timer, then exactly eight
subject reallocs 512 KiB → 768 KiB … 2.5 MiB, the same loop in both arms.
The Sefer oracle shows 8 in-place, 0 declines. Mimalloc's moves/pointer count
is not observed; growth in 256 KiB increments plausibly exceeds its usable
capacities, so its small ratio most likely reflects differing work/paths
rather than an unequal number of realloc calls — but this is hypothesis only.
A future oracle must observe call completion and pointer movement/count on
**both** arms.

## 8. Gaps (not measured)

1. Per-cell time and rusage: P308 wait4 is whole-child (start + warmups + all
   12 cells); copied-cell attribution is impossible.
2. Moved-byte counters absent on both arms; Sefer bytes are calculated only.
3. No mimalloc moves/bytes/activation oracle (zeros ≠ zero moves).
4. No call-completion or pointer-movement oracle on either arm.
5. No timing A/B without alloc-stats (instrumentation overhead unbounded).
6. No per-cell reservation / cache-hit / commit deltas.

## 9. Single candidate lever (hypothesis) and verdict

**Recommendation: NO-GO on a product lever; run the CI measurement first
(§10); decide only by §10 criteria.** The single named candidate is a
**larger LRC headroom factor**: a factor large enough that a fresh exact-span
Large allocation at 256 KiB reserves more than 4 MiB including the payload
offset. Rough potential (hypothesis): avoid the final 2 MiB move in the x2
pattern. Costs (hypothesis): increased virtual-address, RSS, and commit
exposure per Large allocation; compatibility stress on the exact-span cache;
LRC already disabled under NUMA. Importantly, LRC at factor 4 did **not**
change the 3/13 path counts and was slower (measured, §2), so the larger
factor is unproven. An activation oracle would require: a 4th Large in-place
step replacing the final decline, no incremental commit beyond the tail,
moved bytes reduced by 2 MiB, and stable reservation/RSS/THP ledger behavior.

Because the risk is non-trivial and the benefit is hypothetical: **no
implementation, no prototype; verdict stays DESIGN-ONLY / NO-GO.**

## 10. Cell-scoped measurement design (future CI, not implemented)

New minimal gate or example extension: **exactly one cell
`{pattern, payload, allocator}` per child process**. Arguments select the
cell; the child emits one JSON line containing:

- requested / completed realloc count;
- per-call pointer-moved boolean;
- exact bytes copied at the copy site;
- AllocCore in-place/decline path deltas;
- Large reservation delta and large-cache delta;
- rusage minflt/majflt/user/system and memory deltas.

Inside the binary, Linux `RUSAGE_SELF` snapshots are taken immediately before
and after the timed chain; the external `wait4` on the child is recorded too
(it necessarily includes startup). Warmup stays untimed.

Launch accounting by feature-set arm: `production,internals` (alloc-stats
off, the release-timing arm) and `production,alloc-stats,internals` (the
oracle/instrumentation arm). Main matrix: 6 patterns × 2 payload × 2
allocators × 9 paired replications = **216 child launches per arm**, 432
total for the paired feature-set A/B, identically distributed over
arm/rep/cell. Path-activation counters are unavailable in the alloc-stats-off
arm (oracle zeros), so a separate oracle/instrumented launch — or a second
instrumented pass — supplies the oracle; **its latency must never be mixed
into release timing**, and stats builds are compared only after their
overhead is bounded.

**GO criteria (all required):**
1. The P308 copied slowdown reproduces in the isolated child: per-cell
   `RUSAGE_SELF` deltas plus exact moved bytes, reservation counts, and the
   oracles above; paired-over-rep timing CIs show a statistically robust
   copied slowdown. (Whole-process CPU/fault totals do not provide causal
   attribution of time to copy vs faults; no such attribution criterion.)
2. The candidate measurably reduces exact moved bytes and/or fault/reservation
   cost and improves copied timing.
3. No untouched regression (pre-registered thresholds).
4. RSS / commit / VA / THP ledger and allocation-failure fallbacks stay within
   pre-registered bounds.

Otherwise NO-GO. The numeric thresholds above are **proposed design only —
not approved**. Explicit tests exist only if a separate GO decision is later
made: content preservation, alignment, untouched page touch/fault, activation
oracle.

## 11. Related finding (P311)

The P311 measurement (requested future/main citation: the report is expected
at `docs/perf/P311_ZEROED_ALIGNED_STANDING.md` after merge; it is not present
in this tree) reports, for fresh allocations, Sefer `alloc_zeroed` at 1 MiB
with 37,632 minor faults versus mimalloc's 172. The P308 whole-child realloc
gate reports 1,827 vs 115 minor faults. Both show a matching
~two-orders-of-magnitude minor-fault signature.

Hypothesis only, with no common cause established: the two signatures may
share a cause — e.g. pages returned to the kernel on free and faulted in
again, or zeroing pages that the kernel has already zeroed. Investigation is
a **separate task**; the realloc lever decision (§9) should be taken after
that result and after the per-cell / process-isolated judge described in
§10.

## 12. Verdict and next actions

- **Verdict: NO-GO** on the mremap prototype now.
- Justification: refuted mimalloc premise (§3), no remap primitive in
  `aligned-vmem` plus new kernel/FFI, routing, and THP risks (§4), an
  already-measured slower LRC alternative (§2), a hypothetical-only single
  lever (§9), and no per-cell measurement attributing the delta to copying
  (§10).
- Next actions, in order:
  1. Run the §10 cell-scoped CI stage (pure measurement; no product change).
  2. Only pre-registered §10 criteria may flip the verdict; the P311
     investigation (§11) informs the lever decision.
  3. Only if the §10 criteria hold may a scoped design (not code) be drafted
     for a future GO decision.

## 13. Citations

- R34 gate report: `docs/perf/R34_23_REALLOC_AND_VEC_GATE.md:64-145,191-229,240-258`.
- P308: report `docs/perf/P308_NONG1_STANDING.md`, run **47604837498**;
  reducer `docs/perf/p308/p308_nong1_report.mjs`; driver
  `docs/perf/p308/p308_driver.py`; raw
  `docs/perf/p308/data/nong1/raw-realloc.jsonl.gz`.
- Gate source: `examples/r34_23_realloc_direct_gate.rs`
  (lines 73-151, 135-151, 174-204, 211-255, 224, 228, 235-245, 303-361,
  423-459, 502-537).
- Copy sites: `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs:433-485,648-668`;
  fastpath counters: `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:467-525`.
- mimalloc: `mimalloc-0.1.52/src/lib.rs:65-66`;
  `libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:332-368`;
  `libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:361-405` (v2 has the
  corresponding lines).
- P311 (future/main citation, not local): `docs/perf/P311_ZEROED_ALIGNED_STANDING.md`.
