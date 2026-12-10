# P371 slow-path diagnostic results — raw artifacts (run 48477924696)

Raw evidence copied byte-for-byte into this worktree from the P371 diagnostic run artifacts; the external artifact source was not modified. This is the measurement-only diagnostic for task #371 under P395 §5.1.

- **Run:** GitHub Actions run `48477924696` (`workflow_dispatch`).
- **Slot commit:** `895ed7d5bdc17c1ae9d3bc153e1d0ac29f970949`.
- **Base commit:** `159172fd691adb9073f1d8586acb26fb389ed054`.
- **Run metadata:** `headSha` exactly matches the slot commit; the run has ten jobs and every job concluded successfully. Each job's build and run steps succeeded.
- **Cells and repetitions:** the ten cells are `grow64`, `growmix`, `regrow`, `wild`, and `phase`, each with `sefer` and `mi` arms. Each cell has ten repetitions, with `rep` zero-based from 0 through 9.
- **Build model:** each cell was independently built from the same slot commit using `production,internals,bench-internals`. The binary bytes are not identical: there are eight distinct binary SHA-256 values across the cells, as expected for independent builds; this is not an integrity failure. Source identity is established by the slot commit and GitHub run metadata, not binary-hash equality.
- **Timing interpretation:** each cell ran in a separate job on a different host. The binary is instrumented, so times include counter overhead; cross-cell timing ratios are not paired. Exact runner machine details were not captured in the uploaded artifacts even though the workflow's machine-recording step ran. This artifact limitation does not establish whether its output exists elsewhere in the run logs.

## Layout

Each `<scenario>-<arm>/` folder contains `raw.jsonl` and `binary.sha256`. Raw files are byte-for-byte copies of the downloaded artifacts; they are not described as committed or as evidence that the external artifact source was written.

## Per-cell binary SHA-256

| Cell | Binary SHA-256 |
| --- | --- |
| grow64-mi | `b1a039c164ff864e1b29c5c5d811d363b6cfa33fa2d7142fa951ed8b519c4a8f` |
| grow64-sefer | `4805b4dc3cf8fa1af7f26e31b7a642e9f32397c626e585e97c4aaecc402ecb76` |
| growmix-mi | `e5771708c5ba0cdd88ce4a058fc3e8a06dedb10afbcb86c7fb73de7356d3d489` |
| growmix-sefer | `cd2a2383a8ea4c3d909d2456df59486f3aee285714e2673a8343f33efebae0ce` |
| regrow-mi | `4a455195fc316a0ad0c9e2ae9edf0191319a4e30afebf90f956c51300049c06f` |
| regrow-sefer | `b1a039c164ff864e1b29c5c5d811d363b6cfa33fa2d7142fa951ed8b519c4a8f` |
| wild-mi | `982e62a098ea371c8e7741e446add081d4fa03fd73b66911b92de8394d7b67a8` |
| wild-sefer | `d9c1be597dc2303607721d6987d224204aebf224b70ac342d84cf38131621895` |
| phase-mi | `b1a039c164ff864e1b29c5c5d811d363b6cfa33fa2d7142fa951ed8b519c4a8f` |
| phase-sefer | `7031b1e4b57bce96dd9ee29a5ecc6522e7f2f92bcb6cf2ef6be8f423b9cf0ab4` |

Eight distinct hashes among independent per-cell builds are compatible with the run's common source identity. P395 does not require identical binary SHA values across independent per-cell builds to establish source identity.

## Repetition and counter interpretation

The digest validates each cell's `rep` values as the true integers 0..9 exactly once, validates the required counter shapes and activation oracle, and accepts each valid per-cell binary hash independently. Each Sefer slow-path counter has identical observed minimum and maximum across these repetitions. This is a result for these observed repetitions, not a general determinism guarantee.

The event populations are not exclusive partitions or fractions of avoidable searches. Raw files contain the instrumented timed-window deltas; their counter populations must be read according to P395 §5.1 semantics. No source counter is silently converted into an avoided-call estimate. See the generated result report for conclusions and limitations.

## Verification provenance

The GitHub run metadata and this local artifact copy are the evidence described above. Exact host machine details are absent from the uploaded artifacts; no claim is made that no run log exists elsewhere. The copies remain byte-for-byte as received.
