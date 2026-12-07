# P323 — MT judge: first stage of the #321 standard-benchmark batch

This documents the first stage only: `time` and `oracle` modes, with no tail or space pass. Measurements are CI-only; this task runs no local measurements. Arms are `sefer`, `mi` (mimalloc), and `sys` (System control). Product behavior and existing examples remain unchanged. The new `p321_mt_judge` Cargo example requires only `production`; the parent owns the requested EV-1 reverify after the final code push.

## 1. Scope, grid, and launch budget

The full grid is **52 cells**:

| Case | Cells | Axes |
|---|---:|---|
| `xmalloc` | 16 | 2 shapes × (remote/local/queue at T=2,4 + local/queue at T=1) |
| `cache-scratch` | 18 | 2 variants (`native-layout`/`line-isolated`) × T=1,2,4 × bytes=1,8,16 |
| `cache-thrash` | 18 | 2 variants (`native-layout`/`line-isolated`) × T=1,2,4 × bytes=1,8,16 |

For xmalloc at T=1, only `local` and `queue` are valid; `remote` requires T=2 or T=4. Each cache case has both variants at every T×bytes combination. Thus 16+18+18=52 cells.

The seed choices accepted by the slot are `1`, `4`, or `16`; the complete seed set is the 16 odd seeds `1,3,5,…,31`. Launches are sequential, one child process at a time:

- `N_time = cells × seeds × 18 = 52 × 16 × 18 = 14,976` launches (3 arms × 6 repetitions).
- `N_oracle = cells × seeds × 3 = 52 × 16 × 3 = 2,496` launches (3 arms × 1 oracle run).
- Full grid: **17,472 sequential launches** at 16 seeds.

## 2. Canonical cell identity and recipe parameters

A cell identifier is the lowercase-hex SHA-256 of the cell's canonical JSON parameter map, including the immutable recipe revision and its fixed workload parameters. Canonical bytes are compact JSON with no whitespace, sorted keys, and UTF-8 encoding. The cell identity excludes arm, seed, mode, repetition, and host; these are recorded separately. The driver/manifest computes the ID and passes it as `--cell-id`; the worker validates and echoes it. The exact map/key spelling must be reconciled with the worker before dispatch.

Recipe revisions and fixed parameters:

- `xfer-fixed-v1` (`xmalloc`): `payloads=262144`, `batch_size=256`, `batches=1024`, bounded lane capacity of 8 batches. `fixed64` uses 64-byte payloads; `mixed` is uniform over 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, and 2048 bytes. It writes the first `min(size,128)` bytes and reads a sentinel before free. At T≥2, producers=`floor(T/2)` and consumers are the remaining workers; T=1 is a serial local baseline.
- `hoard-write-v1` (`cache-scratch` and `cache-thrash`): `rounds_per_worker=1024`, payload bytes 1/8/16, and `sweeps_per_object_round=max(1,floor(4096/T))`. `native-layout` uses alignment 8; `line-isolated` aligns/pads to the detected coherency-line size (fallback 64 bytes, with reason recorded). Scratch allocates T gifts, then workers free their gifts and allocate/write/free replacements; thrash has no gifts. The final byte is read back.

The canonical map includes the case, recipe revision, variant, T, applicable shape/bytes, and the fixed parameters above. It must distinguish `xfer-fixed-v1` from `hoard-write-v1`; the precise key set is a driver/worker integration contract and must be checked before measurement.

## 3. Schedule and screen sizes

For each cell and seed, run all six permutations of `(sefer,mi,sys)` exactly once, with each arm in each position twice. Each repetition is a matched block; run processes strictly one at a time. Record order, position, and permutation ID. Run one untimed/configuration oracle per arm and cell/seed. Do not pair across host, cell, seed, or configuration.

The full-work screens are fixed by the recipes and do not shrink for a pilot or timeout: xmalloc runs 262,144 payload lifecycles in 1,024 batches of 256; cache runs 1,024 replacement cycles per worker, with the recipe's T-dependent sweep count. The 16 odd seeds are kept together with all repetitions for a cell on one VM. `--seeds 1` and `--seeds 4` are pilot choices, not full-data evidence.

## 4. Worker CLI and JSON contract

