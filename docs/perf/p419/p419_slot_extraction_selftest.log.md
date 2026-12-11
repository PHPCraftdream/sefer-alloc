# P419 extraction self-test transcript (no measurements; saved real records only)
# date: 2026-12-10, worktree: p420-carve-first-flag-20261210
# schema: P419 §6 two-binary/four-arm (feature_off sefer / feature_on sefer_carve0 / feature_on sefer_carve1 / feature_on mi)
# source P410 record: rep=None scenario=realloc_x2_warm arm=sefer_rm1 ns_per_op=37058.778 peak_rss=7680000 realloc_wall_ns=818762
# source P381 record: rep=1 scenario=wild arm=sefer_cache2g realloc_counters present: False

## Stage 1: grep -> sed -> jq -> append, real P410 record, rep=7
$ grep -ac "^{" "<TMP_DIR>\one-p410.out"
1
$ grep -a '^{' one-p410.out | sed "s/^{/{\"rep\":7,/" | jq -e '<gate>'   # verdict >/dev/null
[jq gate passed; verdict discarded]
[RECORD appended to raw-p410.jsonl]
[byte-compare vs independent Python derivation: IDENTICAL]
[raw file contains exactly the record, never the jq verdict]

## Stage 2: same pipeline, real P381 record (expect fail-closed rejection)
$ grep -a '^{' one-p381.out | sed ... | jq -e '<gate>'   # verdict >/dev/null   -> rc=1
[jq gate rejected P381 record as expected: ]
[nothing appended — fail closed]

## Stage 3: P419 validator on appended real P410 records relabeled to valid P419 arm pairs (expect FAIL: missing required arm, NOT a count reason)
$ <PYTHON_EXE> -B -I <REPO>\docs\perf\p419\p419_slot_validator.py <TMP_DIR>\one-relabeled.jsonl wild small 1
[stderr] p419 validation: missing required arm: rep=1 binary_mode=feature_on arm=sefer_carve0
[correctly failed closed with the MISSING REQUIRED ARM reason (feature_on sefer_carve0 / sefer_carve1 never arrive) — not a count reason]

## Stage 4: P419 validator + reducer on a DERIVED two-binary/four-arm fixture (real P410 record relabeled; carve block + readback derived, NOT measured)
$ <PYTHON_EXE> -B -I <REPO>\docs\perf\p419\p419_slot_validator.py <TMP_DIR>\raw-p419-derived.jsonl wild small 12
validation ok: 48 records, kind=small scenario=wild, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed
$ <PYTHON_EXE> -B -I <REPO>\docs\perf\p419\p419_slot_reducer.py <TMP_DIR>\raw-p419-derived.jsonl <TMP_DIR>\p419_summary.md wild
# P419 job summary: scenario `wild` (12 paired repetitions, four required arms (sefer[feature_off], sefer_carve0[feature_on], sefer_carve1[feature_on], mi[feature_on]) rotated on one host, two binaries, instrumented bench-internals builds)

Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 11, tcrit = 2.200985). Times include bench-internals instrumentation overhead; not uninstrumented performance. The reducer prints numbers and flags only; the decision is the owner's.

| ratio | point (95% interval) | criterion flag |
|---|---|---|
| sefer_carve1[feature_on]/sefer[feature_off] | 1.0000 [1.0000; 1.0000] | primary candidate vs feature-off baseline — not claimable (growth needs entire interval < 1 AND control interval including 1) |
| sefer_carve1[feature_on]/sefer_carve0[feature_on] | 1.0000 [1.0000; 1.0000] | feature-on internal A/B (flag alone, same binary) |
| sefer_carve0[feature_on]/sefer[feature_off] | 1.0000 [1.0000; 1.0000] | explicit false arm vs feature-off baseline |
| sefer_carve1[feature_on]/mi[feature_on] | 1.0000 [1.0000; 1.0000] | context |
| sefer[feature_off]/mi[feature_on] | 1.0000 [1.0000; 1.0000] | control |

| arm | median peak RSS (MiB) | RSS ratio vs sefer[feature_off] | RSS delta vs sefer[feature_off] (MiB) | breach (ratio>1.10 AND delta>64 MiB) |
|---|---:|---:|---:|---|
| sefer[feature_off] | 7.3 | 1.0000 | 0.0 | no |
| sefer_carve0[feature_on] | 7.3 | 1.0000 | 0.0 | no |
| sefer_carve1[feature_on] | 7.3 | 1.0000 | 0.0 | no |
| mi[feature_on] | 7.3 | 1.0000 | 0.0 | no |

Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB, both required); a timing win with a breach is escalated to the owner with these numbers, not a GO. Activation evidence: every sefer_carve1[feature_on] small-scenario record passed the carve_first_blocks_before_first_discovery > 0 oracle at validation, and every record's requested/resolved carve_first readback was consistent (n/a nulls on the feature-off binary and mi).

## Stage 5: activation oracle negative (blocks delta 0 on small scenario)
$ <PYTHON_EXE> -B -I <REPO>\docs\perf\p419\p419_slot_validator.py <TMP_DIR>\raw-p419-zeroblocks.jsonl wild small 12
[stderr] p419 validation: rep=1: sefer_carve1 activation oracle: carve_first_blocks_before_first_discovery must be > 0 on scenario wild, got 0
[correctly failed closed on zero carve_first_blocks_before_first_discovery]

## Stage 6: requested/resolved readback mismatch (sefer_carve1 requested true, resolved false)
$ <PYTHON_EXE> -B -I <REPO>\docs\perf\p419\p419_slot_validator.py <TMP_DIR>\raw-p419-mismatch.jsonl wild small 12
[stderr] p419 validation: rep=1 arm=sefer_carve1: carve_first_requested/resolved must both be True on the feature_on binary, got requested=True resolved=False
[correctly failed closed on requested/resolved mismatch]

## Stage 7: wrong build identity (sefer_carve0 record claims binary_mode=feature_off)
$ <PYTHON_EXE> -B -I <REPO>\docs\perf\p419\p419_slot_validator.py <TMP_DIR>\raw-p419-wrongmode.jsonl wild small 12
[stderr] p419 validation: rep=1: (binary_mode, arm) pair ('feature_off', 'sefer_carve0') is not a required P419 arm; required arms are [('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')]
[correctly failed closed on the wrong binary_mode/arm pair]

## Stage 8: checksum mismatch across the four required arms (rep 1 mi carries a divergent checksum)
$ <PYTHON_EXE> -B -I <REPO>\docs\perf\p419\p419_slot_validator.py <TMP_DIR>\raw-p419-badchecksum.jsonl wild small 12
[stderr] p419 validation: rep=1: checksum must be identical across all four required arms, got ["'128-divergent'", '128']
[correctly failed closed on the cross-arm checksum mismatch for rep=1]

SELFTEST PASS
