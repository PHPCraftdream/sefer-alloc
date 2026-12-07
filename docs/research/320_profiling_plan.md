# 320 — Profiling plan: paired G1 judge with perf flamegraphs and a Callgrind fallback

Status: measurement slot (task #320), plan + slot template only; nothing has
been measured yet. Everything in this note is *what to run and why*, not
results. The slot is `.github/workflows/p320-slot.yml.txt` (never a live
`.yml` on main — dispatch-copy compatible: it keeps `name: g1-leafpool-paired`
and `on: workflow_dispatch`, so it can be copied over the live slot file on a
measurement branch, exactly like P315/P318), the driver
`docs/perf/p320/p320_driver.py` and the reducer
`docs/perf/p320/p320_reducer.py` (both cargo-free, git-free,
dependency-free). No product file, example or live workflow is touched.

1. Question and prior art.

   1.1. The open question is the standing one of docs/perf/
   PROFILING_NEXT_STEPS_PLAN.md (item 55): what is *hot inside* the
   allocator during the six G1 judge scenarios — not how large the gap to
   mimalloc is, which docs/perf/p288/judge_table.md already established
   (sefer/mi time ratios 1.07–1.27 at seed 1 scale 1, 7 rounds of ABBA per
   scenario, one process per run).

   1.2. The method is the one that produced the OPT-A…H candidates:
   docs/PROFILE_FLAMEGRAPHS.md (perf `cpu-clock` sampling with readable
   call chains, collapsed stacks, folded sums, flamegraphs, per-symbol self
   tables). That run also recorded the operational traps this slot avoids:
   broken `perf` vs `linux-tools-<kernel>` binaries (use a found-and-tested
   `perf`, never assume a path), and perf ring-buffer IO on slow mounts
   (record into the job's own target directory).

   1.3. Adjacent evidence slots this plan reconciles with:
   - P292 (docs/perf/p292/measurement_branch.patch, never merged): the
     closest predecessor on this same g1-leafpool-paired slot — one plain
     and one line-table build of the judge, native paired ABBA/BAAB runs
     (order `(sefer mi mi sefer)` / `(mi sefer sefer mi)` rotated per rep
     and scenario), wait4 resource usage, Callgrind with cache simulation
     at scale 0.25 and both the host and a 32 MiB last-level cache.
   - P288 (docs/perf/p288/): the judge entry/output contract this slot
     reuses verbatim — `g1_wild_judge <scenario> <arm> <seed> [scale]`
     prints ONE JSON line whose MANDATORY base keys are
     `{scenario, arm, seed, scale, ops, ns_per_op, peak_rss, end_rss,
     checksum}` PLUS extras (the unconditional `pool_req`…`faults` /
     `user_ms` / `kernel_ms` set and any cfg-gated extras); extras are
     allowed and preserved byte-exactly, so the record is strictly more
     than the nine base fields. Both arms of a pair run the
     same seeded op stream, so the `checksum` fields must match and serve
     as a pair integrity check here.
   - P290 (docs/perf/p290/): THP state is READ ONLY. machine.txt carries
     the raw `/sys/kernel/mm/transparent_hugepage/enabled` readback line,
     e.g. `always [madvise] never`, and the active token is extracted by
     the ONE shared bracket rule of docs/perf/p318/thp_mode.py (inlined in
     the reducer so the slot stays a four-file deliverable). P290's lever
     run changed that state; P320 never does.
   - P315 (docs/perf/p315/measurement_branch.patch): the `.yml.txt`
     dispatch-copy convention, the `machine.txt` identity block (git HEAD,
     rustc, cpu `<model> (<n> logical cores)`, os, THP lines, binary
     sha256), and the reducer `--selftest` / report / `--check` triple.
     The slot maintains machine.txt's P315 guarantee under the current
     reducer contract: ONE initial identity block plus append-only
     blocks, NO conflicting duplicate identity keys (`parse_identity`
     tolerates only verbatim repeats; the two binary-sha256 keys stay
     strictly exactly-one-each), and the step-outcome lines use UNIQUE
     keys (`preflight step:`, `timed campaign step:`, …); the raw THP
     readback line, e.g. `THP enabled: always [madvise] never`, is
     preserved verbatim.
   - g1-fault-profile (.github/workflows/g1-fault-profile.yml): builds the
     judge with `RUSTFLAGS="-C force-frame-pointers=yes"`
     `CARGO_PROFILE_RELEASE_DEBUG=line-tables-only` and samples both
     `page-faults` and `cpu-clock` with `--call-graph fp`; P320 keeps the
     same sampling build recipe but as ONE of TWO builds.
   - G1 PMU probes (docs/perf/g1_pmu/g1_pmu.sh, g1_cg.sh): the Callgrind
     precedent for per-symbol `Ir / Dr / Dw / D1mr / D1mw / DLmr / DLmw`
     listings and for recording the binary sha256 next to every listing.
     P320 does NOT inherit their `callgrind_annotate`-grep method as the
     evidence source: instruction-level cost is parsed from the RAW
     `callgrind.out`, and `callgrind_annotate --auto=no --inclusive=no`
     is kept only as a small deterministic per-function-table cross-check
     artifact.

2. Two builds, one hash each, and what each build is used for.

   2.1. `plain`: the shipped release profile, no `RUSTFLAGS`. It runs the
   TIMED paired campaign (bare judge, no profiler — the clean campaign
   times), it is the Callgrind binary, and it is the no-FP `objdump`
   disassembly reference. Frame pointers are not a free flag: forcing them
   changes prologues and register allocation, i.e. it changes GENERATED
   CODE, so nothing that should reflect the shipped codegen may run on the
   fp build.

   2.2. `fp`: `RUSTFLAGS="-C force-frame-pointers=yes"` plus
   `CARGO_PROFILE_RELEASE_DEBUG=line-tables-only` (and strip off) — the
   SAMPLING build ONLY. Frame pointers give complete call chains at
   `--call-graph fp` cost without DWARF unwinding; line tables make
   `perf annotate` readable. Both sha256 values are recorded in
   machine.txt and `bin.sha256`; every raw record carries its own
   campaign's hash, so the reducer can prove which build produced which
   campaign.

3. Two campaigns, one schedule (driver).

   3.0. PREFLIGHT, before any long campaign: the workflow runs
   `p320_driver.py --probe --bin <ABS plain> --scenario grow64 --arm
   sefer --scale 0.25` on the runner — a GENUINE single judge launch
   through the driver's full record build and validation against the
   FULL product JSON (the mandatory base keys plus the unconditional
   extras `pool_req`…`faults` / `user_ms` / `kernel_ms` and any cfg-gated
   extras; extras are allowed and never stripped — the probe is a real
   run whose full stdout the record preserves byte-exactly, never faked).
   A probe rejection FAILS THE SLOT: the preflight step runs with
   `continue-on-error` so it does not abort the job, its outcome is
   recorded in machine.txt (`preflight step: …`) and in `preflight.txt`,
   and the FINAL GATE — the last step before artifact upload, after
   Callgrind, the reducer's (partial) diagnostic and hashing — re-fails
   the job. The first preflight failure is therefore never masked, and
   every later step still runs: Callgrind (`if: always()`), the reducer
   (`if: always()`, writing a PARTIAL DIAGNOSTIC report if the timed
   campaign is gone) and the upload (`if: always()`).

   3.1. Scenarios in manifest order: `grow64`, `growmix`, `regrow`,
   `wild`, `phase`, plus the control `grow1k` (the cap-exceeded case of
   PROFILING_NEXT_STEPS_PLAN.md section 2: its `decommit_calls` delta must
   be 0, which is what makes it a control). Seed 1, scale 1.

   3.2. Each campaign is 16 repetitions x 6 scenarios x one pair of arms
   (`sefer`, `mi`) per scenario = 192 records, one child process per run.
   Per repetition the scenario list is rotated by `(rep-1) % 6`; the pair
   order ALTERNATES with the rep index — odd reps `(sefer, mi)`, even reps
   `(mi, sefer)` — so consecutive repetitions form balanced ABBA/BAAB
   blocks and each arm runs exactly 16 times per scenario, at every
   launch position (8 times at position 0 and 8 at position 1 per cell).

   3.3. TIMED campaign (default driver mode): bare judge runs of the
   plain build; ns_per_op is the clean unprofiled time.

   3.4. PROFILED campaign (`--perf PERF --profile-dir DIR`): EVERY one of
   the same 192 launches is wrapped by the driver as
   `perf record -F 1999 -e cpu-clock --call-graph fp -o
   <scenario>-<arm>.<rep>.perf.data -- <judge ...>` — 16 DISTINCT
   perf.data files per (arm, scenario), 192 per campaign, named and
   uniqueness-checked by the reducer. The judge stdout record is still
   captured, validated and hash/checksum-checked in the same record
   (fields `profiled: true`, `perf_argv`, `perf_data`). The driver's
   wait4 CPU under perf includes the sampler's own overhead, so PROFILED
   ns_per_op values are NEVER presented as normal unprofiled times: the
   reducer reports them in a separate, labelled table.

   3.5. The driver records the basename of the ABSOLUTE `--bin` path in
   each record (no host paths in the raw evidence) plus the binary sha256,
   argv echo, wait4 rusage (utime/stime/minflt/majflt/maxrss) and the
   byte-exact judge stdout. File order IS launch order; everything is
   flushed per line.

4. Profiling arm (workflow, `fp` build) — detection, collapse, render.

   4.1. Software `cpu-clock` availability is DETECTED before use, with
   evidence: perf installed via `linux-tools-$(uname -r)`, falling back to
   `linux-tools-azure` then `linux-tools-generic` (each `perf --version`
   tested; never assuming a path — the g1-fault-profile /
   PROFILE_FLAMEGRAPHS lesson); `perf list sw` and `perf stat -e
   cpu-clock` outputs SAVED (advisory evidence only — the probe record is
   definitive); `kernel.perf_event_paranoid=-1` and `kernel.kptr_restrict=0`
   set via sysctl (output saved; a FAILED sysctl is treated as perf
   unavailable with the failure reason recorded, and the slot still
   proceeds to Callgrind rather than failing silently or early) so the
   software timer and kernel symbols are accessible; then the probe
   `perf record -e cpu-clock` on `/bin/true`. On any failure the profiled
   campaign and all sampling steps are skipped, the explicit reason is
   written to `perf_fallback.txt` and machine.txt (`sampling: no
   (<reason>)`), and the reducer rejects a `sampling: no` run without
   that non-empty reason and prints PROFILE UNAVAILABLE distinctly.

   4.2. Collapse: each of the 16 per-launch perf.data files per cell is
   first dumped with plain `perf script` into
   `perf_script/<scenario>-<arm>.<rep>.script.txt` — the DEFAULT
   columns, WITH the DSO field intact (never stripped): the raw scripts
   are the archived per-run GROUND TRUTH and are retained in the
   artifact. Kernel DSO tagging is then done by the CARGO-FREE REDUCER's
   `--collapse-script` mode (`p320_reducer.py --collapse-script OUT
   INPUT...`): a frame whose DSO is `[kernel.kallsyms]` (or any
   `[kernel.…]`) is folded with the appended `_[k]` marker — no Inferno
   kernel annotation option is assumed — and an unresolved kernel
   address (kptr unavailable) becomes `[unknown]_[k]`, so missing kernel
   symbols stay visible as such. The 16 per-rep folded files are then
   SUMMED into ONE `<scenario>-<arm>.folded.txt` with the reducer's
   `--sum-folded` mode BEFORE any flamegraph/diff rendering. The
   collapse/sum invocations are tee'd into `collapse-stats.txt`
   (archived): the reducer's `--collapse-script` mode prints per-run
   stats — samples, kernel frames, kernel-unresolved count and the
   `kptr_missing` reason, which states explicitly that kernel attribution
   is UNREADABLE for the unresolved samples ("no kallsyms symbol
   (kptr_restrict or missing symbols)") — so the kptr/kernel-symbol
   reason is STORED evidence, not just step status text, even when the
   reducer never runs on real raw data. Rendering
   uses the INSTALLED Inferno Rust commands (`cargo install inferno
   --locked`, versions recorded in machine.txt) for RENDERING ONLY —
   folding/collapse is NEVER an Inferno step: `inferno-flamegraph` per
   cell, and per scenario `inferno-diff-folded --normalize <sefer
   folded> <mi folded>` piped to `inferno-flamegraph --negate` for the
   normalized diff graph (base = sefer, second = mi, so a positive delta
   means mi spends relatively more there; the raw normalized diff folded
   file is kept too). UNKNOWN FRAMES AND DSO/KERNEL FALLBACK (honest
   metric semantics): the reducer counts unknown frames BOTH as unknown
   FRAME OCCURRENCES (every `[unknown]` frame occurrence, any stack
   position, with a WARNING above 10% of all frames) AND as unknown-LEAF
   sample fraction (the leaf-sample share feeding the self tables) — the
   two fractions differ and are reported separately. Kernel attribution
   depends on `kptr_restrict=0`; when kernel symbols are unavailable the
   kernel portion collapses to DSO-level (`[kernel.kallsyms]` rows lose
   symbol detail; perf-script kernel frames become `[unknown]_[k]`), and
   the report presents those shares as DSO-level evidence, never as
   symbol-level claims. The sampling-unavailability reason (including
   the kptr/sysctl wording) is written to `perf_fallback.txt` and
   machine.txt and echoed in the partial diagnostic report so the
   limitation is always traceable.
   KNOWN REDUCER CONFLICT (reported, NOT fixed in this chunk): the
   workflow calls `p320_reducer.py --collapse-script OUT INPUT...` per
   the reducer's documented CLI (its docstring and selftest exercise
   `collapse_script`), but the current `argparse` setup of
   p320_reducer.py only registers `--sum-folded` / `--selftest` — a
   `--collapse-script` invocation would be rejected as an unknown
   argument until the reducer's CLI wiring is fixed.

   4.3. Tables: per cell the workflow saves `perf report --stdio
   --no-children --sort dso,symbol --percent-limit 0 -g none` (kernel time
   appears as the `[kernel.kallsyms]` dso; unresolved frames as
   `[unknown]`). The REDUCER PARSES these saved tables (not merely links
   them) and derives, from the aggregated folded stacks, the deterministic
   per-cell numbers: top-25 self-time symbol table (a symbol's self time
   is its count as LEAF frame) with sample count, % of all samples, % of
   USER samples (denominator: all user leaf samples) and % of KERNEL
   samples (denominator: all kernel leaf samples); the cell's user vs
   kernel frame share; and the page-fault-path sample share (stacks
   crossing handle_mm_fault / do_page_fault / handle_pte_fault /
   exc_page_fault / do_user_addr_fault).

   4.4. Top-8 correspondence pair: the top 8 userspace symbols of each
   cell are selected deterministically from the cell's AGGREGATED folded
   profile (sum of all 16 launches, self time = leaf-frame count; kernel
   `_[k]` leaves excluded) — never from a single repetition's perf report.
   For each selected symbol `perf annotate --symbol=<sym>` output (fp
   build, run on ONE representative per-rep perf.data, recorded as such)
   is gzip'd AND
   the same symbol is disassembled from the NO-FP plain build with
   `objdump -d -C --no-show-raw-insn --disassemble=<sym>` and gzip'd — so
   a hot spot can be read with and without frame-pointer perturbation.
   The selection loop reads the folded profile LINE-WISE (`while IFS=
   read -r`), never by unquoted word-splitting, so demangled symbols with
   spaces survive intact; exactly the top-8 are consumed. Symbols that
   cannot be disassembled or annotated (renamed, inlined,
   munged, or kernel-only) are RECORDED as explicit `.not-found.txt` /
   `.not-annotated.txt` files with the reason, never silently dropped.

5. Callgrind arm (always run, the fallback profiler, plain build).

   Per scenario x arm at scale 0.25 on the PLAIN (no-FP) build, ONE run
   per tag: `valgrind --tool=callgrind --dump-instr=yes --cache-sim=yes
   --LL=33554432,16,64` (instruction + cache simulation with a fixed
   32 MiB / 16-way / 64B last level; deterministic, noise-free — it counts
   instructions, not cycles, and the binary is the shipped codegen). The
   campaigns' 16-rep schedule does NOT apply here: Callgrind is a single
   deterministic run per scenario/arm at scale 0.25, not 16 repetitions.
   The step runs `if: always()`: even when the preflight probe, the timed
   campaign or the sampling steps failed, Callgrind still executes and its
   partial evidence is uploaded. TOP-8 SELECTION AND ANNOTATIONS COME FROM
   THE RAW `callgrind.out` — the ACCURATE source — via
   `docs/perf/p320/p320_cg_extract.py` (CLI contract exactly
   `CGOUT OUTDIR PREFIX`): it parses the actual Callgrind binary format
   (fn/fl/cfn/cfi name compression, relative `+N`/`-N`/`*` positions,
   `calls=` blocks costed to the CALLER), selects the top-8 per-function
   SELF Ir records, and writes per selected function its per-INSTRUCTION
   cost annotation as `cg_<cell>.<i>.<munged>.annotation.txt.gz` (or an
   explicit `.not-annotated.txt` reason, never a silent drop; the
   uncompressed annotation body is checked NON-EMPTY BEFORE gzipping
   inside the extractor). The raw `.out` is retained gzipped as
   `.out.gz`. Additionally — as a DETERMINISTIC CROSS-CHECK ONLY —
   `callgrind_annotate --auto=no --show=Ir --inclusive=no` is run once
   per tag, its output bounded to the header plus the top-8 FUNCTION
   rows, and kept as a small gzipped artifact
   `cg_<cell>.function-table.txt.gz`; its top-8 function names are then
   EXPLICITLY RECONCILED against the raw extractor's selection — each
   table name (munged with the SAME `[^A-Za-z0-9._] -> _` rule as the
   extractor, so demangled/angle-bracket names and spaces match) must
   appear among the extractor's written per-slot artifacts
   (`.annotation.txt.gz` or `.not-annotated.txt`); any divergence is
   RECORDED in `cg_<tag>.top8-mismatch.txt`, never silently accepted.
   The `--inclusive=no` flag excludes cumulative/callee-attributed cost
   from the table. The table is verification evidence, never the
   numbers: the report must not overstate it, and all instruction-level
   cost still comes from the raw extractor. callgrind run/extraction
   failures are recorded per tag
   (`cg_<cell>.not-run.txt`, `<tag>.err`) and fail the Callgrind step
   (outcome recorded in machine.txt and re-asserted by the final gate),
   never hidden; the retired `--cg-top8`/`--cg-section` file-scoped
   excerpt path is gone. If the plain binary is missing (build failure)
   the step writes an explicit `cg/not-run.txt` instead of a doomed run.
   When cpu-clock sampling is unavailable this arm alone still answers
   "which functions burn instructions and cache misses" (the
   P292/g1_cg.sh approach) and the report says PROFILE UNAVAILABLE.

6. Reducer (cargo-free) and integrity.

   6.1. Inputs: the TIMED raw JSONL (or `.gz`), machine.txt next to it,
   the optional `--profile` raw JSONL (the profiled campaign), the
   optional `--folded` directory (aggregated cell files), the optional
   `--reports` directory (saved perf report tables, parsed), and the
   optional `--annotate` / `--objdump` / `--cg-annotate` directories (the
   gzipped perf annotate, objdump and Callgrind top-8 excerpts, parsed
   with their `.not-annotated.txt` / `.not-found.txt` markers — consumed,
   not merely uploaded as artifact files). Never cargo,
   never git.

   6.2. Hard integrity checks, per campaign: exactly 192 records in
   launch order with the rotated-scenario / ABBA-BAAB schedule; ONE
   appropriate binary sha256 across the campaign's records equal to
   machine.txt's (plain for timed, fp for profiled); `profiled` flag
   correct and, in the profiled campaign, exactly 16 DISTINCT
   `<scenario>-<arm>.<rep>.perf.data` names per cell (192 unique overall);
   exit 0, nonzero wait4 CPU, stdout parse equal to the nested `data`,
   the mandatory base schema (`scenario` `arm` `seed` `scale` `ops`
   `ns_per_op` `peak_rss` `end_rss` `checksum`, with `seed=1`, `scale=1`
   echoed) PLUS the unconditional extras (`pool_req`, `pool_res`,
   `thp_req`, `thp_res`, `thp_hinted`, `anon_huge_peak`, `anon_huge_end`,
   `user_ms`, `kernel_ms`, `faults`) and any cfg-gated extras the build
   emits — extra keys are ALLOWED, typed where known, and never stripped
   (the byte-exact `stdout` field keeps the full literal JSON); PAIR
   CHECKSUM equality of sefer and mi for every (rep, scenario).
   (Historical note: an earlier draft claimed a strict nine-key SET —
   that is wrong; the validator enforces the mandatory subset and
   preserves the full extra-key object.)

   6.3. Folded stacks: per `<scenario>-<arm>.folded.txt` (the
   `--sum-folded` aggregate of the 16 per-rep `--collapse-script`
   foldings of the saved perf scripts) the sample total, unresolved
   (`[unknown]`, case-insensitive) accounting in BOTH denominators —
   unknown FRAME OCCURRENCES (any stack position) with an explicit
   WARNING above 10% of all frames, and separately the unknown-LEAF
   sample fraction (the leaf-sample share feeding the self tables) —
   plus the user/kernel frame share, the fault-path sample share and
   the parsed top-25 self table (see 4.3). Saved perf report rows are
   parsed and printed next to the folded-derived table.

   6.3.1. Saved top-8 annotate/objdump/Callgrind excerpts: per cell the
   reducer resolves each of the 8 slot indices from the directory listing
   (the munged middle filename component is matched by `.+`, so the
   scan never depends on the shell's name sanitisation) and reports the
   count of PRESENT vs MISSING annotated and disassembled symbols with
   the recorded missing reason per slot, plus — only where the saved
   format carries numbers — the derived numeric ratios: perf annotate
   per-instruction overhead (count of instruction lines and the top
   instruction percent), objdump instruction-line counts, and per
   Callgrind excerpt the function Ir count and percent of profile total
   plus the hottest annotated line percent. Callgrind excerpts are the
   p320_cg_extract.py RAW per-instruction format (`fn` / `file` /
   `self_ir` / `insn` records parsed straight from the binary .out) —
   NOT a callgrind_annotate layout; the gzipped `callgrind_annotate
   --inclusive=no` `.function-table.txt.gz` files ride along in `cg/`
   purely as the selection cross-check and are not numerically
   reconciled by the reducer; their top-8 NAMES are reconciled by the
   workflow itself (`cg_<tag>.top8-mismatch.txt`, see 5). Data only; no
   conclusions.
   NOTE: if the timed raw JSONL is absent (its campaign step failed), the
   reducer's positional-input contract cannot run; the workflow then
   writes an explicit PARTIAL DIAGNOSTIC report (what ran, the recorded
   step outcomes, the sampling/fallback state INCLUDING the kptr
   wording, the Callgrind evidence census and a per-directory file
   census) instead of skipping silently — recorded outcomes are used for
   the report only and never upgrade the slot's failure to success. No
   fake raw input is ever created for the reducer's positional slot.

   6.4. Statistics (computed, never hand-typed): per scenario x arm
   medians of ns_per_op, ops, maxrss, minflt, majflt over the TIMED
   campaign; per scenario the per-rep paired log ratio sefer/mi of TIMED
   ns_per_op, geometric mean and a 95% two-sided Student-t interval (t
   table inlined, df REPS - 1 = 15). Profiled ns_per_op medians are reported
   separately and labelled "UNDER SAMPLING". Descriptive only — no
   preregistered decision rule; any lever extracted still goes through
   docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md.

   6.5. `--selftest` runs the FULL pipeline on fixtures built by the
   DRIVER's own `p320_driver.build_record` (both campaigns, fixtures
   cannot diverge from real records): parse_identity + validate_records +
   pair_checksum_check on timed AND profiled, folded parsing, perf-report
   parsing, annotate/objdump/Callgrind top-8 parsing (gzipped fixtures in
   the actual saved file formats, with present and missing markers),
   deterministic report + CSV built twice and byte-compared,
   with the fixture's grow64 table printed. Negative controls: missing
   record, broken ABBA/BAAB order, binary-hash mismatch per campaign,
   timed record flagged profiled, pair-checksum divergence, scale /
   ns_per_op / key-set violations, THP readback without brackets,
   `sampling: no` without a fallback reason, wrong or duplicate
   perf.data names. (The CI slot runs BOTH selftests — the driver's
   standalone `--selftest` first, then the reducer's — before any
   campaign; see the workflow's "Tool selftests" step.) `--check` byte-compares the freshly built report and
   CSV against the committed ones without overwriting.

7. Limitations that bound every conclusion drawn from this slot.

   7.1. Hosted VM: the runner is a shared virtual machine — steal time,
   variable cache topology and neighbour noise mean absolute numbers do
   not transfer; only same-job, same-build paired contrasts (and
   Callgrind, which is deterministic) are meaningful, and each measured
   slot run records its own machine identity (cpu model, os, rustc).

   7.2. Different hosts: AMD vs Intel differ in PMU and cache behaviour;
   the host class is recorded (case-insensitively) but no cross-host
   comparison is attempted and no claim is portable between hosts.

   7.3. Software timer bias and skid: `-e cpu-clock` is a software
   sampling clock — it fires from the timer interrupt, so short hot
   functions are under-sampled, samples land on the NEXT instruction after
   the interrupt point (skid), interrupt/kernel-entry work can be
   attributed to the wrong frame, and the sampler itself perturbs the run
   (which is exactly why profiled timings are labelled separately). No
   exact cycle counts exist anywhere in this slot; % of samples is % of
   interrupt observations, not % of time in the hardware-counter sense.

   7.4. Frame-pointer sampling understates leaf cost in a different way:
   FP chains cannot skip frames, so inlined leaf work appears at its
   inline site — helpful for attribution, but the annotate/objdump
   correspondence (fp build vs plain build) is by NAME, and renamed or
   fully-inlined symbols are recorded as not-found, not guessed.

   7.5. Probe and campaign failure semantics: the preflight probe is a
   real judge run — its rejection is a HARD slot failure recorded in
   preflight.txt and machine.txt; preflight and campaign/sampling steps
   run with `continue-on-error` (+ `if: always()` where later steps
   depend on them) so Callgrind, the reducer's partial diagnostic and
   the upload always execute; the OUTCOME GATE is the LAST check before
   the artifact upload (after the reducer ran and the evidence was
   hashed) and re-asserts every failed step — the tool selftests (driver
   `--selftest` and reducer `--selftest`, a dedicated fixture-only
   workflow step with no judge launches), preflight, any campaign or
   sampling step, Callgrind, or the reducer — so a partial report never
   looks like a green
   slot. FALLBACK EXCEPTION: when the probe recorded `sampling: no`, the
   profiled campaign and the sampling-only steps (collapse, tables,
   flamegraphs) have `skipped` outcomes — that is the EXPECTED fallback
   state, not a failure; the gate fails them only when `sampling: yes`
   (it reads the recorded `sampling` state into its own env). `failed` /
   `cancelled` outcomes always fail the gate for every gated step, and
   the selftest / preflight / timed / Callgrind / reducer outcomes are
   gated unconditionally either way. When the timed raw JSONL is missing, the delivered report is
   explicitly labelled a
   PARTIAL DIAGNOSTIC REPORT with no statistics.

8. Scenario-by-scenario reading questions (what to ask of each cell's
   profile once it exists). Questions are individually numbered PER
   SCENARIO; every question that touches sample shares asks explicitly
   for the user / kernel / page-fault share of BOTH arms (Sefer and mi).
   These are QUESTIONS only — no conclusions and no expected answers are
   recorded here.

   8.1. grow64 (plain growth, largest steady-state footprint):
   8.1.1. What share of self samples does `find_segment_with_free_impl`
   take in the Sefer arm vs the mi arm's equivalent lookup path?
   8.1.2. How many instructions (Callgrind Ir) and how much memory
   waiting does the hottest segment-lookup code account for in each arm?
   8.1.3. What are the user / kernel / page-fault shares, by Sefer and by
   mi, and do they differ between the arms?

   8.2. growmix (mixed allocation sizes):
   8.2.1. Does `flush_class_internal` appear in the self-time table, and
   at what share, in Sefer vs mi?
   8.2.2. Does `lane_bank_chance` show heat in either arm, and does it
   correspond to a concrete source line in the annotate/objdump pairs?
   8.2.3. What are the user / kernel / page-fault shares, by Sefer and by
   mi?

   8.3. regrow (drain / refill churn):
   8.3.1. Does `try_drain_freelist_batch` take self samples, and at what
   share, in Sefer vs mi?
   8.3.2. What is `find_segment_with_free_impl`'s share here compared
   with grow64 (8.1.1), per arm?
   8.3.3. What are the user / kernel / page-fault shares, by Sefer and by
   mi?

   8.4. wild (random-size churn):
   8.4.1. Does `lane_second_chance` appear in the self-time table, per
   arm, and at what share?
   8.4.2. Does `lane_bank_chance` appear (compare growmix 8.2.2), per
   arm, and at what share?
   8.4.3. What are the user / kernel / page-fault shares, by Sefer and by
   mi?

   8.5. phase (alternating allocation phases):
   8.5.1. What are the fault and kernel shares, by Sefer and by mi, and
   where in the fault path do the stacks cross (entry vs map vs zeroing)?
   8.5.2. Do the user / kernel / page-fault shares DIFFER BETWEEN PHASE
   BANDS within the run (compare the per-rep folded contributions, not
   only the cell aggregate), and in which band does any difference show?

   8.6. grow1k (control; must show no gap):
   8.6.1. Does the profile confirm the absence of a material gap — i.e.
   do the paired timed ratio and the normalized diff show grow1k near
   parity where the other growth scenarios diverge?
   8.6.2. How do the fault and kernel shares compare between Sefer and
   mi in this control cell, and are they consistent with the other
   growth cells (they differ only in cap overflow)?

9. Second analysis plan (after the profile run exists).

   9.1. Pick the top 2-3 self-time symbols per scenario where sefer and
   mi diverge in the normalized diff AND the timed ratio is material.

   9.2. Read the Callgrind Ir/D1mr/DLmr per-symbol annotations for those
   symbols (deterministic, no sampling bias) and the objdump/annotate
   correspondence pairs to attribute cost to concrete code: source lines
   and instruction sequences, checking whether the hot loop is a lookup,
   a memcpy, an atomic, or bookkeeping.

   9.3. Only then write a lever proposal against
   docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md (with the profile as
   source B evidence and a preregistered gate), or close the question as
   "cost is structural (faults/kernel), not an allocator-code lever".

10. What this slot deliberately does NOT do. No THP writes (P290 owns that
   lever); no gate and no preregistered hypothesis (this is discovery, the
   flamegraph method of PROFILE_FLAMEGRAPHS.md feeding candidate levers);
   no source change, no live workflow edit, no cargo invocation inside the
   Python tools; `large` and `burst` scenarios stay out (P288 already
   covers the large-block regime and `burst` needs `WJ_PROF`, which is
   out of scope here).