One worker launch is one cell × arm × seed × mode. The CLI is:

```text
--case xmalloc|cache-scratch|cache-thrash
--variant remote|local|queue                 (xmalloc only)
--variant native-layout|line-isolated        (cache only)
--shape fixed64|mixed                        (xmalloc only)
--threads 1|2|4
--bytes 1|8|16                               (cache only)
--arm sefer|mi|sys
--seed 1|3|...|31                            (odd values only)
--mode time|oracle
--cell-id <64 lowercase hex>
```

The worker writes exactly one JSON line to stdout (`schema="p321/1"`); diagnostics go to stderr. The worker record has these fields:

```text
schema, case, recipe, variant, shape, T, bytes, arm, seed, cell_id, mode, unit,
counts{alloc,free,remote_free,write_ops,work_units}, timed_ns, full_ns,
checksum, trace_hash, oracle, config
```

`shape` is null for cache, `bytes` null for xmalloc, and `oracle` null in time mode. `timed_ns` and `full_ns` are nanoseconds. `checksum` is a decimal string; `trace_hash` is `fnv64:` plus 16 lowercase hex digits. Do not infer meanings beyond the worker contract. Every integer above 2^53 must be serialized as a decimal string. Missing/unavailable values are `null` with a reason, never fabricated zero.

The driver wraps worker output with launch metadata: order, position, permutation, binary SHA-256, actual argv (including its absolute executable path), exit status, and wait4 process information. The raw record's `bin` value is the executable basename; the absolute binary path is saved in `machine.txt` and supplied to `--bin`.

## 5. Primary axes and units

- xmalloc primary metric: `timed_ns / counts.work_units`, **ns per completed payload** (`unit="completed_payload"`).
- cache-scratch/cache-thrash primary metric: `timed_ns / counts.write_ops`, **ns per written byte**. Also report `timed_ns / counts.work_units`, **ns per worker replacement cycle** (`unit="worker_replacement_cycle"`). `write_ops` counts byte stores across the sweeps. Report the actual unit and denominator; do not substitute or invent work semantics.

## 6. Oracles, configuration, and controls

The tested entry point is a direct call to a static `GlobalAlloc` object through alloc/dealloc shims. **No `#[global_allocator]` is installed.** This first stage calls alloc/dealloc, not realloc/alloc_zeroed.

In oracle mode, xmalloc `remote` expects 262,144 successful foreign frees at T=2,4; `local` and `queue` expect zero, and queue makes zero allocator calls. Cache cases expect zero foreign frees. These are measured at the deallocation call site, not inferred from failed-route allocator statistics. Check alloc/free conservation. T=1 xmalloc is the serial local control.

Cache oracle records line size and the synchronized line census of distinct live objects/writers. `line-isolated` is the negative control; a packed-line positive control validates the census independently. Zero sharing under `native-layout` is valid and is not a reducer failure. The oracle also reports the foreign-free control and line-census results; an absent value is null, not zero.

The worker's `config` readback includes the direct entry point, arm configuration/version observations, THP, line-size result, and worker pinning/readback. A sample shape (illustrative only, not a measurement):

```json
{"entry":"direct:GlobalAlloc::{alloc,dealloc}","arm":"sefer","sefer":{"requested":"SeferAlloc::new() (plain production static, no overrides)","resolved":null,"resolved_unavailable_reason":"no public runtime config readback in this build (readback APIs are internals/alloc-decommit gated); the requested static is verifiable at compile time","stats_foreign_or_unroutable_frees_note":"failed-route counter only; never reported as successful foreign frees"},"versions":{"sefer_crate":"<Cargo package version>","mimalloc_crate":null,"system":null},"thp":{"raw_line":"always [madvise] never","thp_mode":"madvise","unavailable_reason":null},"line_size":{"value":64,"source":"linux:/sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size","fallback_used":null,"unavailable_reason":null},"pinning":{"supported":true,"workers":[{"requested_cpu":2,"readback_cpus":[2],"unavailable_reason":null}]}}
```

THP is read-only. `machine.txt` records the raw `/sys/kernel/mm/transparent_hugepage/enabled` line (example `always [madvise] never`) and defrag line; `config.thp` records raw line and active token. Driver/reducer use the shared strict parser in `docs/perf/p318/thp_mode.py`. No workflow step writes THP sysfs.

