# P606 slot 1 results (thin shim)

This file exists because the frozen digest `docs/perf/p606/p606_s1_digest.py` points its REPORT constant here. The CANONICAL full report - scope, identity, honest attempts record, preregistered outcome prose, confounds, errata - is `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS.md`; read that. The companion CSV is `docs/perf/P606_SLOT1_RESULTS_summary.csv` (byte-identical mirror: `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS_summary.csv`); archives in `docs/perf/p606/results/`. The six GENERATED blocks below are byte-identical to those in the canonical report.

<!-- GENERATED:P606-S1:identity BEGIN -->
- Data source: archived slot archives in docs/perf/p606/results (sha256 verified vs manifest)
- Arm list (design §7.1 WITH the P601-machinery sefer_control anchor — reported design gap): sefer, sefer_control, sefer_stack_b, mi, p606_u2, p606_u1m, p606_u256k, p606_p256k
- clean n=20, diag n=5; paired 95% t intervals on same-repetition log ratios (P601 machinery, one implementation); diagnostic wall time NEVER used.
- Frozen rules (p606_digest_rules.py, preregistered before data): parity upper <= 1.10; dense-win upper <= 0.95; guard upper <= 1.00 else 'price, remains flag'; control window [0.98, 1.02] else UNKNOWN; memory breach = ratio > 1.10 AND delta > 64 MiB (both parts).
- Mechanism (rule c) and H1 (rule d) are SLOT 2; only outcomes 1-3 and the 4/5 time-part decision strings are computed here.
<!-- GENERATED:P606-S1:identity END -->

<!-- GENERATED:P606-S1:time BEGIN -->
### Paired time ratios vs sefer (geomean ratio; interval = two-sided 95% t on paired log ratios, n=20, df=19)

| Scenario | Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---|---:|---:|---:|---|---|
| large_dense | sefer | 49740.360 | 49740.360 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| large_dense | sefer_control | 49435.420 | 49740.360 | ratio = 0.999445 | [0.995778, 1.003125] | PASS |
| large_dense | sefer_stack_b | 40691.345 | 49740.360 | ratio = 0.835873 | [0.822782, 0.849173] | win >=5% |
| large_dense | mi | 30723.551 | 49740.360 | ratio = 0.617051 | [0.604635, 0.629723] | win >=5% |
| large_dense | p606_u2 | 37551.070 | 49740.360 | ratio = 0.762489 | [0.751930, 0.773195] | win >=5% |
| large_dense | p606_u1m | 36120.945 | 49740.360 | ratio = 0.736054 | [0.724647, 0.747641] | win >=5% |
| large_dense | p606_u256k | 33823.443 | 49740.360 | ratio = 0.693418 | [0.682507, 0.704503] | win >=5% |
| large_dense | p606_p256k | 42567.439 | 49740.360 | ratio = 0.862021 | [0.850281, 0.873924] | win >=5% |
| large | sefer | 3381.768 | 3381.768 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| large | sefer_control | 3424.626 | 3381.768 | ratio = 1.016888 | [0.983447, 1.051466] | UNKNOWN |
| large | sefer_stack_b | 11751.603 | 3381.768 | ratio = 3.449278 | [3.312284, 3.591937] | UNKNOWN |
| large | mi | 5259.505 | 3381.768 | ratio = 1.520164 | [1.466093, 1.576229] | UNKNOWN |
| large | p606_u2 | 4428.517 | 3381.768 | ratio = 1.306366 | [1.269871, 1.343909] | UNKNOWN |
| large | p606_u1m | 4624.983 | 3381.768 | ratio = 1.396398 | [1.352214, 1.442025] | UNKNOWN |
| large | p606_u256k | 5084.624 | 3381.768 | ratio = 1.531362 | [1.486101, 1.578000] | UNKNOWN |
| large | p606_p256k | 3326.700 | 3381.768 | ratio = 0.981362 | [0.961418, 1.001719] | UNKNOWN |
| wild | sefer | 23.998 | 23.998 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| wild | sefer_control | 24.299 | 23.998 | ratio = 1.005784 | [0.986494, 1.025451] | UNKNOWN |
| wild | sefer_stack_b | 32.614 | 23.998 | ratio = 1.357547 | [1.329303, 1.386391] | UNKNOWN |
| wild | mi | 19.709 | 23.998 | ratio = 0.816091 | [0.803337, 0.829049] | UNKNOWN |
| wild | p606_u2 | 23.828 | 23.998 | ratio = 0.986787 | [0.970702, 1.003139] | UNKNOWN |
| wild | p606_u1m | 24.975 | 23.998 | ratio = 1.033352 | [1.015726, 1.051284] | UNKNOWN |
| wild | p606_u256k | 29.159 | 23.998 | ratio = 1.209671 | [1.190059, 1.229607] | UNKNOWN |
| wild | p606_p256k | 23.817 | 23.998 | ratio = 0.989930 | [0.973043, 1.007111] | UNKNOWN |
| phase | sefer | 16.437 | 16.437 | ratio = 1.000000 | [1.000000, 1.000000] | baseline |
| phase | sefer_control | 16.355 | 16.437 | ratio = 0.999903 | [0.982980, 1.017117] | PASS |
| phase | sefer_stack_b | 19.422 | 16.437 | ratio = 1.182406 | [1.168640, 1.196335] | price, remains flag |
| phase | mi | 15.837 | 16.437 | ratio = 0.961936 | [0.952116, 0.971857] | within guard |
| phase | p606_u2 | 16.380 | 16.437 | ratio = 0.996719 | [0.982744, 1.010893] | price, remains flag |
| phase | p606_u1m | 16.345 | 16.437 | ratio = 0.992814 | [0.985568, 1.000114] | price, remains flag |
| phase | p606_u256k | 21.625 | 16.437 | ratio = 1.313595 | [1.300395, 1.326929] | price, remains flag |
| phase | p606_p256k | 16.298 | 16.437 | ratio = 0.990598 | [0.983796, 0.997448] | within guard |
<!-- GENERATED:P606-S1:time END -->

