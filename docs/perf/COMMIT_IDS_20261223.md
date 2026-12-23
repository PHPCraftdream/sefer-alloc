# Commit ids of 2026-12-23: two names for the same source

Two commit messages lacked an `Invariant-Check` block that the trailer linter asks for. The messages were
completed before the merge, which gives every later commit of that branch a new id. **No file of any commit
changed:** both ids of a row have the same git tree, so a measurement cited by the left id is the source of
the right one. The left ids stay reachable in the repository of the CI runs under the tags `measured-20261223/*`.

| id in reports and runs | id in this history | subject |
|---|---|---|
| `3d2b39f2f5eafa86ec4f83d5bc72261639084a01` | `ce0965d11dd84d071f52fba0e8b3a3c8196bc3a2` | Merge remote-tracking branch 'origin/main' into p655-class-run-drain-20261223 |
| `37b4b23370d6727629ccd335f4bd69b6513879b2` | `dc16f6a974f1df6d75fd658b76524caaf9f60a0a` | Merge branch 'p656-win-64k-threshold-20261223' into p658-judge-per-arm-20261223 |
| `db706b5051c799b8b2792dec8669fb7b3676a2f0` | `73f2aecb30bf027ab04ae61ed3423568520beaaa` | Merge branch 'p655-class-run-drain-20261223' into p658-judge-per-arm-20261223 |
| `be926d11cc1d2850da4149e6ec4bee54681e047a` | `323b53b8e8f0f689c76404e67d32fa657019d31b` | docs(perf): where the judge's dispatch field is visible |
| `05f47952de13b1ea355f43aa518ab3a27e7d88ad` | `ac590ceec6adc03ce5e29faf5a400ddd22dfda56` | docs: close correctness card 187, all ThreadSanitizer targets are green |
| `a1d5e866bad1a5f68589c63a242cd36e66c00c70` | `69d88916fce03f20ccc4dc3469bf44174ca71b56` | test: one more test sets its own configuration |
| `273f8a858e8d8e1951fb86692843702a609f3c32` | `efa5b2c102a040babbfdb138fb24b9275b70ec13` | perf(opt-in): deep-magazine, 128 slots for 16 to 144 B with exchanges of 64 |
| `b76b73f6ce9acf1e243486b7e98ebc7288bb1f5b` | `380d533cd23a1add1b5f2eb54d1547598fb50a05` | Merge branch 'p658-judge-per-arm-20261223' into p660-region-idle-cost-20261223 |
