# P661 preregistration: `LargeThpMode::Auto` vs `DenseLargeGate` — one question, do we need both huge-page deciders?

Docs-only comparison, 2026-12-26, task #661. Written from code and committed
reports only; no run was made. Filed from the external audit's open finding
O-10 (`docs/research/20261225-115622-audit-followup-open-findings.md`, item
O-10): two systems decide whether large blocks get huge pages — the learning
`LargeThpMode::Auto` and the density sensor `DenseLargeGate` — and the owner
question was never recorded. This file records it.

## The two mechanisms

| | `LargeThpMode::Auto` | `DenseLargeGate` |
|---|---|---|
| Definition | `crates/core/sefer-policy/src/policy/large_thp/large_thp_mode.rs` (variant `Auto`); learner + control selection in `crates/core/sefer-policy/src/policy/large_thp_runtime/` | `crates/core/sefer-alloc-core/src/alloc_core/config/dense_large_gate.rs` |
| Decision basis | a learned per-request-size-group share, driven by the configured `LargeThpGradient` (default `CAUTIOUS`); observations are clean owner-controlled `madvise(MADV_NOHUGEPAGE)` controls | measured residency of a fresh block's own base pages (`mostly_resident`, `mincore` on Linux, `K32QueryWorkingSetEx` on Windows); dense = at least half resident |
| Scope | process-wide (the first explicit config published wins whole) | per-heap; resets to closed when a heap passes to another thread |
| Platforms | Linux/Android only (Android default is `Off`); no-op elsewhere, excluded under `numa-aware`; the advice applies only to fresh `alloc-decommit` Large mappings with `align < SEGMENT` on the non-NUMA path — the biased path bypasses it (`alloc_core_large.rs:813-826`) | Linux with THP `madvise` and 4 KiB pages; Windows 64-bit form additionally requires 4 KiB pages available, 64 KiB reservations supported, and no `large-reserved-capacity` (`dense_large_gate.rs:154`, `windows-large-64k-pages`); miri and `numa-aware` excluded |
| Activation | explicit opt-in only — never a default; `ThpTuple::DEFAULT` is `Always` with the 8 MiB minimum on supported Linux | feature-gated: `dense-large-huge` (joined `production-fast`, P650); the Windows form additionally needs `windows-large-64k-pages` (joined `production-fast`, P663) |
| Effect when active | advises the learned share of each eligible fresh Large range, always with the configured minimum and extent (`PayloadPrefix` unless changed); positive advice is `madvise(MADV_HUGEPAGE)` | while open, lowers the minimum to any Large size and takes the whole usable span (`min_bytes = 0`, `ThpExtent::UsablePrefix`); budget, ledger and observation tokens stay the default ones; on Windows the reservation itself uses 64 KiB pages |
| Cost control | controls are no-THP; the share curve bounds how much is advised | samples are throttled (open: a check every 64→1024 allocations, doubling; closed: at most one query per 32 fresh blocks after the first five — `mincore` on every fresh block cost up to 2.7 % of the `large` scenario) |
| Open/close hysteresis | share moves only through counted observations | opens after 2 dense samples; closes when more than half of the last eight check samples are sparse |
| Interaction | a published runtime policy disables the gate: `fresh_mapping` requires the default (unpublished) policy, and the Windows `ask_64k_pages` likewise; every explicit THP knob marks the gate ineligible, and on Windows `windows_64k_pages_after_segments == 0` also disables it (`lifecycle.rs:307-315`) | the gate exists only when the policy load is `Unpublished` (descriptor version 0) AND `ThpRuntime::current() == ThpTuple::DEFAULT` — a positive equality check, not mere absence of an explicit config; any other tuple state (including `Auto`) keeps it off (`dense_large_gate.rs` `fresh_mapping`/`ask_64k_pages` condition, and the `set_eligible(false)` path) |

So they are not redundant today — they are mutually exclusive: publishing a
runtime policy (choosing `Auto`) turns the gate off for every heap, and the
gate only exists under the default policy. The overlap is in *intent*: both
exist to answer "should this fresh Large mapping carry huge pages".

## Measured numbers, cited

