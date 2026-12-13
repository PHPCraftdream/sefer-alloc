# P426 slot results intake (runs 49034564215 / 49034347935)

## Confirmed run/source identity (from artifact files only)

- Recorded run: **49034564215** (artifact directory `.rush/p426m/49034564215/`).
  Both `machine.txt` files state `git HEAD: 66c2e30bb898a940d3840c2c957f85e275ec9ada`
  (slot commit) and scenarios `growmix` / `grow64` with toggles
  `*callgrind_free_growmix_interval*` / `*callgrind_free_grow64_interval*`.
- Failed/cancelled run: **49034347935** (per task record; no artifacts for it
  exist in the ingested source set — nothing here is derived from it).
- Base commit: **76b4defbefa06b7aad89d19ad6cf9cb46922e097** (per task record).
- Runner identity (from `machine.txt`, both scenarios): host `runnervm5g69j`,
  rustc 1.100.1 (20ddd0171 2026-11-25), valgrind-3.26.0, AMD EPYC 7763
  64-Core Processor (4 logical cores), MemTotal ~16366632/16366624 kB,
  THP `always [madvise] never`, identical Cargo.lock SHA-256
  `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`.
- `bin.sha256` records the measured slot binaries (not copied here):
  growmix `vj-clean` `2f5a28d5...`, `vj-diag` `11c81064...`;
  grow64 `vj-clean` `e935506f...`, `vj-diag` `6fc98fba...`.

## Layout

```
results/
  README.md
  growmix/
    manifest.sha256                  # SHA-256 audit for this scenario
    callgrind_growmix_{sefer,mi}_rep{1,2}.out   (verbatim copies)
    smoke_callgrind_{sefer,mi}.out              (verbatim copies)
    judge_growmix_{sefer,mi}_rep{1,2}.json      (verbatim copies)
    machine.txt, bin.sha256, diag_order.txt, marker_symbols.txt (verbatim copies)
    rec_clean_pack.jsonl.gz          # 40 rec_clean_*.json records
    raw_clean_pack.jsonl.gz          # 40 raw_clean_*.txt records
    raw_diag_pack.jsonl.gz           #  4 raw_diag_*.txt records
    raw_smoke_pack.jsonl.gz          #  4 raw_smoke_*.txt records
    valgrind_pack.jsonl.gz           #  4 valgrind_*.log records
    smoke_valgrind_pack.jsonl.gz     #  2 smoke_valgrind_*.log records
  grow64/
    (same structure; grow64-scenario filenames)
```

Each JSONL line is one record:
`{"source": "<original basename>", "sha256": "<sha256 of original bytes>",
"content_b64": "<exact original file content, base64>"}`.
The gzip payloads are deterministic (`mtime=0`, no filename field).

## Not source-of-numbers

`digest.txt` and `reduce_clean.txt` in the source directories are CI-side
digest/reduce **output**, not source artifacts; they were **not** ingested.
The slot binaries `vj-clean` / `vj-diag` were likewise not requested and not
copied (their hashes are recorded in the copied `bin.sha256` files).

## Hash audit method

- Every ingested original (14 verbatim copies + 94 packaged files per
  scenario) was hashed with SHA-256 before packaging; results are in
  `manifest.sha256` per scenario.
- Verbatim copies: destination file SHA-256 compared with source file
  SHA-256 — all matched.
- Packaged files: each gzip payload was decompressed, the decoded JSONL
  re-parsed, and `base64decode(content_b64)` byte-compared with the original
  source bytes; each record's `sha256` field was recomputed from the original
  bytes — all matched (script assertion, no mismatches).

## Line limit and verbatim files

The 1000-line limit of the repository structure rules applies to code files
(`.rs .mjs .js .py .sh` outside `docs/`). The verbatim artifacts here
(`*.out`, `*.json`, `*.txt`, the packs) are measurement evidence, not code:
their bytes are the evidence, so they are never split, wrapped or edited to
fit a line limit, and the hash sidecars pin them byte for byte.

## Privacy findings (machine.txt)

Both `machine.txt` files contain **no** machine-specific absolute paths and
**no** user names. The only host-related item is the GitHub-hosted-runner
hostname `runnervm5g69j`, which is ephemeral CI naming. Raw copies were
left unmodified.

Unlike `machine.txt`, the raw Callgrind `.out` profiles themselves do contain
absolute Linux object-name paths inside their original profile records
(e.g. as recorded target object names). These files are retained
byte-for-byte per the verbatim artifact requirement, so such paths remain in
the raw profiles. The digest/report generator redacts display labels to
basenames, and the generated report does not reproduce these paths.

These absolute paths are Linux paths of the ephemeral GitHub-hosted CI
runner that produced the profiles, not paths of any developer machine. They
are kept verbatim on purpose: rewriting them would change the profile bytes
and break the sidecar hashes and the provenance of the measured binaries.
