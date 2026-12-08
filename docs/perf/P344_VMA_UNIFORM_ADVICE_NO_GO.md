# P344 — a uniform huge-page advice over the whole raw reservation collapses the VMA count with stable RSS but leaves the time at the noise floor: NO-GO as an acceleration, negative closure of the VMA hypothesis

`bench` — measurement only. This report changes no code, no default and no feature. Item 160's Linux G1 gap left one address-space hypothesis open: ordinary small segments reserve more raw address space than they use, and only the usable range is advised `MADV_HUGEPAGE`, leaving the over-reserved slack as separate VMAs whose merging behavior might cost time (page walks, TLB pressure). Task #344's prototype tests the maximal form: under the measurement-only cfg `p344_uniform_advice` the huge-page hint of an ordinary small segment covers the WHOLE raw reservation, not only the usable range, via the aligned-vmem raw-range helper. `madvise` itself never faults pages in — it sets per-VMA policy only; THP `always` backfills on fault and khugepaged may later collapse eligible PMDs. The verdict below is a negative closure: the VMA-count reduction is real and large, and it does not move the time.

## 0. Verdict

Ratios are geometric means of twelve paired repetitions [95% Student-t interval] of the G1 judge (seed 1, scale 1), one run per host; below 1 the first named build is faster or smaller. Every table is derived by `docs/perf/p344x/p344x_summary.py` from the committed run artifacts (provenance, hashes and tables included); all numbers below are read from that generated summary. Full tables live there; nothing is hand-copied.

1. **NO-GO as an acceleration.** Time `x` / `b` (numerator `vx`, denominator `vb`) is near 1 in every cell of every run: 0.985 to 1.011 across all seven scenarios and three runs, with cross-host variation but no coherent direction. The noise floor `ctl` / `b` is 0.987 to 1.027 — the same band. **Accuracy note (the summary does not claim "all intervals contain 1"):** three cells in the generated tables have `x` / `b` intervals excluding 1 — `grow1k` of run 2 is 0.986 [0.973; 0.999] (about -1.4%), `growmix` of run 3 is 0.991 [0.982; 0.9995] (displayed as upper bound 1.000 after rounding to three decimals; the exclusion is computed on the unrounded value), and `regrow` of run 3 is 0.985 [0.978; 0.992] (about -1.5%). These are isolated, unadjusted host-cell intervals; the same run's `ctl` / `b` intervals sit in a similar band (`grow1k` of run 2: 0.998 [0.985; 1.011]; `growmix` of run 3: 0.994 [0.984; 1.005]; `regrow` of run 3: 0.988 [0.977; 0.999]), no coherent effect direction appears across runs or scenarios, and the summary asserts these are exactly the three significant cells with no uniform trend — insufficient evidence for a speedup claim.
2. **The VMA hypothesis is closed negatively.** Total VMA counts (`vma_total_count`, `b` vs `x`, asserted within +/-2 per run): `grow64` 660 -> 113, `growmix` 700 -> 81, `regrow` 372 -> 65 — the count falls by factors of about 5.8, 8.6 and 5.7, and peak RSS `x` / `b` is 1.000 everywhere. Fewer VMAs with identical RSS and identical time: VMA fragmentation is not a measurable cause of the G1 gap on these hosts.
3. **Full VMA accounting is in the summary.** The complete per-scenario category split (`hg` / `nh` / `neither`) and size histogram (<64 KiB, 64-256 KiB, 256 KiB-2 MiB, 2-4 MiB, 4-8 MiB, >=8 MiB), for arms `b`, `x` and `mi`, are tabulated in `p344x_summary.md` from the `smaps` snapshots; this report defers to it.
4. **`madvise` caveat and counter evidence.** The advice is a policy hint, not a guarantee of huge-page backing; consistently, `thp_hinted` is 0 in every timed record of every arm. The smaps snapshots are separate captured runs (`G1_SMAPS_SNAPSHOT=1`), never mixed into the timed records.
5. **Gap to mimalloc unchanged.** `b` / `mi` keeps its known shape (`grow64` 1.161 to 1.238, `wild` 1.029 to 1.220, `large` 0.556 to 0.747); `x` / `mi` tracks it within the noise floor.

## 1. What and why

1. **Builds.** `examples/g1_wild_judge` with `--features production` (`b`, `ctl`, and the `mi` arm of `vb`) and with `RUSTFLAGS="--cfg p344_uniform_advice --check-cfg=cfg(p344_uniform_advice)"` in its own target directory (`x`, binary `vx`); the checksum of all four labels is asserted equal in every repetition.
2. **Schedule.** Twelve paired repetitions per run in a rotation of the four labels, seven scenarios, one process per launch; then separate captured runs write the full `/proc/self/smaps` map (arms `b` / `x` / `mi` only).
3. **Measurement-only.** Two committed patches, not for merging: `proto/p344_judge_vma_map.patch` (the judge-side VMA accounting with fixed size buckets) and `proto/p344_uniform_advice.patch` (the lever).
4. **Allocator layer under test:** The judge invokes SeferAlloc through direct `GlobalAlloc` trait calls in `examples/g1_wild_judge` — not via an installed `#[global_allocator]` — so all claims above are limited to that judge entrypoint; nothing here measures or claims behavior of the allocator under `#[global_allocator]` installation or `Box::drop` and similar owning-drop paths.

