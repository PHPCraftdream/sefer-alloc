# P601 fixture: real CI run 49908764115 (large_dense), rep 1 per arm

`p601_run_49908764115_large_dense.jsonl` holds 16 verbatim lines from the first
real P601 CI run: for each of the 8 P601 arms the rep-1 record of the clean
series and the rep-1 record of the diag series. Lines are copied byte-for-byte
(no re-serialization) and therefore include the injected `rep`/`slot_arm`/`host`
identity fields exactly as the run produced them.

Known divergence: the judge of that run dropped the `thp_config` object from
`sefer_thp2_cache2g` and `sefer_thp2_cache2g_prefix` records (judge bug, fixed
in Rust separately). Their remaining fields — including the diagnostic root
`thp_advised_bytes_delta` — remain real run data. Because the true per-record
THP advised/charged deltas of the affected arms were never captured (except the
diag advised delta via the root field), these two arms are FORMAT evidence for
the fixed judge's output shape only, NOT mechanism evidence for run
49908764115, until the run is re-shot (owner decides).
