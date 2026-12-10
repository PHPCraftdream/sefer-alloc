# P410 capture-pipeline fixture (`one.out`)

Status: the P410 knob and judge arm are implemented (task #410) but the slot
has never been dispatched — no P410 measurement exists; this fixture only
demonstrates the corrected capture mechanics.

`one.out` models one judge launch's stdout in the saved one.out style: a
`RESULT ...` line followed by exactly ONE JSON record line. The record is a
verbatim committed P405 record (scenario `realloc_x2_warm`, arm `sefer`,
rep 1, seed 10) copied from `docs/perf/p405/results/realloc_x2_warm/raw.jsonl.gz`
— real measured data, not synthetic.

It demonstrates the corrected capture step for the P410 slot
(`docs/perf/p410/p410_slot.yml`, "Paired rotation" steps):

```sh
OUT=docs/perf/p410/fixture
rep=1

# 1. grep extracts exactly the JSON record line (RESULT lines are not JSON)
# 2. sed injects the rep field into the record text
rec=$(grep -a '^{' "$OUT/one.out" | sed "s/^{/{\"rep\":$rep,/")

# 3. jq VALIDATES; the verdict goes to /dev/null (P405 run-1 defect: the
#    verdict lines `true`/`false` were appended into raw.jsonl instead of
#    the records; run 1's artifacts were superseded)
printf '%s\n' "$rec" \
  | jq -e '(.arm=="sefer") and ((.peak_rss|type)=="number") and .peak_rss>0 and ((.realloc_counters|type)=="object")' >/dev/null

# 4. append THE RECORD ITSELF, never the jq verdict
printf '%s\n' "$rec" >> "$OUT/raw.jsonl"
```

Expected result on this fixture:

- `grep -ac '^{' one.out` → `1` (exactly one JSON object).
- `grep -a '^{' one.out` outputs the full record, NOT a `true`/`false`
  verdict and NOT the `RESULT` line. Sample of the real committed record
  (truncated):

  ```
  {"rep":1,"scenario":"realloc_x2_warm","arm":"sefer","seed":10,"scale":1,"ops":18,"ns_per_op":57881.5,"peak_rss":5586944,...
  ```

  Note the keys are the REAL committed keys: root `ns_per_op` (57881.5) and
  `peak_rss` (5586944) — there is no root `elapsed_ns` — and the timed
  region is `realloc_counters.realloc_wall_ns` inside the counters object.

- The DEFECTIVE form (what must never be written) would produce a bare
  verdict line in the raw file:

  ```
  jq -e -c '...' >> raw.jsonl     # WRONG: raw.jsonl gets `true`/`false`
  ```

  The P405 run-1 defect log (`docs/perf/p405/p405_slot.yml` header) records
  exactly this failure mode.

The record was validated against the committed artifact set as follows
(cargo-free, run once while drafting this fixture; not part of any
measurement):

- Executed demonstration on this fixture (drafting session): `grep -ac '^{'`
  returned `1`; `grep -a '^{' one.out | sed ...` produced the full raw record
  line (not a verdict line), which parsed as JSON with
  `arm=sefer`, `ns_per_op=57881.5`, `peak_rss=5586944`,
  `realloc_counters.realloc_wall_ns=1110673`, and NO `elapsed_ns` root key.
  On the drafting machine `jq` was not installed, so the `jq -e ... >/dev/null`
  validation step was exercised with an equivalent JSON parse+check instead;
  the slot YAML itself uses jq on the Ubuntu runner.

- `docs/perf/p405/results/{realloc_x2_cold,realloc_x2_warm,realloc_x1p25}/raw.jsonl.gz`:
  120 records each, arms exactly `sefer`, `sefer_rm1`, `mi`; no root
  `elapsed_ns` on any record; root `ns_per_op` and `peak_rss` positive
  numbers on every record; `realloc_counters.realloc_wall_ns` a positive
  number for every arm including `mi` (single bench-internals build).
- Sefer-arm deterministic oracle held on the sampled records: x2 cells
  16 calls / 3 in-place / 11 Small + 2 Large ReallocMove moves /
  2,359,232 B / advice attempts null, applicable false; x1p25 cell
  32 calls / 32 Small moves / 384,352 B.
- `docs/perf/p381/results/large/raw.jsonl`: 50 records, labels exactly
  `b,cache512m,cache1g,cache2g,mi`; root `ns_per_op` / `peak_rss` present
  and positive (same root-metric convention).
