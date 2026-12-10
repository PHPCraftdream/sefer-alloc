# P410 source artifacts

This evidence is copied from read-only P410 result artifacts. Successful folders contain source raw records, `p410_summary.md`, `machine.txt`, `bin.sha256`, `status.txt`, and available smoke/dependency artifacts. No binary is included. Raw payloads below 200 KiB are kept as `raw.jsonl`; larger payloads are `raw.jsonl.gz` (decoded bytes are checked against the source). All SHA-256 values are source-artifact hashes, except compressed raw rows show both decoded-source and compressed-copy sizes.

## Run/source identity

- Run A: successful cold-x2 and x1p25 timing artifacts, source slot commit `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69`; source artifact folders end in run ID `48497064555`. The warm-x2 attempt failed before JSON; its source artifact folder ends in the same run ID and is kept separately.
- Run B: all five guard scenarios, source slot commit `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69`, source artifact folders end in run ID `48497073815`.
- Run C: successful warm-x2-only timing follow-up, source slot commit `b47bee5076d0a3f6d53230b0148f8862f0d71e8b`, source artifact folder ends in run ID `48498280226`; shared base `8006a4d6af0750c8dc18bfc0bc71cb5adde7b143`. C differs from A/B only in matrix scenario (`scenario: [realloc_x2_warm]`) and judge activation-oracle scope, limited to `grow64/growmix/regrow/wild/phase`.
- A warm failure: P371 activation oracle incorrectly demanded cursor events in every scenario. The warmed x2 chain has no refill in its measured portion; first Sefer smoke exited 2 before JSON. This owner defect was corrected in a separate oracle-fix PR. Exactly three failure artifacts are present; no raw data exists for that attempt.
- Jobs use different hosts; within each job all arms are paired on one host. Do not infer cross-job effects.

## Byte-identity audit

### timing-realloc_x2_cold-48497064555 (run A)

- `bin.sha256`: 111 bytes; SHA-256 `07a81ef18800890445ef3ced65e37fe62e7e4a80eecfc61e267699e29c4b834f`; byte-identical: **YES**.
- `machine.txt`: 463 bytes; SHA-256 `be8c0543f09c485be114e56beddfc484f5cf0a08659307cf23a513c1431f79e0`; byte-identical: **YES**.
- `p410_summary.md`: 1157 bytes; SHA-256 `e0e5e692e387284905c20a05c12b6ac6195663315d4b3f2a7302cf9493d53368`; byte-identical: **YES**.
- `raw.jsonl` → `raw.jsonl.gz`: source 487692 bytes SHA-256 `59bbcc98131afe32eb968c05757650647dd06dde449b367c4ad3008159ef4f53`; gzip 11833 bytes; decoded bytes identical: **YES**.
- `smoke.jsonl`: 12150 bytes; SHA-256 `3a8bbbc09b7fd2ebfa3c65d092eb5a24bb7ddfc235f8dc46629874c0a4f7e8a0`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### timing-realloc_x1p25-48497064555 (run A)

- `bin.sha256`: 109 bytes; SHA-256 `ed1d735f53a3affdb40820930191f4f5fcdd63f3271c725a361801a40c31a96c`; byte-identical: **YES**.
- `machine.txt`: 461 bytes; SHA-256 `3bde6efc7ac443255dda283a79e44f7d6641e39c798bcc0990f9bb913c4c90d5`; byte-identical: **YES**.
- `p410_summary.md`: 1153 bytes; SHA-256 `ab93503e6f6989b7bec81850fab85724cc65bb0dc2953a23cd325e4defc1ce7c`; byte-identical: **YES**.
- `raw.jsonl` → `raw.jsonl.gz`: source 483637 bytes SHA-256 `cecedb8fa1503660173979312a8c6d58a2cc36edbea8dd183af98f409bea56dc`; gzip 11334 bytes; decoded bytes identical: **YES**.
- `smoke.jsonl`: 12049 bytes; SHA-256 `bb3df7d1d10d0b0f9aae8f8d7e93313dad0d6101717b46ce7fdaab3f46f8d159`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### guard-large-48497073815 (run B)

