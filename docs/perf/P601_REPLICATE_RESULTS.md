# P601 Replicate (Run 2): Results

## Scope and provenance

Measurement-only report for the single P601 replicate slot. Runtime code, defaults, APIs, and shipped behavior are unchanged; every result here is a **RESULT UNDER FLAG**, evaluated only for the opt-in arms of `docs/perf/P601_DENSE_NO_PREFAULT_DESIGN.md` (preregistration), and no default change is authorized or recommended. No allocator data was altered or executed locally; the archived judge binaries were not run.

**Allocator layer under test:** observed — the judge calls the arm's `SeferAlloc` methods directly (same judge and same slot definition as the first run); it is **not** installed as a process `#[global_allocator]`. Every P601 conclusion therefore applies to the judge's G1 whole-scenario direct `SeferAlloc` call path only, not to a universal global-allocator path. In particular no `System` allocator arm participates in P601, so nothing here constrains `System` behavior.

Replicate identity: GitHub Actions run `49977963216`, slot commit `1e743d182cf9fc8e9cad8ebec6ed4ea7771d4a9c`, source tree `a6a57bb02f47c539d63ec56da1d20d9f84310551` (origin/main), slot `docs/perf/p601/p601_slot.yml`, measured 2026-12-17. This is the replicate of the first P601 run (`49927553310`, slot commit `282e3548a51ab8a5bad74477743bdf15a14c1248`): the judge build inputs (`examples/g1_wild_judge`), `src`, `crates`, `Cargo.toml`/`Cargo.lock`, `.cargo`, the slot definition (`docs/perf/p601/p601_slot.yml`) and the reducer (`docs/perf/p601/p601_slot_tools.py`) are byte-identical between the two slot commits (`282e3548..1e743d182`); all other differences between the two slot trees are docs/evidence/digest content (~16k lines: `.gitattributes`, `CHANGELOG.md`, `README.md`, `docs/perf/OPEN_ITEMS.md`, the digest, the first-run package). One job and one host per scenario; records are never pooled across hosts or across the two runs. Per scenario, 20 clean repeats and 5 separate diagnostic repeats of the eight preregistered arms (`sefer`, `sefer_control`, `sefer_thp2`, `sefer_cache2g`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b`, `mi`). Only clean `ns_per_op` supplies timing; diagnostic wall time is never used.

**Runs are never pooled.** Every ratio and interval below comes from the replicate's own archives (`docs/perf/p601/results_run2/`), against the replicate's own `sefer` arm, judged by the replicate's own control window on the replicate's own host. The first run keeps its own control and its own host. Differences between the two runs are reported as **observations only**, never as pooled intervals. The comparison table in the GENERATED `comparison` block below lists, for each (scenario, arm), the first-run and the replicate ratio, interval, and verdict side by side, plus the per-scenario host/CPU-class pairs of BOTH runs as printed in the GENERATED `hosts` section below (the digest reads them from the per-scenario archived `host.txt` in `docs/perf/p601/results/` and `docs/perf/p601/results_run2/`, alongside `docs/perf/p601/results/manifest.json` and `docs/perf/p601/results_run2/manifest.json`).

The digest's reducer cross-check passed for all four replicate scenarios (see the GENERATED `reducer_crosscheck` block): every control/verdict/memory/additivity line is identical to the archived `reducer.txt`.

Raw artifacts and reproduction: `docs/perf/p601/results_run2/manifest.json` plus four gzip archives `docs/perf/p601/results_run2/p601-{large_dense,large,wild,phase}.tar.gz` (no binaries). Digest: `docs/perf/p601/p601_results_digest.py --run replicate` (`python -B -I`, stdlib only); it verifies the archives against the manifest and writes `docs/perf/P601_REPLICATE_RESULTS_summary.csv` (32 rows). Every table below is reproduced verbatim from the digest's GENERATED output; no table is hand-written.

## What was measured

Identical preregistered protocol as the first run: whether the opt-in levers — the 2 MiB THP threshold (`sefer_thp2`), the explicit 2 GiB Large-cache budget/headroom (`sefer_cache2g`), their combination (`sefer_thp2_cache2g`), and the used-prefix preference (`sefer_thp2_cache2g_prefix`) — help `large_dense` without prefault, with `sefer_stack_b` retained as the P600 bridge arm and `mi` as the reference; guards `large`, `wild`, `phase`. Statistics: paired log-ratio geometric mean, two-sided 95% Student-t interval, n=20 clean pairs, df=19.

## Preregistered outcomes (exact tables in the GENERATED blocks)

- **Control (`sefer_control`/`sefer` interval inside [0.98, 1.02]):** PASS on `large_dense` (CI [0.992642, 1.016392]) and `large` (CI [0.991267, 1.006180]). **`wild` (CI [0.978840, 1.008811]) and `phase` (CI [0.986661, 1.026788]) fall outside the window** — in each case one bound crosses a window edge — so **all `wild` and `phase` timing verdicts are UNKNOWN** per preregistration; their memory results remain valid (the dual rule does not depend on the timing control). Observation (not pooled): the first run had control PASS on `wild` (CI [0.994361, 1.007107]) and UNKNOWN only on `phase`; the replicate additionally lost `wild`.
- **Dense primary (`large_dense`, timing valid, host Intel Xeon Platinum 8573C):** all five P601 opt-in arms meet the `>=5% win` criterion against `sefer` (numerator arm, denominator `sefer`, 20/20 clean pairs, upper CI ≤ 0.95): thp2 0.921089 [0.914984, 0.927235], cache2g 0.924608 [0.910815, 0.938610], thp2_cache2g 0.854832 [0.843856, 0.865950], thp2_cache2g_prefix 0.852536 [0.841288, 0.863934], stack_b 0.827963 [0.817112, 0.838959]. **No arm reaches parity with `mi`.** **Direct paired arm-vs-`mi` intervals (reducer-emitted, GENERATED `arm_vs_mi` block below):** stack_b [1.350127, 1.387735], thp2_cache2g_prefix [1.391405, 1.427680], thp2_cache2g [1.394044, 1.432662], thp2 [1.499007, 1.546888], cache2g [1.499335, 1.558390] — direct CI uppers 1.387735–1.558390, every one above the 1.10 bound. A ratio of interval bounds and a paired interval are different quantities; both say no parity. Note on the first run: its published derived bounds (2.430–2.906, context-only, quoted from `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS.md` without recalculation) and its direct paired reducer CI uppers 2.302259–2.859457 (GENERATED `arm_vs_mi` block below) are likewise different quantities; same conclusion.
- **Guards (`large`, `wild`):** `sefer_cache2g` on `large` is **within guard** (CI [0.848295, 0.888829], upper ≤ 1.00); every other arm/scenario guard cell on `large` has upper CI > 1.00 and the preregistered wording is exactly **"price, remains flag"** — a cost statement, not a failure verdict. All `wild` and `phase` cells are UNKNOWN (control).
- **Memory (dual rule, breach iff arm/`mi` median peak-RSS ratio > 1.10 AND delta > 64 MiB):** exactly one breach anywhere, same cell as the first run: `large` × `sefer_stack_b`, ratio 1.262574 (1,690,959,872 / 1,339,295,744 median bytes), delta +351,664,128 bytes = +335.373047 MiB — both parts of the rule hold. No breach in `large_dense`, `wild`, or `phase`, and in particular **no memory breach on any non-prefault arm in any scenario**; on dense, `sefer` peak RSS sits only 1.055076× `mi` (2,055,792,640 / 1,948,477,440 bytes, delta +107,315,200 bytes = +102.343750 MiB), below the 1.10 ratio half of the rule.
- **Activation oracles (diagnostic records, never timing):** identical shape to the first run — cache retention ACTIVE for all 5 diagnostic reps of every cache2g-bearing arm in every scenario; positive THP advice for every THP arm in `large_dense`/`large`/`wild` and exactly 0 in `phase`; prefault counters on the bridge arm eligible == accepted with 0 refusals where the P429 diagnostic is active; prefix hits > 0 with deviations ≤ hits; prefault/prefix knobs verified OFF on every non-stack, non-prefix arm by the reducer validators.
- **Additivity (`log(sefer_thp2_cache2g) − log(sefer_thp2) − log(sefer_cache2g) + log(sefer)`):** the `large_dense` mean log contrast is +0.00373266741 with CI [−0.00793554112, +0.0154008759], spanning 0 — consistent with additive combination of thp2 and cache2g on the replicate dense host. `large` CI [−0.0132203783, +0.0516650483] and `phase` CI [−0.0278051709, +0.0265528313] span 0; `wild` is +0.0237774346 with CI [+0.00405726924, +0.0434975999], wholly above 0 — **but this statistic is NOT evidence**: the `wild` and `phase` timing controls are outside [0.98, 1.02] (see below), so the reducer emitted these numbers but those scenarios' control windows failed and their timing results — including these additivity contrasts — are uninterpretable (consistent with the UNKNOWN verdicts below). Descriptive only; the prefix arm is never folded into the contrast.

## First run vs replicate: observations (no pooling)

From the GENERATED `comparison` block below; each run's verdict is judged by its own control and its own host:

- **Confirmed on a second run — dense wins and the `large` protection only:** the dense `win >=5%` verdicts for all five opt-in arms and the `large` `sefer_cache2g` within-guard result are confirmed (first run `large` cache2g Intel Xeon 6975P-C 0.887269 [0.863562, 0.911627]; replicate AMD EPYC 7763 0.868326 [0.848295, 0.888829]). The `wild` and `phase` replicate timings are UNKNOWN (their controls are out of tolerance), so nothing about `wild`/`phase` timing is confirmed by this run.
- **Observed on two UNPAIRED single hosts, cause not established — dense arm-vs-`mi` gap:** on host class A (Intel Xeon Platinum 8573C, replicate) the direct paired arm-vs-`mi` CI uppers are 1.387735–1.558390; on host class B (AMD EPYC 7763, first run) the direct paired CI uppers are 2.382975–2.859457 (the first-run report also published derived context-only bounds 2.430–2.906, a different quantity). That gap is tabulated per arm in the GENERATED `arm_vs_mi` block below: per-arm upper ratios span 1.680423–1.834879 (first-run CI high / replicate CI high, per arm). The hosts are not paired and the cause is not established; no parity in either run.
- **NOT confirmed / changed — `wild` control:** replicate `wild` control CI [0.978840, 1.008811] leaves [0.98, 1.02] (lower bound 0.978840 < 0.98), so **all `wild` timing verdicts are UNKNOWN in the replicate**; the first run's `wild` "price, remains flag" cells were measured on a different host (Intel Xeon 6975P-C) with a PASSing control and are **not reconfirmed here** — they are neither contradicted nor reproduced by this run. (First run: `phase` UNKNOWN only; replicate: `wild` and `phase` UNKNOWN.)
- **Single memory breach unchanged:** `large` × `sefer_stack_b` breaches in both runs (first run ratio 1.262713, delta +335.554688 MiB per the committed first-run report; replicate ratio 1.262574, delta +335.373047 MiB), each judged within its own run. No breach on any non-prefault arm in either run.

## Coverage and limits (what is NOT proven)

- **No parity with `mi`:** no P601 arm reaches the preregistered dense parity bound (upper ≤ 1.10) with `mi` on either run's host; the replicate's best direct paired CI upper is 1.387735 (stack_b, GENERATED `arm_vs_mi` block). Item 162 of `docs/perf/OPEN_ITEMS.md` stays OPEN.
- **CPU classes per scenario and run:** GENERATED `hosts` section below (CPU model, VM name, scenario, run for both runs; byte-verified by `--check`; hostnames are not stable machine identities).
- The replicate manifest's `tree_sha256_of_tree_object` `fafaed405dfe…` is the sha256 of the raw tree object; the `tree` sha1 in each archived `source_identity.txt` (`ba1c30a05406…`) is a different quantity (a git sha1 of the tree) and the two are not expected to be equal. The `tree` sha1 is **recorded, not re-verified by `--check`** (the manifest carries no tree sha1 and the raw git object is not in the archives).
- The first run's `digest_sha256` is not checked (the digest did not exist at the first-run slot commit — explicit skip note in `--check`); the replicate's `digest_sha256` IS verified against the digest blob at its slot commit.
- **Hosts are not paired across runs:** every scenario ran on a different host/CPU class in each run (see the GENERATED `hosts` section). No cross-host or cross-run comparison is valid beyond the observations above; nothing here characterizes how any arm behaves on a *specific* host class in general.
- **Runs are never pooled:** all intervals are within-run, within-host; no cross-run interval exists and none may be formed from this data.
- **`wild` and `phase` are UNKNOWN in the replicate:** their replicate controls left [0.98, 1.02], so no replicate timing conclusion exists for them; only their memory rows and activation oracles are interpretable.
- **The judge uses direct calls, not the global allocator:** nothing is measured or claimed for `System` or any `#[global_allocator]` path.
- Covered: clean full-round `ns_per_op`, clean integer-byte peak RSS, the preregistered criteria, the additivity contrast, and the per-arm activation oracles, all from archived raw JSONL validated by the strict reducer. Not covered: causality, physical page residency (retention is accounting), default-path behavior, kernel THP support and runner variance remain risks.

## Do not repeat / revisit trigger

Do not re-run P601 to chase `mi` parity: the dense gap to `mi` has now been measured on two different host classes (direct paired CI uppers 2.382975–2.859457 on AMD EPYC 7763 in run 1; 1.387735–1.558390 on Intel Xeon 8573C in the replicate, GENERATED `arm_vs_mi` block; the first-run report's published derived bounds 2.430–2.906 are context-only), it is far above the 1.10 parity bound in both, and more repeats of the same slot cannot close it — closure requires a lever-configuration change, not a re-measurement.

The replicate-slot set need not be re-tested absent a structural change: the dense wins, the `large` guard prices, the `large`/`sefer_stack_b` memory breach, and the host-class observation on effect sizes are established within-run results of their respective runs, each judged by its own control.

Reopen conditions:
- The lever configuration changes (THP threshold, Large-cache budget/headroom, prefix preference, stack bridge, or the judge's dense workload) — this voids the affected arm's results in both runs.
- A host is available whose `sefer_control`/`sefer` interval is inside [0.98, 1.02] **for `wild` and `phase`** — only then do those scenarios regain timing verdicts in a new run (the replicate lost `wild` where run 1 had it PASS; `phase` is UNKNOWN in both runs).
- Any owner decision requiring cross-host generalization must be a new preregistered slot with per-host pairing; nothing in either run authorizes pooling.

## Evidence pointers

- Report (this file): `docs/perf/P601_REPLICATE_RESULTS.md`; generated CSV `docs/perf/P601_REPLICATE_RESULTS_summary.csv`; digest `docs/perf/p601/p601_results_digest.py` (`--run replicate`).
- First-run package: report `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS.md`, CSV `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS_summary.csv`, archives `docs/perf/p601/results/`.
- Replicate archives + manifest: `docs/perf/p601/results_run2/p601-large_dense.tar.gz`, `docs/perf/p601/results_run2/p601-large.tar.gz`, `docs/perf/p601/results_run2/p601-wild.tar.gz`, `docs/perf/p601/results_run2/p601-phase.tar.gz`, `docs/perf/p601/results_run2/manifest.json`.
- Design/preregistration: `docs/perf/P601_DENSE_NO_PREFAULT_DESIGN.md`; slot `docs/perf/p601/p601_slot.yml`; reducer/digest tools `docs/perf/p601/p601_slot_tools.py`.

<!-- GENERATED:P601-DIGEST:identity BEGIN -->
### Run and slot identity

- run `49977963216`, slot commit `1e743d182cf9fc8e9cad8ebec6ed4ea7771d4a9c`, source tree `a6a57bb02f47c539d63ec56da1d20d9f84310551`, tree object `fafaed405dfeb6abd72d36a3a0121c086d1c3647fe5e9794239fdc4f153fd113`, runner `ubuntu-latest`, cargo_lock sha256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`.
- Reducer `docs/perf/p601/p601_slot_tools.py` sha256 `38622d3fdbd241a8f6aac17d9d8c9068bc7c3b45c16934989f243f1d257e6e0a`; digest sha256 `4be02ffa7233fdaea548ea3b2a708983d329f6ecaafe11f38f83c71814599614`.
- All numbers below come only from the four archives in `docs/perf/p601/results_run2/`; clean `ns_per_op` only (n=20), diagnostic wall time never used; paired log-ratio geometric mean with two-sided 95% Student-t interval, n=20, df=19, tcrit_975(19)=2.093024 (same construction as the reducer).
<!-- GENERATED:P601-DIGEST:identity END -->

<!-- GENERATED:P601-DIGEST:time BEGIN -->
### Paired time ratios vs sefer (geomean ratio = geomean(arm ns_per_op) / geomean(sefer ns_per_op), exactly, since the paired log-ratio mean equals the log-ratio of geometric means)


#### large_dense (host cpu: INTEL(R) XEON(R) PLATINUM 8573C; control CI=[0.992642,1.016392] in [0.98,1.02]: PASS)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 61222.122 | 61222.122 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 61573.355 / 61573.355) | [1.000000, 1.000000] | baseline |
| sefer_control | 61087.832 | 61222.122 | ratio = 1.004446 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 61847.138 / 61573.355) | [0.992642, 1.016392] | PASS |
| sefer_thp2 | 56622.959 | 61222.122 | ratio = 0.921089 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 56714.555 / 61573.355) | [0.914984, 0.927235] | win >=5% |
| sefer_cache2g | 56018.538 | 61222.122 | ratio = 0.924608 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 56931.240 / 61573.355) | [0.910815, 0.938610] | win >=5% |
| sefer_thp2_cache2g | 52322.631 | 61222.122 | ratio = 0.854832 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 52634.855 / 61573.355) | [0.843856, 0.865950] | win >=5% |
| sefer_thp2_cache2g_prefix | 52021.368 | 61222.122 | ratio = 0.852536 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 52493.499 / 61573.355) | [0.841288, 0.863934] | win >=5% |
| sefer_stack_b | 50413.226 | 61222.122 | ratio = 0.827963 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 50980.466 / 61573.355) | [0.817112, 0.838959] | win >=5% |
| mi | 36276.408 | 61222.122 | ratio = 0.604882 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 37244.602 / 61573.355) | [0.594172, 0.615785] | reference |

#### large (host cpu: AMD EPYC 7763 64-Core Processor; control CI=[0.991267,1.006180] in [0.98,1.02]: PASS)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 4894.679 | 4894.679 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 4869.014 / 4869.014) | [1.000000, 1.000000] | baseline |
| sefer_control | 4873.791 | 4894.679 | ratio = 0.998695 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 4862.662 / 4869.014) | [0.991267, 1.006180] | PASS |
| sefer_thp2 | 5684.945 | 4894.679 | ratio = 1.178332 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 5737.316 / 4869.014) | [1.152777, 1.204454] | price, remains flag |
| sefer_cache2g | 4297.402 | 4894.679 | ratio = 0.868326 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 4227.889 / 4869.014) | [0.848295, 0.888829] | within guard |
| sefer_thp2_cache2g | 5054.484 | 4894.679 | ratio = 1.043034 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 5078.547 / 4869.014) | [1.011698, 1.075341] | price, remains flag |
| sefer_thp2_cache2g_prefix | 5101.419 | 4894.679 | ratio = 1.050132 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 5113.109 / 4869.014) | [1.016491, 1.084886] | price, remains flag |
| sefer_stack_b | 17069.325 | 4894.679 | ratio = 3.460234 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 16847.926 / 4869.014) | [3.317907, 3.608666] | price, remains flag |
| mi | 8080.815 | 4894.679 | ratio = 1.635735 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 7964.415 / 4869.014) | [1.576130, 1.697593] | reference |

#### wild (host cpu: AMD EPYC 9V45 96-Core Processor; control CI=[0.978840,1.008811] in [0.98,1.02]: UNKNOWN -> all timing verdicts UNKNOWN)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 13.392 | 13.392 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 13.553 / 13.553) | [1.000000, 1.000000] | baseline |
| sefer_control | 13.512 | 13.392 | ratio = 0.993713 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 13.468 / 13.553) | [0.978840, 1.008811] | UNKNOWN |
| sefer_thp2 | 13.512 | 13.392 | ratio = 0.994991 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 13.485 / 13.553) | [0.980383, 1.009816] | UNKNOWN |
| sefer_cache2g | 13.099 | 13.392 | ratio = 0.967662 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 13.115 / 13.553) | [0.955107, 0.980381] | UNKNOWN |
| sefer_thp2_cache2g | 13.430 | 13.392 | ratio = 0.985982 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 13.363 / 13.553) | [0.973981, 0.998131] | UNKNOWN |
| sefer_thp2_cache2g_prefix | 13.356 | 13.392 | ratio = 0.993281 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 13.462 / 13.553) | [0.969341, 1.017814] | UNKNOWN |
| sefer_stack_b | 19.432 | 13.392 | ratio = 1.447211 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 19.614 / 13.553) | [1.416998, 1.478069] | UNKNOWN |
| mi | 11.078 | 13.392 | ratio = 0.828912 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 11.234 / 13.553) | [0.807538, 0.850851] | reference |

#### phase (host cpu: AMD EPYC 9V74 80-Core Processor; control CI=[0.986661,1.026788] in [0.98,1.02]: UNKNOWN -> all timing verdicts UNKNOWN)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 14.565 | 14.565 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 14.593 / 14.593) | [1.000000, 1.000000] | baseline |
| sefer_control | 14.563 | 14.565 | ratio = 1.006525 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 14.688 / 14.593) | [0.986661, 1.026788] | UNKNOWN |
| sefer_thp2 | 14.454 | 14.565 | ratio = 1.001321 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 14.612 / 14.593) | [0.981025, 1.022037] | UNKNOWN |
| sefer_cache2g | 14.611 | 14.565 | ratio = 1.006861 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 14.693 / 14.593) | [0.997129, 1.016689] | UNKNOWN |
| sefer_thp2_cache2g | 14.572 | 14.565 | ratio = 1.007561 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 14.703 / 14.593) | [0.991510, 1.023871] | UNKNOWN |
| sefer_thp2_cache2g_prefix | 14.583 | 14.565 | ratio = 1.016404 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 14.832 / 14.593) | [0.986053, 1.047688] | UNKNOWN |
| sefer_stack_b | 18.169 | 14.565 | ratio = 1.253295 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 18.289 / 14.593) | [1.240186, 1.266544] | UNKNOWN |
| mi | 12.721 | 14.565 | ratio = 0.875244 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 12.772 / 14.593) | [0.868682, 0.881855] | reference |
<!-- GENERATED:P601-DIGEST:time END -->

<!-- GENERATED:P601-DIGEST:verdicts BEGIN -->
### Preregistered verdicts (criteria independent; dense win upper 95% CI <= 0.95; dense parity vs mi upper <= 1.10; guard upper <= 1.00 else "price, remains flag"; control window [0.98,1.02] else scenario timing UNKNOWN)

| Scenario | Arm | Verdict |
|---|---|---|
| large_dense | sefer | baseline |
| large_dense | sefer_control | PASS |
| large_dense | sefer_thp2 | win >=5% |
| large_dense | sefer_cache2g | win >=5% |
| large_dense | sefer_thp2_cache2g | win >=5% |
| large_dense | sefer_thp2_cache2g_prefix | win >=5% |
| large_dense | sefer_stack_b | win >=5% |
| large_dense | mi | reference |
| large | sefer | baseline |
| large | sefer_control | PASS |
| large | sefer_thp2 | price, remains flag |
| large | sefer_cache2g | within guard |
| large | sefer_thp2_cache2g | price, remains flag |
| large | sefer_thp2_cache2g_prefix | price, remains flag |
| large | sefer_stack_b | price, remains flag |
| large | mi | reference |
| wild | sefer | baseline |
| wild | sefer_control | UNKNOWN |
| wild | sefer_thp2 | UNKNOWN |
| wild | sefer_cache2g | UNKNOWN |
| wild | sefer_thp2_cache2g | UNKNOWN |
| wild | sefer_thp2_cache2g_prefix | UNKNOWN |
| wild | sefer_stack_b | UNKNOWN |
| wild | mi | reference |
| phase | sefer | baseline |
| phase | sefer_control | UNKNOWN |
| phase | sefer_thp2 | UNKNOWN |
| phase | sefer_cache2g | UNKNOWN |
| phase | sefer_thp2_cache2g | UNKNOWN |
| phase | sefer_thp2_cache2g_prefix | UNKNOWN |
| phase | sefer_stack_b | UNKNOWN |
| phase | mi | reference |
<!-- GENERATED:P601-DIGEST:verdicts END -->

<!-- GENERATED:P601-DIGEST:memory BEGIN -->
### Clean median peak RSS and the memory dual rule (breach iff ratio > 1.10 AND delta > 64 MiB; ratio = arm median peak_rss bytes / mi median peak_rss bytes; delta = arm median bytes - mi median bytes)

| Scenario | Arm | Median bytes | Ratio vs mi | Delta bytes | Delta MiB | Breach |
|---|---|---:|---:|---:|---:|---|
| large_dense | sefer | 2055792640.0 | ratio = 1.055076 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2055792640.0 / 1948477440.0) | 107315200.0 | 102.343750 | False |
| large_dense | sefer_control | 2055792640.0 | ratio = 1.055076 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2055792640.0 / 1948477440.0) | 107315200.0 | 102.343750 | False |
| large_dense | sefer_thp2 | 2055815168.0 | ratio = 1.055088 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2055815168.0 / 1948477440.0) | 107337728.0 | 102.365234 | False |
| large_dense | sefer_cache2g | 2097911808.0 | ratio = 1.076693 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2097911808.0 / 1948477440.0) | 149434368.0 | 142.511719 | False |
| large_dense | sefer_thp2_cache2g | 2097928192.0 | ratio = 1.076701 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2097928192.0 / 1948477440.0) | 149450752.0 | 142.527344 | False |
| large_dense | sefer_thp2_cache2g_prefix | 2084192256.0 | ratio = 1.069652 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2084192256.0 / 1948477440.0) | 135714816.0 | 129.427734 | False |
| large_dense | sefer_stack_b | 2097862656.0 | ratio = 1.076668 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2097862656.0 / 1948477440.0) | 149385216.0 | 142.464844 | False |
| large_dense | mi | 1948477440.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 1948477440.0 / 1948477440.0) | 0.0 | 0.000000 | False |
| large | sefer | 547110912.0 | ratio = 0.408506 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 547110912.0 / 1339295744.0) | -792184832.0 | -755.486328 | False |
| large | sefer_control | 547094528.0 | ratio = 0.408494 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 547094528.0 / 1339295744.0) | -792201216.0 | -755.501953 | False |
| large | sefer_thp2 | 695801856.0 | ratio = 0.519528 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 695801856.0 / 1339295744.0) | -643493888.0 | -613.683594 | False |
| large | sefer_cache2g | 561575936.0 | ratio = 0.419307 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 561575936.0 / 1339295744.0) | -777719808.0 | -741.691406 | False |
| large | sefer_thp2_cache2g | 707244032.0 | ratio = 0.528072 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 707244032.0 / 1339295744.0) | -632051712.0 | -602.771484 | False |
| large | sefer_thp2_cache2g_prefix | 718786560.0 | ratio = 0.536690 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 718786560.0 / 1339295744.0) | -620509184.0 | -591.763672 | False |
| large | sefer_stack_b | 1690959872.0 | ratio = 1.262574 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 1690959872.0 / 1339295744.0) | 351664128.0 | 335.373047 | True |
| large | mi | 1339295744.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 1339295744.0 / 1339295744.0) | 0.0 | 0.000000 | False |
| wild | sefer | 119162880.0 | ratio = 0.268163 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 119162880.0 / 444366848.0) | -325203968.0 | -310.138672 | False |
| wild | sefer_control | 119185408.0 | ratio = 0.268214 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 119185408.0 / 444366848.0) | -325181440.0 | -310.117188 | False |
| wild | sefer_thp2 | 177827840.0 | ratio = 0.400183 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 177827840.0 / 444366848.0) | -266539008.0 | -254.191406 | False |
| wild | sefer_cache2g | 119173120.0 | ratio = 0.268186 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 119173120.0 / 444366848.0) | -325193728.0 | -310.128906 | False |
| wild | sefer_thp2_cache2g | 177866752.0 | ratio = 0.400270 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 177866752.0 / 444366848.0) | -266500096.0 | -254.154297 | False |
| wild | sefer_thp2_cache2g_prefix | 179795968.0 | ratio = 0.404612 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 179795968.0 / 444366848.0) | -264570880.0 | -252.314453 | False |
| wild | sefer_stack_b | 365473792.0 | ratio = 0.822460 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 365473792.0 / 444366848.0) | -78893056.0 | -75.238281 | False |
| wild | mi | 444366848.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 444366848.0 / 444366848.0) | 0.0 | 0.000000 | False |
| phase | sefer | 310507520.0 | ratio = 0.541583 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310507520.0 / 573333504.0) | -262825984.0 | -250.650391 | False |
| phase | sefer_control | 310577152.0 | ratio = 0.541704 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310577152.0 / 573333504.0) | -262756352.0 | -250.583984 | False |
| phase | sefer_thp2 | 310534144.0 | ratio = 0.541629 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310534144.0 / 573333504.0) | -262799360.0 | -250.625000 | False |
| phase | sefer_cache2g | 310540288.0 | ratio = 0.541640 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310540288.0 / 573333504.0) | -262793216.0 | -250.619141 | False |
| phase | sefer_thp2_cache2g | 310552576.0 | ratio = 0.541661 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310552576.0 / 573333504.0) | -262780928.0 | -250.607422 | False |
| phase | sefer_thp2_cache2g_prefix | 310706176.0 | ratio = 0.541929 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310706176.0 / 573333504.0) | -262627328.0 | -250.460938 | False |
| phase | sefer_stack_b | 491511808.0 | ratio = 0.857288 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 491511808.0 / 573333504.0) | -81821696.0 | -78.031250 | False |
| phase | mi | 573333504.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 573333504.0 / 573333504.0) | 0.0 | 0.000000 | False |
<!-- GENERATED:P601-DIGEST:memory END -->

<!-- GENERATED:P601-DIGEST:additivity BEGIN -->
### Additivity (large_dense primary; paired per-repeat log(sefer_thp2_cache2g)-log(sefer_thp2)-log(sefer_cache2g)+log(sefer), mean and two-sided 95% t CI, n=20, df=19)

| Scenario | Mean log contrast | CI95 | n | df | tcrit |
|---|---:|---:|---:|---:|---:|
| large_dense | 0.00373266741 | [-0.00793554112, 0.0154008759] | 20 | 19 | 2.093024 |
| large | 0.019222335 | [-0.0132203783, 0.0516650483] | 20 | 19 | 2.093024 |
| wild | 0.0237774346 | [0.00405726924, 0.0434975999] | 20 | 19 | 2.093024 |
| phase | -0.000626169787 | [-0.0278051709, 0.0265528313] | 20 | 19 | 2.093024 |

Interpretation is descriptive only; the prefix arm is reported descriptively and never folded into the contrast. No cause is asserted and no default change follows.
<!-- GENERATED:P601-DIGEST:additivity END -->

<!-- GENERATED:P601-DIGEST:arm_vs_mi BEGIN -->
### arm-vs-mi parity (paired, reducer)

Paired arm-vs-mi 95% t intervals as emitted by each run's own reducer (`dense <arm> vs mi parity upper<=1.10` lines, extracted from that run's own archives; the two runs are NEVER pooled; each interval is the exact recomputation pinned string-for-string to the archived reducer.txt by the reducer_crosscheck section).

| Run | Scenario | Arm | CI low | CI high | upper <= 1.10 |
|---|---|---|---:|---:|---|
| first run | large_dense | sefer_thp2 | 2.611542 | 2.721493 | NO |
| first run | large_dense | sefer_cache2g | 2.749374 | 2.859457 | NO |
| first run | large_dense | sefer_thp2_cache2g | 2.339388 | 2.417597 | NO |
| first run | large_dense | sefer_thp2_cache2g_prefix | 2.327511 | 2.399106 | NO |
| first run | large_dense | sefer_stack_b | 2.302259 | 2.382975 | NO |
| replicate | large_dense | sefer_thp2 | 1.499007 | 1.546888 | NO |
| replicate | large_dense | sefer_cache2g | 1.499335 | 1.558390 | NO |
| replicate | large_dense | sefer_thp2_cache2g | 1.394044 | 1.432662 | NO |
| replicate | large_dense | sefer_thp2_cache2g_prefix | 1.391405 | 1.427680 | NO |
| replicate | large_dense | sefer_stack_b | 1.350127 | 1.387735 | NO |

- Direct paired CI uppers span 2.382975–2.859457 (first run); no arm meets the 1.10 parity bound in any run.
- Direct paired CI uppers span 1.387735–1.558390 (replicate); no arm meets the 1.10 parity bound in any run.

| Arm | First-run CI high (numerator: first-run paired arm-vs-mi CI upper, AMD EPYC 7763) | Replicate CI high (denominator: replicate paired arm-vs-mi CI upper, Intel(R) Xeon(R) Platinum 8573C) | Upper ratio (numerator/denominator) |
|---|---|---:|---:|
| sefer_thp2 | 2.721493 | 1.546888 | 1.759335 |
| sefer_cache2g | 2.859457 | 1.558390 | 1.834879 |
| sefer_thp2_cache2g | 2.417597 | 1.432662 | 1.687486 |
| sefer_thp2_cache2g_prefix | 2.399106 | 1.427680 | 1.680423 |
| sefer_stack_b | 2.382975 | 1.387735 | 1.717169 |

- Per-arm upper ratios span 1.680423–1.834879 (first-run CI high / replicate CI high, per arm).
<!-- GENERATED:P601-DIGEST:arm_vs_mi END -->

<!-- GENERATED:P601-DIGEST:oracles BEGIN -->
### Activation oracles (diagnostic records only; never timing evidence)

- **Cache retention** (ACTIVE iff the arm diagnostic `sefer_large_cache_used_post` strictly exceeds the same repetition's baseline `sefer` `large_cache_config.resolved_headroom_bytes`; accounting only, never physical residency):
  - large_dense / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large_dense / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large_dense / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large_dense / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
- **THP advice** (sum of diagnostic `thp_advised_bytes_delta` over the 5 diagnostic reps; must be > 0 in large_dense/large/wild and exactly 0 in phase):
  - large_dense / sefer_stack_b: advice sum = 7631536128 (5 reps)
  - large_dense / sefer_thp2: advice sum = 8684306432 (5 reps)
  - large_dense / sefer_thp2_cache2g: advice sum = 7631536128 (5 reps)
  - large_dense / sefer_thp2_cache2g_prefix: advice sum = 7539261440 (5 reps)
  - large / sefer_stack_b: advice sum = 7631536128 (5 reps)
  - large / sefer_thp2: advice sum = 8684306432 (5 reps)
  - large / sefer_thp2_cache2g: advice sum = 7631536128 (5 reps)
  - large / sefer_thp2_cache2g_prefix: advice sum = 7539261440 (5 reps)
  - wild / sefer_stack_b: advice sum = 371195904 (5 reps)
  - wild / sefer_thp2: advice sum = 371195904 (5 reps)
  - wild / sefer_thp2_cache2g: advice sum = 371195904 (5 reps)
  - wild / sefer_thp2_cache2g_prefix: advice sum = 371195904 (5 reps)
  - phase / sefer_stack_b: advice sum = 0 (5 reps)
  - phase / sefer_thp2: advice sum = 0 (5 reps)
  - phase / sefer_thp2_cache2g: advice sum = 0 (5 reps)
  - phase / sefer_thp2_cache2g_prefix: advice sum = 0 (5 reps)
- **Prefault/prefix activation** (bridge arm `sefer_stack_b` prefault counters; prefix arm `sefer_thp2_cache2g_prefix` prefix counters; eligible==accepted, refusals==0; prefix hits>0, deviations<=hits):
  - large_dense / sefer_stack_b prefault (eligible,accepted,refusals) per rep: rep1=(193, 193, 0), rep2=(219, 219, 0), rep3=(219, 219, 0), rep4=(188, 188, 0), rep5=(188, 188, 0)
  - large_dense / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: rep1=(3848, 2831), rep2=(3818, 2451), rep3=(3818, 2451), rep4=(3803, 2733), rep5=(3803, 2733)
  - large / sefer_stack_b prefault (eligible,accepted,refusals) per rep: rep1=(193, 193, 0), rep2=(219, 219, 0), rep3=(219, 219, 0), rep4=(188, 188, 0), rep5=(188, 188, 0)
  - large / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: rep1=(3848, 2831), rep2=(3818, 2451), rep3=(3818, 2451), rep4=(3803, 2733), rep5=(3803, 2733)
  - wild / sefer_stack_b prefault (eligible,accepted,refusals) per rep: N/A (P429 diagnostic not active in this scenario)
  - wild / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: N/A (P429 diagnostic not active in this scenario)
  - phase / sefer_stack_b prefault (eligible,accepted,refusals) per rep: N/A (P429 diagnostic not active in this scenario)
  - phase / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: N/A (P429 diagnostic not active in this scenario)
- **Prefault/prefix off** on every non-stack, non-prefix P601 arm: enforced by the reducer validators (`check_series` -> `validate_p429` OFF counters must be quiet-zero; `validate_p601_stack` prefault slots zero). All archived records passed, else this digest would have failed closed.
<!-- GENERATED:P601-DIGEST:oracles END -->

<!-- GENERATED:P601-DIGEST:reducer_crosscheck BEGIN -->
### Cross-check vs archived reducer.txt (exact-string comparison of every control/verdict/memory/additivity line; mechanism[] record dumps excluded)

| Scenario | Result | Detail |
|---|---|---|
| large_dense | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
| large | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
| wild | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
| phase | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
<!-- GENERATED:P601-DIGEST:reducer_crosscheck END -->

<!-- GENERATED:P601-DIGEST:comparison BEGIN -->
### First run vs replicate (paired within each run; the two runs are NEVER pooled: each ratio and interval comes from that run's own archives, its own sefer arm and its own control; each verdict is judged by ITS OWN control window and ITS OWN host; differences between the two estimates are reported as observations only)

| Scenario | Arm | First-run ratio | First-run 95% interval | First-run verdict | Replicate ratio | Replicate 95% interval | Replicate verdict |
|---|---|---:|---|---|---:|---|---|
| large_dense | sefer | 1.000000 | [1.000000, 1.000000] | baseline | 1.000000 | [1.000000, 1.000000] | baseline |
| large_dense | sefer_control | 0.993160 | [0.987156, 0.999201] | PASS | 1.004446 | [0.992642, 1.016392] | PASS |
| large_dense | sefer_thp2 | 0.840339 | [0.830791, 0.849997] | win >=5% | 0.921089 | [0.914984, 0.927235] | win >=5% |
| large_dense | sefer_cache2g | 0.883814 | [0.871027, 0.896789] | win >=5% | 0.924608 | [0.910815, 0.938610] | win >=5% |
| large_dense | sefer_thp2_cache2g | 0.749627 | [0.739706, 0.759682] | win >=5% | 0.854832 | [0.843856, 0.865950] | win >=5% |
| large_dense | sefer_thp2_cache2g_prefix | 0.744857 | [0.732481, 0.757443] | win >=5% | 0.852536 | [0.841288, 0.863934] | win >=5% |
| large_dense | sefer_stack_b | 0.738311 | [0.726858, 0.749945] | win >=5% | 0.827963 | [0.817112, 0.838959] | win >=5% |
| large_dense | mi | 0.315212 | [0.308597, 0.321968] | reference | 0.604882 | [0.594172, 0.615785] | reference |
| large | sefer | 1.000000 | [1.000000, 1.000000] | baseline | 1.000000 | [1.000000, 1.000000] | baseline |
| large | sefer_control | 0.998210 | [0.992601, 1.003850] | PASS | 0.998695 | [0.991267, 1.006180] | PASS |
| large | sefer_thp2 | 1.226380 | [1.208975, 1.244036] | price, remains flag | 1.178332 | [1.152777, 1.204454] | price, remains flag |
| large | sefer_cache2g | 0.887269 | [0.863562, 0.911627] | within guard | 0.868326 | [0.848295, 0.888829] | within guard |
| large | sefer_thp2_cache2g | 1.105780 | [1.075399, 1.137018] | price, remains flag | 1.043034 | [1.011698, 1.075341] | price, remains flag |
| large | sefer_thp2_cache2g_prefix | 1.131950 | [1.103475, 1.161159] | price, remains flag | 1.050132 | [1.016491, 1.084886] | price, remains flag |
| large | sefer_stack_b | 2.849438 | [2.728270, 2.975986] | price, remains flag | 3.460234 | [3.317907, 3.608666] | price, remains flag |
| large | mi | 1.951819 | [1.877597, 2.028976] | reference | 1.635735 | [1.576130, 1.697593] | reference |
| wild | sefer | 1.000000 | [1.000000, 1.000000] | baseline | 1.000000 | [1.000000, 1.000000] | baseline |
| wild | sefer_control | 1.000714 | [0.994361, 1.007107] | PASS | 0.993713 | [0.978840, 1.008811] | UNKNOWN |
| wild | sefer_thp2 | 1.043778 | [1.031847, 1.055847] | price, remains flag | 0.994991 | [0.980383, 1.009816] | UNKNOWN |
| wild | sefer_cache2g | 0.993331 | [0.985178, 1.001552] | price, remains flag | 0.967662 | [0.955107, 0.980381] | UNKNOWN |
| wild | sefer_thp2_cache2g | 1.028119 | [1.018625, 1.037702] | price, remains flag | 0.985982 | [0.973981, 0.998131] | UNKNOWN |
| wild | sefer_thp2_cache2g_prefix | 1.033432 | [1.025199, 1.041731] | price, remains flag | 0.993281 | [0.969341, 1.017814] | UNKNOWN |
| wild | sefer_stack_b | 1.301765 | [1.288393, 1.315275] | price, remains flag | 1.447211 | [1.416998, 1.478069] | UNKNOWN |
| wild | mi | 0.955857 | [0.942282, 0.969627] | reference | 0.828912 | [0.807538, 0.850851] | reference |
| phase | sefer | 1.000000 | [1.000000, 1.000000] | baseline | 1.000000 | [1.000000, 1.000000] | baseline |
| phase | sefer_control | 1.019082 | [0.978665, 1.061167] | UNKNOWN | 1.006525 | [0.986661, 1.026788] | UNKNOWN |
| phase | sefer_thp2 | 1.000933 | [0.975768, 1.026747] | UNKNOWN | 1.001321 | [0.981025, 1.022037] | UNKNOWN |
| phase | sefer_cache2g | 1.004370 | [0.983181, 1.026015] | UNKNOWN | 1.006861 | [0.997129, 1.016689] | UNKNOWN |
| phase | sefer_thp2_cache2g | 1.003328 | [0.991058, 1.015751] | UNKNOWN | 1.007561 | [0.991510, 1.023871] | UNKNOWN |
| phase | sefer_thp2_cache2g_prefix | 0.995081 | [0.984466, 1.005810] | UNKNOWN | 1.016404 | [0.986053, 1.047688] | UNKNOWN |
| phase | sefer_stack_b | 1.325143 | [1.303871, 1.346761] | UNKNOWN | 1.253295 | [1.240186, 1.266544] | UNKNOWN |
| phase | mi | 0.969441 | [0.940777, 0.998977] | reference | 0.875244 | [0.868682, 0.881855] | reference |

Observations (no pooling): for each arm the two estimates above are separate measurements; a difference between them is stated as an observation and never folded into a single interval. Each verdict reuses the exact per-run classification (win >=5% / within guard / price, remains flag / memory dual rule / UNKNOWN when that run's own control is outside [0.98,1.02]).
- large_dense: first run host `host=runnervm5g69j; cpu=AMD EPYC 7763 64-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu AMD EPYC 7763 64-Core Processor); replicate host `host=runnervmee2he; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu INTEL(R) XEON(R) PLATINUM 8573C).
- large: first run host `host=ip-10-0-143-152; cpu=Intel(R) Xeon(R) 6975P-C; kernel=Linux 7.0.0-1018-aws; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu Intel(R) Xeon(R) 6975P-C); replicate host `host=runnervmee2he; cpu=AMD EPYC 7763 64-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu AMD EPYC 7763 64-Core Processor).
- wild: first run host `host=ip-10-0-134-154; cpu=Intel(R) Xeon(R) 6975P-C; kernel=Linux 7.0.0-1018-aws; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu Intel(R) Xeon(R) 6975P-C); replicate host `host=runnervm5g69j; cpu=AMD EPYC 9V45 96-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu AMD EPYC 9V45 96-Core Processor).
- phase: first run host `host=runnervm5g69j; cpu=AMD EPYC 9V45 96-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu AMD EPYC 9V45 96-Core Processor); replicate host `host=runnervm5g69j; cpu=AMD EPYC 9V74 80-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)` (cpu AMD EPYC 9V74 80-Core Processor).
<!-- GENERATED:P601-DIGEST:comparison END -->

<!-- GENERATED:P601-DIGEST:hosts BEGIN -->
### Hosts per scenario and run (from each run's manifest and per-scenario archived host.txt; hostnames are not stable machine identities)

| Scenario | Run | Host (VM) | CPU model |
|---|---|---|---|
| large_dense | first run (run 49927553310) | runnervm5g69j | AMD EPYC 7763 64-Core Processor |
| large_dense | replicate (run 49977963216) | runnervmee2he | INTEL(R) XEON(R) PLATINUM 8573C |
| large | first run (run 49927553310) | ip-10-0-143-152 | Intel(R) Xeon(R) 6975P-C |
| large | replicate (run 49977963216) | runnervmee2he | AMD EPYC 7763 64-Core Processor |
| wild | first run (run 49927553310) | ip-10-0-134-154 | Intel(R) Xeon(R) 6975P-C |
| wild | replicate (run 49977963216) | runnervm5g69j | AMD EPYC 9V45 96-Core Processor |
| phase | first run (run 49927553310) | runnervm5g69j | AMD EPYC 9V45 96-Core Processor |
| phase | replicate (run 49977963216) | runnervm5g69j | AMD EPYC 9V74 80-Core Processor |
<!-- GENERATED:P601-DIGEST:hosts END -->
