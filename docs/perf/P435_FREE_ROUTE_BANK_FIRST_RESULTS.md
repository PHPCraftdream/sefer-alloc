<!-- BEGIN P435 GENERATED: do not edit -->
instrumented A/B, not clean production A/B.

# P435 free-route bank-first — archived instrumented results: instrumented A/B, not clean production A/B

## Provenance

Task #460; archived run `49561542035`. The input evidence was read-only from the supplied run directory; raw evidence is archived under `docs/perf/p435/results/`. Base `main` SHA `728033b99781d6e2513518eba95ac932d5624c99`; slot commit `69a9545b7f465c70d738d74a044822177feb7553` (source tree `b04c17064520a239e6c573bba72f2d2b05edc0f5`), target `x86_64-unknown-linux-gnu`; source status is clean. Rustc: `rustc 1.100.1 (20ddd0171 2026-11-25); binary: rustc; commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf; commit-date: 2026-11-25; host: x86_64-unknown-linux-gnu; release: 1.100.1; LLVM version: 23.1.5`. Cargo: `cargo 1.100.1 (3acc79c0c 2026-11-05)`. Each scenario was run in one hosted job on one host (seven scenarios, each 12 repetitions × 3 arms: OFF, ON, mimalloc). For repetition `rep` (1–12), the seed was `1001 + rep`, scale was 1, and the arm order cycled through all six permutations of the three arms (OFF, ON, mimalloc), repeating the six-order cycle twice. No binaries are retained. Artifacts do not identify the runner model or physical machine; only the Rust compiler host target is available, and that target is not physical-runner identity. The total source evidence of the archive is 897607 bytes; the archive policy is gzip for every member when this total exceeds 200 KiB (stored compression: gzip); each archived manifest records original and stored SHA256/byte sizes. Build order: production + internals + bench-internals; ON differs only by `free-route-bank-first`; mimalloc uses the OFF binary. Companion summary: `docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS_summary.csv`.

## Allocator layer / entry point under test

The tested layer is SeferAlloc through the existing G1 wild-judge path; mimalloc is the reference arm. This report does not establish performance of a process-global allocator composition.

The preregistered slot is instrumented: `bench-internals` lookup diagnostics execute in the measured region. These timing results are not clean production A/B and do not establish production behavior.

| Scenario | Source commit | Tree SHA | Target | OFF binary SHA256 | ON binary SHA256 |
|---|---|---|---|---|---|
| growmix | `69a9545b7f465c70d738d74a044822177feb7553` | `b04c17064520a239e6c573bba72f2d2b05edc0f5` | `x86_64-unknown-linux-gnu` | `740aa0e79c2cab70c13708c5d1e0d8f2e180c27d0d435a79356d97bd15f2bc9f` | `67ec7cf8b2cc9e241255bc9612c0c5ac5e4cbf01d3b1342bbd4d07c6c1fc518f` |
| grow64 | `69a9545b7f465c70d738d74a044822177feb7553` | `b04c17064520a239e6c573bba72f2d2b05edc0f5` | `x86_64-unknown-linux-gnu` | `deecc6855449ba8de8a5581cf8d773d52d6a3e730b80a753b7884df7be120fcf` | `46e587de49c46a701758e3a896f8d3e1211e11343a0bf9cc51e8a0970dc3d617` |
| regrow | `69a9545b7f465c70d738d74a044822177feb7553` | `b04c17064520a239e6c573bba72f2d2b05edc0f5` | `x86_64-unknown-linux-gnu` | `d9992a6aa6f3b897727d17da4afd93158acee64a4ae3f2cc7db9244a3a676c5f` | `cc5b0a867a0997f041d0e8c641383c6d5d14a9184d0022982e60b7ce80529b99` |
| wild | `69a9545b7f465c70d738d74a044822177feb7553` | `b04c17064520a239e6c573bba72f2d2b05edc0f5` | `x86_64-unknown-linux-gnu` | `e06c9466095c79d82071387ba692e7e53f04630f41c0676442f221fde0117180` | `ff23e31e8b47823c1e761c1f337cb9bfe2b42e4dfcac4f357fe686bdb618122d` |
| phase | `69a9545b7f465c70d738d74a044822177feb7553` | `b04c17064520a239e6c573bba72f2d2b05edc0f5` | `x86_64-unknown-linux-gnu` | `a5975745de171e1208065a6e2f5c08bc56cd0060135d2511ddde9edf81f1c571` | `403d6233f4d0b7d6052bac2dbc1b1af4ed5fd42b35c0a801a103a50da0b3c395` |
| grow1k | `69a9545b7f465c70d738d74a044822177feb7553` | `b04c17064520a239e6c573bba72f2d2b05edc0f5` | `x86_64-unknown-linux-gnu` | `94e7905e2096ee766fdc2db20426f0adfe99bb1a03c2463708a67dbc7743ea7d` | `444a1b55143abd7af52ff4cdf1d6b022061131b806eb40ef791e4e235f33c7e7` |
| large | `69a9545b7f465c70d738d74a044822177feb7553` | `b04c17064520a239e6c573bba72f2d2b05edc0f5` | `x86_64-unknown-linux-gnu` | `949759a03e2841caa005e73657090256f5643804965cb37cdaf6cbf10ca5f27a` | `e08868c8ae106e6c7ded5d1c550f356df183bd0ad66d90ae1f187335418c42f4` |

