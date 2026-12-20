# P607 slot fixtures — FIXTURE, NOT DATA

These files are synthetic/selftest inputs for `docs/perf/p607/p607_slot_tools.py`
(`--selftest`) and `docs/perf/p607/p607_fixture.py`. They NEVER enter reports
and are never cited as measurements (the P606 fixture discipline).

- `p607_from_p606_slot1_records_large_dense.jsonl` — REAL run-49908764115
  large_dense records (relabeled by P606; `docs/perf/p606/fixtures_s1/`)
  under the P607 arms per the P604 relabel discipline: `sefer`,
  `sefer_control`, `mi` verbatim; `p606_u256k` verbatim (the re-run arm);
  the six `p607_*` arms cloned from the real `p606_u256k` records with only
  the arm identity changed. Real record shape: NO `p600_stack`, NO
  `thp_config`, P429 levers OFF, no external `large_cache_config` on the
  u256k-derived arms (P606 errata E5/E8 carry forward; config verified
  judge-internally).
- `pass.jsonl` — synthetic §8(e) pass control: `sefer_control`/`sefer`
  ratio 1.00, arm/`mi` parity ratio 1.05, memory delta +10 MiB
  (ratio <= 1.10 AND delta < 64 MiB -> NO breach) -> parity PASS, no breach,
  decision OUTCOME 1 on every p607 arm.
- `fail.jsonl` — synthetic §8(e) fail control: `sefer_control`/`sefer`
  ratio 1.03 (outside [0.98, 1.02]), parity ratio 1.15, memory ratio 1.15
  (+~292 MiB) -> timing UNKNOWN on every dense verdict + memory breach True.
- `void.jsonl` — the pass grid with a PRESENT `thp_config` injected on a
  `p607_*` diag record: the frozen judge (enabled.rs emission list) cannot
  emit that field, so validation/reduce must fail closed (VOID).

Each file stores only the 20 rep-1 templates (10 arms x clean/diag; the
series is re-derivable from the diag-only `p429_activation` field). The
selftest expands them into the full 20x10 clean / 5x10 diag ABBA matrices
with a small deterministic multiplicative noise (paired CI non-degenerate)
and runs them through the SAME production validate -> reduce path the slot
uses. Thresholds proven reachable AND rejectable on both sides (P603 lesson).