<!-- GENERATED:P606-S1:verdicts BEGIN -->
### Preregistered verdicts (frozen rules)

| Scenario | Arm | Verdict |
|---|---|---|
| large_dense | sefer | baseline |
| large_dense | sefer_control | PASS |
| large_dense | sefer_stack_b | win >=5% |
| large_dense | mi | win >=5% |
| large_dense | p606_u2 | win >=5% |
| large_dense | p606_u1m | win >=5% |
| large_dense | p606_u256k | win >=5% |
| large_dense | p606_p256k | win >=5% |
| large | sefer | baseline |
| large | sefer_control | UNKNOWN |
| large | sefer_stack_b | UNKNOWN |
| large | mi | UNKNOWN |
| large | p606_u2 | UNKNOWN |
| large | p606_u1m | UNKNOWN |
| large | p606_u256k | UNKNOWN |
| large | p606_p256k | UNKNOWN |
| wild | sefer | baseline |
| wild | sefer_control | UNKNOWN |
| wild | sefer_stack_b | UNKNOWN |
| wild | mi | UNKNOWN |
| wild | p606_u2 | UNKNOWN |
| wild | p606_u1m | UNKNOWN |
| wild | p606_u256k | UNKNOWN |
| wild | p606_p256k | UNKNOWN |
| phase | sefer | baseline |
| phase | sefer_control | PASS |
| phase | sefer_stack_b | price, remains flag |
| phase | mi | within guard |
| phase | p606_u2 | price, remains flag |
| phase | p606_u1m | price, remains flag |
| phase | p606_u256k | price, remains flag |
| phase | p606_p256k | within guard |
<!-- GENERATED:P606-S1:verdicts END -->

<!-- GENERATED:P606-S1:memory BEGIN -->
### Clean median peak RSS and the memory dual rule (breach iff ratio > 1.10 AND delta > 64 MiB; bytes exact, MiB display only)

