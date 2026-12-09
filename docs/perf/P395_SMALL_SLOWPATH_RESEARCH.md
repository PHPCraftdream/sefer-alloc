# P395 — the small-size slow path: per-entry decomposition, cursor-hint analysis, and lever decisions (continuation #369, corrected)

Status: design/research document (documentation-only task). No `src/`, `crates/`,
`examples/`, `tests/`, `.github/` or `Cargo.toml` file changed; no build, bench,
`cargo`, perf, valgrind, miri/loom/kani or npm command was run while producing it.
Companion derived artifacts: `docs/perf/p395/p395_digest.py` (the only generator),
`docs/perf/p395/p395_digest.csv`, `docs/perf/p395/p395_flush_compare.csv`,
`docs/perf/p395/p395_tables.generated.md` (its outputs), and the own summary
`docs/perf/P395_SMALL_SLOWPATH_RESEARCH_summary.csv` (also generator-written,
with a 40-hex `commit_sha` header). Everything else is a citation. The committed
P380 report (`docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS.md`) is cited but NOT
edited; its errata are recorded in section 8 of this document.

## Allocator layer under test

Allocator layer under test: `SeferAlloc` as a `#[global_allocator]`-eligible
GlobalAlloc implementation. The G1 judge harness invokes `SEFER.alloc` and
`SEFER.dealloc` directly through the GlobalAlloc trait methods
(`examples/g1_wild_judge/enabled.rs:169,214`); it does NOT install `SeferAlloc`
as the actual process-wide `#[global_allocator]`. All conclusions in this report
therefore apply to these explicit GlobalAlloc entrypoints and do NOT establish
process-wide global registration, TLS, or drop behavior.

Evidence labeling, inherited from `docs/perf/P372_G1_SMALL_GAP_LEVER_RANKING.md`:

- **CONFIRMED** — read directly from a committed document, the committed source
  in this checkout, or re-derived by the generator script in `docs/perf/p395/`
  from the raw external profile.
- **HYPOTHESIS** — a mechanism proposed but not demonstrated by any measurement
  here.
- **UNESTABLISHED** — the data in hand cannot decide it.

Standing rule (inherited): Ir is never translated to nanoseconds.

External raw source: the Callgrind outputs, annotation extracts, and the 190
disassembly listings of profile run `48274767299` (GitHub artifact
`p380-slot-48274767299` of workflow run 48274767299, digest
`sha256:2c9a2df75ea205cfa00e0a1b4779d2280e3862415be49ec1536e27a7b72fdffa`,
`head_sha ded2b684635221d6dfbf36ddce12c8a6501329ec`). The Callgrind outputs of
that run are also committed in this tree under `docs/perf/p380/results/profile/cg/`
(the generator reads them from there; no machine-absolute path is written
anywhere). The artifact zip was re-fetched read-only for this iteration and the
disassembly facts of section 3.2 were re-verified from it directly.

## 1. What was verified and how

Every number in tables T1–T4 (section 2/3/5, all generator-emitted) was
re-derived by `docs/perf/p395/p395_digest.py` (run with `python -B -I`) from the
raw Callgrind outputs of profile run 48274767299. The parser is now
**position-accurate** over the full callgrind raw grammar:

