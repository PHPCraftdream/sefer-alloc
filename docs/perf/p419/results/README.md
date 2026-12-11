# P419 archived CI evidence

Task #398, phase 1: evidence copied read-only from the seven P419 CI cells listed below. The slot commit is `11a212aac2da092eb70724e5d06e8e1f4ce132b9`; the base `main` commit is `5c58fca1f5f140554dabda7a60a96c4465a9a709`. The source identity is the manual-dispatch small run `48762551961` and guards run `48762560877`. Each scenario directory contains only `raw.jsonl.gz`, `smoke.jsonl.gz`, `raw.jsonl.source.sha256`, `smoke.jsonl.source.sha256`, `bins.sha256`, `build_identity.txt`, `machine.txt`, and `status.txt`. The SHA-256 sidecars hash the decompressed source JSONL bytes; the digest verifies both sidecars against decompressed gzip content before reducing records. The archived gzip payloads decompress to the original source records. No uncompressed JSONL copies are retained in this archive.

Source records contain 12 repetitions per each of four required arms (48 records/job) and four smoke rows/job. The artifacts preserve the capture and build provenance. Not recorded or archived: executable binaries are not included; `p419_summary.md` is excluded and is not a data source; every archived `status.txt` is empty (0 bytes); and no per-launch stdout/stderr or CI log bundle is retained in the evidence inventory. The source worktrees were read only.

| Scenario | Source CI artifact cell |
|---|---|
| grow64 | p419-small-grow64-48762551961 |
| growmix | p419-small-growmix-48762551961 |
| regrow | p419-small-regrow-48762551961 |
| wild | p419-small-wild-48762551961 |
| phase | p419-small-phase-48762551961 |
| large | p419-guard-large-48762560877 |
| vecgrow | p419-guard-vecgrow-48762560877 |

Recompute from this archive with `python -B -I docs/perf/p419/p419_results_digest.py`. The generated summary is `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS_summary.csv`; the digest's generated Markdown table block is stored at `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS_generated.md` and inserted verbatim into the results report.
