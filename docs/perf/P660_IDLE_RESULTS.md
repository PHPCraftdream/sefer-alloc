# Idle retention, pilot results (task #660)

Verdict: **DEFER**. Pilot on hosted runners, non-promotable by the plan; no
default changed. Plan: [P660_IDLE_RETENTION.md](P660_IDLE_RETENTION.md).
Activation: ok.

At 16 workers on Linux a full trim returns about 3.6 GiB of RSS and a bounded
trim about 1.0 GiB, but the first burst after idle is 6 to 9 times (full) and
2.8 to 4.2 times (bounded) slower. The wake gate (at most 1.05 in every cell)
fails on every Linux cell. Whole rounds, sleep included, stay within 1.04.
Windows passes the bounded gate in most cells and the full gate rarely.

- Run `52028998878` (fork), commit `038d9369180e6262357800326f018cc9f199f5b7`,
  three Linux and three Windows runners.
- Tables: [P660_IDLE_tables.md](P660_IDLE_tables.md); CSV:
  [P660_IDLE_summary.csv](P660_IDLE_summary.csv).
- Raw: [_raw_p660_idle.log.gz](_raw_p660_idle.log.gz). Reproduce: decompress,
  then `node scripts/p660_idle.mjs --raw <log> --csv
  docs/perf/P660_IDLE_summary.csv --tables docs/perf/P660_IDLE_tables.md
  --check`.
