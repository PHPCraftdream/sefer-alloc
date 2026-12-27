# P693B — preregistration: does the opt-in primordial THP close the short-thread gap, and what does it cost?

Written and committed BEFORE any run of this series was dispatched or
read. Nothing below is derived from a result; every threshold, bound and
decision class is fixed here first. Attribution and mechanism:
[P693_SHORT_THREAD_FIX.md](P693_SHORT_THREAD_FIX.md) and
[P693_SHORT_THREAD_RESULTS.md](P693_SHORT_THREAD_RESULTS.md) (one worker,
1024 blocks of 1-2 KiB, `production`, hosted Ubuntu, commit `eb7dae7a7`:
Sefer 427 minor faults in the alloc phase against mimalloc's 1, no wall
time measured); harness shape: [P669_CHURN_PREREG.md](P669_CHURN_PREREG.md).
**No causal claims are made or supported** — a verdict or flag below
names a measurement outcome, never an attribution to a mechanism.

## 1. Question

Task #693: measure whether `LargeCacheConfig::primordial_huge_page(true)`
(design doc §2; default off, `production` unchanged) closes the P669
`short`-cell wall gap on hosted Linux, and what it costs in resident
memory.

## 2. Harness

`examples/p669_churn.rs`, mode `p693b 0` (the P669 `short` cell, stream
0, 1 worker, 1024 small blocks of 1-2 KiB), dispatched ONLY through the
`p693b` input of the existing `.github/workflows/p669_churn.yml`
(original and `p693` paths keep their exact behavior; `p693b` gates three
new jobs). ONE FRESH PROCESS PER SAMPLE (the workflow spawns the
binary once per sample; cross-arm state cannot leak by construction).
Three arms doing identical work — ONE example source, three builds of
the same `p693_*` phase wrappers, no per-arm branching in the workload
path; only the `#[global_allocator]` static differs:

- `production` — `--features production`, the default arm, knob off
  (`SeferAlloc::new(CachedPayloadDecommit::Keep)`, byte-for-byte the
  existing production static);
- `production-thp` — `--features production` plus
  `RUSTFLAGS="--cfg p693b_primordial_thp"`: the SAME `Keep` policy with
  `.primordial_huge_page(true)` flipped on;
- `mi` — `--features production --cfg rp2_mimalloc` (mimalloc's own
  allocator; the option does not exist there — the arm's labelled
  mechanism is "mimalloc is the process allocator").

- **Hosts:** exactly 3 fresh hosted-Linux runners (`Linux-1..3`), same
  run SHA, same run id, attempt 1; binaries byte-identical across the 3
  hosts (one build artifact per arm, sha256 in each host's `.meta`
  before the samples are taken — R29-6 identity rule).
- **Schedule:** 9 timed repeats numbered 1..9; arms rotated per
  repetition by `(rep + HOST + i) % 3`, so no arm is systematically
  first/last on any host. 27 samples per host, 81 processes total. No
  rep-0 diagnostic: the mechanism evidence is the per-sample readback
  below, not counters.
