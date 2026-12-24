# docs/research — perf research reports index

One line per report. Verdicts are taken from the reports themselves; no new
conclusions are stated here. Task #255 and #258 have no standalone report in
this set (#258's evidence is the P258 artifact set analyzed by the #254
inline audit; its row below points there). The #259 report exists only in a
read-only sibling worktree and is NOT packaged here — this is an unresolved
merge dependency (see the note below the table).

| file | task | one-line verdict |
|---|---|---|
| [253A_grow64_refill_flush_cost.md](253A_grow64_refill_flush_cost.md) | #253A | all savings bounds are extreme upper envelopes (0..12.02, 0..13.76, ≤9.34 Ir/op), no point estimate supportable; caller-edge attribution needs CI follow-up |
| [253B_class_map_metadata_misses.md](253B_class_map_metadata_misses.md) | #253B | state bytes cannot explain any part of the measured production D1/LL gap; removed from the ranked miss mechanisms |
| [253C_flush_segment_lookup.md](253C_flush_segment_lookup.md) | #253C | prototype option 1 (`bank_find` on own-cache miss inside flush) only with break-even hit rate h=36–52% measured first; option 3 rejected |
| [253D_flush_run_bookkeeping.md](253D_flush_run_bookkeeping.md) | #253D | only O1 (`MaybeUninit` zero-init removal, ~0.56 Ir/op gross) is a recommended design; O4 candidate only, O2 deferred, O7/O8 rejected |
| [253E_phase_wild_time_gap.md](253E_phase_wild_time_gap.md) | #253E | the phase/wild wall-clock gap is hardware-dependent — CI runners are AMD EPYC 7763/9V74 or Intel Xeon 6973P-C depending on run |
| [254_inline_codegen_audit.md](254_inline_codegen_audit.md) | #254/#258 | no inline candidate above 1 Ir/op (largest removable bound 0.99 Ir/op); only small levers; sole safe recommendation is the #258 recycled_bases zero-init removal (P258 evidence) |
| [256_class_code_layout_design.md](256_class_code_layout_design.md) | #256 | class-code tile-record report `docs/perf/P259_CLASS_TILE_RECORDS.md` added by the pull request that carries the class-code tile records |
| [257_discovery_scan_design.md](257_discovery_scan_design.md) | #257 | recommended design C3 (bounded stale negative, streak-64): est. ≈20 Ir/op grow64/grow1k, ≈11 growmix, ≈10 regrow; design only, nothing implemented in this report |
| [260_thp_always_notes.md](260_thp_always_notes.md) | #260 | THP `always` regression: reasoned NO-GO conclusion; the mechanism is unproven (no quantitative Large-only rejection) |

## Audit reports of 2026-12-24 (in Russian)

Read-only audits; their findings are tracked through the open-items indexes and
fix tasks, not here.

| file | subject |
|---|---|
| [20261224-093508-known-problems-inventory.md](20261224-093508-known-problems-inventory.md) | inventory of known problems |
| [20261224-094125-audit-globalalloc-hardening-leaks-exhaustion.md](20261224-094125-audit-globalalloc-hardening-leaks-exhaustion.md) | `GlobalAlloc` hardening, leaks, exhaustion |
| [20261224-094301-audit-598-concurrency-deadlocks.md](20261224-094301-audit-598-concurrency-deadlocks.md) | concurrency and deadlocks |
| [20261224-094317-audit-memory-safety-and-arithmetic.md](20261224-094317-audit-memory-safety-and-arithmetic.md) | memory safety and arithmetic |
| [20261224-094442-audit-599-lifecycle-and-oom.md](20261224-094442-audit-599-lifecycle-and-oom.md) | lifecycle and out-of-memory |
| [20261224-094610-sefer-perf-mt-memory-tails-audit.md](20261224-094610-sefer-perf-mt-memory-tails-audit.md) | multi-thread performance, memory, tails |
| [20261224-094619-audit-604-tests-and-model-checks.md](20261224-094619-audit-604-tests-and-model-checks.md) | tests and model checks |
| [20261224-094646-audit-features-settings-api.md](20261224-094646-audit-features-settings-api.md) | features, settings, API |
| [20261224-094949-sefer-alloc-quality-boundaries-smells-dead-code-docs.md](20261224-094949-sefer-alloc-quality-boundaries-smells-dead-code-docs.md) | code quality, boundaries, dead code, docs |
| [20261224-095011-audit-supply-chain-measurements-ci-release.md](20261224-095011-audit-supply-chain-measurements-ci-release.md) | supply chain, measurements, CI, release |

## P258 artifact storage (`_artifacts/p258/`, R34-24 hybrid tiering)

158 gzip files are packaged verbatim under `_artifacts/p258/` (all P258
gzips except the full objdump — every one of them is under 2 MiB
uncompressed, including all 12 raw Callgrind dumps in the 200 KiB–2 MiB
tier, kept gzip per R34-24 tier 2). Per-file storage tiers:

- under 200 KiB uncompressed: the bulk of the set (ops metadata, sha256,
  nm, gate profiles, small Callgrind dumps) — stored verbatim in gzip;
- 200 KiB–2 MiB uncompressed: the 12 raw Callgrind scenario dumps
  (`P258_cg_*`) and similar — stored gzip per R34-24 tier 2(b).

**Omitted file (R34-24 tier 3 — over 2 MiB, not committed even compressed):**

- `P258_g1_objdump.gz` — uncompressed size 5,775,236 bytes; uncompressed
  SHA-256 `ae921a1a3affd3f74499c4ba44923aa593806ce34b7f440933f66eac4a8052a6`;
  compressed (packaged-source) sha256
  `ee2333cf850b4bf6172c9315067f9ac9c6af4ee1543689acdfe287acd4e71578`.