## 7. Reduction and loss rule

Reducer `--selftest` exercises negative controls without launching the worker; `--check` must regenerate report, CSV, and losses byte-identically from raw inputs. Validation rejects malformed/duplicate/missing records or cells, wrong config/host, failed conservation, zero required denominator, and unbalanced order. A valid T=1 zero-remote-free control and a valid allocator result with zero native-layout sharing must not be rejected.

For the primary normalized time metric, `r_sr=(ns/unit)_sefer/(ns/unit)_mi` within each matched repetition. Within each seed, `L_s=mean_r(log(r_sr))`; report `exp(L_s)` with a two-sided 95% Student-t interval over the six paired logs (df=5), min/median/max seed ratios, worst seed, and counts of seed ratios above 1 and 1.03 out of 16. Overall point estimate is `exp(mean_s L_s)` with equal weight per seed. Its 95% seed-cluster bootstrap uses 10,000 resamples and bootstrap seed 321, resampling seeds and then repetitions within selected seeds while keeping paired arm blocks intact; report percentile endpoints 2.5%/97.5%. **LOSS iff** point >1.03 and lower 95% bound >1. For throughput, orient as `mi rate / sefer rate`. Report absolute values for all arms and System ratios. AMD and Intel results remain separate and are never averaged.

## 8. Host separation and sharding

`machine.txt` includes CPU model and `lscpu`, read-only THP lines, rustc, git HEAD, nproc, and absolute binary path/hash. Derive host class from that file as AMD or Intel, case-insensitively; reject mixed host classes in a paired summary. Parent dispatch may choose the AMD/Intel runner; slot `host` input is informational and cannot override machine evidence. Preserve `runs-on: ubuntu-latest` in this template, following P318 style; actual host selection/dispatch may be handled by the parent.

Shard by cases or by disjoint lists of **whole cells** using `--cells`. Never split a cell's 16 odd seeds or its six time repetitions across VMs; matched blocks and seed inference require one host to own the full cell. Shard estimates scale by whole-cell share.

## 9. Slot workflow, timeout, and artifacts

`.github/workflows/p323-slot.yml.txt` is template text only, not a live workflow. It does exactly one release build:

```sh
cargo build --release --example p321_mt_judge --features production
```

The slot accepts `cases` and `seeds` inputs, runs driver `--selftest`, then the sequential time+oracle driver, gzips raw JSONL, runs reducer `--selftest`, reduction and `--check`, and uploads artifacts with `if: always()`. Its full-grid sequential estimate is 17,472 launches (14,976 time + 2,496 oracle); timeout is set to 360 minutes, with whole-cell sharding available for dispatch. The only `latest` shorthand is the required `runs-on: ubuntu-latest`; toolchain follows P318's `dtolnay/rust-toolchain@stable` style.

Artifacts are exactly `raw.jsonl.gz`, `report.md`, `summary.csv`, `losses.jsonl`, `machine.txt`, and `binary.sha256`. The workflow records the absolute executable path for driver `--bin`; raw `bin` is basename only. Binary SHA is recorded separately. THP remains read-only on every path, including failure handling.

The documented command sequence is:

```sh
python3 -I docs/perf/p323/p323_driver.py --selftest
python3 -I docs/perf/p323/p323_driver.py \
  --bin <ABSOLUTE path to p321_mt_judge> --out raw.jsonl \
  --cases xmalloc,cache-scratch,cache-thrash --seeds 16 \
  --reps 6 --arms sefer,mi,sys --modes time,oracle
gzip -f raw.jsonl
python3 -I docs/perf/p323/p323_reducer.py --selftest
python3 -I docs/perf/p323/p323_reducer.py raw.jsonl.gz \
  --machine machine.txt --report report.md \
  --csv summary.csv --losses losses.jsonl
python3 -I docs/perf/p323/p323_reducer.py raw.jsonl.gz \
  --machine machine.txt --check --report report.md \
  --csv summary.csv --losses losses.jsonl
```

## 10. Explicitly out of scope

No tail or space modes; no local measurement run; no product, THP, or existing-example changes; no THP sysfs writes; no added dependency or allocator arm; no pooling results across AMD and Intel.