- **Reported per sample** (one headerless CSV line per sample):
  - `wall_ns` — whole sample: worker spawn through join (the P669
    `short` wall axis);
  - `thread_ns` — the worker's alloc+free loop (the P669 `work_ns`
    window, one worker); `Instant` around the SAME
    `p693_alloc_all`/`p693_free_all` phase wrappers;
  - `minflt_vec`, `minflt_alloc`, `minflt_free`, `minflt_drop` —
    per-phase minor faults via `getrusage(RUSAGE_THREAD)` deltas inside
    the worker (the P693 attribution's phase boundaries; allocation or
    cleanup after the worker returns is NOT measured, exit-trim
    included — same boundary as the `p693` native pass);
  - `rss_end_kib`, `rss_peak_kib` — `/proc/self/status` `VmRSS` and
    `VmHWM` in KiB, read after the worker joined (post-exit-trim
    residency: the primordial is never returned at thread exit, so the
    knob's cost should show here) through a stack buffer, without an
    intervening allocation.

## 3. Mechanism proof per sample (activation check)

Every sample prints a mech line read back FROM THE ALLOCATOR, and fails
(nonzero exit, no data row emitted) if its own readback contradicts its
compiled-in label:

- `mech,production,sefer,primordial_thp=off` — the process-wide
  first-wins flag, `SeferAlloc::primordial_thp_published()`, read
  `false` after the worker ran;
- `mech,production-thp,sefer,primordial_thp=on` — the same readback
  `true`;
- `mech,mi,mimalloc,mi_version=<n>` with `n > 0` — direct
  `extern "C"` `mi_version()` from the linked mimalloc runtime.

The runner re-validates each mech line against the REQUESTED arm before
appending the row (exact strings above; `BAD SAMPLE`/`BAD MECH` → job
fails), and writes it to `<host>.mech.csv` (`rep,mech,arm,flavor,detail`).
The readback is an attempt oracle, not kernel acceptance: it proves the
advice path is in force, not that the kernel granted huge pages. Kernel
THP mode is recorded per host in `.meta` (`thp_enabled=`, e.g. `always
madvise [never]`) for interpretation — recorded, never judged, and hosts
may legitimately differ. `mi_version` proves the mimalloc runtime is
linked and live in-process; that `GLOBAL` is the mimalloc static in that
build is carried by the compile-time cfg exclusivity of the three
allocator statics (pinned by contract tests) plus the arm-label echo.

## 4. Derivation (checked script, no hand transcription)

`docs/perf/p693b/derive.py` (Python stdlib only):

```
python docs/perf/p693b/derive.py --logs <logs> \
    --csv <summary.csv> --md <digest.md> [--check]
```

Per host: median of every reported field over the 9 repeats per arm
(9 samples → the median is an exact sample value). Per host: wall and
thread ratios `median(num)/median(den)` for `production/mi`,
`production-thp/mi`, `production-thp/production`; RSS deltas
`median(num) − median(den)` in KiB for `production-thp/production`
(primary cost pair) and `production/mi` (informational). The digest
prints all of the above for ALL arms, the per-host verdict inputs, the
mechanism evidence table (every mech row, committed evidence, not a
footnote), and the verdict. The script asserts the arithmetic it
prints: `verify()` re-derives every printed number independently from
the raw samples before anything is written, and `--check` re-derives
from the files and byte-compares against the saved CSV/MD (a mismatch
or missing file is a rejection; nothing is written).

### Acceptance of data (reject, do not reinterpret)

`derive.py` hard-rejects the dataset (exit 2) on: incomplete series
(any of the 9 repeats missing for any (host, arm)); duplicate samples
or mech rows; any file in `--logs` other than exactly
`Linux-1..3.csv`/`.mech.csv`/`.meta`; rows or mech lines outside the
declared arm set; `workers != 1`, `blocks != 1024`, `stream != 0`;
nonpositive `wall_ns`/`thread_ns`/`rss_end_kib`; `rss_peak_kib <
rss_end_kib`; a mech row missing, duplicated, or contradicting its arm
(the activation check is part of the dataset); `mi_version <= 0`;
`attempt != 1`; hosts disagreeing on run SHA or run id (or an empty
run id); hosts disagreeing on any arm binary sha256.

## 5. Targets and bounds (fixed before any run)

Ratio threshold and RSS bound, in the units of §2:

1. **Premise (must hold for any gap claim):** `wall production/mi > 1.10`
   on **all 3 hosts** — the P669 short-cell gap this series claims to
   close actually reproduces on the run's hosts. If the premise fails,
   the verdict is "PREMISE NOT REPRODUCED" and NO gap-closing or
   gap-reduction claim is available from this series.
2. **Primary target (effectiveness):** `wall production-thp/mi <= 1.10`
   on **all 3 hosts** → verdict **"GAP CLOSED (wall axis)"**.
3. **Secondary target:** `wall production-thp/mi < wall production/mi`
   on **all 3 hosts** (with the primary target missed) → verdict
   **"GAP REDUCED, NOT CLOSED"**; otherwise (premise holding)
   **"GAP NOT REDUCED"**. The thread axis (`thread_ns` ratios and
   verdict inputs) is reported alongside but gates nothing: a material
   divergence between the wall and thread axes is itself a result
   requiring explanation, not a detail to omit (P669 rule).
4. **No-harm bound (follow-up flag):** `wall production-thp/production
   > 1.10` on **all 3 hosts** → flag "wall regression vs off on all 3 hosts" (the knob must not make the arm slower than leaving it off).
5. **Fault-signature bound (follow-up flag, any-host rule):** on any
   host, `median(minflt_alloc, production-thp) >= median(minflt_alloc,
   production)` → flag "alloc fault signature absent on <host>" — the
   mechanism's predicted effect (the 427-vs-1 minor-fault signature of
   the attribution run) did not show in the timed arms.
6. **Memory cost bounds (follow-up flags, any-host rule):** on any
   host, `median(rss_peak_kib, production-thp) − median(rss_peak_kib,
   production) > 4096` KiB → flag "RSS peak bound breached on <host>";
   same rule for `rss_end_kib` → "RSS end bound breached on <host>".
   4096 KiB is the absolute worst-case residency cost of the knob per
   fresh heap slot (< 4 MiB, both 2 MiB PMD windows of the 4 MiB
   primordial barely touched — design doc §3), which this single-slot,
   one-worker series must not exceed. A LOWER end/peak delta is fine
   (the bound is one-sided: only the increase is bounded).

## 6. Decision rule

The only sanctioned outcomes are the verdict classes of §5 (1-3) and
the flags of §5 (4-6), plus the recorded numbers. Nothing else is
claimed — the flags name measurements to investigate, never causal
attributions; a GO/NO-GO-style verdict, a default-flip proposal, or a
CHANGELOG-facing performance claim from this series requires a separate,
preregistered gate under the standing evidence rules (P669 §5
discipline). This file is committed BEFORE any run of the series is dispatched; the
`p693b-aggregate` job runs the contract tests and derives the summary
with `--check` against itself, so a dataset that violates this
preregistration's acceptance rules cannot produce a summary.