- `positions: instr line` / `events: Ir` are read from each file's header; a
  cost line is `<p1> <p2> <Ir>` with per-component resolution of absolute
  values, `+N`/`-N` (relative to the previous record's SAME component) and `*`
  (equal), with the previous-position state carried across EVERY line;
- a `calls=<N> [target position...]` record is followed by exactly one cost
  line at the CALLER position: that line's Ir is the CALLEE's inclusive cost
  at the call site and is never part of the caller's self Ir, but the line is
  NOT skipped before position accumulation — it advances the previous-position
  state; the target position of the `calls=` line is resolved and kept with
  the call record;
- a directive line (`call=`, `cfi=`, `fi=`/`fe=`, `jcnd=`, `jump=`, ...) is
  skipped, including the `call=` callee-name lines an earlier draft of the
  parser mis-parsed;
- **sanity asserts**: for every tracked function, sum(per-address Ir) must
  equal the function's self Ir — the script aborts otherwise (this caught two
  real bugs in the previous parser draft: a dropped `call=` skip and an
  inclusive-record leak into self Ir). With both fixed, the parser reproduces
  the committed P380 T5/T7 numbers exactly (T1: 86,023,128 / 44,598,608 /
  50,520,114 self Ir grow64; 656.3 / 340.2 / 193.5 Ir per call), and the
  first 12 resolved records of the real raw file are printed as a
  format-sanity sample on every run. The `calls=` semantics follow the P320
  parser spec (`docs/perf/p320/p320_cg_extract.py`) and are verified against
  a REAL raw excerpt on every iteration: a real `calls=5 0xa83f0 +33` line's
  target position is NOT a cost line — the FOLLOWING record is the inclusive
  caller cost that must advance the running position state but never enter
  self Ir (an earlier handoff note claiming "the calls-line position is the
  cost base" is wrong and is not used);
- **synthetic fixture self-test (new, runs on EVERY generator invocation,
  before any output is written)**: an embedded synthetic Callgrind fixture
  exercising absolute positions, `+N`/`-N` relative tokens, `*` (equal), a
  `calls=` line with a target position, and the inclusive caller record that
  follows it, with HAND-COMPUTED expected resolved addresses and Ir values
  asserted exactly (including that the inclusive Ir never leaks into self Ir
  and that position state IS carried across the inclusive record); a
  deliberately wrong base position must change the parser's resolution or
  the run aborts (position-sensitivity check);
- **binary identity (fail-closed, replacing the previous draft's
  `same_executable` command-path claim)**: the cg `cmd:` line records a
  command PATH only, which is NOT binary identity. The identity evidence now
  used is the committed slot manifest `docs/perf/p380/results/profile/
  machine.txt`, which records `plain binary sha256:
  bc0175eb448af2f68f95ac8e27dcc3a2f1c5d2bbd05d1ebf228e8f37d89d35e0` for the
  ONE plain build of profile run 48274767299 (all 12 Callgrind cells of that
  slot, including the three tracked scenarios), plus the committed manifest
  `sha256.txt`, whose `machine.txt` entry the generator re-verifies against
  the actual file bytes before ANY output is written. If the manifest chain
  or the plain-binary sha line were missing or mismatched, the generator
  aborts and T2 is NOT emitted — the per-address comparison of T2 is legal
  only under this asserted single-plain-binary identity;

Three independent cross-checks agree (unchanged from the previous draft, now
re-derived by the corrected parser):

1. Self Ir per function in T1 equals the committed T5 table
   (`docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS.md`).
2. Ir per call equals the committed T7 column (656.3/340.2/193.5 grow64;
   593.8/531.9/707.7 growmix; 462.8/531.2/205.9 regrow).
3. Whole-run identity: the three tracked functions hold 181,141,850 Ir in
   grow64 (T1 sum), matching the committed P380 allocation-side attribution.

Data limitations established up front (unchanged, they shape every claim):

- **No source-line attribution exists in the Callgrind runs** (`plain` build,
  line column 0 everywhere; the committed annotation extracts show `file ???`,
  line 0). The decomposition is per machine instruction; any per-source-line
  claim would be invented. Zero `line` also means **no address↔source claim is
  made anywhere in this document** — T2's addresses are compared only with
  each other, inside one executable.
- **The disassembly listings are from the `fp` build**, whose symbol layout
  differs from the `plain` build measured by Callgrind (verified: the hottest
  Callgrind records of `find_segment_with_free_impl` sit at `0x685c0`–
  `0x687fa`, outside that symbol's fp-build range `0x66e60..0x67c20`). The
  disassembly is used qualitatively only (call sites, atomic sites); no
  address↔mnemonic↔Ir join is attempted between builds.
- **Aggregation** (inherited from P380 §3): Callgrind once per cell at scale
  0.125 with start-up included; perf two runs per cell, whole-process sampling;
  paired timing n = 8 on one hosted CPU model (AMD EPYC 9V74), `cpu-clock` the
  only exposed clock — no hardware counters.

## 2. Campaign history (generator-emitted)

All quantitative campaign tables in this document are emitted by
`docs/perf/p395/p395_digest.py` into `docs/perf/p395/p395_tables.generated.md`
and inserted verbatim below; no numeric Markdown table is hand-entered. The
campaign table's numbers were re-read from the cited committed files of this
tree and embedded as data in the generator (corrections vs the previous draft
are listed in section 8).

```text
<!-- GENERATED by docs/perf/p395/p395_digest.py; do not edit. -->
<!-- commit_sha=b14abd32e87362145f6bc39ccae92237420bc330 -->
<!-- input grow64-sefer.out.gz sha256=b5fc9b76035910711fa1f997d431bd79b0b81cdabbbdf400cf7b18423095cdc1 -->
<!-- input growmix-sefer.out.gz sha256=2c3325b658a67f38fe63ac04fcf6a04b4f8f69b4cf5a1fd637f535f6f27bb9a7 -->
<!-- input regrow-sefer.out.gz sha256=28589c927077399a108a09c9b4928a800d82178a3ecee1092e94852e3daefa38 -->
<!-- summary_csv docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS_summary.csv sha256=f4c3226532c6d28f87f90c56693ab19a39f494bf2e438b9125bf25ce3af63f10 -->
<!-- cg cmd (identical across the three files): target/p380-slot/bin/plain grow64 sefer 1 0.125 -->
<!-- plain binary sha256=bc0175eb448af2f68f95ac8e27dcc3a2f1c5d2bbd05d1ebf228e8f37d89d35e0 (machine.txt; manifest sha256.txt verified; one plain build for all three profiles) -->

### T1. Per-function Ir decomposition (plain build, profile 48274767299)

| scenario | function | self Ir | calls | ops | calls/op | Ir/call | share of scenario sefer Ir | distinct insns |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| grow64 | `find_segment_with_free_impl` | 86023128 | 131072 | 4194304 | 0.031250 | 656.3 | 0.1306 | 205 |
| grow64 | `try_carve_batch` | 44598608 | 131106 | 4194304 | 0.031258 | 340.2 | 0.0677 | 288 |
| grow64 | `flush_class_internal` | 50520114 | 261111 | 4194304 | 0.062254 | 193.5 | 0.0767 | 140 |
| growmix | `find_segment_with_free_impl` | 6781086 | 11420 | 365020 | 0.031286 | 593.8 | 0.0684 | 205 |
| growmix | `try_carve_batch` | 6113163 | 11493 | 365020 | 0.031486 | 531.9 | 0.0616 | 415 |
| growmix | `flush_class_internal` | 15926798 | 22504 | 365020 | 0.061651 | 707.7 | 0.1605 | 172 |
| regrow | `find_segment_with_free_impl` | 2874242 | 6211 | 274218 | 0.022650 | 462.8 | 0.0509 | 183 |
| regrow | `try_carve_batch` | 3077580 | 5794 | 274218 | 0.021129 | 531.2 | 0.0545 | 405 |
| regrow | `flush_class_internal` | 3330974 | 16179 | 274218 | 0.059001 | 205.9 | 0.0590 | 159 |

### T2. flush_class_internal per-address comparison (same plain binary; Ir totals and Ir per call at identical instruction addresses)

| address | Ir g64 | Ir gmix | Ir regrow | Ir/call g64 | Ir/call gmix | Ir/call regrow | d(Ir/call) gmix-g64 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0x6dba0 | 2097152 | 338596 | 134410 | 8.032 | 15.046 | 8.308 | 7.014 |
| 0x6dba4 | 2097152 | 338596 | 134410 | 8.032 | 15.046 | 8.308 | 7.014 |
| 0x6dba7 | 2097152 | 338596 | 134410 | 8.032 | 15.046 | 8.308 | 7.014 |
| 0x6dba9 | 2097152 | 338596 | 134410 | 8.032 | 15.046 | 8.308 | 7.014 |
| 0x6dbac | 2097152 | 338596 | 134410 | 8.032 | 15.046 | 8.308 | 7.014 |
| 0x6dbb2 | 2097152 | 338596 | 134410 | 8.032 | 15.046 | 8.308 | 7.014 |
| 0x6dbb5 | 2097152 | 338596 | 134410 | 8.032 | 15.046 | 8.308 | 7.014 |
| 0x6dbb7 | 2097152 | 182720 | 132144 | 8.032 | 8.119 | 8.168 | 0.088 |
| 0x6dbba | 2097152 | 182720 | 132144 | 8.032 | 8.119 | 8.168 | 0.088 |
| 0x6dbbd | 2097152 | 182720 | 132144 | 8.032 | 8.119 | 8.168 | 0.088 |
| 0x6dbc1 | 2097152 | 182720 | 132144 | 8.032 | 8.119 | 8.168 | 0.088 |
| 0x6dbc5 | 2097152 | 182720 | 132144 | 8.032 | 8.119 | 8.168 | 0.088 |
| 0x6dbc8 | 2097152 | 182720 | 132144 | 8.032 | 8.119 | 8.168 | 0.088 |
| 0x6dbcb | 2097152 | 182720 | 132144 | 8.032 | 8.119 | 8.168 | 0.088 |
| 0x6d990 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d991 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d993 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d995 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d997 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d999 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d99a | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9a1 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9a6 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9a9 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9b1 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9b9 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9be | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9c3 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9c8 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9cd | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9d2 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9d7 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9db | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9e0 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9e2 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6d9e5 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6d9e9 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6d9ed | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6d9f3 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6d9fb | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da02 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da09 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da10 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da14 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da1b | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da20 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da39 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da3c | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da42 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da45 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da4c | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da4f | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da74 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6da77 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db6d | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db72 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db7a | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db7e | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db83 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db86 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db8c | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db90 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6db93 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbcd | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dbd0 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dbd3 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbd6 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbd9 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbe0 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbe3 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbe8 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbf0 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dbf4 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc3b | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc3f | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc42 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc45 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc4b | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc4f | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc52 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc54 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dc57 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dcb0 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dcb3 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dcb6 | 261111 | 178380 | 18445 | 1.000 | 7.927 | 1.140 | 6.927 |
| 0x6dcbc | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dcc3 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dcc4 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dcc6 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dcc8 | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dcca | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dccc | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6dccd | 261111 | 22504 | 16179 | 1.000 | 1.000 | 1.000 | 0.000 |
| 0x6db5d | 260011 | 4571 | 14430 | 0.996 | 0.203 | 0.892 | -0.793 |
| 0x6db62 | 260011 | 4571 | 14430 | 0.996 | 0.203 | 0.892 | -0.793 |
| 0x6da7d | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6da80 | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6da84 | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6da87 | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6da8a | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6da8d | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6da92 | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6da96 | 1100 | 173809 | 4015 | 0.004 | 7.723 | 0.248 | 7.719 |
| 0x6db64 | 1100 | 119367 | 3764 | 0.004 | 5.304 | 0.233 | 5.300 |
| 0x6db69 | 1100 | 119367 | 3764 | 0.004 | 5.304 | 0.233 | 5.300 |
| 0x6da9c | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6da9f | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6daa3 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6daa6 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6daaa | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6daad | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dab0 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dab7 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6daba | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dac0 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dac4 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dac7 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dac9 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dacc | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dad2 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dad5 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6daf0 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6daf3 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dafa | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dafc | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6db00 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6db03 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6db05 | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6db0a | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6db0d | 0 | 54442 | 251 | 0.000 | 2.419 | 0.016 | 2.419 |
| 0x6dbf6 | 35 | 1014 | 983 | 0.000 | 0.045 | 0.061 | 0.045 |
| 0x6dbfd | 35 | 1014 | 983 | 0.000 | 0.045 | 0.061 | 0.045 |
| 0x6dc00 | 35 | 1014 | 983 | 0.000 | 0.045 | 0.061 | 0.045 |
| 0x6dc02 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc05 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc0c | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc0f | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc13 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc1a | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc20 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc25 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc28 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc2d | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc31 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc34 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6dc38 | 35 | 1014 | 0 | 0.000 | 0.045 | 0.000 | 0.045 |
| 0x6da60 | 0 | 243 | 15 | 0.000 | 0.011 | 0.001 | 0.011 |
| 0x6da65 | 0 | 243 | 15 | 0.000 | 0.011 | 0.001 | 0.011 |
| 0x6da6b | 0 | 243 | 15 | 0.000 | 0.011 | 0.001 | 0.011 |
| 0x6da6f | 0 | 243 | 15 | 0.000 | 0.011 | 0.001 | 0.011 |
| 0x6da72 | 0 | 243 | 15 | 0.000 | 0.011 | 0.001 | 0.011 |
| 0x6da51 | 0 | 87 | 15 | 0.000 | 0.004 | 0.001 | 0.004 |
| 0x6da53 | 0 | 87 | 15 | 0.000 | 0.004 | 0.001 | 0.004 |
| 0x6dc59 | 35 | 39 | 20 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc60 | 35 | 39 | 20 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc62 | 34 | 38 | 19 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc67 | 34 | 38 | 19 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc69 | 34 | 38 | 19 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc6e | 34 | 38 | 19 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc70 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc75 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc78 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc7b | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc7e | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc83 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc87 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc90 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc95 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc98 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dc9b | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dca0 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |
| 0x6dca3 | 33 | 37 | 18 | 0.000 | 0.002 | 0.001 | 0.002 |

Shared-address sums (addresses with cost in BOTH grow64 and growmix): 140 of 172 addresses; Ir on shared addresses: grow64 50520114 / growmix 14564359; addresses unique to grow64 hold 0 Ir, unique to growmix hold 1362439 Ir, unique to regrow hold 0 Ir.

### T3. Campaign history (facts read from the cited committed files of this tree)

| Lever (campaign) | Measured result (fact) | Constraint that fired | Source |
|---|---|---|---|
| FLUSH_N sweep 4/8/12/16 at TCACHE_CAP=16 (R25-3) | N=16: -1.5% bulk-free Ir but 2.42x Ir and 20x refill-count regression on oscillating live-set; N=4 and N=12 both show NO gate-1 win (+14.4% / +0.7%) and no gate-1 win means no flip: N=4 gate 2 burst 2334 vs baseline 2588 better but gate 3 oscillating 25845 vs 25719 worse; N=12 gate 2 2913 and gate 3 27761 both worse than baseline; weighted baseline N=8 remains unbeaten | oscillating live-set gate 3 kill | `docs/perf/R25_3_FLUSH_N_SWEEP_GATE.md:36-41; docs/perf/OPEN_ITEMS.md:1790-1797` |
| Magazine-free own-thread small free (P335) | grow64 x/b 0.968-0.976, growmix 0.976-0.990, wild 1.281-1.285, phase 1.193-1.219 | not-worse-in-any-cell fails in wild/phase | `docs/perf/P335_DIRECT_FREE_NO_GO.md:5-6` |
| Carve-first refill (P336) | grow64 x/b 0.892-0.934, but wild peak RSS x/b 1.724-1.726; find_segment Ir -97% in regrow | +10%/+64 MiB RSS band fails; merged Ok(0)/Err(()) review blocker | `docs/perf/P336_CARVE_FIRST_PROTOTYPE.md:1-4` |
| Uniform huge-page advice (P344) | VMA counts 5.7-8.6x lower, RSS ratio 1.000, time 0.985-1.011 (noise floor) | no time effect | `docs/perf/P344_VMA_UNIFORM_ADVICE_NO_GO.md:1-2` |
| Negative discovery cache (P345) | find_segment CALLS fall (grow64 32768->9 at scale 0.03125; CALL counts, not cache misses), RSS delta invisible at 3 decimals, time x/b interval contains 1 in 16 of 21 cells | "material and consistent" not met | `docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md:1-6` |
| 32-entry free-path own cache (P251/P250) | PR #339 +106..+150 Ir LTO from by-value HeapCore copy; in-place construction removed it; OWN_CACHE_SIZE raised 16->32 (historical transition) with the 9216->9472 B pin raise; CURRENT shipped value is 32 (`table_constants.rs:102`) | HeapCore byte budget | `docs/perf/P251_OWNCACHE32_IR.md:1-4; docs/perf/P250_HEAPCORE_IN_PLACE.md:1-4` |
| Refill scan-skip lever (ii), bounded negative scan in NULL-sidecar arm (P253 task #275) - NO-GO, never merged (measurement branch only, commit 83b7cc2654) | paired time head/base 95% interval contains 1 in ALL six G1 scenarios (grow64 0.997, grow1k 0.987, growmix 0.999, regrow 1.003, wild 1.008, phase 1.005) | NO-GO (separate campaign from the leaf pool GO) | `docs/perf/P253_REFILL_SCAN_SKIP_NOGO.md:1-8` |
| Leaf-chunk pool (P253 task #238) - GO, shipped | grow64 0.926 (9/9), grow1k 0.933 (9/9), growmix 0.965 (9/9), regrow 0.953 (9/9); wild 1.004, phase 1.002; grow1k faults 24997->9643; +7 Ir thin-LTO cold row | GO | `docs/perf/P253_G1_LEAFPOOL_LINUX.md:39-46` |
| Small-pool-adaptive regrow (P222) | NULL: no pooled-segment reuse on regrow in either arm | mechanism not exercised | `docs/perf/P222_PAIRED_RESULT.md:1-4` |
| Per-block flush cost micro-opt (R24-3..R28-1, GR-1) | isolated flush_class(8) = 449 Ir (56.1 Ir/block); five NO-GO-or-exhausted findings | region exhausted at per-block scope | `docs/perf/OPEN_ITEMS.md:440-441` |
| Flush-block/header prefetch (P325/P327) | within noise except grow64 +1.8..+2.4% on 3 of 4 hosts | regression | `docs/perf/P372_G1_SMALL_GAP_LEVER_RANKING.md table row 8 / s3.8` |
| B4 s11 per-class discovery cursor (shipped) | IAI A/B: +32 Ir on 16-byte small-object cells (+0.06-0.29%), 0 on large cells (CELL-level delta; per-probe cost UNESTABLISHED); B4_CURSOR_HITS/B4_CURSOR_MISSES counters exist but were NOT read in the P380 campaign | shipped; hit rate on G1 shapes unmeasured | `docs/perf/B4_CURSOR_IAI_AB_summary.csv; class_cursor.rs:88-98` |

### T4. L1-L7 verdicts (ceilings computed from T1; labels per the report's evidence rules)

| Lever | Verdict | Ceiling (computed) | Memory cost | What changes the verdict |
|---|---|---|---|---|
| L1 refill batch (frequency) | NO-GO as an implementable step (storage-gated) | 65.3 M Ir = half of grow64 find+carve self Ir under a true 2x ops/miss; share of grow64 gap 0.324 | naive 16->32 slots = +6272 B per Tcache vs 8 B headroom under the 9472 B pin: breaks it | a storage design clearing all four preconditions of the report s6 |
| L2 active-segment cursor measurement | DIAGNOSTIC CANDIDATE (measurement only; no behavioral prototype proposed — the shipped cursor IS the current behavior) | WHOLE observed self-Ir of find_segment_with_free_impl in grow64: 86023128 Ir = mean 656.3 Ir/call x 131072 calls = 20.5 Ir/op (a MEAN, not a per-call cap) = 42.6% of the grow64 WHOLE-PROCESS Ir gap (ir_sefer−ir_mi = 658464127−456758224 = 201705903, summary CSV); upper bound before cursor probe/invalidation costs; per-probe cost UNESTABLISHED (the +32 Ir IAI cell is not per-probe) | 0 new bytes: reuses the existing shipped 2 x SMALL_CLASS_COUNT (= 98 B in the cited default config) cursor in AllocCore, inside the HeapCore pin | callsite event-counter diagnostic on the G1 shapes, per path (scalar vs magazine batch): cursor hit->refill completes (mag) vs scalar hit->alloc completed; hit followed by later discovery in the same refill (mag only); miss->discovery (scalar Ok(None) / magazine drained-empty) vs magazine miss->Err short refill (no scan) vs scalar miss->Err propagated WITHOUT discovery; no-cursor->discovery; wrapper find calls; rescue (forced) DIRECT impl calls outside the entry wrapper — hits/(hits+find_calls) REJECTED as an avoiding-call fraction |
| L3 cheaper flush entry | DIAGNOSTIC CANDIDATE (group-count measurement experiment; behavioral prototype NO-GO) | THEORETICAL DIFFERENTIAL, not a realistic available ceiling: growmix 11.571556800000002 M Ir if EVERY entry fell to grow64's 193.5 Ir/call (differential share of growmix gap 0.954); regrow analog 0.2006196000000001 M Ir - per-entry 193.5-vs-707.7 is NOT quantitatively decomposed by T2 | 0 | a controlled group-count change in the SAME plain build (or a line-aware same build); T2 alone gives repeat frequencies only |
| L4 merge refill+carve | NO-GO (P336 precedent), redesign-only | P336 measured find_segment Ir -97% in regrow, killed by wild RSS 1.72x | P336's wild RSS failure must be designed away first | a protocol keeping distinct Ok(0)/Err(()) outcomes and free-reuse-before-bump |
| L5 wild/phase time-only gap | deferred (needs PMU host) | Ir gap approx 1: no Ir ceiling exists | n/a | one PMU session showing >= +0.15 misses/op in the two lane symbols |
| L6 extra zeroing growmix/regrow | UNESTABLISHED | page-zeroing samples are mixed sign (+20%/-13.5%/-4%): no ceiling | n/a | a zeroed-bytes counter, not samples |
| L7 try_drain_freelist_batch (regrow) | deferred pending decomposition | 31.2% of regrow top-8 user period (P380 T6); no per-entry decomposition exists | n/a | the same per-entry decomposition as this study |
```

## 3. Reading of the decomposition

### 3.1 Per-function table (T1) — frequency/cost split (CONFIRMED numbers)

Unchanged in substance from the previous draft, now generator-derived:

- grow64 enters the refill slow path 31.25 times per 1000 ops (0.031250
  calls/op, T1) against mimalloc's 7.8 (committed P380 T7); growmix/regrow
  enter less often than mi but pay more per entry (593.8/531.9 and
  707.7 vs grow64's 193.5 for flush). The grow64 gap is a FREQUENCY gap; the
  growmix/regrow gaps are per-entry cost gaps.
- `find_segment_with_free_impl` 656.3 Ir/entry in grow64 against 593.8 in
  growmix and 462.8 in regrow: same scan machinery, different executed cold
  arms (205/205/183 distinct instruction addresses) — direction CONFIRMED,
  per-arm attribution UNESTABLISHED (no line or branch data).

### 3.2 Disassembly facts (qualitative, fp build, artifact run 48274767299 — CORRECTED)

The previous draft repeated the committed P380 §3 claim that the `a_alloc` /
`a_dealloc` listings "contain no `call` instruction at all". **That claim is
FALSE and is corrected here** (re-verified directly from the artifact
listings; the committed P380 report is left unedited, see section 8):

- `objdump/grow64-sefer.1.0x4a2d0.disasm.txt` (symbol
  `g1_wild_judge::enabled::a_alloc`, `0x4a2d0..0x4a6a0`) contains **11 `call`
  instructions, every one of them an indirect GOT dispatch**
  (`call *0x7e4fe..0x7e607(%rip)`, all resolving to the same GOT entry
  `c8b60 <_DYNAMIC+0x6c0>`; e.g. at `0x4a553`, `0x4a56f`, `0x4a58b`, ...).
  These are the judge's dispatches to the OTHER allocator arms — mimalloc /
  the System allocator branches of the judge (the sefer arm itself is
  inlined, see below), one per non-sefer arm branch, NOT calls INTO sefer
  internals and NOT a generic "whichever allocator" dispatch. The same
  GOT-dispatch shape appears in `a_dealloc` (`0x52730` listing).
- **Transfers into the slow functions (re-checked in this iteration)**: no
  direct `call` or `jmp` transfer from the listed `a_alloc` / `a_dealloc`
  bodies into `refill_magazine_miss` / `refill_magazine_slow` or any of the
  three hot slow functions is present in the verified listings (the only
  calls are the indirect GOT arm dispatches above). The slow-path entry
  therefore lives in a symbol that is NOT among the hot-top-8 listings of
  the artifact (e.g. an inlined intermediate or a differently-outlined
  caller); no tail-call is inferred and no address is mapped across the fp
  and plain builds (the two builds' layouts are known to differ, section 1).
- What the "fully inline" finding actually establishes (CONFIRMED, weaker than
  the old wording): **sefer's fast path is inlined into the judge functions
  and there are no DIRECT `call` instructions to sefer helper symbols from
  `a_alloc`/`a_dealloc`** — the only calls present are the indirect GOT arm
  dispatches above. The P380 §3 conclusion that the hot path carries no
  out-of-line sefer call overhead therefore survives, but the letter of the
  old sentence ("no call instruction at all") is wrong.
- Slow-path call sites of the three hot functions (fp build, qualitative;
  branch/jmp shapes are NOT interpreted — only observed call sites are
  listed, no unsupported `jmp`-entry assumption is made):
  - `find_segment_with_free_impl` (`0x66e60` listing): direct calls to
    `process_ingress` (×2: `0x671f5`, `0x674e6`),
    `maybe_materialize_directory` (×3: `0x6723d`, `0x6795b`, `0x679ee`),
    `drain_segment_sidecar` (×4: `0x673ca`, `0x6763d`, `0x6787e`,
    `0x678fc`), one `memcpy@GLIBC_2.14` PLT call (`0x66fbb`), plus indirect
    GOT calls (`0x67979` → `c8700`, `0x67b90/0x67ba2/0x67bb4` → `c8b30`).
  - `flush_class_internal` (`0x6d5b0` listing): one direct call to
    `release_or_pool_empty_segment` (`0x6d8b6`) plus indirect GOT calls
    (`0x6d91b` → `c8b30`, `0x6d930` → `c8700`, `0x6d944` → `c8770`).
  - `try_carve_batch` (`0x72220` listing): one indirect REGISTER call
    `call *%r11` (`0x72c75`), indirect GOT calls (`c8748`/`c8b30`/`c8700`/
    `c89b0` groups), and one atomic site `lock incq (%rax)` (`0x726ad`).
- Atomic/lock sites remain scarce (0–2 per listing across the three
  functions; 2–3 in `try_carve_batch`'s cold tails) — the entry cost is table
  walks, re-checks and cold branches, not atomics (unchanged conclusion).

### 3.3 Flush: 253D decomposition vs the P380 per-entry numbers

Committed bookkeeping facts (`docs/research/253D_flush_run_bookkeeping.md`,
lines 62–95 = §1.2 per-instruction classification, lines 140–156 = §2 fixed
per-call cost): growmix `flush_class_internal` runs ≈7.967 segment-groups per
call with ≈1.011 blocks per group (772.39 Ir/call in THAT study's older
binary; fixed per-call cost 29 Ir/call = 21-instruction prologue incl. 9 Ir
`recycled_bases` zero-init + 8-instruction epilogue; per-run bookkeeping
grouping ≈30 Ir/outer: run setup 9 + accepted-count/`set_head` 9 +
live-counter/eligibility 9 + backedge 3); grow64 ≈1 group of ≈8.032
blocks/group.

Against P380 (this tree's run): grow64 193.5 vs growmix 707.7 Ir per
`flush_class_internal` entry (T1). The scenario comparison alone cannot
separate fixed from per-run/group cost because the lookup hit/miss mix and
branch mix change between scenarios — which is exactly why T2 was produced.

### 3.4 The per-address comparison (T2) — what the new table establishes

T2 is the one legal per-instruction comparison: same symbol, same plain
binary, same Callgrind build, addresses aligned across scenarios. Readings
(CONFIRMED arithmetic on generator output; mechanism labels marked):

- 140 of 172 addresses carry cost in BOTH grow64 and growmix; addresses
  unique to grow64 hold 0 Ir, unique to growmix 1,362,439 Ir, unique to
  regrow 0 Ir (script `flush_stats`). The function body is the same code;
  growmix executes extra per-call arms, it does not run different code.
- The highest per-call excess addresses (e.g. `0x6dba0..0x6dbb5`:
  8.032 executions per call in grow64 vs **15.046** executions per call in
  growmix, delta 7.014 EXECUTIONS PER CALL — these are measured per-call
  execution counts of one plain binary, not "once per group / twice per
  call" group claims). T2 by
  itself establishes ONLY repeat frequencies at identical addresses of one
  plain binary. What those addresses ARE — that the delta addresses are
  run-bookkeeping code and that the delta is the per-run/group multiplicative
  component — is INFERRED from 253D's classification of an OLDER build
  (`docs/research/253D_flush_run_bookkeeping.md`, fp-study); it is not
  established for this plain build (no line data), and a scenario change also
  changes lookup-hit/miss and branch paths, so address deltas mix several
  causes. The 15.046-vs-8.032 ratio is RELATED CAUTIOUSLY to 253D's ≈7.97
  groups/call figure (consistent in magnitude), but no "two groups per call"
  claim is made from T2 alone.
- Addresses at ≈1.0 exec/call in all scenarios (e.g. `0x6d990..0x6d995`) are
  executed once per call in every scenario; their per-call Ir is equal across
  scenarios, so a constant per-call frame cost is NOT the growmix excess
  (CONFIRMED at address level; again, its source role is inferred from 253D's
  older-build classification, not line-identified here).
- Arithmetic ceiling, labeled THEORETICAL DIFFERENTIAL: growmix per-entry
  707.7 − grow64 193.5 = 514.2 Ir/entry of scenario difference; × 22,504
  entries = 11,571,557 Ir (script `L3 ceiling`). This is the differential if
  EVERY growmix entry behaved like a grow64 entry — it is NOT a realistic
  available ceiling: no measured mechanism removes that whole differential,
  and 253D's fixed (29 Ir/call) vs per-run (≈30 Ir/outer) breakdown explains
  the MECHANISM on its own older build/workload but does not quantitatively
  decompose the P380 193.5-vs-707.7 difference (different build, different
  run). Whether a design can capture part of it is UNESTABLISHED until a
  controlled experiment changes the group count (see section 5 L3). T2 shows
  WHICH same-address instructions repeat and how often; the exact
  source-line/function sub-block of any address remains unidentified (no
  line symbols).

What T2 does NOT establish: the T2 comparison is legal, but it produces
repeat frequencies only. A causal fixed-vs-group split requires either a
controlled group-count change in the SAME plain build (one binary, one knob,
two profiles through this same T2 script) or a line-aware build with source
attribution. Scenario comparison cannot produce the split, and this document
does NOT claim that T2 proves the growmix excess is per-run multiplicative;
it reports the hypothesis as 253D-consistent, conditioned on that future
experiment.

### 3.5 Source cross-reference (functions named by this report; lines verified in this checkout)

| symbol | location | role in the small slow path |
|---|---|---|
| `a_alloc` / `a_dealloc` | `examples/g1_wild_judge/enabled.rs:169` / `:214` | judge-side wrappers: every G1 workload allocation/free enters the allocator here |
| `GlobalAlloc::alloc` / `dealloc` | `src/global/sefer_alloc/global_alloc.rs:98` / `:122` | global allocator entry; routes into the sefer path (fallback at `:41`) |
| `alloc_small` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:106` | small-class alloc entry: freelist pop first, refill miss path below |
| `refill_class` / `refill_class_bump` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:58` / `:133` | magazine refill (the slow path counted as "refill miss" in T1) |
| `find_segment_with_free` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:106` | discovery wrapper; `B4_FIND_SEGMENT_CALLS` incremented here at `scan.rs:108` under `bench-internals` |
| `find_segment_with_free_impl` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:224` | the O(segments) discovery scan (T1/T2 subject) |
| `try_drain_freelist_batch` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:509` | freelist drain (L7; 31.2% of regrow top-8 user period) |
| `carve_block_with_refill` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:63` | single-block carve used by the refill miss path |
| `try_carve_batch` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:831` | batch carve (T1/T2 subject) |
| `ingress` / `process_ingress` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/ingress_discovery.rs:61` / `:101` | routed-ingress (ghost P23) discovery side |
| `maybe_materialize_directory` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/directory.rs:61` | lazy directory materialization on the discovery path |
| `drain_sidecar_ingress` | `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs:503` | drain-side: foreign-free ingress sidecar drain |
| `flush_class_internal` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:654` | magazine flush, per-run grouping (T2 subject) |
| `flush_run` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:779` | one same-segment run inside `flush_class` |
| `free_magazine_full` | `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:709` (fast variant `:700`) | magazine-full free release path |
| `dealloc_small` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs:42` | small-class free entry |
| `pop_from_class_cursor` / `batch_drain_from_class_cursor` / `alloc_small_via_discovery` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs:157` / `:179` / `:213` | the L2 cursor probe paths (scalar and magazine batch) |
| `refill_magazine_miss` | `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:765` | magazine-empty dispatch: depot reload attempt, else falls into `refill_magazine_slow` (the T1 "refill miss" slow path) |
| `refill_magazine_slow` | `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:816` | outlined cold refill path (depot reload, Large-descriptor obligations, segment refill) |
| `drain_segment_sidecar` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:163` | discovery-side sidecar drain of one segment |
| `release_or_pool_empty_segment` | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs:204` | empty-segment release/pool return on the deallocation side |
| `dbg_b4_cursor_counters` / `dbg_b4_collapse_counters` | `src/global/sefer_alloc/diag.rs:135` / `:58` | diagnostic counter readers (bench-internals) |

## 4. L2 — the existing persistent per-class active-segment cursor (new section)

The lever named "L2 = persistent active segment per class" ALREADY EXISTS in
shipped code — it is the B4 §11 per-class discovery cursor, not a
`FLUSH_N`-style knob, and no new storage is required to evaluate it:

- **Mechanism (CONFIRMED, source)**: `small_class_cursor: [u16;
  SMALL_CLASS_COUNT]` (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/
  alloc_core_impl.rs:312`, `CLASS_CURSOR_NONE = u16::MAX` at `:244`) remembers,
  per small class, the slot id of the segment the last discovery served from.
  Before every discovery the cursor is probed FIRST — in the scalar path
  (`pop_from_class_cursor`, `find_segment/class_cursor.rs:157-173`, called from
  `alloc_small_via_discovery` `:213-228`) and in the magazine batch-drain path
  (`batch_drain_from_class_cursor`, called at
  `alloc_core_small_magazine.rs:383-386` — the call site sits immediately
  BEFORE `find_segment_with_free`). A probe validates the hint
  (`cursor_probe_base` `:106-151`: slot non-null, kind Small/Primordial,
  write-once header `segment_id == slot`, not `small_cur`, bin head non-empty,
  NUMA-node match under the feature); on a HIT the block is served with NO
  discovery on THAT refill-loop iteration;
  on a stale/empty miss the cursor is kept (empty-bin) or cleared (stale) and
  **discovery still runs, starting one slot AFTER the
  cursor's slot** (`class_cursor_scan_start`, `:29-36`) — a miss is never a
  trusted negative. IMPORTANT MECHANICS (source-verified): in the magazine
  refill loop (`alloc_core_small_magazine.rs:368-410`) a cursor hit (`n !=
  0`) makes the loop `continue` — it bypasses discovery only on THAT
  iteration, and the loop may iterate again and invoke discovery LATER IN
  THE SAME refill; in the scalar path (`alloc_small_via_discovery`,
  `class_cursor.rs:213-228`) a cursor miss falls straight into
  `find_segment_with_free` (`scan.rs:106`, which increments
  `B4_FIND_SEGMENT_CALLS` at `scan.rs:108`). A `try_drain_freelist_batch`
  `Err(())` on a cursor branch returns a SHORT refill (`return filled`)
  without any scan. The OOM rescue path calls
  `find_segment_with_free_forced` (`scan.rs:127` → `find_segment_with_free_impl`)
  OUTSIDE the counted wrapper — rescue impl calls never increment
  `B4_FIND_SEGMENT_CALLS` but DO appear as impl `calls=` in Callgrind
  (relevant to the §5.1 crosscheck).
- **Distinct from prior campaigns** (all three verified against their
  reports): P336 carve-first reordered discovery vs carving and died on wild
  RSS; P345's negative-discovery cache reduced discovery CALL COUNTS (grow64
  32,768→9 at scale 0.03125 — CALL counts, not cache misses) by trusting a
  negative, and its time gain was small and host-dependent; the cursor is a
  POSITIVE hint with no negative trust, shipped before P345, and P345's
  failure does not bound it. Exact negative-trust additions to the cursor are
  rejected on P345's evidence (section 5).
- **P257 comparison caveat** (corrected framing): `docs/research/
  257_discovery_scan_design.md:85-127` reports ≈14.549 slot-loop visits per
  find call and 656.3 Ir/call for grow64 — but that is a DIFFERENT run of a
  DIFFERENT binary snapshot (p375-audit); its counts must never be mixed into
  the P380-run arithmetic. What carries over is structural: the P380 grow64
  scan cost (656.3 Ir/call, 131,072 calls) is consistent with a
  slot-loop-dominated scan, so eliminating find calls actually avoided by a
  cursor hit removes at most the MEAN 656.3 Ir per avoided call (mean, not
  a per-call cap; upper bound before probe/invalidation costs, section 4).
- **What the 131,072 count is (and is not)**: it is the actual Callgrind
  `calls=` count of `find_segment_with_free_impl` — discovery scan
  invocations reaching the wrapper. Each such call STARTS a scan, but a scan
  is not necessarily a full linear pass over the directory: the scan may
  return on a directory hit or terminate early, so these calls must not be
  labeled "full scans". P380's counts alone also say NOTHING about cursor
  hits: a P380 counter cannot reveal whether a call was preceded by a cursor
  hit (which would have avoided the wrapper find entirely) or which scan
  path served it (UNESTABLISHED).
- **The required counter/measurement already exists but was NOT read in the
  P380 campaign**: `B4_CURSOR_HITS` / `B4_CURSOR_MISSES`
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/counters.rs:115,
  :122`, `bench-internals`-gated), exposed as
  `SeferAlloc::dbg_b4_cursor_counters()`, and
  `B4_FIND_SEGMENT_CALLS` via `SeferAlloc::dbg_b4_collapse_counters()[0]`
  (`alloc_core/mod.rs:249-256`). IMPORTANT SCOPE CAVEAT: the existing
  producer that emits `b4_cursor_hits`/`b4_cursor_misses` per window,
  `examples/b4_collapse_probe.rs:380-396` (summarized by
  `scripts/b4_cursor_probe_summary.mjs`, exercised by
  `tests/b4_class_cursor_discovery_burst.rs:151-188`), is a larson/mstress
  MULTI-THREAD collapse probe — its workloads are NOT the G1 scenarios, so
  its counters cannot be read as a G1 profile. The G1 judge
  (`examples/g1_wild_judge/enabled.rs`) currently reports only U31
  discovery-scan counts (`dbg_b4_u31_discovery_scans`); it does NOT print
  `b4_find_segment_calls` or the cursor counters today (see section 5.1).
  The P380 artifact contains NO cursor counter, therefore **no share of the
  131,072 grow64 find calls may be attributed to cursor hits or misses from
  this artifact** (UNESTABLISHED). The honest ceiling statement: the WHOLE
  observed self-Ir of `find_segment_with_free_impl` in grow64 is 86,023,128
  Ir = mean 656.3 Ir per call × 131,072 calls = 20.5 Ir/op as a MEAN (656.3
  is the mean per call, NOT a cap for any individual call). This whole
  self-Ir is the UPPER BOUND on what eliminating find calls could save —
  before cursor probe / invalidation costs, which are NOT subtracted and
  whose per-probe cost is UNESTABLISHED (the +32 Ir delta in one IAI cell of
  `docs/perf/B4_CURSOR_IAI_AB_summary.csv` is a CELL-level A/B delta, not a
  per-probe cost) — and it amounts to ≈42.6% of the grow64 sefer−mi Ir gap
  (86,023,128 / 201,705,903 = 42.66%, script-printed; the denominator
  201,705,903 is the WHOLE-PROCESS grow64 Ir gap, defined as
  `ir_sefer − ir_mi` = 658,464,127 − 456,758,224, from the committed
  `docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS_summary.csv` `grow64` row —
  whole-process Callgrind Ir, NOT an allocator-only gap) at a hypothetical
  avoiding-call fraction of 1.0; the realizable gain is that fraction × the
  ceiling, with the fraction to be measured by the event-counter run below.
- **Memory and ownership (CONFIRMED, CORRECTED)**: the cursor costs
  2 × `SMALL_CLASS_COUNT` = 98 B per `AllocCore` in the cited default
  config. `SMALL_CLASS_COUNT` is FEATURE-DEPENDENT, not a constant 49:
  `SIZE_CLASS_TABLE.len()` (`crates/core/sefer-segment/src/support/
  size_classes.rs:238`) is 49 in the default/`production` composition, 55
  under `medium-classes`, and 58 under `medium-classes-wide`
  (`segment_directory/mod.rs:27`); "49" applies only to the cited build.
  The cursor field lives in `AllocCore`
  (`alloc_core_impl.rs:312`), and `HeapCore` contains `AllocCore` BY VALUE
  (`pub(crate) core: AllocCore`, `crates/core/sefer-registry/src/registry/
  heap_core/core.rs:113`) — so the cursor IS part of the 9,472 B `HeapCore`
  pin (`core.rs:271` `assert!(size_of::<HeapCore>() <= 9472)`): the shipped
  B4 change already consumed 98 B of that pin budget per heap, and any
  future L2 storage growth competes for the SAME remaining headroom the L1
  analysis measured (~8 B). The previous draft's "NOT in HeapCore — the pin
  untouched" wording was WRONG and is withdrawn. The field doc records the
  real multiplier: it is inline in every registry
  `HeapSlot` (`MAX_HEAPS` = 4096), i.e. ≈393 KiB worst-case registry-wide
  footprint ALREADY PAID by the shipped B4 change (`alloc_core_impl.rs:308-312`).
  A "true pointer per class" design (8 B × `SMALL_CLASS_COUNT` × 4096 ≈
  1.57 MiB registry-wide in the default config)
  was evaluated and REJECTED for this reason — the slot-id+`base_at()` design
  is the correct representation; no duplicate pointer is added.
- **Invalidation / ABA (CONFIRMED from source)**: cursors store the
  write-once header `segment_id` (slot), never a pointer; the slot's current
  base is re-read fresh via `table.base_at(slot)` so a recycled slot reads
  NULL and a stale cursor can never name unmapped memory
  (`alloc_core_impl.rs:309-311`); explicit invalidation at segment
  release/recycle (`invalidate_class_cursor_for_slot`, gated
  `alloc-decommit`) and full clear at heap (re-)claim / cold-trim directory
  release (`invalidate_all_class_cursors`, `:60-78`). Correctness of the
  probe protocol is enforced by `tests/b4_class_cursor_discovery_burst.rs`.
- **P23 / P10 / P12 interaction**: the probe is owner-private single-writer
  (no new atomics; 0–2 `lock` sites in the whole listing are pre-existing);
  on a miss the ingress poll and discovery still run, so the routed-ingress
  semantics (ghost P23) are preserved by construction; the batch drain uses
  the same owner primitives as discovery's own drain, adding no P10
  owner-drain or P12 depot protocol surface. No protocol file changes are
  required for the measurement candidate below.

**L2 verdict: CANDIDATE — as a diagnostic measurement first, with a runtime
refinement strictly conditional on its outcome** (section 5).

## 5. L1–L7 decisions

Table T4 (generator-emitted, section 2 block) carries the computed ceilings.
Decisions, one per lever:

- **L1 (refill batch / magazine storage) — NO-GO as an implementable step.**
  Unchanged from the previous draft's correction: the magazine physically
  holds `TCACHE_CAP = 16` slots; naively doubling `PerClass` 16→32 adds
  +6,272 B per inline `Tcache` against 8 B headroom under the 9,472 B pin —
  it breaks the pin DEFINITELY. (Layout facts, source-verified against the
  CURRENT `#[repr(C)]` layout (`tcache.rs:231-245`, `:305-320`, const-asserts
  `:338-369`): `PerClass` is 136 B at 64-bit with both features — with the
  declaration order `count`, `parked`, `ovf`, `marks`, `virgin_mask` (when
  `virgin-zero-skip`), `limit`, `slots`, `count: u8` sits at offset 0
  (`parked` 1, `ovf` 2, `marks` 3), `virgin_mask: u16` at offset 4 when
  cfg'd (`limit` at 6, or `limit` at 4 when the mask is off), and
  `slots: [*mut u8; 16]` starts at offset 8, so `slots[15]` sits at offset
  128. The slots-at-offset-0 / `count`-at-128/130 layout quoted in the
  previous draft is the HISTORICAL pre-`repr(C)` `repr(Rust)` layout
  recorded in the source comments (`tcache.rs:218-223`), not the shipped
  one. The in-tree asserts (`tcache.rs:74-83`, `offset_of!` checks at
  `:338-369`) pin OFFSETS only — they constrain layout, they do NOT prove
  any one-cache-line placement (physical cache-line sharing depends on
  placement and the slot accessed, `tcache.rs:207-210`), and `slots[15]`
  at offset 128 sits outside the counter's leading 64-byte line. No
  "one-cache-line" claim is made anywhere in this
  document.) **CORRECTED REFERENCE**: the four storage pre-conditions are
  NOT in this document's §6 (which is the config-compatibility section);
  they belong to the earlier draft's storage step. Restated against verified
  in-tree constraints, any L1 storage design must clear: (1) the 9,472 B
  `HeapCore` pin (`core.rs:271`) with the shipped cursor already inside it;
  (2) `TCACHE_CAP <= 16` (u16 `virgin_mask`, `tcache.rs:74-76`) and the
  power-of-two slot-indexing assert (`:81-83`); (3) no field added to
  `LargeCacheConfig` (section 6); (4) not-worse-in-any-scenario paired
  evidence (P335 precedent). **Alternative L1 carriers evaluated and
  rejected (source-verified)**: the per-segment `BinTable` free lists
  ALREADY serve excess blocks on the scalar carve path
  (`find_segment/scan.rs:52` area — `carve_block_with_refill` pushes
  `REFILL_BATCH = 31` extra carved blocks onto their OWN segments'
  `BinTable[class_idx]`), so free/reuse state retention exists — but that
  neither creates a LARGER magazine batch (`TCACHE_CAP` still caps the
  magazine) nor avoids the discovery LOOKUP path (a `BinTable` hit still
  requires finding the segment first); the depot reload path
  (`refill_magazine_miss`, `hot.rs:765`) and the foreign-free side-table
  (`sidecar_drain.rs`) serve different protocols (depot hand-off, cross-
  thread publication), not per-thread magazine capacity; a dedicated
  per-class segment freelist duplicates what the `BinTable` bins already
  encode. None of the four changes the frequency/lookup economics L1
  targets, so L1 stays closed until the L2 measurement says how much
  frequency remains uncaptured.
- **L2 (active-segment cursor) — DIAGNOSTIC CANDIDATE (consistent with the
  T4 table and section 5.2); the shipped cursor IS the current behavior, so
  no behavioral L2 prototype is proposed. The selected candidate is ONLY the
  diagnostic measurement of section 5.1.**
- **L3 (cheaper flush entry) — DIAGNOSTIC CANDIDATE: the group-count
  experiment.** Ceiling 11,571,557 Ir in growmix (95% of the growmix sefer-mi
  Ir gap of 12,129,384) and 200,620 Ir in regrow (script-printed). That
  ceiling is a THEORETICAL DIFFERENTIAL (grow64's per-entry cost applied to
  every growmix entry), not a realistic available ceiling: T2 does not
  quantitatively decompose 193.5 vs 707.7 (section 3.4) — it establishes
  repeat frequencies at shared addresses only; the "per-run multiplicative
  on run-bookkeeping addresses" reading is 253D-consistent inference, not a
  measured split. The remaining gate is a controlled experiment: one
  group-count knob change profiled in the SAME plain build (or a line-aware
  same build), through the same T2 script. Per-block work stays bounded
  NO-GO by R24-3..R28-1.
- **L4 (merge refill+carve) — NO-GO (P336 precedent); redesign-only**, same
  three structural requirements as before (distinct `Ok(0)`/`Err(())`,
  free-reuse-before-bump, early `kind_at`/routed-ingress order preserved).
- **L5 (wild/phase time-only gap) — DEFERRED** (needs a PMU host; the
  falsifiable prediction and closure rule are unchanged).
- **L6 (extra zeroing growmix/regrow) — UNESTABLISHED** (committed samples
  have mixed sign; needs a zeroed-bytes counter, not samples).
- **L7 (`try_drain_freelist_batch`, 31.2% of regrow top-8 user period) —
  DEFERRED pending the same per-entry decomposition** before any prototype;
  any change must keep the P10 owner-drain protocol.

### 5.1 The first (and only) candidate of this iteration: L2 cursor event-rate measurement

A diagnostic candidate — no production change, no storage, no config, zero
default-path Ir by construction. The current cursor is ALREADY the shipped
active-segment hint (B4 §11); no new L2 runtime code is a candidate until
the measurement shows uncovered events:

- **Event semantics and metric validity (source-verified; CORRECTED — the
  previous draft's `hits/(hits+find_calls)` estimate is REJECTED
  entirely)**: the call-graph mechanics make a simple ratio invalid:
  - a cursor hit in the magazine refill loop makes that loop `continue`
    (`alloc_core_small_magazine.rs:387-394`); it bypasses discovery only on
    THAT iteration, and the same refill may later invoke discovery — hit and
    find-call are NOT exclusive, per-op events;
  - a cursor miss falls into discovery (`batch_drain_from_class_cursor` →
    `find_segment_with_free`), but a `try_drain_freelist_batch` `Err(())` on
    the cursor branch returns a SHORT refill (`return filled`) with NO scan
    (`alloc_core_small_magazine.rs:378-382`) — a miss does not always
    produce a find call either;
  - the scalar path (`pop_from_class_cursor` → `alloc_small_via_discovery`,
    `class_cursor.rs:157-228`) is NOT unconditional either: a scalar miss
    can propagate `Err(())` (class-spill OOM from popping the cursor
    segment) STRAIGHT to the caller via `?` (`class_cursor.rs:213-215`)
    WITHOUT any discovery find call; only the `Ok(None)` outcome falls into
    discovery. A scalar HIT returns immediately — the "hit then later
    discovery in the same refill" event exists ONLY on the magazine batch
    loop;
  - the OOM rescue calls `find_segment_with_free_forced`
    (`scan.rs:127`) → `find_segment_with_free_impl` OUTSIDE the counted
    wrapper (`scan.rs:106-108`): those impl calls increment Callgrind
    `calls=` but NOT `B4_FIND_SEGMENT_CALLS`, so even the Callgrind
    crosscheck identity cannot hold without a rescue counter;
  - `B4_CURSOR_MISSES` counts probe failures for an ALREADY-EXISTING cursor
    only; a no-cursor state does not increment misses; one hit has no
    guaranteed 1:1 relationship to one alloc op.
  Therefore `hits/(hits+find_calls)` and `hits/(hits+misses)` are BOTH
  rejected as avoiding-call fractions; no fraction is computed from raw
  cumulative counters alone.
- **Measurement plan (design-only; callsite event counters in ONE measured
  window)**: instead of ratios of cumulative atomics, the diagnostic build
  instruments the DECISION POINTS with explicit outcome counters (all
  `bench-internals`-gated, design names only — nothing implemented here):
  `cursor_hit_refill_completed` (magazine batch: hit and the refill loop
  finishes without a later discovery), `cursor_hit_followed_by_discovery`
  (MAGAZINE BATCH ONLY: hit, loop `continue`, discovery still invoked later
  in the SAME refill — no scalar analog, since a scalar hit returns
  immediately and completes the alloc), `cursor_hit_alloc_completed`
  (scalar: hit serves the alloc with no discovery),
  `cursor_miss_then_discovery_scalar` (scalar `Ok(None)` ONLY → wrapper
  find) and `cursor_miss_then_discovery_magazine` (batch drained empty →
  discovery), `cursor_miss_short_refill` (MAGAZINE: the `Err(())` short
  refill, `return filled`, no scan) and
  `cursor_miss_scalar_error_propagated` (SCALAR `Err(())`: propagated to
  the caller with NO discovery call — a DISTINCT event from the magazine
  short refill), `no_cursor_then_discovery_scalar` /
  `no_cursor_then_discovery_magazine` (the no-cursor fast path, PER PATH,
  NOT counted by hits or misses, which tally cursor-present outcomes
  only), plus the existing wrapper `B4_FIND_SEGMENT_CALLS` and a NEW
  `find_impl_forced_rescue_calls` counter AT the rescue call site —
  OUTSIDE the counted wrapper (`scan.rs:106-108`). The baseline
  `B4_CURSOR_HITS` / `B4_CURSOR_MISSES` events are COARSE outcome tallies
  and are DISTINCT from the detailed per-call-site events above: they
  count probes, not the path-specific outcomes, and neither set is
  derivable from the other. Each detailed counter is a direct observation
  of one edge of the decision graph above. The counters report EVENT
  POPULATIONS and are compared ONLY against a NAMED behavior scheme
  (below); no "avoidable-event fraction" such as
  `hit_followed_by_discovery − discovery-callable` is computed, and none
  CAN be, until an exact counterfactual scheme AND the event identities
  establish one. Hits and misses remain outcome counts for the
  cursor-PRESENT state only (the no-cursor fast path increments neither),
  and each event above names its path (scalar vs magazine batch)
  explicitly.
- **Comparison against the specific candidate scheme (required by this
  revision)**: the measured event mix is compared explicitly between the
  CURRENT shipped hint behavior (probe → hit bypasses one iteration; miss
  keeps/clears cursor and always runs discovery; never a trusted negative)
  and the PROPOSED alternative behavior(s) under consideration (e.g.
  cursor-promotion on refill, or any change to what a hit skips). The
  decision-relevant question is: which of the measured event populations
  would the alternative actually change, and by how much — i.e. the
  measurement must name the scheme it evaluates. If no specific alternative
  scheme is on the table, the diagnostic still stands (it measures the
  shipped cursor's coverage), but no behavioral conclusion is drawn.
- **What changes the decision (pre-registered)**: the diagnostic DECIDES
  between (a) "cursor coverage is already material on the G1 growth shapes"
  — then a behavioral refinement specification would be drafted SEPARATELY
  (not part of this document) and would go through the full section 7
  gates; (b) "coverage is negligible" — then L2 is closed as NO-GO with the
  measured event counters recorded; (c) "the event mix cannot be
  attributed" (e.g. hits dominated by `followed_by_discovery`) — then L2 is
  closed as UNDECIDED and L3's group-count experiment becomes the next
  candidate. There is NO fraction threshold (no ≥ 0.5 rule); the criteria
  are the measured event populations themselves.
- **Measurement vehicle (design-only plan; nothing implemented here)**:
  extend the bench-internals reporting of the G1 judge
  (`examples/g1_wild_judge/enabled.rs`) AFTER the timed region —
  simultaneously reporting the per-run deltas of
  `SeferAlloc::dbg_b4_collapse_counters()[0]` (`B4_FIND_SEGMENT_CALLS`),
  `SeferAlloc::dbg_b4_cursor_counters()[0]`/`[1]` (`B4_CURSOR_HITS` /
  `B4_CURSOR_MISSES`; note the no-cursor caveat above), and the op count.
  Today the judge prints only U31 scan counts
  (`dbg_b4_u31_discovery_scans`); the cursor/producer example
  (`examples/b4_collapse_probe.rs`) runs larson/mstress multi-thread
  workloads, which are NOT the G1 scenarios and must not be used as a G1
  profile (`b4_collapse_probe` is NOT the measurement vehicle).
- **Counter storage semantics (source-verified)**: `B4_CURSOR_HITS`,
  `B4_CURSOR_MISSES` (`counters.rs:115, :122`) and
  `B4_FIND_SEGMENT_CALLS` (`counters.rs:15`) are process-global
  `pub static AtomicU64` with NO run-start reset API anywhere in the tree;
  they accumulate for the whole process lifetime under `bench-internals`.
  The G1 judge runs exactly ONE scenario per process, but process startup,
  allocator warm-up and the untimed setup portion of the scenario still
  increment them, so a "final value" is NOT a timed-region value. The
  harness must therefore take a baseline snapshot BEFORE the timer starts
  and a second snapshot AFTER the timer ends, reporting only the
  delta between the two — this IS a (minimal, diagnostic-build-only)
  change to `examples/g1_wild_judge/enabled.rs`, listed in the
  instrumentation task of section 5.2. Counters are never reset in place.
  No one-to-one hit↔call↔op identity is assumed; it is what the
  trace/counter crosscheck above must establish before any fraction is
  computed.
- **Coverage**: all FIVE G1 scenarios at the P380 scale, reported per
  scenario; the paired timed rotation and the profiled (Callgrind) pass
  stay SEPARATE slots — counters are read only from the diagnostic
  bench-internals build, never mixed with paired time numbers.
- **Protocol**: a `p380_profile_slot.yml`-shaped diagnostic slot
  (bench-internals diagnostic build; NO paired timed rotation in the same
  slot, no GO/NO-GO acceptance): record the judge's post-timed-region
  counter deltas (find calls, cursor hits, cursor misses, ops) per
  scenario, and — in a separate profiled slot only — the Callgrind
  `calls=` count of `find_segment_with_free_impl` for the trace/counter
  crosscheck above; report like P380 (generated tables, committed in-slot
  summary). The diagnostic build's overhead is excluded by construction,
  exactly as in the P380 slot split.
- **Decision rule (pre-registered here, revised)**: the diagnostic's own
  output is the callsite event-counter table per scenario (measurement plan
  above); its consequences are the pre-registered "what changes the
  decision" cases. If the event populations show material avoidable
  discovery AND a specific alternative scheme is identified, L2 MAY promote
  to a separately specified behavioral slot (through the full gate of
  section 7); otherwise L2 is closed (NO-GO or UNDECIDED) with the measured
  event counters recorded, and L3's group-count experiment becomes the
  next candidate. There is NO fraction threshold (no ≥ 0.5 rule).
- **Tests/CI**: none new are required for the measurement (the counter scope
  is already classified and its oracle test exists; `bench-internals`
  gating makes zero default effect structural). If a runtime refinement is
  later proposed, it inherits the existing gates: default-path Ir gate
  (section 7), IAI A/B (the CELL-level +32 Ir small-cell delta of
  `docs/perf/B4_CURSOR_IAI_AB_summary.csv` is an aggregate reference only;
  PER-PROBE cost is UNESTABLISHED and any behavioral proposal must measure
  it), and the ghost inventory rules for any new ordered site.
- **Explicitly disallowed by this document**: naive `TCACHE` 16→32 widening
  (breaks the HeapCore pin, +6,272 B — section 5 L1); negative-trust
  additions to the cursor (P345 evidence); any per-class true-pointer hint
  duplicating the cursor (registry-wide ×4096 cost for no measured benefit).

### 5.1.1 Standalone design-only plan / GO-NO-GO for the L2 diagnostic (design only — NOTHING implemented by this document)

This is a measurement/diagnostic candidate, NOT a runtime optimization: no
L2 runtime code is proposed or guaranteed here, and no paired 1.1
acceptance is defined for the diagnostic arm itself. The default build is
unchanged; a "default IAI 0 delta" gate does NOT apply to the diagnostic
feature arm (it only becomes applicable to a LATER behavioral refinement,
see the conditional stage below).

**Exact additive diagnostic-only fields/counters** (design target file:
`examples/g1_wild_judge/enabled.rs`, `bench-internals`-gated only,
appended JSON keys, mirroring the Task #362 pattern at
`enabled.rs:805-847`):
- snapshot of the EXISTING process-global counters BEFORE the timed region
  (before `let t = Instant::now()` at `enabled.rs:503`):
  `B4_FIND_SEGMENT_CALLS` (`dbg_b4_collapse_counters()[0]`),
  `B4_CURSOR_HITS` / `B4_CURSOR_MISSES` (`dbg_b4_cursor_counters()[0]`/`[1]`).
  This SNAPSHOT-ONLY read of EXISTING counters adds NO new atomic static
  and NO R2 ghost inventory BY ITSELF.
- HOWEVER, the section 5.1 callsite outcome events
  (`cursor_hit_refill_completed`, `cursor_hit_followed_by_discovery`,
  `cursor_hit_alloc_completed`, `cursor_miss_then_discovery_scalar`,
  `cursor_miss_then_discovery_magazine`, `cursor_miss_short_refill`,
  `cursor_miss_scalar_error_propagated`,
  `no_cursor_then_discovery_scalar`, `no_cursor_then_discovery_magazine`)
  and `find_impl_forced_rescue_calls` REQUIRE NEW bench-internals
  diagnostic counters at their decision/call sites. Whichever storage
  implementation is chosen, each such counter IS a new ordered counter
  site and MUST be classified in `ghost-rules.json` under the R2
  scope/inventory and have a corresponding scope test/fixture BEFORE any
  use. Phase 1 of this document does NOT implement them: they are
  PROPOSED requirements only, and NO claim is made that the existing
  counters suffice or that "no R2 update" holds for the full design.
- appended delta fields in the post-timed report (after the timer stops,
  `enabled.rs:805+`): raw deltas of `B4_FIND_SEGMENT_CALLS`
  (`"find_calls_delta"`), `B4_CURSOR_HITS` / `B4_CURSOR_MISSES`
  (`"cursor_hits_delta"` / `"cursor_misses_delta"`) and the op count
  (`"ops"`, already emitted at `enabled.rs:987`) with per-op keys
  `"find_calls_per_op"`, `"cursor_hits_per_op"`, `"cursor_misses_per_op"`.
  NO ratio of these counters is emitted as an "avoiding-call fraction" —
  `hits/(hits+find_calls)` is rejected outright (section 5.1 event
  semantics). The avoiding-capability evidence is the SECTION 5.1 callsite
  event-counter set (design, per path: `cursor_hit_refill_completed` and
  `cursor_hit_followed_by_discovery` (magazine batch only),
  `cursor_hit_alloc_completed` (scalar),
  `cursor_miss_then_discovery_scalar` /
  `cursor_miss_then_discovery_magazine`, `cursor_miss_short_refill`
  (magazine), `cursor_miss_scalar_error_propagated` (scalar, no
  discovery call), `no_cursor_then_discovery_scalar` /
  `no_cursor_then_discovery_magazine`,
  `find_impl_forced_rescue_calls`), reported as raw event counts over the
  same one measured window, snapshotted before the timed region like the
  existing atomics. Counters are never reset in place
  (no reset API exists in the tree, `counters.rs:15, :115, :122`); the
  diagnostics are the ONLY output path for these deltas (no behavior
  change, no alloc-path read).

**Scenario and per-op normalization**: all five G1 scenarios at the P380
scale, one scenario per process; per-op values are
`counter_delta / run.ops` using the judge's existing `ops` counter — a
ratio, not an Ir claim; no per-line Ir numbers are asserted (raw line
Ir = 0 as always).

**Cross-check with Callgrind calls**: in a SEPARATE profiled slot,
compare the diagnostic `find_calls_delta` against the Callgrind
`calls=` count of `find_segment_with_free_impl`
(`scan.rs:224`, one `calls=` entry per profiled scenario process).
WINDOW CAVEAT (measurement-plan semantics; no new experiment): the
committed Callgrind `calls=` counts are WHOLE-PROCESS counts at scale
0.125 (process startup included), while the bench-internals judge
snapshots its deltas before `Instant::now` and reads them after the timed
workload — the two windows are NOT the same, so the committed T1 counts
must NOT be claimed equal to the judge deltas in any scenario; Callgrind
serves as OVERALL CONTEXT only. A correct per-scenario comparison
requires a NARROWLY SPECIFIED separate timed-window Callgrind setup —
Callgrind client-request instrumentation (`CALLGRIND_START/STOP_
INSTRUMENTATION`) or a dump bracketing exactly the timed workload, or an
in-window impl call count — so both sides count the same window.
Acceptance for the crosscheck (event identity), under that matched
window only: the two counts agree for every scenario AFTER accounting
for the known exclusions — the OOM rescue path calls
`find_segment_with_free_forced` (`scan.rs:127`) →
`find_segment_with_free_impl` as a DIRECT impl caller OUTSIDE the counted
P380 entry wrapper (`scan.rs:106-108`), so Callgrind impl `calls=` =
wrapper calls + rescue direct calls; the diagnostic must therefore also
report `find_impl_forced_rescue_calls` and the identity is
`find_calls_delta + rescue_delta == cg_impl_calls`. If the runner slot
cannot mark the same window, there is NO identity proof and the decision
stays DIAGNOSTIC-ONLY — a diagnostic-only NO-GO for behavioral
refinement (stop; no fraction is promoted — none is computed in the first
place under the section 5.1 metric rejection).

**Bench-internals vs clean paired separation**: the diagnostic arm runs
ONLY in the bench-internals diagnostic slot; paired timed rotations and
the profiled Callgrind pass stay separate slots, exactly as the P380
slot split. No diagnostic key ever enters a paired-time report.

**Design-only test/oracle names (nothing created here; the current B4
cursor tests stay untouched)**: a NEW test file, provisionally named
`tests/g1_judge_diag_counters.rs` (design name only), would check: (a)
no-cursor semantics — a fresh allocator with cursor `CLASS_CURSOR_NONE`
(`alloc_core_impl.rs:244`) increments neither hits nor misses; (b) a
cursor hit increments `B4_CURSOR_HITS` and never enters
`find_segment_with_free_impl`; (c) a stale-cursor miss increments
`B4_CURSOR_MISSES` AND still runs discovery (a miss never suppresses
discovery); (d) snapshot-delta arithmetic — deltas are non-negative and
equal `after − before` (monotone atomics), never absolute values. The
existing `tests/b4_class_cursor_discovery_burst.rs` keeps passing
unchanged.

**Conditional paired/CI next-stage schema and gates** (apply ONLY if the
crosscheck-proved event identity holds AND the measured event populations
show material avoidable discovery AND a specific alternative scheme has
been named): then a separately specified behavioral
refinement would enter the section 7 gates — default-path 0-Ir-growth
gate, IAI A/B (CELL-level reference only; per-probe cost must be measured
by that proposal), and machine-code equivalence with the
`ghost_zero_cost` scope caveat (equivalence holds only within the
verified ghost scope; anything outside it must be re-inventoried). Until
that separate specification exists, L2 remains a diagnostic measurement,
not a runtime change.

**GO/NO-GO summary**: GO = run the diagnostic measurement — the additive
bench-internals extension with TWO clearly separated parts: (a) a
SNAPSHOT-ONLY read of the EXISTING `B4_FIND_SEGMENT_CALLS` /
`B4_CURSOR_HITS` / `B4_CURSOR_MISSES` counters (adds no new atomic and no
R2 inventory), and (b) the PROPOSED per-call-site outcome events and
`find_impl_forced_rescue_calls`, which REQUIRE new diagnostic counters,
R2 classification in `ghost-rules.json` with scope tests/fixtures, and are
NOT implemented by this phase. The shipped cursor stays the behavior —
this is a measurement, not an L2 prototype. NO-GO = any behavioral L2
refinement, until the crosscheck identity holds
and the measured event populations justify a named alternative scheme; if
event identity cannot be proven, stop with a diagnostic-only NO-GO for
behavioral refinement.

### 5.2 Candidate classification for this iteration (explicit per-lever prototype-or-NO-GO)

The phase continuation asks for a chosen candidate prototype or NO-GO per
lever. Honest classification, in order of evidence:

- **Chosen candidate of this iteration: DIAGNOSTIC ONLY — the L2 cursor
  event-counter reporting extension (instrumentation, not behavior).** The
  owner decision in section 10 authorizes the diagnostic run; no permission
  is re-asked here. The instrumentation design is section 5.1; concretely it
  touches ONLY:
  - `examples/g1_wild_judge/enabled.rs` — add a bench-internals counter
    snapshot before the timed loop and a delta report after it (baseline /
    delta protocol of section 5.1, because the counters are process-global
    cumulative atomics with no reset);
  - the diagnostic slot files of the measurement protocol (generated tables
    + committed per-slot summary CSV, generator-emitted like this report's).
  It delivers NO allocator speedup by construction. Its upper bound, even
  at a hypothetical avoiding-call fraction of 1.0 and before cursor
  probe/invalidation costs, is the WHOLE observed grow64 self-Ir of
  `find_segment_with_free_impl` (86,023,128 Ir = mean 656.3 Ir/call =
  20.5 Ir/op mean; T4 L2 row; ≈42.6% of the grow64 Ir gap) — a
  HYPOTHETICAL bound (656.3 is a mean, not a per-call cap), not an
  expected gain. Proposed test names and
  invariants for the instrumentation change (all existing harnesses, no new
  production code): `tests/b4_class_cursor_discovery_burst.rs` keeps passing
  unchanged (cursor probe protocol invariant: a hit never enters
  `find_segment_with_free_impl`; a miss never suppresses discovery); the
  judge's delta report invariant is
  `find_calls_delta >= 0`, `hits_delta + misses_delta >= 0`, and per the
  crosscheck the identity
  `find_calls_delta + rescue_delta == Callgrind impl calls` (the
  `hits/(hits+find_calls)` quotient is NOT used anywhere — rejected,
  section 5.1).
- **Every BEHAVIORAL runtime candidate: NO-GO today.** No behavioral
  prototype is currently sufficiently substantiated — the only measured
  quantities (T1/T2 Ir decomposition) do not isolate an avoiding-call
  fraction or a per-entry flush split, so any behavioral change would be
  unfalsifiable against its claimed ceiling. Classification per lever:
  L1 NO-GO (storage-gated, section 5); L2 behavioral refinement NO-GO
  until the L2 event evidence exists AND the decision rule of section 5.1
  fires (crosscheck-proven identity + measured material avoidable
  discovery + a NAMED alternative scheme); L3 behavioral
  prototype NO-GO until the controlled fixed-vs-run group-count experiment
  in the SAME plain build runs (a `MaybeUninit`-style zero-init variant is
  the only concrete L3 implementation idea on file —
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`
  flush entry — and it is worth at most ~0.56 Ir/op, far from
  gap-closing, so it does not by itself justify a prototype);
  L4 NO-GO (P336 precedent); L5 DEFERRED (PMU host); L6 UNESTABLISHED;
  L7 DEFERRED pending per-entry decomposition.
- **First NEXT design candidate (not a prototype): the L3 fixed-vs-run
  group-count experiment.** After the L2 diagnostic closes, the next step
  is the L3 measurement experiment of section 5 (one group-count knob
  change in the same plain build, through the same T2 script), not a
  behavioral prototype.

## 6. Config-source compatibility (verified, corrected — rev. 2)

Verified facts (this checkout):

- `LargeCacheConfig` is a plain public struct (not `#[non_exhaustive]`) whose
  doc records the #332 precedent: adding public fields is **source-breaking
  for exhaustive struct literals** (naming every field), private/
  `#[non_exhaustive]` fields would block outside construction entirely (a
  strictly larger break), and the repo then accepted that break with a
  changelog note (`crates/core/sefer-policy/src/large_cache_config.rs:218-231`
  — the "Source compatibility note"; setters at `:430-:783`).
  **Correction of the previous revision:** the same applies to the
  `SmallSegmentPoolConfig` embedding — `pub pool` was itself a NEW public
  field added to `LargeCacheConfig` (`large_cache_config.rs:268`), i.e. that
  same source-breaking change. Adding any new field to `LargeCacheConfig`
  breaks exhaustive public struct literals; "a nested type held inside
  `LargeCacheConfig` keeps existing literals working" is FALSE. Therefore
  the hard constraint is: **no field may be added to `LargeCacheConfig`**
  (public, private, or `#[non_exhaustive]`) — existing exhaustive
  `LargeCacheConfig` literals must keep compiling.
- The construction chain is `SeferAlloc::with_config` →
  `HeapRegistry::claim_lease_with_config`
  (`crates/core/sefer-registry/src/registry/heap_registry/claim.rs:213`) →
  `HeapCore::new_with_config`
  (`crates/core/sefer-registry/src/registry/heap_core/core.rs:381`,
  `pub(crate)`) → `AllocCore::new_with_config` / `new_with_config_and_owner`
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs:190,210`,
  `alloc-decommit`-gated). All of these are internal plumbing, not crate
  facade API; the config is read once at materialisation (first TLS bind)
  into per-core resolved state (`lifecycle.rs` writes
  `core.large_cache_budget_bytes` / `decay_config` from the config), so a
  construction-time knob implies no hot-path branch.
- `SeferAlloc` (this checkout, `src/global/sefer_alloc/core.rs:133`) has
  only private fields; its `config` field is private and
  `#[cfg(feature = "alloc-decommit")]`-gated (`core.rs:139-140`). Outside
  code cannot construct `SeferAlloc` by struct literal today (private
  fields; `#[global_allocator]` static), so adding a private field to
  `SeferAlloc` preserves source compatibility **as verified for the current
  layout**. Note: the `config` field exists only under `alloc-decommit`;
  without that feature the struct is a ZST — any new internal state must be
  gated the same way.

Proposed design (candidate architecture / hypothesis — NOT a verified
implementation path; the exact plumbing cannot be proven without a runtime
patch, which this research iteration does not make):

- A NEW additive public config wrapper type, e.g. `SeferConfig`, holding an
  existing `LargeCacheConfig` BY VALUE plus the new small-path knob (any
  enum it needs follows the existing `#[non_exhaustive]`-on-enum + builder
  pattern, as `LargeCacheMode`, `:505-521`). No field is added to
  `LargeCacheConfig` and that type stays byte-identical. Everything else
  defaults (`SeferConfig::new()` wraps `LargeCacheConfig::DEFAULT`) and a
  `const` builder setter chain matches the repo style.
- A NEW additive public constructor `SeferAlloc::with_sefer_config(...)`
  (sibling of the existing `SeferAlloc::new` / `with_config`): existing
  `SeferAlloc::new()`/`with_config()` call sites and their generated machine
  code are untouched, and the new constructor is additive so no literal or
  call site breaks.
- Cold config plumbing through the EXISTING chain only: the wrapper's
  large-cache part flows through the current
  `with_config` → `claim_lease_with_config` → `HeapCore::new_with_config` →
  `AllocCore::new_with_config` path; the new knob would have to travel that
  same chain (either as an added internal parameter on those internal
  `pub(crate)`/crate-internal fns, or via a feature-gated internal extension
  of the resolved state written once at `AllocCore` construction — WHICH of
  these is workable is unverified). The value is read once during initial
  binding; the default `new()`/`with_config()` path gains no new branch.
- Possible private internal state: a feature-gated private field on
  `SeferAlloc` (and matching feature-gated private state in
  `HeapCore`/`AllocCore`) is source-compatible per the verified current
  layout above, but whether it is NEEDED at all — or whether the knob can be
  fully resolved at first bind into per-core state with no `SeferAlloc`
  field — is part of the unproven hypothesis.
- WITHDRAWN: the previous revision's recommendation to follow the
  `SmallSegmentPoolConfig` shape ("a separate opt-in config type nested in
  `LargeCacheConfig` via one new public field + builder setter + changelog
  note") — it contradicts the verified literal break
  (`large_cache_config.rs:218-231`) and the user's source-compatibility
  requirement, so the builder-in-existing-struct conclusion is removed from
  this document.

## 7. Default gate (zero Ir growth) — what actually enforces it

Verified against the scripts (this checkout):

- `scripts/ghost_zero_cost.mjs` DOES enforce default machine-code identity:
  it builds `examples/ghost_zero_cost_probe.rs` (`--features production`,
  release, repo RUSTFLAGS) from BASE and HEAD and requires (1) the normalized
  disassembly of EVERY function in `.text` to be identical (addresses,
  address-valued immediates, symbol hashes, `+offset` suffixes removed;
  functions compared by name) and (2) identical Callgrind Ir totals for the
  probe (with `--require-ir`, red when valgrind is absent). So for changes
  inside the probe's exercised surface, a default-path codegen change is
  caught mechanically, and "exactly 0 delta" is the pass condition, not a
  0.5% noise band.
- What it does NOT cover: behavior of a runtime config knob exercised only
  outside the probe's code paths (the probe binary is built from HEAD probe
  source on both sides — an opt-in-mode change that leaves default code
  identical passes; a change the probe never calls is not covered by its Ir
  totals, only by the `.text` identity of what IS in the binary).
- **CI wrapper caveat (verified)**: the CI job runs the proof as
  `node scripts/ghost_zero_cost.mjs --base "$BASE" --allow-declared-runtime
  --head "$PR_HEAD" --require-ir` (`.github/actions/ci-ghost-zero-cost/
  action.yml:26`), and `--allow-declared-runtime` engages the skip rule of
  `scripts/ghost_diff.mjs:41` (`zeroCostSkip`): for a PR whose subjects
  declare `perf(runtime)` / `perf(opt-in)` / `fix(perf)` with no
  verification-scoped commit and no ghost/build-input changes, the regular
  exact zero-cost proof is SKIPPED by design. So for a PR class
  `perf(opt-in)` the default path may NOT be mechanically proven by the
  stock CI job at all.
- **Required companion gate (specification, fail-closed)**: every default
  cell of the existing `npm run iai` set must allow exactly **0 Ir growth**
  — ANY growth, however small, requires investigation before merge; there
  is NO `+0.5%` (or any) Ir allowance anywhere in this document or its
  gates. And for the default path specifically, a SEPARATE fail-closed
  normalized machine-code compare is required (independent of the ghost
  probe): build the default production binary on BASE and HEAD, dump
  normalized `.text` (addresses, address-valued immediates, symbol hashes,
  `+offset` suffixes removed; functions compared by name), require byte
  equality of the normalized dump AND equality of the two binaries'
  `sha256` inputs recorded in the slot summary — any difference fails the
  gate. No existing perfgate script performs a
  standalone arbitrary-binary objdump/hash compare; where needed it must be
  specified as above rather than claimed to exist. `ghost-zero-cost` checks
  ghost-abstraction zero cost, not arbitrary runtime-config addition — this
  clause is the equivalent check for those cases.
- **Allocator layer under test (scope caveat)**: the G1 judge calls the
  allocator's `GlobalAlloc` methods DIRECTLY on the `SEFER` static —
  `SEFER.alloc(l)` at `examples/g1_wild_judge/enabled.rs:169` and
  `SEFER.dealloc(p, l)` at `:214` — NOT through an installed
  `#[global_allocator]`. Every conclusion of this document about
  allocator entry cost therefore applies to THAT harness path
  (`GlobalAlloc::alloc`/`dealloc` called explicitly by the judge);
  the behavior likely transfers to these entrypoints, but this is NOT
  evidence for a process-wide global allocator registration, its TLS
  setup, or drop-path behavior — any such claim would need its own
  measurement.

## 8. Corrections register (facts fixed in this iteration; the cited reports are NOT edited)

1. **P380 §3 erratum (recorded here, P380 report untouched)**: "the listings
   of `a_alloc` and `a_dealloc` ... contain no `call` instruction at all" —
   false as written; each contains indirect GOT arm-dispatch calls
   (section 3.2). The sefer fast path being inline (no direct sefer helper
   calls) is the correct, surviving statement.
2. **`OWN_CACHE_SIZE` = 32** (`crates/core/sefer-segment/src/segment/
   segment_table/impl_group/table_constants.rs:102`, raised 16→32 by #229 per
   `docs/perf/P239_G1_OWNCACHE_SIZE_LINUX.md`; the HeapCore pin was raised
   9216→9472 B in the same change). The previous draft's hard-constraints
   bullet said 16 — wrong; T3 (generator) carries the corrected campaign row.
3. **P345 wording**: P345 reduced discovery CALL COUNTS (Callgrind `calls=`;
   grow64 32,768→9 at scale 0.03125) — not "magazine/store misses"; T3's row
   and section 4 use the CALL wording.
4. **Parser**: the digest parser now maintains position state across every
   line, consumes the post-`calls=` inclusive record at the caller position
   without leaking its Ir into self Ir, keeps the `call=` directive skip, and
   asserts per-target sum(per-address Ir) == self Ir (section 1).
5. **First-draft errors already withdrawn earlier and re-checked**: the
   invalid "repeat refill within one entry" L1 step remains withdrawn; the
   P253 double-campaign naming is now made VISIBLE in T3 itself: the
   refill scan-skip NO-GO (task #275, never merged, measurement branch
   only `83b7cc2654`) and the leaf-chunk-pool GO (task #238, shipped) are
   SEPARATE rows of the generated table.
6. **T3 completeness (this iteration)**: the R25-3 row now carries the
   N=4 (+14.4%) and N=12 (+0.7%) no-gate-1-win facts
   (`docs/perf/OPEN_ITEMS.md:1793`), previously omitted.
7. **Cursor-metric semantics (this iteration)**: the previous draft's §5.1
   proposed f = hits/(hits+misses) as the avoiding-call fraction and named
   `b4_collapse_probe` as if it profiled G1. Both wrong: misses count only
   probes of an existing cursor (no-cursor state does not increment), a
   hit has no guaranteed 1:1 relation to an alloc op, and
   `b4_collapse_probe` runs larson/mstress multi-thread workloads, not G1
   scenarios (`examples/g1_wild_judge/enabled.rs` prints only U31 scans
   today). Section 5.1 now specifies the event-counter protocol with the
   hits/(hits+find_calls) caveat and the per-miss-link-counter fallback
   (SUPERSEDED by correction 9 below in the same iteration).
8. **T2/253D framing (this iteration)**: T2's per-address comparison is
   valid and kept numerically unchanged, but it establishes repeat
   frequencies only; the per-run-multiplicative reading and the
   address-to-source-role grouping are inferences from 253D's OLDER build,
   whose 29 Ir/call fixed / ≈30 Ir/outer per-run breakdown explains the
   mechanism but does not quantitatively decompose P380's 193.5 vs 707.7.
   The L3 11.57 M Ir figure is now labeled a THEORETICAL DIFFERENTIAL, not
   a realistic available ceiling (section 3.4, section 5, T4 row).
9. **Cursor-metric rejection (this iteration, superseding correction 7)**:
   `hits/(hits+find_calls)` is rejected ENTIRELY as an avoiding-call
   fraction, not merely caveated: a magazine cursor hit bypasses discovery
   only on THAT refill-loop iteration and the same refill may later invoke
   discovery; a cursor-branch `Err(())` short-refills without a scan; the
   OOM rescue calls `find_segment_with_free_impl` OUTSIDE the counted
   wrapper (`scan.rs:106` vs `:127`). Section 5.1 now specifies callsite
   outcome counters in one measured window instead of any quotient of
   cumulative atomics.
10. **Binary identity (this iteration)**: the previous draft's
   `same_executable=True` claim was derived from the cg `cmd:` line — a
   command PATH, not binary identity. Identity is now asserted from the
   committed `machine.txt` plain-binary sha256
   (`bc0175eb448af2f68f95ac8e27dcc3a2f1c5d2bbd05d1ebf228e8f37d89d35e0`)
   with the `sha256.txt` manifest chain verified fail-closed by the
   generator before any output (section 1).
11. **HeapCore inclusion (this iteration)**: `HeapCore` contains `AllocCore`
   BY VALUE (`core.rs:113`), so the shipped L2 cursor (98 B in the cited
   default config) IS inside the 9,472 B `HeapCore` pin (`core.rs:271`);
   the previous draft's "NOT in HeapCore / pin untouched" wording is
   withdrawn (section 4).
12. **Small-class count (this iteration)**: `SMALL_CLASS_COUNT` is
   feature-dependent (49 default, 55 `medium-classes`, 58
   `medium-classes-wide`; `size_classes.rs:238`); "49" and "98 B" apply
   only to the cited default build (section 4, T4 row).
13. **Layout claims (this iteration)**: no "one-cache-line" assertion is
   made anywhere; the in-tree asserts pin OFFSETS only (`tcache.rs:74-83`,
   `:338-369`), and the CURRENT `#[repr(C)]` `PerClass` layout is `count`
   offset 0, `virgin_mask` offset 4 when cfg'd, `slots` starting at offset
   8, with `slots[15]` at offset 128 outside the counter's leading 64-byte
   line (`tcache.rs:231-245`, `:305-320`, `:338-369`) (section 5 L1).
14. **T2 wording (this iteration)**: "once per run in grow64 / about twice
   per call in growmix" replaced by measured EXECUTIONS PER CALL (8.032 vs
   15.046 at `0x6dba0..0x6dbb5`), related cautiously to 253D, no "two
   groups per call" claim (section 3.4).
15. **Judge dispatch wording (this iteration)**: the indirect GOT calls in
   `a_alloc`/`a_dealloc` are dispatches to the OTHER allocator arms
   (mimalloc/System), not a generic "whichever allocator" dispatch; no
   direct transfer from the listed `a_alloc`/`a_dealloc` bodies into the
   slow functions exists in the verified listings (section 3.2).

## 9. Reproduction

- Tables/CSVs: `python -B -I docs/perf/p395/p395_digest.py --cg-dir
  docs/perf/p380/results/profile/cg --out-dir docs/perf/p395 --summary-csv
  docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS_summary.csv --report-csv
  docs/perf/P395_SMALL_SLOWPATH_RESEARCH_summary.csv --commit-sha
  b14abd32e87362145f6bc39ccae92237420bc330` reproduces section 2's block
  byte-for-byte (deterministic; read-only inputs; prints the raw-format
  sample, the sanity assert result, the same-executable check, and the
  ceiling lines). No absolute machine path appears in any tracked line or
  generator output. The run also prints the synthetic-fixture self-test
  result and the fail-closed binary-identity line (plain binary sha256
  from `machine.txt`, manifest-verified); the generator ABORTS before any
  output if that identity chain fails, so T2 cannot be emitted without it.
- Disassembly facts of section 3.2 were verified from artifact
  `p380-slot-48274767299` (download URL is the repo's artifact API;
  digest `sha256:2c9a2df7...` recorded in the header). The artifact is not
  committed (retention and the 2 MiB policy), consistent with P380 §4.
- Historical NO-GO/GO commits (read-only `git log`): P336 `090174cc8`,
  P335 `e7702ad51`, P253 scan-skip NO-GO `80ab0fc0a`, leaf pool GO
  `519503f4e`, P250/P251 `5029eb1fe`/`d74c0e503`, P237 `82ae46040`,
  P222 `27c238f0b`.

## 10. Owner decisions (updated; previously answered items NOT re-asked)

Deep research / config-flag / RSS +10% OR +64 MiB / 1.1 target permissions
are recorded as granted and are not asked again.

1. **Diagnostic cursor event design (NEW — details to confirm)**: the
   section 5.1 measurement splits into (a) a SNAPSHOT-ONLY read of the
   EXISTING `B4_FIND_SEGMENT_CALLS` / `B4_CURSOR_HITS` /
   `B4_CURSOR_MISSES` counters (adds no atomic and no R2 inventory), and
   (b) the PROPOSED per-call-site outcome events, PER PATH (scalar vs
   magazine batch): `cursor_hit_refill_completed` /
   `cursor_hit_followed_by_discovery` (magazine batch only),
   `cursor_hit_alloc_completed` (scalar),
   `cursor_miss_then_discovery_scalar` (scalar `Ok(None)` only) /
   `cursor_miss_then_discovery_magazine` (drained empty),
   `cursor_miss_short_refill` (magazine `Err(())`),
   `cursor_miss_scalar_error_propagated` (scalar `Err(())`, no
   discovery call), `no_cursor_then_discovery_scalar` /
   `no_cursor_then_discovery_magazine`, plus
   `find_impl_forced_rescue_calls` (at the rescue call site, outside the
   counted wrapper) — these REQUIRE new bench-internals diagnostic
   counters, R2 classification in `ghost-rules.json` with scope
   tests/fixtures before use, and are NOT implemented in this phase; the
   existing counters alone do NOT suffice. Is this the dimension set the
   owner wants measured, or should the set be trimmed/extended? Nothing is
   implemented until confirmed.
2. **Are the diagnostic dimensions justified / sufficient?** Specifically:
   is per-scenario event counts over one measured window (all five G1
   scenarios, bench-internals diagnostic build, Callgrind crosscheck
   `find_calls_delta + rescue_delta == impl calls` under a MATCHED
   timed-window Callgrind setup — if no same-window marking is possible,
   the crosscheck yields no identity proof and the decision stays
   diagnostic-only) accepted as the
   decision basis for closing or promoting L2 — in place of the rejected
   fraction metric?
3. **Unresolved scope**: (a) L3 group-count experiment — approve one
   controlled profile (plain binary, one group-count knob) so the
   fixed-vs-per-run split becomes measured rather than inferred?
   Theoretical differential at stake: 11.6 M Ir growmix (95% of that
   scenario's Ir gap) — a differential ceiling, not a realistic available
   one (section 3.4). (b) L5 PMU session — run once, bounded, only if
   wild/phase stays in scope; otherwise record the deferral. (c) L1
   remains closed as storage-gated unless the owner separately funds the
   storage-design research phase (constraints restated in section 5 L1);
   the naive 16→32 widening is ruled out by the HeapCore pin and is not
   offered as an option. (d) Config-flag API shape (after §6 rev. 2): if
   the small-path knob is ever approved, is the additive public wrapper +
   additive constructor shape of §6 (`SeferConfig` holding
   `LargeCacheConfig` by value + `SeferAlloc::with_sefer_config`) the
   accepted design, on the explicit constraint that NO field is added to
   `LargeCacheConfig`? The §6 plumbing remains a candidate
   architecture/hypothesis needing owner sign-off plus a runtime patch
   before it can be called verified.
