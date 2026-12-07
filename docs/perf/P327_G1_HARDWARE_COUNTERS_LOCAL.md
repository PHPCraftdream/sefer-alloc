# P327 — hardware counters for the G1 gap on a local Intel host: the dTLB page walks carry 41% of the `growmix` gap (task #327)

`bench` — measurement only; no allocator code, default or feature changed. P325 and P326 left the G1 time gap at instruction parity without a confirmed cause (simulated cache misses, shown not to carry the time by the prefetch test; simulated branch mispredictions, at most a fifth). The hosted CI runners expose no hardware counters; the owner allowed the local machine. This report is the first measurement with real counters: an Intel Core i7-11800H (Tiger Lake) under WSL2 (kernel 6.18), whose virtual PMU delivers the core events in user mode. All tables are produced by `docs/perf/p327/p327_tables.py` from the committed raw data (`--check` byte-compares `docs/perf/p327/p327_tables.md`); the numbers in the text are copied from it.

## 1. Findings

1. **The counters work under WSL2.** `perf stat` and `perf record` count `cpu-cycles`, `instructions`, `branch-misses`, `mem_load_retired.l1/l2/l3_miss`, `dtlb_load_misses.walk_completed/walk_active/stlb_hit`, `cycle_activity.stalls_*`, `br_misp_retired.all_branches` and `l1d_pend_miss.pending` for 100% of the run, without multiplexing (`p327_probe_events.sh`); the top-down events (`slots`, `topdown-*`) are not available; only user-mode events (`perf_event_paranoid=2`).
2. **The gap does not look the same here as on the CI hosts** (table 2, cycles per operation, Sefer minus mi): `growmix` +148.4 cycles (Sefer / mi 1.461), `wild` +12.3 (1.176), `grow64` +9.1 (1.129), `phase` −1.3 (0.983), `regrow` −57.1 (0.855: Sefer is faster here). One host model, one OS layer; the CI AMD results are not reproduced by this machine and are not replaced by it.
3. **`growmix`: the dTLB page walks carry 41% of the cycle gap.** Cycles with an active page walk per operation 119.99 for Sefer against 59.01 for mimalloc (+61.0 of the +148.4 cycle gap); completed walks 1.294 against 0.641 per operation (2.02 times); cycles stalled on memory +77.6, so the walks are about four fifths of the memory stalls that differ. The instruction gap is +40.3 per operation. Cache levels do not carry it: L3 misses 0.659 against 0.678 per operation (0.97 times), L2 misses 1.13 times, L1 misses 1.14 times; the STLB hits are fewer for Sefer (2.02 against 2.58), the walks are more.
4. **Where the `growmix` walks are** (table 3, `perf record` on `dtlb_load_misses.walk_active`): the judge's own `Run::free` 74.67 cycles per operation for Sefer against 47.33 for mi (+27.3: the same code reading the freed block, the blocks sit on different pages), `flush_class_internal` 23.45 (mi has no counterpart), `find_segment_with_free_impl` 7.32, `lane_bank_chance` 3.62. The allocator's own code is therefore about +34 of the +61 walk cycles, the block placement seen from the judge the rest.
5. **`wild`: branch mispredictions and a little of the walks.** `br_misp_retired` 0.294 against 0.101 per operation (2.9 times, +0.19 per operation, about 4 cycles of the 12.3 at 20 cycles each — an assumption), walk cycles +1.7 (14%), stalls on memory +5.6. `grow64`: the gap is instructions (+34.9 per operation, 1.311 times) at a better IPC; walk cycles +2.0 (22% of 9.1 cycles). `phase` and `regrow` have no gap on this host.
6. **Both arms are huge-page backed at the peak of `growmix`** (table 4: 1 300 480 of 1 336 836 KiB resident for Sefer, 1 163 264 of 1 189 332 for mi) but Sefer holds its heap in 364 mappings of 4 MiB, mimalloc in 36 (one arena of 1 GiB). The translations to cover are about the same (two 2 MiB pages per Sefer segment); why Sefer walks twice as often is **not established**: STLB reach with mappings of different pages, the 4 KiB sidecar and table structures, and the block placement are the candidates.

## 2. Not established

1. A single host model (Tiger Lake, a laptop, WSL2 with a virtualised PMU) and five judge processes per cell: the ratios are medians, not paired intervals. Cycles per operation are robust against frequency, the timed ratios of the same runs were too noisy to use (for example `growmix` 1.474 with the interval 1.110 to 1.959, `regrow` 0.715 with 0.549 to 0.931, from `time.jsonl` and `p327_reduce_time.py`).
2. Whether the AMD CI hosts have the same page-walk excess: their gap is larger and the counters cannot be read there. A host with a PMU that is not the laptop (bare metal or a larger runner) would settle it.
3. The cause of the extra walks (finding 6) and how much of the `Run::free` excess is the allocator's placement of blocks rather than the judge.
4. User-mode events only: kernel page-fault time is outside these counters (the CI profiles put it at a third to a half of the `growmix` and `regrow` gaps on AMD).

## 3. Next

1. Find the source of the extra walks in `growmix`: record `dtlb_load_misses.walk_completed` with call graphs per segment structure, vary the number of segments touched per flush (the judge's block order), and compare with THP `always` for Sefer on this machine (the one switch that needs a system setting; the owner decides).
2. Candidate levers if the walks come from header and sidecar pages: keep the hot per-segment fields of the flush and the scan in one page per heap rather than one per segment (a compact side table), which also serves the integrity question of task #328.
3. Repeat the counters on any other host with a PMU before a design is chosen.

## 4. Reproduction and identity

1. Tree `main` `af6f1246`; judge built in WSL2 (`cargo build --release --example g1_wild_judge --features production`), binary sha256 in `docs/perf/p327/machine.txt`.
2. `p327_time.sh` (timing), `p327_perf.sh` with `p327_sets.sh` (counters, four sets of four events, five repetitions, alternating arms), `p327_record.sh` (per-function attribution), `p327_smaps.sh` (mappings), `p327_probe_events.sh` (which events count); raw data `time.jsonl`, `perf-set1..4.csv`, `rep-*.txt`, `smaps-growmix-*.json`.
3. The scripts write to `$P327_OUT` (default `./p327-out`); copy the files they produce next to `p327_tables.py` (`time.jsonl`, `perf-set1..4.csv`, `rep-*.txt`, `smaps-growmix-*.json`). `python -I docs/perf/p327/p327_tables.py --check`.
