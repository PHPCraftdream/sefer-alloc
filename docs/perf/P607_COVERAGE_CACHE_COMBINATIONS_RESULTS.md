# P607 — coverage (u256k) × cache budget / headroom / huge-page-budget combinations results: measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #363 step (parent #363; card 162 in `docs/perf/OPEN_ITEMS.md`). Measurement-only report for the single P607 slot run (design `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md`, preregistered before any data; slot `docs/perf/p607/p607_slot.yml`, frozen tooling `docs/perf/p607/p607_slot_tools.py` + `docs/perf/p607/p607_digest_rules.py`). **Runtime code, defaults, APIs and shipped behavior are unchanged; no default change is authorized or recommended; every arm's lever stays under a user flag per the owner rule** — `perf(runtime)` was not used. No allocator code was executed locally; the slot binaries are NOT committed (their sha256 travels in each job's `vj-clean.sha256`/`vj-diag.sha256` sidecars and in `docs/perf/p607/results/manifest.json`) and were never run from the artifacts.

Every table and every number below is reproduced verbatim from the fail-closed digest `docs/perf/p607/p607_results_digest.py` (default mode, `python -B -I -X utf8`), which reads ONLY the committed archives `docs/perf/p607/results/p607-<scenario>.tar.gz` (verified against `manifest.json`: archive bytes + sha256, exact member list, per-member bytes + sha256), runs the FROZEN validators/statistics imported from `p607_slot_tools.py` (which reuses the P601 machinery and the frozen `p606_digest_rules` by import — one implementation, no copied formulas), and — before any number is printed — requires the archived `reducer.txt` of each job to be reproduced BYTE FOR BYTE by a fresh run of the SAME frozen reducer on the archived `clean.jsonl`/`diag.jsonl`/`host.txt` members. No table is hand-written. Companion CSV: `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS_summary.csv` (written by the same digest run). Archive layout and reproduction commands: `docs/perf/p607/results/README.md`.

## Scope

One slot, one CI run, four CI jobs (one per scenario): `large_dense` (primary), `large`, `wild`, `phase` (guards) — CI run `50549403130` (manual dispatch, runner `ubuntu-latest`, all four jobs succeeded). Each job: 10 arms (`sefer`, `sefer_control`, `p606_u256k` re-run in the same slot, `mi`, plus the six new u256k-delta arms `p607_b1g`, `p607_b512m`, `p607_b256m`, `p607_h512m`, `p607_thp_cap`, `p607_b1g_cap`), n=20 clean + n=5 diagnostic repetitions, ABBA order, paired 95% t intervals on same-repetition log ratios. All arms are EXISTING user handles composed in the judge through `SeferAlloc::with_dense_config` (`examples/g1_wild_judge/p607_stack.rs`) — one-or-two-setter deltas on the P606 winner config; no new runtime code. **No allocator runtime code was changed** for this measurement. Hosts differ per job and are NEVER pooled: comparisons are valid only WITHIN a job.

## Allocator layer under test

Direct `GlobalAlloc` calls on static `SeferAlloc` instances at the G1 judge layer (`examples/g1_wild_judge/dispatch.rs:145`: `super::thp::p607_stack::P607::allocator_for_diag(arm).alloc(l)` and the sibling `dealloc`/`realloc` routes; the statics are built via `SeferAlloc::with_dense_config`, `examples/g1_wild_judge/p607_stack.rs:70-71` and the sibling arm statics) — NOT the installed `#[global_allocator]` chain. The G1 judge prices allocator behavior for the shipping configuration, and the shipping path installs SeferAlloc as the process global allocator, so a verdict here speaks for the layer users run (design §"Allocator layer under test"); but behavior of a real application that installs these configs as its own `#[global_allocator]` is NOT measured here and NOT claimed. `mi` is direct mimalloc.

## Identity

