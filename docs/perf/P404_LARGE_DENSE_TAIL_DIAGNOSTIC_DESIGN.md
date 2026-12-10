# P404 — Large-Dense Tail Diagnostic: Design (task #363, DRAFT)

Status: **draft design, measurement-only.** No measurements exist behind this
document; no GO/NO-GO or mechanism claim is made anywhere in it. Code changes
are confined to `examples/g1_wild_judge/` (a new diagnostic module and three
wiring edits) and this directory; `src/`, `crates/` and `.github/` are
untouched, and the slot `docs/perf/p404/p404_slot.yml` is manual-only
(`workflow_dispatch`) and intentionally not linked from any workflow.

## 0. Availability limitation of the P400 source (stated up front)

This design was specified against the research document
`docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH.md`. **That file is NOT present
in this checkout** (`docs/perf/P400*` does not exist; no `docs/perf/p400/`
directory; no tracked file or available worktree copy references
`P400_LARGE_DENSE_THP_TAIL_RESEARCH`; the tracked tree contains no P400
report at all), although the task states it was merged. Consequences, kept
honest here rather than papered over:

- No H1/H2/H3 **wording, ordering, or preregistered thresholds from P400 are
  reproduced or paraphrased in this document**, because they cannot be
  verified against a source. Inventing them would be fabrication.
- Section 5 therefore maps only three **generic, clearly-labelled candidate
  hypotheses** (H1/H2/H3 as labels only), derived from the already-measured
  P353/P381 context present in this tree. Their exact formulation, any
  numbers, and any decision thresholds attributed to them remain **unresolved
  until the P400 document is available**; the slot and the reducer make no
  declaration either way (see §6).

## 1. Question

Item 162 of `docs/perf/OPEN_ITEMS.md` records that Sefer is 1.8–3.1× slower
than mimalloc on the G1 `large_dense` scenario on all six measured hosts,
with minor-fault medians ~204k (Sefer `b`) vs ~1130 (`mi`) and kernel-time
medians 420–530 ms vs 70–205 ms (P381 slot re-measurement: faults 203913 vs
1130). The open question is *where* the dense wave spends its fault traffic:
at the initial fill, during the 5000-block replacement wave, or in the final
teardown — and what the anonymous address-space census looks like while that
traffic happens. P404 instruments exactly that decomposition.

## 2. Sources (file:line, this worktree)

| Source | Use |
|---|---|
| `examples/g1_wild_judge/scenarios.rs:253-275` | `large_dense` body: fill loop (`log_size(64 KiB, 32 MiB)` until `GIB * scale` live), per-fresh-block `touch_pages`, replacement loop with the existing `k % 1000 == 0` sampler, `free_all` teardown |
| `examples/g1_wild_judge/scenarios.rs:14-18` | `sample_smaps` — the single shared sampler call site every phase boundary goes through |
| `examples/g1_wild_judge/scenarios.rs:228-248` | `large` (sparse twin), used as the comparison shape, not instrumented by P404 |
| `examples/g1_wild_judge/enabled.rs:412-470` | timer start/stop around the scenario dispatch |
| `examples/g1_wild_judge/enabled.rs:527-531` | post-timer final `sample_smaps` |
| `examples/g1_wild_judge/enabled.rs:937-946` | the single RESULT JSON line; P404 appends `tail_*` keys only |
| `examples/g1_wild_judge/smaps.rs:54-95,135-175` | existing P316 smaps parse (VMA/Rss/AnonHugePages) and its capture/peak contract; P404 does not modify it |
| `examples/g1_wild_judge/enabled.rs:654-662` | existing `anon_huge_peak` / `anon_huge_end` fields (unchanged) |
| `docs/perf/OPEN_ITEMS.md:250-256` | item 162 (dense gap, fault/kernel medians) |
| `docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md` | P381 slot protocol (rotation, strict smoke, fail-closed validation) patterned by `docs/perf/p404/p404_slot.yml` |