- `bin.sha256`: 97 bytes; SHA-256 `604b4f0c173db7b12681793994538342b9a6cb3ae1e335f69c4a294f271c76bd`; byte-identical: **YES**.
- `libmimalloc-sys.txt`: 207 bytes; SHA-256 `1f67920d2f96e6fd273d4e8f668f0554fdfc29df32f69fe97f9d0c8afc9076c1`; byte-identical: **YES**.
- `machine.txt`: 611 bytes; SHA-256 `7abb3c2773cfbc50123eadb54992a1dfa308034cd8cd9662c0e4859eb0d4ee99`; byte-identical: **YES**.
- `p410_summary.md`: 906 bytes; SHA-256 `16fa935ab09bfa1dc75abc756d91eadbc2649ec1ea0050e1d77f15f90b1a868b`; byte-identical: **YES**.
- `raw.jsonl`: 86373 bytes; SHA-256 `72ce5727c4b18f8f67bdf254dcbd73f7f85ee0650168712d21b4ebf2b10db1c6`; byte-identical: **YES**.
- `smoke.txt`: 8613 bytes; SHA-256 `6f3300a371e1912b0d5ee90e4f636c50a9c39be8a2efd5dd33451c627cd3ee33`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### guard-large_dense-48497073815 (run B)

- `bin.sha256`: 103 bytes; SHA-256 `b5dfe0c268f4cd9df834ccc4dfacb66af49ae2def3a2f86872370bd6a7321449`; byte-identical: **YES**.
- `libmimalloc-sys.txt`: 207 bytes; SHA-256 `1f67920d2f96e6fd273d4e8f668f0554fdfc29df32f69fe97f9d0c8afc9076c1`; byte-identical: **YES**.
- `machine.txt`: 610 bytes; SHA-256 `c0fbabbcdcbd8aad1be15ea22eee12b5db24a23734c64adda1ecc1c898ab9468`; byte-identical: **YES**.
- `p410_summary.md`: 984 bytes; SHA-256 `6d5dcfcd7635ec9640c8f7b5c9c5565a4127d703c1dfc8510dbf57cbf078dc2f`; byte-identical: **YES**.
- `raw.jsonl`: 86835 bytes; SHA-256 `dc8bd6b3810d4c67a2c9440b748e093d8d5640e3ab0f65bb218800a24ef9e1d4`; byte-identical: **YES**.
- `smoke.txt`: 8658 bytes; SHA-256 `e7a75a34710a9c0081c018edf68ed232e2e6f73fe10a7cf6934087e2883daddc`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### guard-wild-48497073815 (run B)

- `bin.sha256`: 96 bytes; SHA-256 `83539461f2a4fd1eb924604c0242ecc160f55cfaa43e20e810aeca59b93039b3`; byte-identical: **YES**.
- `libmimalloc-sys.txt`: 207 bytes; SHA-256 `1f67920d2f96e6fd273d4e8f668f0554fdfc29df32f69fe97f9d0c8afc9076c1`; byte-identical: **YES**.
- `machine.txt`: 610 bytes; SHA-256 `582cf5ec52640abf647125b66218b429112d7e6fd2a612f292f1dac4dba4675a`; byte-identical: **YES**.
- `p410_summary.md`: 903 bytes; SHA-256 `a75b4e07390d2c4081241d4b373cabbe0be7c98b295236d6ed316ffb8ca21f60`; byte-identical: **YES**.
- `raw.jsonl`: 87141 bytes; SHA-256 `edf23b50f7d7a93e90ad321b353aff5a554547153dd6fe98f9a9415995cd3245`; byte-identical: **YES**.
- `smoke.txt`: 8690 bytes; SHA-256 `43f5c8b6c98d41c0435c85648e10e9e87eced66736ad54cf6581a5bf7c06d8f0`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### guard-phase-48497073815 (run B)

