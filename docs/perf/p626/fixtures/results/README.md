# P626 synthetic results package -- NOT measured data

This directory is a packed P626 results package built by
`docs/perf/p626/p626_slot_fixtures.py gen-results` from 14 SYNTHETIC jobs
(`p626_slot_tools.synthetic_job`): `manifest.sha256.json` plus one
deterministic tar.gz archive per dispatch job. Everything here is synthetic
NOT data and must never be cited as a measurement; see
`SYNTHETIC_NOT_DATA.txt`.

Each job exercises one branch of the preregistered cell rules:

- runs 90000000001-90000000004 (class `AMD EPYC 9V74 80-Core Processor`):
  three all-green `pass` jobs selected for every cell, then a `breach` job
  (growmix time FAIL, grow64 memory breach) that lands in the descriptive
  rows without changing the PASS verdicts.
- runs 90000000005-90000000008 (class `Intel(R) Xeon(R) 6975P-C`): the
  first three include a `breach` job, so the growmix time and grow64 memory
  cells FAIL; the 4th `pass` job is descriptive only.
- runs 90000000009-90000000011 (class `AMD EPYC 7763 64-Core Processor`):
  an `anchor_one` job whose regrow control anchor is outside the window
  (invalidating that scenario's time axis only), plus two `pass` jobs, so
  the regrow time cell stays `insufficient data` while all other cells PASS.
- runs 90000000012-90000000013 (class `AMD EPYC 9V45 96-Core Processor`,
  the optional class): two `pass` jobs, below N_MIN, so every cell is
  `insufficient data`.
- run 90000000014 (class `Intel(R) Xeon(R) 6973P-C`): a `void_payload` job
  whose raw.jsonl fails the O3 compact payload-start oracle; the digest
  reports it as VOID.

`manifest.sha256.json` is exactly the output of
`p626_pack_results.build_package`; `p626_results_digest.py --selftest`
loads this package and asserts the derived verdicts above.
