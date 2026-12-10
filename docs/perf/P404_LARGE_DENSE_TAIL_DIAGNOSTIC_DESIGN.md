# P404 — Large-Dense Tail Diagnostic: Design (task #363, DRAFT)

Status: **draft design, measurement-only.** No measurements exist behind this
document; no GO/NO-GO or mechanism claim is made anywhere in it. Code changes
are confined to `examples/g1_wild_judge/` (a new diagnostic module and three
wiring edits) and this directory; `src/`, `crates/` and `.github/` are
untouched, and the slot `docs/perf/p404/p404_slot.yml` is manual-only
(`workflow_dispatch`) and intentionally not linked from any workflow.

## 0. P400 sync (read and honored; supersedes the earlier "P400 absent" note)

The P400 research document IS present in this tree after the main merge
(`docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH.md`, rev F, §§0–8 were re-read
before this revision). This design previously stated that P400 was absent;
that claim is REMOVED — it was true of the earlier checkout only.
What P404 takes from P400, verbatim in substance:

- **P400 §0 verdict: NOT DECIDABLE.** The measured `faults` counter is the
  process-wide `/proc/self/stat` field 10 `minflt` — it includes startup,
  the Small free-list route and the final frees, none of which P400's
  Large-route model covers. All H1/H2/H3 model-vs-measured ratios are
  cache-affected (P400 §2.2/§3) and are EXCLUDED from the ±25% arithmetic;
  P400 §3 states the comparisons are cache-affected and excluded, and §6
  contains lever ceilings only — **no prototype is recommended**.
- **H1 ("madvise-mode pole", P400 §2.1):** advised windows intersecting the
  touched range fault as ONE huge event each; every touched page outside the
  advised ranges faults as 4 KiB (including pages of fully-touched unadvised
  windows).
- **H2 ("always-mode pole"):** every touched 2 MiB window fully inside the
  mapping's anon VMA faults as one huge event; sub-8 MiB Large mappings are
  MADV_NOHUGEPAGE-pinned and stay per-page.
- **H3 ("idealized geometry pole"):** the H2 accounting with the payload at
  the span root / ideal window geometry; H3 − H2 isolates the root+4096
  offset and is NOT a measured benefit of anything.
- Cache hits preserve the historical advice/pinning state; the cache path
  policy is HISTORY-DEPENDENT and no model variant is the exact production
  cache (P400 §2.1/§3).