| Scenario | Arm | Median bytes | Ratio vs mi | Delta bytes | Delta MiB | Breach |
|---|---|---:|---:|---:|---:|---|
| large_dense | sefer | 2055931904.0 | ratio = 1.055114 | 107390976.0 | 102.416016 | False |
| large_dense | sefer_control | 2056044544.0 | ratio = 1.055171 | 107503616.0 | 102.523438 | False |
| large_dense | sefer_stack_b | 2098063360.0 | ratio = 1.076736 | 149522432.0 | 142.595703 | False |
| large_dense | mi | 1948540928.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| large_dense | p606_u2 | 2139934720.0 | ratio = 1.098224 | 191393792.0 | 182.527344 | False |
| large_dense | p606_u1m | 2153674752.0 | ratio = 1.105276 | 205133824.0 | 195.630859 | True |
| large_dense | p606_u256k | 2175279104.0 | ratio = 1.116363 | 226738176.0 | 216.234375 | True |
| large_dense | p606_p256k | 2098057216.0 | ratio = 1.076732 | 149516288.0 | 142.589844 | False |
| large | sefer | 547172352.0 | ratio = 0.408561 | -792094720.0 | -755.400391 | False |
| large | sefer_control | 547155968.0 | ratio = 0.408549 | -792111104.0 | -755.416016 | False |
| large | sefer_stack_b | 1690996736.0 | ratio = 1.262628 | 351729664.0 | 335.435547 | True |
| large | mi | 1339267072.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| large | p606_u2 | 1077147648.0 | ratio = 0.804281 | -262119424.0 | -249.976562 | False |
| large | p606_u1m | 1175449600.0 | ratio = 0.877681 | -163817472.0 | -156.228516 | False |
| large | p606_u256k | 1359718400.0 | ratio = 1.015271 | 20451328.0 | 19.503906 | False |
| large | p606_p256k | 707260416.0 | ratio = 0.528095 | -632006656.0 | -602.728516 | False |
| wild | sefer | 119181312.0 | ratio = 0.268166 | -325249024.0 | -310.181641 | False |
| wild | sefer_control | 119197696.0 | ratio = 0.268203 | -325232640.0 | -310.166016 | False |
| wild | sefer_stack_b | 365531136.0 | ratio = 0.822471 | -78899200.0 | -75.244141 | False |
| wild | mi | 444430336.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| wild | p606_u2 | 240521216.0 | ratio = 0.541190 | -203909120.0 | -194.462891 | False |
| wild | p606_u1m | 356974592.0 | ratio = 0.803218 | -87455744.0 | -83.404297 | False |
| wild | p606_u256k | 1165133824.0 | ratio = 2.621634 | 720703488.0 | 687.316406 | True |
| wild | p606_p256k | 179906560.0 | ratio = 0.404803 | -264523776.0 | -252.269531 | False |
| phase | sefer | 310607872.0 | ratio = 0.541800 | -262680576.0 | -250.511719 | False |
| phase | sefer_control | 310609920.0 | ratio = 0.541804 | -262678528.0 | -250.509766 | False |
| phase | sefer_stack_b | 491524096.0 | ratio = 0.857377 | -81764352.0 | -77.976562 | False |
| phase | mi | 573288448.0 | ratio = 1.000000 | 0.0 | 0.000000 | False |
| phase | p606_u2 | 310571008.0 | ratio = 0.541736 | -262717440.0 | -250.546875 | False |
| phase | p606_u1m | 310571008.0 | ratio = 0.541736 | -262717440.0 | -250.546875 | False |
| phase | p606_u256k | 1041381376.0 | ratio = 1.816505 | 468092928.0 | 446.408203 | True |
| phase | p606_p256k | 310659072.0 | ratio = 0.541890 | -262629376.0 | -250.462891 | False |
<!-- GENERATED:P606-S1:memory END -->

<!-- GENERATED:P606-S1:decision BEGIN -->
### Decision table (design §9 outcomes; time part only)