## 2. CI hosts

Three runs, one host per run; CPU, THP mode and measured HEAD are read from each run's committed `machine.txt` and tabulated in the summary (all: THP `always [madvise] never`, rustc 1.100.1):

| run | host | THP | measurement branch | GitHub Actions run |
|---|---|---|---|---|
| run1 | Intel Xeon 6975P-C (4 logical cores) | always [madvise] never | `p344x-vma-measure-20261208` | 48019313976 |
| run2 | AMD EPYC 7763 (4 logical cores) | always [madvise] never | `p344x-vma-measure-20261208` | 48019322700 |
| run3 | AMD EPYC 9V74 (4 logical cores) | always [madvise] never | `p344x-vma-measure-20261208` | 48019331711 |

All three runs are on the measurement branch `p344x-vma-measure-20261208` at HEAD `3818131644511e35f96a37f232e551cd953ca06a`; the run IDs above identify the manual `workflow_dispatch` invocations of `g1-leafpool-paired.yml` (dispatched with `gh workflow run g1-leafpool-paired.yml --ref p344x-vma-measure-20261208`).

## 3. Limitations

1. **No control smaps snapshot and no `grow1k` smaps snapshot exist** in the artifacts (the captured runs cover arms `b` / `x` / `mi` and six scenarios).
2. The smaps snapshots are separate captured runs, not the timed repetitions; counts vary slightly run-to-run (address-space layout), hence the +/-2 tolerance on the claimed totals.
3. `thp_hinted` is 0 in every timed record; the effect is visible only in the smaps accounting and RSS, not in that counter.
4. Measurement-only cfg, manual dispatch, single seed (1) and scale (1); every interval is within-run.
5. Binary sha256s differ per run (rebuilt binaries; run1 and run3 share the same `vx` hash).

## 4. Reproduction

1. **Source.** Measurement branch `p344x-vma-measure-20261208`, measured HEAD (all three runs, from `machine.txt`): `3818131644511e35f96a37f232e551cd953ca06a`. GitHub Actions run IDs: run1 `48019313976`, run2 `48019322700`, run3 `48019331711`. (The branch name and run IDs are recorded here from the task record; the committed `machine.txt` artifacts carry the HEAD only — the patches below are the source of truth for the code.) Patch sha256s, computed by the summary from the committed `proto/` files: `p344_judge_vma_map` `ea56e689eb193ac75d0f78dfc48e9bfbc6a9c0648a84912db4faff926e2d30c7`; `p344_uniform_advice` `09b28ebaf1fa086ed62978cf406189c257e5450af34cafb103db75a857d74cb5`.
2. **Binary sha256s** (from each run's `bin.sha256`, tabulated in the summary): run1 `vb` `1c374381b4f476c6ebcb26874a361a9dcee96f472b594bf1ebe5055d15e20446` / `vx` `83bbd15762afcdd3e7cef680903f9f7f17d67070319c9a28c633ad1a7b32c611`; run2 `vb` `b75c2fc954a99af169dc568599989353c84a5795d271577e58f2597400309b98` / `vx` `e18ccd0699d10f8dd552c8233a54871f9680ce1f9a0c3e8ee46e5d541b8af0c9`; run3 `vb` `a05384ee772e7f656bcc01a0f2827bc11e3f5c1e247f6c3ccd482befd7ec75b6` / `vx` `83bbd15762afcdd3e7cef680903f9f7f17d67070319c9a28c633ad1a7b32c611`.
3. **Slot.** `docs/perf/p344x/proto/p344x_slot.yml` (workflow name `g1-leafpool-paired`, `workflow_dispatch`): copy it over `.github/workflows/g1-leafpool-paired.yml` on a branch at the measured commit, then dispatch the manual workflow against the measurement branch with `gh workflow run g1-leafpool-paired.yml --ref p344x-vma-measure-20261208`, download the artifact into an empty directory. (The runs tabulated in §2 were dispatched this way; the command here is for future reproduction, not a claim of re-running CI.)
4. **Raw data.** Committed per run under `docs/perf/p344x/run1..run3/` (`raw.jsonl`, `machine.txt`, `bin.sha256`, `smaps/`, `status.txt`).
5. **Tables.** `python -I docs/perf/p344x/p344x_summary.py --check` regenerates `p344x_summary.md` / `p344x_summary.csv` from those runs; the summaries are the full reproducible outputs and carry the complete VMA category and size tables.

## 5. Next step

None for this lever: the VMA-count axis of the Linux G1 gap is closed as a measured non-cause (stable RSS, time at the noise floor). Item 160's remaining leads — kernel time and the user-time gap of `wild`, `phase` and `grow64` — are untouched by this result.