- **P400 §5 prereg measurement prerequisite:** the mechanism is identified
  only if the phase split + census reconstruct the whole-process count
  within ±25% under exactly one hypothesis WITH an exact-policy cache
  trajectory (oracle-matched hits/releases); otherwise the D3 counter
  semantics must be pinned first. P400 §5's D1/D5 sample at EVERY existing
  `sample_smaps` point; **P404 intentionally scopes D1/D5 to the single
  `live_peak` point only** (an explicit cost-scope difference: no additional
  expensive timed smaps/rollup reads inside the replacement wave; the
  user's P404 `live_peak` specification is retained).
- **P404 implements a SUBSET of P400 §5: D1, D3, D5, D6 only.** D2 (advice
  ledger) and D4 (cache/adaptive counters) are NOT implemented — P404 has
  no allocator counters — so the P400 prerequisite exact-policy cache
  trajectory (oracle-matched hits/releases) is NOT available from this
  slot, and the whole-process comparator is not established. P404
  therefore **must not and does not declare H1/H2/H3 identified** from its
  reduced evidence (see §6).
- P400 §5 D6 names `khugepaged/collapse_failed`; the P404 user spec names
  `pages_to_scan`. P404 reports BOTH (`pages_collapsed`, `full_scans`,
  `pages_to_scan`, `collapse_failed`, all nullable), so D6 aligns with
  P400 while preserving the user's request.
- P400 §6 lever ceilings are out of scope here: nothing in this design
  implies D1/D3/D5/D6 alone distinguish full hypothesis/cache behavior, and
  no prototype or lever is recommended.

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
- Census unit: anonymous ALLOCATOR VMAs. Classification is PREFIX-based on
  the VMA header pathname, where the pathname is the ENTIRE remainder of
  the header line after the inode field, parsed WITHOUT splitting on its
  internal spaces (the kernel does not quote it, so e.g.
  `[anon:name with space]` keeps its space; only line-boundary whitespace is
  trimmed). A VMA is counted as anonymous when its pathname is ABSENT, or
  starts exactly `[anon:` or `[anon_shmem:` (this includes e.g.
  `[anon:mimalloc]`, `[anon_shmem:...]`, `[anon:name with space]`). Named
  specials (`[heap]`, `[stack]`, `[vdso]`, `[vvar]`, `[vsyscall]`,
  `[stack:...]` — any other bracketed name) are counted in the EXCLUDED
  `named_special` category; ordinary pathname mappings are counted in the
  EXCLUDED `file_backed` category. Both excluded categories report mapping
  counts and summed `Rss` (fail-closed on a missing `Rss`), so the census
  total RSS is comparable with the D5 rollup (below).
- Bins by VMA size: `<2`, `2–4`, `4–8`, `8–16`, `>=16` MiB. Per bin:
  `mappings`, `rss_kib` (summed `Rss`), `anon_huge_kib` (summed
  `AnonHugePages`), `vmflags_hg` and `vmflags_nh` (counts of VMAs whose
  `VmFlags` line contains `hg` / `nh`).
- RSS consistency (parse-level, NOT a mechanism claim):
  `rss_gap_pct = abs(sum(bins rss_kib) + named_special.rss_kib +
  file_backed.rss_kib − tail_rollup.rss_kib) * 100 / tail_rollup.rss_kib`
  (0.0 when both are zero; 100.0 when the rollup is zero but the census is
  not). It is emitted as a number in `tail_rollup` together with the boolean
  `rss_gap_over_5pct` (`true` iff `rss_gap_pct > 5.0`). A gap above 5% is
  REPORTED and is NOT a failure (non-atomicity between the smaps snapshot
  and the separate rollup instant makes small gaps expected); the value is
  still fail-closed VALIDATED as numeric/boolean by the slot.
- Same arms: the census runs identically for `sefer` (`b`),
  `sefer_cache2g` and `mi`; the slot reduces per-arm medians.
- Failure policy: mandatory, fail closed (exit 2 before JSON).

### D5 — rollup (`tail_rollup`)

`Rss` and `AnonHugePages` from `/proc/self/smaps_rollup` at the SAME single
`live_peak` boundary as the census (mandatory, fail closed), plus the
`rss_gap_pct` / `rss_gap_over_5pct` consistency fields defined under D1.
This gives the process totals the census bins plus the excluded categories
should approximately add up to. Like D1, no rollup read exists at any
replacement mark. This is a DELIBERATE cost-scope difference from P400 §5
(there: D1/D5 at every existing sample point); the single `live_peak` scope
avoids additional expensive timed smaps/rollup reads inside the wave.

### D6 — host THP (`tail_host_thp`)

Read at the process-start baseline (`begin`) and after the run (`end`):
`/sys/kernel/mm/transparent_hugepage/enabled` and `.../defrag` (the
BRACKET-SELECTED mode — the kernel prints e.g. `always [madvise] never`, the
value here is `madvise` — with a safe fallback to the full trimmed line when
no brackets are present; unavailable files stay `null`) and
`/sys/kernel/mm/transparent_hugepage/khugepaged/{pages_collapsed,
full_scans,pages_to_scan,collapse_failed}` (integers). `pages_to_scan` is
the user's P404 specification; `collapse_failed` is added as a P400-D6
alignment EXTENSION — both are reported, both nullable, so this D6 aligns
with P400 §5's D6 while preserving the requested `pages_to_scan`. D6 is
OPTIONAL: an unavailable entry is JSON `null` and never fails the run.

### JSON shape

Appended keys only, in one block produced by one formatter
(`tail_diag::finish_json`):

```
,"tail_phase_minflt":[{"label":..,"minflt_delta":N},...]
,"tail_census":{"label":"live_peak","bins":{"lt_2mib":{...},...},"named_special":{"mappings":N,"rss_kib":N},"file_backed":{"mappings":N,"rss_kib":N}}
,"tail_rollup":{"label":"live_peak","rss_kib":N,"anon_huge_kib":N,"rss_gap_pct":F,"rss_gap_over_5pct":B}
,"tail_host_thp":{"begin":{...},"end":{...}}
```

Off Linux (`cfg(target_os = "linux")` gates every reader; no unsafe, no new
dependency) all four values are JSON `null`. On Linux with the diagnostic
off, no keys are appended at all.

### Parser mirror check (not a Rust test)

`docs/perf/p404/p404_smaps_parse_check.py` is an INDEPENDENT PYTHON MIRROR
of the pure Rust parser `parse_smaps(&str)` (the Linux `census_now()` only
reads `/proc/self/smaps` and calls it). The script states in its header that
it is NOT a Rust test; it pins the algorithm with hand-specified synthetic
smaps fragments (anonymous without pathname, `[anon:mimalloc]`,
`[anon_shmem:...]`, `[anon:name with space]`, named specials `[heap]` /
`[stack]` / `[vdso]` / `[stack:...]`, file-backed paths including one with
an internal space, `hg`/`nh`/none flag sets) and asserts hand-calculated
expected bins and excluded counts/RSS. It is executed ONLY as
`python -B -I docs/perf/p404/p404_smaps_parse_check.py` (no pycache). Its
passing does NOT constitute a Rust-parser test; it documents the shared
algorithm.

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

## 5. Hypotheses — exactly as defined in P400 §2.1 (NOT identified here)

P400 §0's verdict is **NOT DECIDABLE**: the measured counter is the
process-wide `/proc/self/stat` `minflt` (startup + Small route + frees
included), and P400's Large-route model excludes the Small route; ALL
model-vs-measured comparisons are cache-affected (P400 §3) and excluded from
the ±25% arithmetic. The hypotheses, verbatim in substance from P400 §2.1:

- **H1 ("madvise-mode pole"):** advised windows intersecting the touched
  range fault as ONE huge event each; every touched page outside the advised
  ranges faults as 4 KiB, INCLUDING pages of fully-touched unadvised windows.
- **H2 ("always-mode pole"):** every touched 2 MiB window fully inside the
  mapping's anon VMA faults as one huge event; sub-8 MiB Large mappings are
  NOHUGEPAGE-pinned per page. Pinned sub-8 MiB per page.
- **H3 ("idealized geometry pole"):** the H2 accounting with the payload at
  the span root / ideal window geometry; isolates the root+4096 offset. It
  is NOT a measured benefit.

Cache hits preserve the historical advice/pinning (HISTORY-DEPENDENT cache
path policy; no model is the exact production cache; P400 §3: comparisons
are cache-affected and excluded from ±25%).

**P404 does NOT identify any of H1/H2/H3.** Its measurable fields map to
P400's diagnostics only partially and with limitations: D1/D5 run at ONE
point (`live_peak`) instead of every sample point (cost scope), and D2/D4
(advice ledger, cache/adaptive counters) are NOT implemented, so the P400
§5 prerequisite — an exact-policy cache trajectory with oracle-matched
hits/releases plus a whole-process comparator — is not available from this
slot. No hypothesis is confirmed, weighted or excluded here, and no
prototype is recommended (P400 §5/§6).

## 6. Preregistered identification rule (slot; conservative)

`docs/perf/p404/p404_slot.yml`: one job, one scenario `large_dense`, one
host, three arms (`b`/`sefer`, `sefer_cache2g`, `mi`), rotated launch order,
10 repetitions, one build, binary identity re-checked after the series,
strict per-label smoke with the diagnostic on, fail-closed raw-record
validation (including the excluded categories, `rss_gap_pct` numeric and
`rss_gap_over_5pct` boolean, and the `collapse_failed` D6 extension), and a
reducer that prints per-arm medians: D3 phase deltas, the D1 bin table at
`live_peak`, the excluded mapping categories, `rss_gap_pct` (median) with
the over-5% flag, the D5 rollup, and the host THP state. The reducer prints
`Declaration: none` and states that nothing is identified whenever the
cache-policy/whole-process comparator is not established — which is ALWAYS
the case for this slot (no D2/D4 counters, no oracle-matched trajectory).
The Python parse check (`python -B -I docs/perf/p404/p404_smaps_parse_check.py`)
is part of the design text and was run during drafting; no measured/GO
claims exist in this directory.

## 7. Non-measurements

This design measures nothing: no numbers in this document are results; the
slot has not been dispatched; the example compiles check-only (see the task
record) and was never run here. `src/`, `crates/`, `.github/` are unchanged,
and no git write was performed.
