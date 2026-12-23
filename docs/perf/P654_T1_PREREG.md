# P654 T1 preregistration: product shared Large regions against the emulator (measurement only, no series data yet)

> **Not run (2026-12-23).** Superseded before any series run by `docs/perf/P654_T3_PREREG.md`, which says why. The text below is kept as written.

Task #589. Frozen before any series data. Design: `docs/perf/P654_LARGE_REGION_PRODUCT_DESIGN.md` section 3. Model: `docs/perf/P646_LARGE_REGION_STAGE0_DESIGN.md`.

**Trial before this document.** A tooling trial of three hosts (branch `trial/p654-1`, never evidence) was started before it. It uses its own temporary workflow and tools, not those below.

> TRIAL RESULT (filled in before any series run; run 51348750731, commit of stage 2, two EPYC 7763 and one EPYC 9V74, six link orders, never evidence): `large_dense` product/`r64` 0.9945, 0.9995, 0.9872; product/`mi` 0.9744, 0.9601, 0.9670; peak 1604 MiB against 1858 for `mi` (0.86). No rule was changed after reading it.

## 1. Question

Does the product implementation of shared Large regions (`large-region`, mode `Always`) keep the speed of the P646 emulator `region_r64`?

## 2. What is measured

- **Entry point:** `sefer_region_always` is `GlobalAlloc` of a static `SeferAlloc::with_config` (`examples/g1_wild_judge/region_always.rs`), the layer a program gets as `#[global_allocator]`. The judge calls it through its `#[inline(never)]` shims; the process global allocator stays `System`. `region_r64` is one dispatch above the same kind of entry point, as in P646.
- **Build:** one, `--features "production-fast large-region"`, twelve link orders (seed = round). Every arm comes from it, `mi` too.
- **`mi` from the same build.** mimalloc is a separate C library; the arm never calls `SeferAlloc`. Each job records the resolved features of `mimalloc` and `libmimalloc-sys` for `production` and for the build (`cargo metadata`) and is void if they differ.
- **Arms** (tool name, judge arm):

| arm | judge arm | what it is |
|---|---|---|
| `r64` | `region_r64` | the emulator |
| `product` | `sefer_region_always` | the product, mode `Always`, default sizes |
| `prod` | `sefer_default` | this build with regions compiled in and `Off` |
| `prod_control` | `sefer_default` | same binaries (A/A anchor) |
| `mi` | `mi` | mimalloc |

`sefer_default` here is today's `production-fast` (density gate included) plus the unused region code, not `production` as in P646's `prod`.

## 3. Grid and hosts

- Scenarios `large_dense`, `large`, `wild`, `phase`; scale 1; 12 rounds; seed `2r - 1`; per round each arm four launches in `large_dense`, two in the others; 600 launches, one process each. Arm order within a round: blocks of the five arms as a Latin square, even rounds backwards.
- Hosts: three valid AMD jobs and three valid Intel jobs, at most 12 dispatches, the first three valid of each vendor by run id.
- Job limit 25 minutes (workflow `.github/workflows/p654_t1_slot.yml`, manual; input `trial` marks a tooling run that never enters the series). Estimate from the P646 job, not measured: about 10 minutes.

## 4. Estimators and rules (all on `large_dense`)

- Job ratio `product/r64`: geometric mean over the 12 rounds of (mean `ns_per_op` of `product` in the round / mean of `r64`).
- Pooled: geometric mean of the six selected job ratios. Its interval: two-sided 95 % Student-t on the six log job ratios (5 degrees of freedom).
- Peak of a job: median `peak_rss` of `product` / median of `mi`.

In this order:

1. **STOP** if the pooled point is above **1.025**, or the peak over `mi` is above **0.95** in any of the six jobs.
2. **GO** if the upper bound of the pooled interval is at most 1.025 (the peak rule holds by step 1).
3. Else **UNDECIDED**: one profile-guided fix and one repeat of the whole series (new commit, new results directory, digest with `--repeat`), then stop: in the repeat this outcome reads STOP.

No result before six jobs are selected. Fewer than three valid jobs of a vendor in 12 dispatches: NOT SHOWN.

## 5. Activation evidence

Per job, from a diagnostic build (`production-fast large-region internals bench-internals`, one untimed `large_dense` launch of `sefer_region_always` and of `sefer_default`):

- requested, resolved and in-force values: mode `Always`, 256 MiB regions, 16 at most, 32 MiB blocks, 256 MiB idle plus share;
- regions created and runs carved above zero;
- nothing refused: `map_refused` = 0, `purge_refused` = 0, `advice_refused` false;
- `share_refused` is reported and voids nothing: it is the process budget saying no to more idle memory, which lowers no block to another path, and the final free of all blocks asks for more than the budget by construction.

Per timed launch: `sefer_region_always` records the requested and resolved values (no counters in a timed build); `region_r64` records its own counters as in P646. The huge-page share (`anon_huge_peak / peak_rss`, median, `large_dense`) of `product` and of `r64` is at least 95 %. Faults of the product are reported beside the emulator's.

## 6. A job is void if

As P646 section 6, as far as it applies:

1. THP is `never` (or unreadable).
2. Arms of one scenario and seed differ in `ops` or `checksum`, or seed 1 of `large`, `wild`, `phase` misses the judge's frozen values.
3. A binary is not the one its round needs, two link orders give one binary, a record is not `compact-on`, a run file is missing, or the build's features differ.
4. `r64`: settings differ from P646 section 3, a block was refused, a region lacks the advice, or no region was created, no run carved or none merged.
5. `product`: a launch's requested or resolved values differ from section 5, or a timed launch carries counters.
6. The diagnostic build shows a config conflict, a missing item of section 5, or `sefer_default` without peak retention.
7. The mimalloc features differ between the two feature sets.
8. The huge-page share of `product` or `r64` is below 95 %.
9. The anchor `sefer_default` second/first of `large_dense` is outside 0.94..1.06.
10. CPU class neither AMD nor Intel.

At series level: a re-run attempt is never evidence; a run beyond the 12th dispatch is not counted; a job whose commit, tree, lock file or rustc differs from the series is void.

## 7. Reported without a rule

`product` over `mi` and over `sefer_default` in all four scenarios, pooled and per job; `product/r64` in the other three; median `ns_per_op`, peaks, faults and huge-page share of every arm.

## 8. Commands

The workflow must be on the default branch before `gh workflow run` sees it; the series commit must be pushed. All dispatches of a series run the same commit of `<branch>`.

```sh
# tooling run, never evidence
gh workflow run p654_t1_slot.yml --ref <branch> -f trial=true
# one series job; 6 to 12 of these
gh workflow run p654_t1_slot.yml --ref <branch> -f trial=false
```

After the runs finish (artifacts are kept 30 days); the repeat series uses `results/t1-repeat` and `--repeat`:

```sh
D=docs/perf/p654/results/t1
T="python -B -I -X utf8 docs/perf/p654/p654_t1_tools.py"
gh run download <run id> --dir <one new empty dir for all runs>
mkdir -p $D
$T pack --art-root <that dir> --out-dir $D      # all jobs in one call
gh run list --workflow p654_t1_slot.yml -L 40 \
  --json databaseId,headSha,status,displayTitle \
  --jq '.[] | [.databaseId, .headSha, .status, .displayTitle] | @tsv' > $D/dispatches.tsv
$T digest --results $D --write docs/perf/P654_T1_RESULTS_generated.md
$T digest --results $D --check docs/perf/P654_T1_RESULTS_generated.md
```

`pack` names and leaves out job directories without a full record set; the digest lists their runs as without data.