| Scenario | Arm | Parity upper | Win upper | Memory breach | Decision |
|---|---|---:|---:|---|---|
| large_dense | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large_dense | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large_dense | sefer_stack_b | 1.3745216229140007 | 0.849173 | False | OUTCOME 3: time improves vs base (upper <= 0.95) but no parity -> combine the winning coverage arm with the remaining P601 stack deltas; rerun in a new preregistered slot |
| large_dense | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large_dense | p606_u2 | 1.2522409179432428 | 0.773195 | False | OUTCOME 3: time improves vs base (upper <= 0.95) but no parity -> combine the winning coverage arm with the remaining P601 stack deltas; rerun in a new preregistered slot |
| large_dense | p606_u1m | 1.2109355939890685 | 0.747641 | True | OUTCOME 3: time improves vs base (upper <= 0.95) but no parity -> combine the winning coverage arm with the remaining P601 stack deltas; rerun in a new preregistered slot |
| large_dense | p606_u256k | 1.1427556064440232 | 0.704503 | True | OUTCOME 3: time improves vs base (upper <= 0.95) but no parity -> combine the winning coverage arm with the remaining P601 stack deltas; rerun in a new preregistered slot |
| large_dense | p606_p256k | 1.4166536741489912 | 0.873924 | False | OUTCOME 3: time improves vs base (upper <= 0.95) but no parity -> combine the winning coverage arm with the remaining P601 stack deltas; rerun in a new preregistered slot |
| large | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | sefer_stack_b | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| large | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p606_u2 | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p606_u1m | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p606_u256k | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| large | p606_p256k | n/a | n/a | False | guard scenario only; negative-control decision is large_dense time part + slot 2 |
| wild | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | sefer_stack_b | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p606_u2 | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p606_u1m | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p606_u256k | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| wild | p606_p256k | n/a | n/a | False | guard scenario only; negative-control decision is large_dense time part + slot 2 |
| phase | sefer | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | sefer_control | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | sefer_stack_b | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | mi | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p606_u2 | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p606_u1m | n/a | n/a | False | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p606_u256k | n/a | n/a | True | n/a (guard scenario / baseline / reference / control anchor) |
| phase | p606_p256k | n/a | n/a | False | guard scenario only; negative-control decision is large_dense time part + slot 2 |
<!-- GENERATED:P606-S1:decision END -->

<!-- GENERATED:P606-S1:oracles BEGIN -->
### Oracles (diagnostic records only; never timing evidence)

- large_dense cache retention: rep1/sefer_stack_b=ACTIVE, rep2/sefer_stack_b=ACTIVE, rep3/sefer_stack_b=ACTIVE, rep4/sefer_stack_b=ACTIVE, rep5/sefer_stack_b=ACTIVE
- large cache retention: rep1/sefer_stack_b=ACTIVE, rep2/sefer_stack_b=ACTIVE, rep3/sefer_stack_b=ACTIVE, rep4/sefer_stack_b=ACTIVE, rep5/sefer_stack_b=ACTIVE
- wild cache retention: rep1/sefer_stack_b=ACTIVE, rep2/sefer_stack_b=ACTIVE, rep3/sefer_stack_b=ACTIVE, rep4/sefer_stack_b=ACTIVE, rep5/sefer_stack_b=ACTIVE
- phase cache retention: rep1/sefer_stack_b=ACTIVE, rep2/sefer_stack_b=ACTIVE, rep3/sefer_stack_b=ACTIVE, rep4/sefer_stack_b=ACTIVE, rep5/sefer_stack_b=ACTIVE
- phase phase thp_advised_bytes_delta (p606_* arms; DESCRIPTIVE only — no threshold, no prediction for u2/u1m): rep1/p606_p256k=0, rep1/p606_u1m=0, rep1/p606_u2=0, rep1/p606_u256k=3179282432, rep2/p606_p256k=0, rep2/p606_u1m=0, rep2/p606_u2=0, rep2/p606_u256k=3254779904, rep3/p606_p256k=0, rep3/p606_u1m=0, rep3/p606_u2=0, rep3/p606_u256k=3254779904, rep4/p606_p256k=0, rep4/p606_u1m=0, rep4/p606_u2=0, rep4/p606_u256k=3250585600, rep5/p606_p256k=0, rep5/p606_u1m=0, rep5/p606_u2=0, rep5/p606_u256k=3250585600
<!-- GENERATED:P606-S1:oracles END -->