<!-- GENERATED:P607-RES:identity BEGIN -->
- Data source: archived slot archives in docs/perf/p607/results (sha256 verified vs manifest)
- CI run 50549403130 (manual dispatch, runner ubuntu-latest); slot commit 58599e6df82e01fc2c809a0ca4cc8d51885b10b7 (carrier p724-p607-slot-run1-20261219, archive tag archive/p724-p607-slot-run1-20261219, branch deleted); the binaries are NOT committed — their sha256 travels in each job's vj-clean.sha256 / vj-diag.sha256 sidecars
- TWO trees, named separately: source commit 25198ddd5576f383d98e4023433e71b92a4a28cb (origin/main, PR #614 merge) with ITS tree 45f7aeeb818f4a27adde7080880b3fde95e1456c, and the slot-commit tree 0cb2b6e25009209e0ff5f57e4a4e8fb35871da4a (the carrier = source + .github/workflows/g1-leafpool-paired.yml only); they are DISTINCT trees and are recorded as distinct
- Arm list (design §7, WITH the P601-machinery sefer_control anchor): sefer, sefer_control, p606_u256k, mi, p607_b1g, p607_b512m, p607_b256m, p607_h512m, p607_thp_cap, p607_b1g_cap
- clean n=20, diag n=5 per scenario/job; paired 95% t intervals on same-repetition log ratios (P601 machinery, one implementation); diagnostic wall time NEVER used.
- Frozen rules (p607_digest_rules.py reusing p606_digest_rules.py, preregistered before data): parity upper <= 1.10; dense-win upper <= 0.95; guard upper <= 1.00 else 'price, remains flag'; control window [0.98, 1.02] else UNKNOWN (then §8(a): up to two re-dispatches, then the memory rule decides); memory breach = ratio > 1.10 AND delta > 64 MiB (both parts).
- large_dense (job p607-slot-large_dense): archive p607-large_dense.tar.gz 93803 bytes, sha256-verified, 763 members (per-run files included verbatim — the archive is under the 2 MiB tier-3 bound, so CLAUDE.md R34-24 tiers 1/2 apply, not tier 3); host: host=runnervmee2he; cpu=AMD EPYC 9V45 96-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)
- large_dense binary sha256 (from vj-*.sha256, binaries NOT in git): clean f55bbbeb4fad1de83c45c793a99b8cb208df0ff2dadee6db8c70796bed8e0daa, diag b8eea770e46e39de9344292e000e93d42ba0956e62a39d39dc7ac37bee5d8bd2
- large (job p607-slot-large): archive p607-large.tar.gz 89604 bytes, sha256-verified, 763 members (per-run files included verbatim — the archive is under the 2 MiB tier-3 bound, so CLAUDE.md R34-24 tiers 1/2 apply, not tier 3); host: host=runnervmee2he; cpu=AMD EPYC 7763 64-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)
- large binary sha256 (from vj-*.sha256, binaries NOT in git): clean 71f2c39ea685be226cec1e714946678c59e2bff357ac236b16d5ef24636cbf84, diag d37698a479e9b9cfe642ea8112c6e4087d6f15350fa1faac318d0a803dc4dfe9
- wild (job p607-slot-wild): archive p607-wild.tar.gz 79946 bytes, sha256-verified, 763 members (per-run files included verbatim — the archive is under the 2 MiB tier-3 bound, so CLAUDE.md R34-24 tiers 1/2 apply, not tier 3); host: host=runnervmee2he; cpu=AMD EPYC 7763 64-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)
- wild binary sha256 (from vj-*.sha256, binaries NOT in git): clean f55bbbeb4fad1de83c45c793a99b8cb208df0ff2dadee6db8c70796bed8e0daa, diag 9cd991c1b3624b10dd5fed52ef2692bef73d2e92f64d19a483f148c24181512d
- phase (job p607-slot-phase): archive p607-phase.tar.gz 82943 bytes, sha256-verified, 763 members (per-run files included verbatim — the archive is under the 2 MiB tier-3 bound, so CLAUDE.md R34-24 tiers 1/2 apply, not tier 3); host: host=runnervmee2he; cpu=AMD EPYC 9V45 96-Core Processor; kernel=Linux 7.0.0-1024-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05)
- phase binary sha256 (from vj-*.sha256, binaries NOT in git): clean a830d5a2332c11e77ac9469e400007a08439865a95ebed07b64e03193bfd5d34, diag 69fe5de13147564ddccd01398ad40e54f0882ea28c77d760786160be7cd436ed
- control anchor: PASS in 4/4 jobs (numerator = jobs whose sefer_control/sefer CI sits inside [0.98, 1.02], denominator = all 4 jobs); per §8(a) no repeat dispatch was required
<!-- GENERATED:P607-RES:identity END -->

The carrier `p724-p607-slot-run1-20261219` (archived tag `archive/p724-p607-slot-run1-20261219`, commit `58599e6df82e01fc2c809a0ca4cc8d51885b10b7`, branch deleted) differs from its source, the PR #614 merge `25198ddd5576f383d98e4023433e71b92a4a28cb`, ONLY in `.github/workflows/g1-leafpool-paired.yml` (verified read-only: `git diff --stat 58599e6df82e01fc2c809a0ca4cc8d51885b10b7 25198ddd5576f383d98e4023433e71b92a4a28cb` shows exactly that one file, 67 insertions / 126 deletions); `git rev-parse` gives the two DISTINCT trees recorded above, and each job's archived `source_identity.txt` matches the slot commit, the slot tree and the Cargo.lock sha256 (verified fail-closed by the digest).

**Hosts are NOT pooled.** Each job ran on its own host VM (same runner hostname string, different CPU classes per `host.txt`): `large_dense` AMD EPYC 9V45 (96-Core), `large` AMD EPYC 7763 (64-Core), `wild` AMD EPYC 7763 (64-Core), `phase` AMD EPYC 9V45 (96-Core); all kernel `Linux 7.0.0-1024-azure`, rustc/cargo 1.100.1. The identical hostname string across jobs proves neither shared nor distinct physical machines; the CPU class per job is the recorded fact. Every figure is within-job only.