- `Auto` with `CAUTIOUS` (P358, `docs/perf/P358_G1_AUTO_USABLE_PREFIX.md`
  and `p358_board.md`, numbers quoted in `LargeThpMode::Auto`'s rustdoc):
  sparse `large` win (auto2/b 0.7214–0.7795, auto4/b 0.7664–0.8479, wholly
  below 1 in every run, peak RSS shrinking) — but no dense `large_dense` gain.
  `Auto` was never adopted as a default.
- Baseline mode costs (P353, `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md` and
  `p353_board.md`, quoted in `LargeThpMode`'s rustdoc): sparse `large` is
  where advice costs (`noadv` 0.1464–0.3569, `Off` 0.3231–0.3784); dense
  `large_dense` is where it pays (`Off` 2.2764–2.3012 against ctl
  2.2685–2.2826).
- The gate (`docs/perf/P650_DENSE_GATE_PREREG.md` and
  `docs/perf/P650_DENSE_GATE_RESULTS.md`, one dispatch, run 51308412468,
  six Linux hosts, source `74e25b93…`): GO — `large_dense` head/base
  0.4298 [0.4139; 0.4464] (bound 0.85), the seven G1 scenarios 0.9884 to
  1.0036 (bound 1.015), the gate opened once in `large_dense` (2.08 GB
  advised) and never elsewhere, page faults 183,474 → 9,111, peak 2028.3 vs
  1960.8 MiB (guard 1.10/64 MiB holds). At P650 time this looked like a standing mimalloc
  gap (time/mi 1.1747, peak/mi 1.12, above the 1.10 peak rule) — a historical reading,
  later corrected: with large regions the same bundle measured `large_dense` head/base
  0.8853 vs without regions (`P654_T3_RESULTS.md:49`), and the shipped Linux
  `production-fast` bundle reached `large_dense` time/mi 1.0110 with no memory breach on
  any host (`P668_RESULTS.md:20-33`), closing the then-tracked OPEN_ITEMS item 174. The
  currently active item 174 (P675 multithreaded `large_dense`) is a different, unrelated
  question.
- Windows form (`docs/perf/P663_WINDOWS_LARGE_64K_DESIGN.md`, closed as
  OPEN_ITEMS item 178): first run NO-GO (`large` head/base 1.0182,
  `P663_RESULTS.md`), then GO in the changed form with `windows-large-spans`
  on both sides; joined `production-fast` with GO, `large_dense` 0.7531 of
  mimalloc (`P663_RESULTS.md`, `P663_WITH_SPANS2_DIGEST.md`).
- The cost control is real: the closed-gate pause took `large`, `wild` and `phase`
  samples from 120/277/572 (tooling run) to 7/12/21 (large/wild/phase respectively), and
  `large` sits at 0.9985 of base (P650 results).

## Recommendation

Keep `DenseLargeGate` as the sole recommended automatic huge-page path in
`production-fast`. `LargeThpMode::Auto` stays a compatibility opt-in: it
learns from resident pages of owner-free no-THP controls (P358, "Mechanism"
section, `docs/perf/P358_G1_AUTO_USABLE_PREFIX.md` line 9), and its measured
win is sparse-side only, with no dense gain. The recommendation below may be
overturned only by the head-to-head in the next section; nothing else
promotes `Auto`.

## Decision (2026-12-26)

The recommendation stands and the head-to-head is not run. The decision
rule below needs at least a 15 % gain in `large_dense`; `Auto` has no dense
gain (P358), and configuring it turns off both the gate and the automatic
regions, so the outcome is predictable. `Auto` keeps its sparse-side gain as
an explicit opt-in. Run the protocol below if a dense workload ever shows a
gain for `Auto`.

## Head-to-head protocol (only run the owner authorizes)

Pinned, per P650's protocol (`docs/perf/P650_DENSE_GATE_PREREG.md`,
run 51308412468): Linux 64-bit, THP `madvise`, 4 KiB pages, six hosts, same
scenarios (`large_dense`, `large`, plus `grow64 grow1k growmix regrow wild
phase` as guards), repetitions and intervals unchanged.
The deciding ratio is elapsed time B/A. A is the untouched shipped `production-fast` bundle including `large-region` (`Cargo.toml:554`). Require the gate to open and actual region allocations in `large_dense` (`region_block.rs:89-106`). B uses the same full build with the explicit P358 `auto2` tuple (`CAUTIOUS`) configured before heap creation. This enables the THP learner but disables the density gate and automatic region routing (`large_region/builder.rs:60-66`). Require zero region allocations and gate openings in B plus valid learner controls and learned shares. Missing activation evidence or incomplete records make the comparison inconclusive. Report mimalloc separately.

Repeat A and B with `large-region` omitted from BOTH builds only as a direct-mapping diagnostic. This pair cannot decide replacement. No run is authorized here.
- **Decision rule (fixed):** `Auto` replaces the gate only if the pooled
  upper 95% bound is at most 0.85 in `large_dense` AND at most 1.015 in
  every one of the seven guard scenarios AND the P650 memory guard holds
  (peak over base above 1.10 and by more than 64 MiB anywhere fails).
  Otherwise the gate is retained.
- **Harness adaptation required:** the current judge harness must be adapted
  to the full comparison and diagnostic pair before any run; the run happens on GitHub CI like
  every gate.
- **Raw evidence:** raw records plus digest and `<REPORT>_summary.csv`, per
  the CLAUDE.md artifact rules.