## Preregistered decision rules

GO requires growmix ON/OFF paired 95% CI upper bound < 1.0 and growmix ON/MI upper bound <= 1.10; each other scenario requires ON/OFF upper bound <= 1.05. Memory stop for a scenario requires both `ON median * 10 > OFF median * 11` (strictly >1.10 RSS ratio) and signed `ON median - OFF median > 67108864 bytes` (>64 MiB). Both strict predicates must hold; a single predicate is insufficient.

## Exact results

Ratios are ON/OFF, geometric mean of paired run ratios; intervals are paired log-ratio Student-t 95% CIs. For growmix, ON/MI is also shown. The archived instrumented run shows no bank-first win: growmix ON/OFF is 2.2% slower and regrow is 4.0% slower. The ON/OFF 95% CIs for the other five scenarios pass their preregistered guards and are compatible with noise. These are instrumented-run findings, not production results.

| Scenario | Pairs | ON/OFF GM [95% CI] | ON/MI GM [95% CI] | Time guard | Decision |
|---|---:|---|---|---|---|
| growmix | 12 | 1.022423 [1.016758; 1.028120] | 1.355572 [1.318815; 1.393353] | ON/OFF < 1.0 and ON/MI <= 1.10 | NO-GO |
| grow64 | 12 | 0.959569 [0.905155; 1.017253] | n/a | ON/OFF <= 1.05 | GO |
| regrow | 12 | 1.040374 [1.028146; 1.052748] | n/a | ON/OFF <= 1.05 | NO-GO |
| wild | 12 | 1.002539 [0.978140; 1.027546] | n/a | ON/OFF <= 1.05 | GO |
| phase | 12 | 1.006064 [0.994907; 1.017346] | n/a | ON/OFF <= 1.05 | GO |
| grow1k | 12 | 1.004512 [0.988243; 1.021048] | n/a | ON/OFF <= 1.05 | GO |
| large | 12 | 0.993486 [0.984892; 1.002154] | n/a | ON/OFF <= 1.05 | GO |

## Peak RSS

Exact median peak RSS bytes; memory-stop flag is the preregistered criterion.

| Scenario | OFF median peak RSS (bytes) | ON median peak RSS (bytes) | ON/OFF ratio | Signed delta (MiB) | Memory stop | ON/OFF > 1.10? | Signed delta > 64 MiB (67,108,864 bytes)? |
|---|---:|---:|---:|---:|---|---|---|
| growmix | 1369389056 | 1369462784 | 1.000054 | +0.070 | false | `False` | `False` |
| grow64 | 1367300096 | 1367291904 | 0.999994 | -0.008 | false | `False` | `False` |
| regrow | 693092352 | 693100544 | 1.000012 | +0.008 | false | `False` | `False` |
| wild | 126742528 | 126703616 | 0.999693 | -0.037 | false | `False` | `False` |
| phase | 331409408 | 331476992 | 1.000204 | +0.064 | false | `False` | `False` |
| grow1k | 1173739520 | 1173727232 | 0.999990 | -0.012 | false | `False` | `False` |
| large | 559081472 | 559159296 | 1.000139 | +0.074 | false | `False` | `False` |

## Bank-first activation

| Scenario | ON bank probe attempts | Conservative first-hit lower bound | Lower-bound fraction |
|---|---:|---:|---:|
| growmix | 17457762 | 15274091 | 0.874917 |
| grow64 | 3565 | 3011 | 0.844600 |
| regrow | 3515592 | 3515592 | 1.000000 |
| wild | 44819235 | 44078884 | 0.983481 |
| phase | 4052833 | 4019078 | 0.991671 |
| grow1k | 10034 | 9259 | 0.922763 |
| large | 10636 | 10636 | 1.000000 |

## Exact conclusion

The measured failures are growmix (ON/OFF upper bound 1.028120 is not <1.0; ON/MI upper 1.393353 >1.10) and regrow (ON/OFF upper 1.052748 >1.05). Both memory-stop predicates are false in every scenario. No cause is identified. This instrumented growmix ON/MI value of 1.355572 cannot be compared directly with P470's production value of about 1.17: the build and host differ. This is not clean production A/B and does not transfer to production. The cause of the gap versus mimalloc has not been established.

Production `aggregate` verdict: **NO-GO**.

## Interpretation and limits

The archive establishes these instrumented paired measurements only. `bank_chance` counts probe entries; the conservative activation calculation subtracts possible unrelated bank diagnostic hits and is not an accepted-free count. RSS medians are descriptive and memory-stop follows the preregistered conjunction. Instrumentation may affect timed cost; no clean production timing, production suitability, code-generation identity, safety conclusion, default change, or merge recommendation follows. The feature remains opt-in/default-off.

## Reproduction

Use Python standard library only. `python -B -I docs/perf/p435/p435_results_digest.py --selftest`; `--print` prints the generated report; `--check-report docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md` verifies report and CSV. Writing output requires explicit `--write`. Each scenario manifest hashes every archived source member and enforces exact inventory and safe paths.
<!-- END P435 GENERATED -->