## Preregistered criteria vs outcome (design §8)

The criteria were frozen BEFORE data (`p607_digest_rules.py`, reusing the frozen `p606_digest_rules` functions): parity = the upper bound of the paired 95% CI of arm/`mi` ≤ 1.10 on `large_dense`; dense-win = upper ≤ 0.95 vs `sefer`; guards "price, remains flag" if the guard upper vs `sefer` > 1.00; control window [0.98, 1.02] (§8(a): on failure, up to two re-dispatches, then UNKNOWN and the memory rule decides); memory violation = median peak-RSS ratio > 1.10 AND delta > 64 MiB — BOTH conditions, bytes exact (§8(b)); winner = parity AND no memory violation on `large_dense` (§8(c)); §8(d) outcome table verbatim. Oracles (grid, config-readback, path-activation, control anchor) and the byte-exact reducer reproduction are below.

<!-- GENERATED:P607-RES:oracles BEGIN -->
### Oracles per job (GENERATED; grid/config-readback/path-activation and the control anchor; diagnostic records never timing evidence)

- large_dense: record grid validated fail-closed by the frozen validator: clean 20x10 = 200 records, diag 5x10 = 50 records; 5x10 = 50 clean/diag workload-identity pairs matched (seed, scale, ops, checksum)
- large_dense: control anchor (sefer_control/sefer): control CI=[0.983365,1.004473] in [0.98,1.02]: PASS
- large_dense: config readback / path-activation (frozen reducer line; u256k-derived arms are verified judge-internally — the frozen enabled.rs emission list gives them NO external thp_config, validated fail-closed): activation oracles: {"mi": "not_applicable", "p606_u256k": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": true}, "p607_b1g": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b1g_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b256m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 268435456, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 536870912, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_h512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 536870912, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_thp_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "sefer": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}, "sefer_control": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}}
- large_dense: cache-retention oracle (diagnostic records): mechanism[cache retention]: {}
- large: record grid validated fail-closed by the frozen validator: clean 20x10 = 200 records, diag 5x10 = 50 records; 5x10 = 50 clean/diag workload-identity pairs matched (seed, scale, ops, checksum)
- large: control anchor (sefer_control/sefer): control CI=[0.997118,1.011751] in [0.98,1.02]: PASS
- large: config readback / path-activation (frozen reducer line; u256k-derived arms are verified judge-internally — the frozen enabled.rs emission list gives them NO external thp_config, validated fail-closed): activation oracles: {"mi": "not_applicable", "p606_u256k": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": true}, "p607_b1g": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b1g_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b256m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 268435456, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 536870912, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_h512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 536870912, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_thp_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "sefer": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}, "sefer_control": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}}
- large: cache-retention oracle (diagnostic records): mechanism[cache retention]: {}
- wild: record grid validated fail-closed by the frozen validator: clean 20x10 = 200 records, diag 5x10 = 50 records; 5x10 = 50 clean/diag workload-identity pairs matched (seed, scale, ops, checksum)
- wild: control anchor (sefer_control/sefer): control CI=[0.988011,1.007139] in [0.98,1.02]: PASS
- wild: config readback / path-activation (frozen reducer line; u256k-derived arms are verified judge-internally — the frozen enabled.rs emission list gives them NO external thp_config, validated fail-closed): activation oracles: {"mi": "not_applicable", "p606_u256k": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": true}, "p607_b1g": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b1g_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b256m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 268435456, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 536870912, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_h512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 536870912, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_thp_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "sefer": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}, "sefer_control": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}}
- wild: cache-retention oracle (diagnostic records): mechanism[cache retention]: {}
- phase: record grid validated fail-closed by the frozen validator: clean 20x10 = 200 records, diag 5x10 = 50 records; 5x10 = 50 clean/diag workload-identity pairs matched (seed, scale, ops, checksum)
- phase: control anchor (sefer_control/sefer): control CI=[0.990965,1.007772] in [0.98,1.02]: PASS
- phase: config readback / path-activation (frozen reducer line; u256k-derived arms are verified judge-internally — the frozen enabled.rs emission list gives them NO external thp_config, validated fail-closed): activation oracles: {"mi": "not_applicable", "p606_u256k": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": true}, "p607_b1g": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b1g_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 1073741824, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b256m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 268435456, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_b512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 536870912, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_h512m": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 536870912, "requested_thp_advised_cap_bytes": 0, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "p607_thp_cap": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "requested_budget_bytes": 2147483648, "requested_headroom_bytes": 2147483648, "requested_thp_advised_cap_bytes": 1073741824, "resolved_config_oracle": "judge-internal (thp::config_json, exit 2 fail-closed)", "thp_min_256k": true}, "sefer": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}, "sefer_control": {"prefault_fresh_large": false, "prefer_used_large_prefix": false, "thp_min_256k": false}}
- phase: cache-retention oracle (diagnostic records): mechanism[cache retention]: {}
<!-- GENERATED:P607-RES:oracles END -->

<!-- GENERATED:P607-RES:time BEGIN -->
### Paired time ratios vs sefer (geomean ratio; interval = two-sided 95% t on paired log ratios, n=20, df=19)

| Scenario | Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---|---:|---:|---:|---|---|
| large_dense | sefer | 39899.709 | 39899.709 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| large_dense | sefer_control | 40279.256 | 39899.709 | ratio = 0.993862 | [0.983365, 1.004473] | PASS |
| large_dense | p606_u256k | 15368.927 | 39899.709 | ratio = 0.394992 | [0.387541, 0.402587] | win >=5% |
| large_dense | mi | 14001.518 | 39899.709 | ratio = 0.356646 | [0.348098, 0.365405] | win >=5% |
| large_dense | p607_b1g | 15708.954 | 39899.709 | ratio = 0.402849 | [0.395377, 0.410462] | win >=5% |
| large_dense | p607_b512m | 18260.766 | 39899.709 | ratio = 0.451505 | [0.436956, 0.466539] | win >=5% |
| large_dense | p607_b256m | 26142.620 | 39899.709 | ratio = 0.653619 | [0.631912, 0.676072] | win >=5% |
| large_dense | p607_h512m | 16113.319 | 39899.709 | ratio = 0.416305 | [0.406988, 0.425836] | win >=5% |
| large_dense | p607_thp_cap | 39751.868 | 39899.709 | ratio = 1.023695 | [0.978155, 1.071356] | no >=5% win |
| large_dense | p607_b1g_cap | 43598.491 | 39899.709 | ratio = 1.105936 | [1.057261, 1.156852] | no >=5% win |
| large | sefer | 4475.656 | 4475.656 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| large | sefer_control | 4503.922 | 4475.656 | ratio = 1.004408 | [0.997118, 1.011751] | PASS |
| large | p606_u256k | 7316.360 | 4475.656 | ratio = 1.637771 | [1.588436, 1.688639] | price, remains flag |
| large | mi | 7253.445 | 4475.656 | ratio = 1.593662 | [1.539074, 1.650187] | price, remains flag |
| large | p607_b1g | 7633.630 | 4475.656 | ratio = 1.714633 | [1.664183, 1.766612] | price, remains flag |
| large | p607_b512m | 8940.327 | 4475.656 | ratio = 1.955217 | [1.884870, 2.028190] | price, remains flag |
| large | p607_b256m | 13237.966 | 4475.656 | ratio = 2.941315 | [2.857147, 3.027963] | price, remains flag |
| large | p607_h512m | 7956.442 | 4475.656 | ratio = 1.777915 | [1.720880, 1.836840] | price, remains flag |
| large | p607_thp_cap | 4537.435 | 4475.656 | ratio = 1.037111 | [1.010421, 1.064507] | price, remains flag |
| large | p607_b1g_cap | 4765.272 | 4475.656 | ratio = 1.084095 | [1.059019, 1.109765] | price, remains flag |
| wild | sefer | 23.758 | 23.758 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| wild | sefer_control | 23.837 | 23.758 | ratio = 0.997530 | [0.988011, 1.007139] | PASS |
| wild | p606_u256k | 29.061 | 23.758 | ratio = 1.215554 | [1.200627, 1.230667] | price, remains flag |
| wild | mi | 19.806 | 23.758 | ratio = 0.831653 | [0.816540, 0.847045] | within guard |
| wild | p607_b1g | 29.172 | 23.758 | ratio = 1.226510 | [1.213916, 1.239235] | price, remains flag |
| wild | p607_b512m | 29.401 | 23.758 | ratio = 1.241654 | [1.225691, 1.257824] | price, remains flag |
| wild | p607_b256m | 29.520 | 23.758 | ratio = 1.246184 | [1.230120, 1.262458] | price, remains flag |
| wild | p607_h512m | 29.937 | 23.758 | ratio = 1.254584 | [1.237530, 1.271874] | price, remains flag |
| wild | p607_thp_cap | 28.799 | 23.758 | ratio = 1.217895 | [1.195602, 1.240605] | price, remains flag |
| wild | p607_b1g_cap | 28.547 | 23.758 | ratio = 1.202344 | [1.189965, 1.214853] | price, remains flag |
| phase | sefer | 11.305 | 11.305 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| phase | sefer_control | 11.343 | 11.305 | ratio = 0.999333 | [0.990965, 1.007772] | PASS |
| phase | p606_u256k | 13.082 | 11.305 | ratio = 1.162642 | [1.146403, 1.179111] | price, remains flag |
| phase | mi | 10.465 | 11.305 | ratio = 0.938327 | [0.914551, 0.962721] | within guard |
| phase | p607_b1g | 13.047 | 11.305 | ratio = 1.156593 | [1.141992, 1.171381] | price, remains flag |
| phase | p607_b512m | 13.457 | 11.305 | ratio = 1.201033 | [1.179873, 1.222572] | price, remains flag |
| phase | p607_b256m | 13.745 | 11.305 | ratio = 1.223150 | [1.206251, 1.240285] | price, remains flag |
| phase | p607_h512m | 13.099 | 11.305 | ratio = 1.164213 | [1.137770, 1.191270] | price, remains flag |
| phase | p607_thp_cap | 12.491 | 11.305 | ratio = 1.107024 | [1.096273, 1.117881] | price, remains flag |
| phase | p607_b1g_cap | 12.611 | 11.305 | ratio = 1.110329 | [1.096354, 1.124483] | price, remains flag |
<!-- GENERATED:P607-RES:time END -->

<!-- GENERATED:P607-RES:verdicts BEGIN -->
### Preregistered verdicts (frozen rules)

| Scenario | Arm | Verdict |
|---|---|---|
| large_dense | sefer | baseline |
| large_dense | sefer_control | PASS |
| large_dense | p606_u256k | win >=5% |
| large_dense | mi | win >=5% |
| large_dense | p607_b1g | win >=5% |
| large_dense | p607_b512m | win >=5% |
| large_dense | p607_b256m | win >=5% |
| large_dense | p607_h512m | win >=5% |
| large_dense | p607_thp_cap | no >=5% win |
| large_dense | p607_b1g_cap | no >=5% win |
| large | sefer | baseline |
| large | sefer_control | PASS |
| large | p606_u256k | price, remains flag |
| large | mi | price, remains flag |
| large | p607_b1g | price, remains flag |
| large | p607_b512m | price, remains flag |
| large | p607_b256m | price, remains flag |
| large | p607_h512m | price, remains flag |
| large | p607_thp_cap | price, remains flag |
| large | p607_b1g_cap | price, remains flag |
| wild | sefer | baseline |
| wild | sefer_control | PASS |
| wild | p606_u256k | price, remains flag |
| wild | mi | within guard |
| wild | p607_b1g | price, remains flag |
| wild | p607_b512m | price, remains flag |
| wild | p607_b256m | price, remains flag |
| wild | p607_h512m | price, remains flag |
| wild | p607_thp_cap | price, remains flag |
| wild | p607_b1g_cap | price, remains flag |
| phase | sefer | baseline |
| phase | sefer_control | PASS |
| phase | p606_u256k | price, remains flag |
| phase | mi | within guard |
| phase | p607_b1g | price, remains flag |
| phase | p607_b512m | price, remains flag |
| phase | p607_b256m | price, remains flag |
| phase | p607_h512m | price, remains flag |
| phase | p607_thp_cap | price, remains flag |
| phase | p607_b1g_cap | price, remains flag |
<!-- GENERATED:P607-RES:verdicts END -->

<!-- GENERATED:P607-RES:memory BEGIN -->
### Clean median peak RSS and the memory dual rule (breach iff ratio > 1.10 AND delta > 64 MiB; bytes exact, MiB display only)

| Scenario | Arm | Median bytes | Ratio vs mi | Delta bytes | Delta MiB | Breach |
|---|---|---:|---:|---:|---:|---|
| large_dense | sefer | 2055831552.0 | ratio = 1.055063 | 107292672.0 | 102.322266 | False |
| large_dense | sefer_control | 2055858176.0 | ratio = 1.055077 | 107319296.0 | 102.347656 | False |
| large_dense | p606_u256k | 2175219712.0 | ratio = 1.116334 | 226680832.0 | 216.179688 | True |
| large_dense | mi | 1948538880.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| large_dense | p607_b1g | 2175193088.0 | ratio = 1.116320 | 226654208.0 | 216.154297 | True |
| large_dense | p607_b512m | 2105911296.0 | ratio = 1.080764 | 157372416.0 | 150.082031 | False |
| large_dense | p607_b256m | 2089803776.0 | ratio = 1.072498 | 141264896.0 | 134.720703 | False |
| large_dense | p607_h512m | 2153172992.0 | ratio = 1.105019 | 204634112.0 | 195.154297 | True |
| large_dense | p607_thp_cap | 2136197120.0 | ratio = 1.096307 | 187658240.0 | 178.964844 | False |
| large_dense | p607_b1g_cap | 2136160256.0 | ratio = 1.096288 | 187621376.0 | 178.929688 | False |
| large | sefer | 547213312.0 | ratio = 0.408569 | -792127488.0 | -755.431641 | False |
| large | sefer_control | 547201024.0 | ratio = 0.408560 | -792139776.0 | -755.443359 | False |
| large | p606_u256k | 1359765504.0 | ratio = 1.015250 | 20424704.0 | 19.478516 | False |
| large | mi | 1339340800.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| large | p607_b1g | 1359759360.0 | ratio = 1.015245 | 20418560.0 | 19.472656 | False |
| large | p607_b512m | 1309382656.0 | ratio = 0.977632 | -29958144.0 | -28.570312 | False |
| large | p607_b256m | 1220259840.0 | ratio = 0.911090 | -119080960.0 | -113.564453 | False |
| large | p607_h512m | 1342005248.0 | ratio = 1.001989 | 2664448.0 | 2.541016 | False |
| large | p607_thp_cap | 776718336.0 | ratio = 0.579926 | -562622464.0 | -536.558594 | False |
| large | p607_b1g_cap | 776701952.0 | ratio = 0.579914 | -562638848.0 | -536.574219 | False |
| wild | sefer | 119226368.0 | ratio = 0.268267 | -325206016.0 | -310.140625 | False |
| wild | sefer_control | 119232512.0 | ratio = 0.268280 | -325199872.0 | -310.134766 | False |
| wild | p606_u256k | 1165113344.0 | ratio = 2.621576 | 720680960.0 | 687.294922 | True |
| wild | mi | 444432384.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| wild | p607_b1g | 1165195264.0 | ratio = 2.621760 | 720762880.0 | 687.373047 | True |
| wild | p607_b512m | 1165154304.0 | ratio = 2.621668 | 720721920.0 | 687.333984 | True |
| wild | p607_b256m | 1165082624.0 | ratio = 2.621507 | 720650240.0 | 687.265625 | True |
| wild | p607_h512m | 1165101056.0 | ratio = 2.621549 | 720668672.0 | 687.283203 | True |
| wild | p607_thp_cap | 1094230016.0 | ratio = 2.462084 | 649797632.0 | 619.695312 | True |
| wild | p607_b1g_cap | 1094207488.0 | ratio = 2.462034 | 649775104.0 | 619.673828 | True |
| phase | sefer | 310603776.0 | ratio = 0.541691 | -262793216.0 | -250.619141 | False |
| phase | sefer_control | 310671360.0 | ratio = 0.541808 | -262725632.0 | -250.554688 | False |
| phase | p606_u256k | 1041436672.0 | ratio = 1.816258 | 468039680.0 | 446.357422 | True |
| phase | mi | 573396992.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| phase | p607_b1g | 1041403904.0 | ratio = 1.816201 | 468006912.0 | 446.326172 | True |
| phase | p607_b512m | 1041326080.0 | ratio = 1.816065 | 467929088.0 | 446.251953 | True |
| phase | p607_b256m | 1042247680.0 | ratio = 1.817672 | 468850688.0 | 447.130859 | True |
| phase | p607_h512m | 1041463296.0 | ratio = 1.816304 | 468066304.0 | 446.382812 | True |
| phase | p607_thp_cap | 840316928.0 | ratio = 1.465506 | 266919936.0 | 254.554688 | True |
| phase | p607_b1g_cap | 840355840.0 | ratio = 1.465574 | 266958848.0 | 254.591797 | True |
<!-- GENERATED:P607-RES:memory END -->

<!-- GENERATED:P607-RES:decision BEGIN -->
### Decision table (design §8(d) outcomes; large_dense time part; the 'no effect' outcome is decided mechanically against the re-run p606_u256k parity interval of the SAME job)

| Scenario | Arm | Parity upper | Win upper | Memory breach | Decision |
|---|---|---:|---:|---|---|
| large_dense | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large_dense | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large_dense | p606_u256k | 1.1209018374333202 | 0.402587 | True | OUTCOME 3: improvement (upper <= 0.95 vs sefer) without parity -> partial: next lever / kernel_ms analysis; if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic |
| large_dense | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large_dense | p607_b1g | 1.1426456693207383 | 0.410462 | True | OUTCOME 3: improvement (upper <= 0.95 vs sefer) without parity -> partial: next lever / kernel_ms analysis; if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic |
| large_dense | p607_b512m | 1.3059529569230048 | 0.466539 | False | OUTCOME 3: improvement (upper <= 0.95 vs sefer) without parity -> partial: next lever / kernel_ms analysis; if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic |
| large_dense | p607_b256m | 1.869266359401489 | 0.676072 | False | OUTCOME 3: improvement (upper <= 0.95 vs sefer) without parity -> partial: next lever / kernel_ms analysis; if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic |
| large_dense | p607_h512m | 1.1864867353073842 | 0.425836 | True | OUTCOME 3: improvement (upper <= 0.95 vs sefer) without parity -> partial: next lever / kernel_ms analysis; if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic |
| large_dense | p607_thp_cap | 3.0191624705192632 | 1.071356 | False | no parity and no >=5% win vs base on this arm (time part); outside the re-run u256k interval -> the knob moved time |
| large_dense | p607_b1g_cap | 3.2583699644518616 | 1.156852 | False | no parity and no >=5% win vs base on this arm (time part); outside the re-run u256k interval -> the knob moved time |
| large | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p606_u256k | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p607_b1g | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p607_b512m | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p607_b256m | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p607_h512m | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p607_thp_cap | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p607_b1g_cap | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p606_u256k | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| wild | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p607_b1g | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p607_b512m | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p607_b256m | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p607_h512m | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p607_thp_cap | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p607_b1g_cap | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p606_u256k | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p607_b1g | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p607_b512m | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p607_b256m | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p607_h512m | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p607_thp_cap | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p607_b1g_cap | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
<!-- GENERATED:P607-RES:decision END -->

From the GENERATED `decision` block, quoted outcomes per arm on `large_dense`: `p606_u256k`, `p607_b1g`, `p607_b512m`, `p607_b256m`, `p607_h512m` — OUTCOME 3 (improvement ≤ 0.95 vs `sefer` without parity → partial; next lever / kernel_ms analysis; escalate to a fault-path diagnostic if kernel_ms still dominates); `p607_thp_cap`, `p607_b1g_cap` — "no parity and no >=5% win vs base on this arm (time part); outside the re-run u256k interval → the knob moved time". **No arm reaches parity ≤ 1.10 and no arm is a §8(c) winner; nothing approaches a default change.** Per §8(a) the control anchor passed in 4/4 jobs (numerator = jobs whose `sefer_control`/`sefer` CI sits inside [0.98, 1.02], denominator = all 4 jobs), so no re-dispatch was required and no time verdict is UNKNOWN.

## Session rule of the owner

The owner's session rule (time upper ≤ 1.10 vs `mi` AND memory ratio > 1.10 AND delta > 64 MiB vs `mi`) is EXACTLY the preregistered §8(c) winner rule of this design — the table below applies nothing wider than the design, so unlike P608 there is no "not preregistered" extension to flag; the guard-scenario price of each arm is recorded separately (GENERATED `verdicts` + `memory` blocks) per §8(c) and goes into the flag description, never blocking the `large_dense` decision.

<!-- GENERATED:P607-RES:session_rule BEGIN -->
### Owner session rule on large_dense (GENERATED; time parity upper <= 1.10 vs mi AND memory not breached vs mi) — this is EXACTLY the preregistered §8(c) winner rule of the design; NOTHING wider than the design is applied, so no 'not preregistered' extension exists in this report

| Scenario | Arm | Parity upper vs mi | <= 1.10 | Memory ratio vs mi | Memory delta MiB | Memory breach | Winner (parity AND no breach) |
|---|---|---:|---|---:|---:|---|---|
| large_dense | sefer | n/a | n/a | 1.055063 | 102.322266 | False | n/a (baseline / control anchor / reference)
| large_dense | sefer_control | n/a | n/a | 1.055077 | 102.347656 | False | n/a (baseline / control anchor / reference)
| large_dense | p606_u256k | 1.1209018374333202 | NO | 1.116334 | 216.179688 | True | no |
| large_dense | mi | n/a | n/a | 1.000000 | 0.000000 | False | n/a (baseline / control anchor / reference)
| large_dense | p607_b1g | 1.1426456693207383 | NO | 1.116320 | 216.154297 | True | no |
| large_dense | p607_b512m | 1.3059529569230048 | NO | 1.080764 | 150.082031 | False | no |
| large_dense | p607_b256m | 1.869266359401489 | NO | 1.072498 | 134.720703 | False | no |
| large_dense | p607_h512m | 1.1864867353073842 | NO | 1.105019 | 195.154297 | True | no |
| large_dense | p607_thp_cap | 3.0191624705192632 | NO | 1.096307 | 178.964844 | False | no |
| large_dense | p607_b1g_cap | 3.2583699644518616 | NO | 1.096288 | 178.929688 | False | no |
<!-- GENERATED:P607-RES:session_rule END -->

## Frozen-reducer reproduction check

<!-- GENERATED:P607-RES:reducer BEGIN -->
### Frozen-reducer reproduction check (GENERATED; the archived reducer.txt of each job vs a fresh run of the SAME frozen p607_slot_tools.reduce on the archived clean/diag/host members)

- large_dense: archived reducer.txt (225519 bytes) byte-match vs frozen reduce on the archive: MATCH
- large: archived reducer.txt (221955 bytes) byte-match vs frozen reduce on the archive: MATCH
- wild: archived reducer.txt (190063 bytes) byte-match vs frozen reduce on the archive: MATCH
- phase: archived reducer.txt (191397 bytes) byte-match vs frozen reduce on the archive: MATCH
<!-- GENERATED:P607-RES:reducer END -->

## Descriptive observations (from the GENERATED blocks only; observation separated from conclusion)

- **Budget dose–response on `large_dense`** (`time`, `memory`, `decision` blocks): parity upper vs `mi` rises monotonically as the budget shrinks — `p606_u256k` (2 GiB) 1.1209018374333202, `p607_b1g` 1.1426456693207383, `p607_b512m` 1.3059529569230048, `p607_b256m` 1.869266359401489 — while the peak-RSS ratio vs `mi` falls (1.116334 → 1.116320 → 1.080764 → 1.072498). A smaller budget trades time against memory in the measured window; no tested budget reaches parity.
- **Headroom knob** (`p607_h512m`): parity upper 1.1864867353073842 and memory ratio 1.105019 (breach) — neither memory below breach-free nor time improved relative to the u256k base.
- **THP advised-bytes cap arms** (`p607_thp_cap`, `p607_b1g_cap`) on `large_dense`: parity uppers 3.0191624705192632 / 3.2583699644518616 — the knob moved time materially (the frozen reducer's "knob moved time" outcome); on the guards they lower peak RSS vs the u256k-derived budget arms (wild 2.462034/2.462084 vs ~2.62; phase 1.465506/1.465574 vs ~1.82) but stay in breach.
- **Guard scenarios** (`verdicts`, `memory` blocks): every new arm on every guard pays "price, remains flag" on time vs `sefer` and breaches memory vs `mi` on `wild` and `phase`; on `large` no new arm breaches memory, but all pay time (uppers 1.01–3.03). `mi` itself is "price, remains flag" on `large` (slower than `sefer` there) and "within guard" on `wild`/`phase`.
- **Memory dual-rule condition split on `large_dense`** (`memory` block): `p607_b512m`/`p607_b256m`/`p607_thp_cap`/`p607_b1g_cap` clear the ratio condition (≤ 1.10) but all four still exceed the delta condition (> 64 MiB: 150.082031 / 134.720703 / 178.964844 / 178.929688 MiB) — only BOTH conditions together would matter, and none breaches except the three breach=True rows.
- **Control anchors**: all four jobs sit inside [0.98, 1.02] (`oracles` block) — unlike P606 slot 1 (`large`/`wild` UNKNOWN), every time verdict in this run is decided.

## Confounds and limits

- ONE host VM per job, one run, n=20 clean pairs per arm (per-record workload identity (seed, scale, ops, checksum) matched clean-vs-diag by the frozen validator); intervals are wide relative to small true effects. Hosts are never pooled; cross-job comparison is invalid.
- `thp_config` is not emitted by the frozen judge (`enabled.rs` emission list) for the `p606_*`/`p607_*` arms — the requested knob tuple is verified judge-internally (`thp::config_json`, exit 2 fail-closed BEFORE any record) and the digest validates the ABSENCE of the field fail-closed; there is NO external readback of the resolved THP tuple. This is the slot's known, documented deviation (P606 errata E5/E8 carried forward).
- The intervals are the slot's estimator (paired 95% t on same-repetition log ratios, P601 machinery); they are not a claim about any other estimator or host.
- The mechanism behind any time or memory movement is NOT tested in this slot (no diagnostic slot was run; design §10). Diagnostics (`mechanism[...]` reducer lines) are recorded in the archives and are never timing evidence.
- Comparisons with P606 slot-1 numbers are context only — different runs, different hosts, never pooled.

## What is NOT established

- CAUSALITY of any time change (pairing only) and the mechanism behind the remaining gap to `mi`.
- Whether any tested combination would reach parity on a different host class, under THP `always`, or under the installed `#[global_allocator]` chain.
- Whether the guard memory excess of the u256k-derived arms is coverage-geometry-driven (design HC) or something else — arms 5/6 moved guard RSS materially but did not clear the dual rule, and no mechanism slot was run.
- Any default-change claim; the owner rule keeps every lever under a flag.

## Next steps (hypotheses only — no default recommendation)

- HYPOTHESIS (from the §8(d) OUTCOME 3 next step, mechanically printed for five arms): if kernel_ms still dominates the residual gap, the gap is not cache-addressable — escalate to a fault-path diagnostic (new preregistered slot) rather than another cache arm.
- HYPOTHESIS: the budget dose–response (time worsens as memory falls) suggests the trade-off curve has no parity point in the tested range; a wider budget sweep is unlikely to close both axes at once — a different lever family (or accepting a flag) is the realistic path.
- OWNER DECISION: whether any arm's combination is worth naming as a user flag despite never reaching parity (per §8(d), OUTCOME 3 is "partial", not a flag recommendation).
- Any further slot on these arms needs a NEW preregistered question; do not re-run this slot definition (below).

## Do not repeat / revisit trigger

Do NOT re-run the P607 slot as dispatched: it answers its preregistered question (no combination of the tested cache-budget/headroom/THP-cap knobs on the u256k base closes BOTH time and memory on `large_dense`; guards keep their price). Revisit only on a judge/scenario/rule change, a materially different host class, host THP mode `always`, or a NEW preregistered lever family. Do not pool hosts; do not compare across jobs or with P606 numbers.