New code: `examples/g1_wild_judge/tail_diag.rs` (module docs state the same
contract inline).

## 3. Instrument design

Activation: `G1_TAIL_DIAG=1` AND scenario `large_dense`. Without either, the
judge's JSON bytes are exactly unchanged (the module returns an empty string;
`tail_diag::on_boundary` is a no-op) — the append-only rule of this judge is
preserved for every pre-existing consumer.

### D3 — minor-fault phase split (`tail_phase_minflt`)

- Reader: `/proc/self/stat`, field 10 (`minflt`). Parsing starts after the
  LAST `)` of the line, because the `comm` field may contain spaces and
  parentheses; after `)`, the tokens are fields 3.., so `minflt` is the 8th
  token (state, ppid, pgrp, session, tty_nr, tpgid, flags, minflt).
- Boundaries — explicit tags on EXISTING `sample_smaps` call sites of
  `large_dense`, no new points and no duplicate diagnostic read:
  - `initial_wave` — the post-fill sample;
  - the k=0 sampler call consumes NO tag and NO diagnostic read (the P316
    sample itself remains; it sits before the first replacement);
  - `replacement_{k}` — only at the existing `k % 1000 == 0` cadence, for
    `k > 0`, after exactly `k` replacements. The loop runs
    `k in 0..(5000 * scale)` and samples at k=0 plus every positive
    multiple of 1000 STRICTLY BELOW `(5000 * scale)`, so the marks are
    deterministic: 1000, 2000, 3000, 4000 at scale 1 (there is NO k=5000
    sampler) and up to 9000 at scale 2;
  - `live_peak` — the `free_all` sampler call, after ALL replacements and
    BEFORE the first free (the peak live set);
  - `final_frees` — the post-timer sampler call, taken immediately after
    the timer stops and BEFORE any other post-run diagnostic read
    (realloc/lookup/large-cache/THP diagnostics follow it), so its delta
    spans the teardown frees AND the post-timer wall_ns/timer-stop
    bookkeeping plus the immediately placed existing `smaps::sample`
    (including that sample's probe work); the stat read's own self-effects
    at the D3 endpoint are not separately attributable, and no uniformity
    claim is made. It excludes the later unrelated diagnostics (armed
    automatically once `live_peak` is recorded; no extra call site). This
    early placement applies ONLY when the diagnostic is active: the active
    flag is captured from `tail_diag::begin` BEFORE the timer (the
    already-needed env check), so no state access or lock happens after
    wall_ns; diagnostic-OFF runs keep the EXISTING post-timer sample at its
    exact original late location, preserving the zero-change sampled
    baseline (`anon_huge_peak`/sampler behavior) for every pre-existing
    consumer.
- Interval semantics: each `minflt_delta` is the CHECKED difference of the
  cumulative counter between consecutive marks; a decreasing counter fails
  closed (no silent saturation). `final_frees` spans the teardown frees AND
  the immediate post-timer P316 sampler work at that boundary — the sampler
  read is part of that boundary's possible minflt contribution, while the
  stat read's own self-effects are not separable. The `live_peak` delta covers the FINAL replacement chunk — up to
  the last 1000 replacements, since the last mark is the largest multiple
  of 1000 strictly below `(5000 * scale)` (4000 at scale 1) — plus this
  boundary's probe overhead; it is NOT empty or near-zero.
- Failure policy: mandatory. Any Linux read/parse error of
  `/proc/self/stat` (baseline or boundary) prints a diagnostic and exits
  code 2 BEFORE any JSON is produced (same exit-code convention as the
  judge's verification failures).

### D1 — anonymous-VMA census (`tail_census`)

- Reader: `/proc/self/smaps`, parsed at EXACTLY ONE boundary: `live_peak`,
  the existing `free_all` sampler call — the peak LIVE SET, taken before
  any free. This is a deliberate cost control: the full-smaps read is the
  most expensive probe in the set (its cost grows with VMA count and with
  4 KiB-PTE mappings), so running it at every D3 mark would add heavy
  syscalls inside the timed replacement wave. No smaps read exists at any
  replacement mark, and no new sampler point was created.
- Census unit: anonymous VMAs only. Anonymity criterion: a VMA header line
  with no pathname token (exactly five header fields). Named specials
  (`[stack]`, `[heap]`, `[anon:*]`) and file-backed VMAs are excluded by
  design — the census targets allocator mappings, which carry no name.
  (Caveat, stated here because the kernel does not label it: a file-backed
  private mapping of a deleted file also has no name field only when the
  path is absent, which the five-field test treats as anonymous; in this
  judge the process maps no files during the run, so the practical exposure
  is loader/library mappings, which always carry a path.)
- Bins by VMA size: `<2`, `2–4`, `4–8`, `8–16`, `>=16` MiB. Per bin:
  `mappings`, `rss_kib` (summed `Rss`), `anon_huge_kib` (summed
  `AnonHugePages`), `vmflags_hg` and `vmflags_nh` (counts of VMAs whose
  `VmFlags` line contains `hg` / `nh`).
- Same arms: the census runs identically for `sefer` (`b`),
  `sefer_cache2g` and `mi`; the slot reduces per-arm medians.
- Failure policy: mandatory, fail closed (exit 2 before JSON).

### D5 — rollup (`tail_rollup`)

`Rss` and `AnonHugePages` from `/proc/self/smaps_rollup` at the SAME single
`live_peak` boundary as the census (mandatory, fail closed). This gives the
process totals the census bins should approximately add up to, as a
parse-consistency check. Like D1, no rollup read exists at any replacement
mark.

### D6 — host THP (`tail_host_thp`)

Read at the process-start baseline (`begin`) and after the run (`end`):
`/sys/kernel/mm/transparent_hugepage/enabled` and `.../defrag` (the
BRACKET-SELECTED mode — the kernel prints e.g. `always [madvise] never`, the
value here is `madvise` — with a safe fallback to the full trimmed line when
no brackets are present; unavailable files stay `null`) and
`/sys/kernel/mm/transparent_hugepage/khugepaged/{pages_collapsed,
full_scans,pages_to_scan}` (integers). D6 is OPTIONAL: an unavailable entry
is JSON `null` and never fails the run.

### JSON shape

Appended keys only, in one block produced by one formatter
(`tail_diag::finish_json`):

```
,"tail_phase_minflt":[{"label":..,"minflt_delta":N},...]
,"tail_census":{"label":"live_peak","bins":{"lt_2mib":{...},...}}
,"tail_rollup":{"label":"live_peak","rss_kib":N,"anon_huge_kib":N}
,"tail_host_thp":{"begin":{...},"end":{...}}
```

Off Linux (`cfg(target_os = "linux")` gates every reader; no unsafe, no new
dependency) all four values are JSON `null`. On Linux with the diagnostic
off, no keys are appended at all.

## 4. Overhead and non-distortion rationale

- No new sampling points: every measurement sits at an existing
  `sample_smaps` call site (the P316 cadence: post-fill, per 1000
  replacements for `k > 0`, live peak, post-timer) plus one baseline read
  taken immediately before the timer (after the judge's existing pre-run
  snapshots and counter baselines, so the baseline minflt is not charged
  with any preparatory diagnostics). The k=0 sampler call takes NO
  diagnostic read. No optional reads exist outside these boundaries, and
  nothing is per-op.
- **Probe cost is scoped and honestly declared:** the cheap single-line
  `/proc/self/stat` read (D3) runs at the baseline and at every tagged
  boundary (initial wave, each k>0 1000-replacement mark, live peak,
  final frees). The EXPENSIVE probes — the full `/proc/self/smaps` census
  (D1) and the `/proc/self/smaps_rollup` read (D5) — run ONLY at the
  `live_peak` boundary, so no smaps/rollup syscalls are added at any
  1000-replacement mark inside the timed wave.
- **Probe attribution, stated precisely:** the existing `sample_smaps`
  (P316) always runs FIRST at every boundary, and its own rollup read may
  contribute to the FOLLOWING D3 interval. At `live_peak` the census
  (`/proc/self/smaps`) and rollup (`/proc/self/smaps_rollup`) also run
  before the stat read, so their work may contribute to the live-peak
  delta. `/proc/self/stat` is the LAST measurement read, but its own
  userspace read-buffer allocation/handling is not separately attributable
  and may or may not appear in the returned count. The mandatory
  `std::fs::read_to_string` buffers DO allocate on every read; no
  zero-distortion claim is made, and the D3 boundary probe work is NOT
  claimed to be fully included or uniform across arms: the equal probe
  schedule on every arm at every boundary is a protocol feature of this
  diagnostic, not proof of equal faults or equal cost. The diagnostic runs
  only on dedicated diagnostic runs (the P404 slot), never alongside the
  paired timing runs of other tasks.
- Allocation policy in the measured window: the record container is
  preallocated once before the timer (capacity 16; max 12 boundaries at
  `scale <= 2`) and is built BEFORE the baseline stat read, so the baseline
  is the last pre-timer operation of `begin`; the smaps parser allocates
  nothing per line (borrowed tokens); the tag setters allocate nothing.
  JSON formatting happens after the timer stops. The per-read `/proc`
  buffers remain the one unavoidable allocation source (declared above),
  and the baseline read itself may carry a small self-read buffer effect —
  no zero-effect claim is made for it either.
- Phase deltas are boundary-window differences of a monotone process-wide
  counter (checked, fail-closed on decrease); the diagnostic does not
  allocate through the allocator under test, does not bind a heap, and adds
  no allocation-side call.

## 5. Hypotheses — CAUTIOUS, P400-dependent (see §0)

The referenced P400 document is absent from this checkout, so no hypothesis
wording, ordering or threshold from it is reproduced. Only generic candidate
labels are listed, derived from the P353/P381 context in this tree; their
resolution requires the P400 source:

- **H1 (label only, unresolved):** the dense gap is dominated by fault
  traffic during the replacement wave rather than the initial fill — to be
  judged by whether `replacement_*` deltas carry the bulk of `minflt_delta`
  for Sefer but not `mi`.
- **H2 (label only, unresolved):** the traffic concentrates in specific
  anonymous-VMA size bins (e.g. the <2 MiB eligibility band recorded as a
  hypothesis-only explanation in item 162) — judged by the D1 bin columns,
  including `vmflags_hg`/`vmflags_nh`.
- **H3 (label only, unresolved):** teardown/final-free behaviour differs
  (release vs retention) — judged by the `final_frees` delta and the
  end-state census.

No hypothesis is confirmed, weighted or excluded here.

## 6. Preregistered identification rule (slot)

`docs/perf/p404/p404_slot.yml`: one job, one scenario `large_dense`, one
host, three arms (`b`/`sefer`, `sefer_cache2g`, `mi`), rotated launch order,
10 repetitions, one build, binary identity re-checked after the series,
strict per-label smoke with the diagnostic on, fail-closed raw-record
validation, and a reducer that prints ONLY per-arm medians: D3 phase deltas,
the D1 table (bin × mappings/Rss/AnonHugePages/hg/nh at `live_peak`, the
peak live set), and the host THP state. Rule: a mechanism is identified only
if, under ONE single hypothesis, the phase split plus the census together
reproduce the full `minflt` within ±25%; otherwise the slot makes **no
declaration**. The reducer prints `Declaration: none` unconditionally; no
measured/GO claims exist in this directory.

## 7. Non-measurements

This design measures nothing: no numbers in this document are results; the
slot has not been dispatched; the example compiles check-only (see the task
record) and was never run here. `src/`, `crates/`, `.github/` are unchanged,
and no git write was performed.