- Reproduction command: `objdump -d target/g1-audit/g1`.
- Disassembled binary sha256
  `10b37178f93ae19b0b60c6e86d770b7857772b93540457249317a0743b41dd9d`
  (also packaged as `P258_g1_sha256.txt.gz`).
- In-repo excerpt (under the 200 KiB ceiling):
  `_artifacts/p258/P258_g1_objdump_excerpt.txt` has pinned SHA-256
  `ee311062954c694073428c4a5992402f6781fc724a93823e92e221f23ede4f34`, retains complete
  `flush_class_internal`, `lane_second_chance`, and `mi_free` bodies for whole-symbol
  statistics, and carries all 90 report-cited instruction addresses (including 0x68c82,
  0x68caf, and 0x68fbe). All cited context and omitted regions carry `TRUNCATED` markers
  and the full reproduction command. This is not a full objdump.
- `_artifacts/p258/P258_omitted_blocks_snapshot.json` is a <200 KiB exact-content
  snapshot of the six full-dump-dependent generated bodies (`identity`, `scenario`,
  `edge-rank`, `wild-edges`, `candidates`, `cand-detail`) from the pre-change original
  report. Provenance and rejected-source comparison are documented in the file. The
  current report bodies were checked against it byte-for-byte; it is only an expected-body
  snapshot of the non-recomputable blocks, not derived output and not a replacement for
  the missing full dump.
  Without a full dump, `--check` verifies exact identity, presence and contents of those six
  bodies against the snapshot; it regenerates/checks every other block and the summary CSV,
  and fails if the snapshot is absent/mismatched or any derivable output differs. It prints
  `NOT-REGENERATED-WITHOUT-THE-FULL-DUMP` once for each omitted block.
- The full-dump option is explicit, not environment-based:
  `node docs/research/p258_inline_audit_report.mjs --objdump <path-to-uncompressed-text-objdump>`
  accepts only an uncompressed text dump whose SHA-256 equals
  `ae921a1a3affd3f74499c4ba44923aa593806ce34b7f440933f66eac4a8052a`. To check all
  generated content with the full dump, run
  `node docs/research/p258_inline_audit_report.mjs --check --objdump <path-to-uncompressed-text-objdump>`.
- The script writes/checks `P258_INLINE_AUDIT_summary.csv` alongside the raw P258
  artifacts. It includes one row per scenario/arm, one per gate bench/optimization row, and
  derived report metrics for the largest g1 edge bound, the candidate-8 baseline/threshold,
  the largest observed gate delta, and the wild edge counts. Sample counts and key
  Ir/ops/timing fields come from packaged metadata/profiles. Commit SHA, feature set, and
  CPU/OS are `unknown` where source artifacts do not establish those values; no identity
  fields are inferred. Model bounds, observed baselines and requested (unmeasured) thresholds
  are distinctly status-labeled.
- P258 g1 raw measurements came from the p375 audit; gate profiles came from p348/cg.
- Full-dump identity/reproduction: uncompressed objdump SHA-256
  `ae921a1a3affd3f74499c4ba44923aa593806ce34b7f440933f66eac4a8052a`; exact command
  `objdump -d target/g1-audit/g1`; binary SHA-256
  `10b37178f93ae19b0b60c6e86d770b7857772b93540457249317a0743b41dd9d`.

## Scripts (all cargo-free; no machine paths)

- `analyze_253E.mjs`, `pair_runs_253E.mjs` — 253E paired-rotation analysis.
  Run from `docs/research/`: their default artifact paths resolve to the
  packaged `_artifacts/{p367,p308,g1-bank-*}/raw.jsonl` files (six raw JSONL
  runs copied verbatim under `_artifacts/`, each under 200 KiB).
  `node analyze_253E.mjs [--report-summary] [files…]`,
  `node pair_runs_253E.mjs [--report-summary] [files…]`.
- `p258_inline_audit_report.mjs` — regenerates/`--check`s the generated
  blocks of `254_inline_codegen_audit.md` (#254) from the packaged P258 gzips.
  The full `P258_g1_objdump.gz` (5.8 MB uncompressed) is intentionally not committed.
  A SHA-256-pinned `--objdump <uncompressed-text-path>` enables complete regeneration/check.
  Excerpt-only mode checks each of the six non-recomputable full-dump block bodies against
  the documented expected-body snapshot and prints a `NOT-REGENERATED-WITHOUT-THE-FULL-DUMP`
  marker for each; it regenerates and checks all derivable blocks, all report-cited
  instruction lines, and the summary CSV. `P258_INLINE_AUDIT_summary.csv` is derived from
  the packaged profile/ops data and report decision values, and is written/checked by the
  script. No report verdicts or published numbers are altered by excerpt-only handling.

## External / sibling context

- The P402 input bundle included a caller-supplied `p402-thp-analyze.mjs` helper. A source-only helper copy is now packaged at [`_artifacts/p402/p402-thp-analyze.mjs`](_artifacts/p402/p402-thp-analyze.mjs); its raw inputs remain external.
- **P259 report** (task #259, tile-records implementation + measurement):
  exists only in the read-only sibling worktree
  `p256c-class-tile-records-20261202`; it is not packaged here yet. This is
  an unresolved merge dependency; the #256 row above intentionally does not
  claim the report file exists on this branch.
- `docs/perf/P257_OWN_SEGMENT_BANK.md` is tracked in main and cited
  repo-relatively by 253E and 254.
- Scratch evidence areas (`.rush/stdin` sibling paths, `p375/audit/`,
  `p327/g1-callgrind-46598078235/`, p402 THP raw evidence) remain external
  to the repo; the cited source-only helpers are packaged as described above.
