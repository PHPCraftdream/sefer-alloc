# P448 run 49462230842 archive

## Provenance and scope

Task #448, run `49462230842`, slot commit `a6cf72717acec9e5b83ba3ff99ddd42e83801a0a`, base commit `a47cdfcec2bb29f7d888015c78455c161d23f330`. This archive has the `grow64` and `growmix` jobs selected from the slot upload glob at `docs/perf/p448/p448_slot.yml:193-204`. The uploaded artifacts below were copied byte-for-byte from each job. Existing archived evidence was retained.

## Included source upload artifacts (each scenario)

Each job contributes 82 matching files:

- 20 `rec_p448_<scenario>_<arm>_rep<N>.json` records per each of `mi`, `sefer`, and `sys` (60 total; reps 1–20).
- 3 smoke records: `smoke_p448_mi.json`, `smoke_p448_sefer.json`, `smoke_p448_sys.json`.
- 4 Callgrind profiles: `callgrind_<scenario>_<arm>_rep<N>.out`, arms `mi` and `sefer`, reps 1–2.
- 8 judge artifacts: `judge_p448_cg_<scenario>_<arm>_rep<N>.json` and matching `.txt`, arms `mi` and `sefer`, reps 1–2.
- `docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS.md` (archived in the scenario directory as `P448_SMALL_FREE_NO_FLUSH_RESULTS.md`).
- `p448_win_order.txt`, `callgrind_order.txt`, `machine.txt`, `bin.sha256`, `valgrind_version.txt`, and `p448_build.txt`.

Here `<scenario>` is `grow64` or `growmix`. Thus the exact judge text filenames are `judge_p448_cg_grow64_mi_rep1.txt`, `judge_p448_cg_grow64_mi_rep2.txt`, `judge_p448_cg_grow64_sefer_rep1.txt`, `judge_p448_cg_grow64_sefer_rep2.txt`, and the corresponding four `growmix` names. The four judge JSON names per scenario have the same stems and `.json` suffix.

The current archive also retains previously copied evidence not matched by the source upload glob: in each scenario, `callgrind_generator_print.txt`, `callgrind_generator_rc.txt`, `callgrind_generator_stderr.txt`, `reducer_rc.txt`, `reducer_stderr.txt`, and `reducer_stdout.txt`. These retained files were not altered except that the manifest was refreshed to inventory all archived artifacts.

## Exclusions

The upload glob does not match binaries, compiled/build outputs, or arbitrary job files; none were added. In particular, there is no executable/binary artifact in this archive. Raw smoke/build and other matched text/JSON logs are included as uploaded (`smoke_p448_*.json`, `p448_build.txt`, judge `.txt`, order/environment files, and per-job docs report). Source-tree docs are not part of the glob; the only docs artifact included is the explicitly matched per-job report. No files outside the slot upload patterns were copied from the source jobs.

## Integrity and privacy

`grow64/manifest.sha256.json` and `growmix/manifest.sha256.json` inventory every archived file in their respective directories other than the manifest itself, with SHA-256, original byte count, archived byte count, and `compression: none`. Hashes and sizes were computed from the copied/read-back bytes; source copies were made without text conversion or normalization. Read-back verification consists of recomputing each manifest SHA-256 and size and checking the exact directory inventory against the manifest; all entries validate. The manifests record identical original and archived sizes.

local paths of source dump are not present in new repository-authored files; CI-runner paths in raw Callgrind are byte-preserved. Raw uploaded files are intentionally not redacted or normalized; CI machine identifiers and absolute CI runner build paths present in those raw files remain verbatim.