- `bin.sha256`: 97 bytes; SHA-256 `75c3e80950ee56fd3598f58db0d4de3dbf61f48b416c166007186142380ef280`; byte-identical: **YES**.
- `libmimalloc-sys.txt`: 207 bytes; SHA-256 `1f67920d2f96e6fd273d4e8f668f0554fdfc29df32f69fe97f9d0c8afc9076c1`; byte-identical: **YES**.
- `machine.txt`: 611 bytes; SHA-256 `8d055de50b9b78ccac9f7e846a53b95d2eb1f4848c17266ffd2647be0e15601d`; byte-identical: **YES**.
- `p410_summary.md`: 905 bytes; SHA-256 `b906ebdb6d46e4c6d7eb6ebe06f4745813bbf24f9b813cf9a53f536a3e9f7282`; byte-identical: **YES**.
- `raw.jsonl`: 87773 bytes; SHA-256 `876be3398e3c1e29fe34d22a6a510d200a25bd7563f73977566f46e5e1ebeed0`; byte-identical: **YES**.
- `smoke.txt`: 8753 bytes; SHA-256 `7e2c81af55af971f8d0fd2a298f859f35bd7ec16d8eb9f8060ec0c83e57f006b`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### guard-vecgrow-48497073815 (run B)

- `bin.sha256`: 99 bytes; SHA-256 `0e766eff861cad2479a4e49cab2fd7d988b9447163ef21238a94d92aca37c9e7`; byte-identical: **YES**.
- `libmimalloc-sys.txt`: 207 bytes; SHA-256 `1f67920d2f96e6fd273d4e8f668f0554fdfc29df32f69fe97f9d0c8afc9076c1`; byte-identical: **YES**.
- `machine.txt`: 613 bytes; SHA-256 `f42dfa7cd5723399a62524a2d46abadabe2b7a8a7a43d103107e37d1db994b0f`; byte-identical: **YES**.
- `p410_summary.md`: 907 bytes; SHA-256 `ece42f218bd5d35a671ed2bbe952fe35c02630c9ef211276249974c22c19c236`; byte-identical: **YES**.
- `raw.jsonl`: 86013 bytes; SHA-256 `1b5e92c0bbff9f6a2af7fdcdcce765012df0af3e701ced3cf4fcfdc4cad08268`; byte-identical: **YES**.
- `smoke.txt`: 8577 bytes; SHA-256 `37c95a76dda91d8b927500cfc208d149f788caad75ac6bbbc58a895b279be74c`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### timing-realloc_x2_warm-48498280226 (run C)

- `bin.sha256`: 111 bytes; SHA-256 `c798b9109019352ed823211d2348cac149765d06dc7a264d9be66cf51cdf3c3e`; byte-identical: **YES**.
- `machine.txt`: 463 bytes; SHA-256 `ab23e552e553d98506eae27d0efd24a0f190b95445de112457396a5f16494a38`; byte-identical: **YES**.
- `p410_summary.md`: 1157 bytes; SHA-256 `be3b7dbc4bd475f10880710cab2d3cc57764e475180e3311cc7eb7f061ae14a4`; byte-identical: **YES**.
- `raw.jsonl` → `raw.jsonl.gz`: source 487284 bytes SHA-256 `bb28c3c99f7daad6192c50fc2f4a046403d31c6d0863af7248fd2be206e21bd5`; gzip 11770 bytes; decoded bytes identical: **YES**.
- `smoke.jsonl`: 12140 bytes; SHA-256 `1d4e3e4b2b49bd53fc9e75bdd9dae464aca790c58adea7bd1457c119948a7d08`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

### failed-warm-run-A (run A failed attempt)

- `bin.sha256`: 111 bytes; SHA-256 `cd47ba86995a427f0383d357feebebecb5af1b3ea6de5d1191321f2bbd858507`; byte-identical: **YES**.
- `machine.txt`: 454 bytes; SHA-256 `a6e3dd551937707cdff563b3cb90eb1b4db976fb1cd477fcf858cdef280157b6`; byte-identical: **YES**.
- `status.txt`: 0 bytes; SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`; byte-identical: **YES**.

Every copied artifact was directly compared against its read-only source, including metadata, summary, smoke and dependency files. The only representation change is gzip for raw payloads within the specified uncompressed-size band; decoded bytes were compared byte-for-byte.
