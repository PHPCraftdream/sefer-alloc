# P421 — Small-G1 Phase-Diagnostic Slot (task #389; judge diagnostic implemented in source — docs/slot are the documentation part)

Scope: the judge-side diagnostic itself IS implemented in
`examples/g1_wild_judge/` (`phase_diag.rs`, wired in `enabled.rs` and
`scenarios.rs`) by ANOTHER worker; this task does NOT edit it further. The
gate is BUILD-TIME: `PHASE_DIAG: bool = option_env!("WJ_PHASE_DIAG").is_some()`
(the `WJ_THP` idiom) — a binary built with `WJ_PHASE_DIAG=1` present at build
time emits the diagnostic, a binary built without it contains no hook code at
all. (An active scenario from grow64/growmix/regrow/wild/phase is also
required.) The diagnostic reads cumulative process counters at real phase
boundaries via `getrusage(RUSAGE_SELF)` (raw FFI, Linux only) and appends one
`phase_deltas` key to the RESULT JSON; a clean build's JSON has NO extra key.

The P421 documentation part covers ONLY the design report (this file), the
manual measurement slot (`docs/perf/p418/p418_slot.yml`, dispatch-only, not
linked from `.github/workflows`), and the fail-closed validator/reducer
(`docs/perf/p421/p421_slot_tools.py`). No change to `src/`, `crates/`,
`.github/`, Cargo files, or tests.

## Activation (owner/parent, one-shot branch)

The slot is activated by an OWNER, on a ONE-SHOT BRANCH created for the
single run: copy `docs/perf/p418/p418_slot.yml` over
`.github/workflows/g1-leafpool-paired.yml` ON THAT BRANCH, dispatch it via
`workflow_dispatch`, and NEVER merge the branch. Nothing under `.github/` is
edited by the documentation change itself, and dispatching remains subject to
the usual owner authorization for measurement slots.

## What was delivered

1. **Runnable manual slot (revised in place): `docs/perf/p418/p418_slot.yml`.**
   `workflow_dispatch` only, never referenced from `.github/workflows` on the
   main tree. One dispatch = a strategy MATRIX over ALL FIVE small scenarios
   (grow64/growmix/regrow/wild/phase; `large_dense` out of scope), producing
   one JOB PER SCENARIO on the host chosen by the `runner` input; one
   scenario per job/host, NO cross-host pooling.

2. **Fail-closed validator/reducer: `docs/perf/p421/p421_slot_tools.py`.**
   Validates ONE actual judge JSON object per record with the slot-injected
   `rep` as the FIRST key (`validate`, `validate-diag`; capture mode is
   INFERRED from the clean/diag filename or forced with `--capture=` — the
   slot injects ONLY `rep`, no `label`/`capture`/`order` fields), reduces the
   clean paired rows (`reduce-clean`: exactly 20 pairs per scenario, arms per
   filename, equal checksum inside each pair) and the diagnostic series
   (`reduce-diag`: 2 reps, deterministic first-arm rotation read from
   `diag_order.txt` written by the slot, or from filename rep parity — never
   from record fields), and separately ingests the REAL legacy P380/P410
   record trees (`validate-legacy`). Duplicate JSON keys (e.g. a second
   `rep`) FAIL validation; last-wins reliance is not allowed.

3. **G1 card updated** in `docs/perf/OPEN_ITEMS.md` (item 160): the prior
   `Update (#389, P421)` / `Evidence` entries are preserved and a dated
   correction note is APPENDED (history untouched).

4. **Stale P418 comments reconciled**: `P418_SMALL_G1_TIME_GAP_RESEARCH.md` §4
   carries a dated update note superseding the "non-runnable as written"
   claims for the slot, now stating the build-time `WJ_PHASE_DIAG` gate
   (correcting the earlier wording that described a runtime `G1_PHASE_DIAG=1`
   environment gate); §4 item 9 is annotated accordingly. This documentation
   task adds no further judge edits — the diagnostic already lives in
   `examples/g1_wild_judge`.

## Slot design (key decisions)

- **Two DISTINCT builds, separate target dirs.** CLEAN binary:
  `cargo build --release --example g1_wild_judge --features "production
  internals"` with `WJ_PHASE_DIAG` explicitly unset at build time, in its own
  `CARGO_TARGET_DIR` (so the build-time gate cannot be satisfied by cached
  artifacts of the other build). DIAG binary: built with env `WJ_PHASE_DIAG=1`
  AT BUILD TIME and `--features "production internals bench-internals
  alloc-decommit"`, in a separate `CARGO_TARGET_DIR`. The clean series uses
  ONLY the clean binary and no diagnostic env; the diagnostic series uses
  ONLY the diag binary.
- **Clean series: exactly 20 paired sefer/mi rows** for the job's scenario on
  the same host, seed 1, scale 1, launch order rotated per repetition (odd
  rep: sefer first; even rep: mi first). The reducer requires exactly 20
  paired cells per scenario present, one sefer + one mi per rep, and equal
  checksums inside each pair.
- **Diagnostic rotation**: 2 reps with rotated arms so each arm leads exactly
  once (rep 1 sefer-led, rep 2 mi-led). The leader mapping is written to
  `diag_order.txt` by the slot; the reducer reads it from THAT file (or
  falls back to filename rep parity) — the record itself carries no injected
  ordering field.
- **Capture pipeline per invocation (P415-proven, rep-first)**: raw stdout is
  preserved verbatim as `raw_*.txt`; `grep -c '^{'` must equal 1; then
  `rec=$(grep -a '^{' "$raw" | sed "s/^{/{\"rep\":$rep,/")` — the judge
  record is kept byte-identical EXCEPT the injected `rep` first key (the
  judge RESULT JSON contains no `rep` key of its own, verified in
  `enabled.rs`, so no duplicate keys and no last-wins reliance);
  `jq -e` validates `$rec` with its verdict discarded to `/dev/null` (never
  appended); `printf '%s\n' "$rec" >> <record file>` writes exactly that
  record. No other field is injected.
- **Strict smoke in EVERY matrix job** (also the timed probe-cost record):
  loops over ALL FIVE scenarios x BOTH binaries x BOTH arms (20 invocations).
  Per invocation: exactly one JSON object, expected `arm`/`scenario`,
  positive `peak_rss`. The diag smoke asserts, for grow64/sefer,
  `phase_deltas` with at least one POSITIVE meaningful counter
  (minflt/majflt/utime_us/stime_us) at a scale large enough to produce
  activity (grow64 scale 1 fills 1 GiB). The clean smoke asserts the record
  carries NO `phase_deltas` key at all (the clean build cannot emit it).
  Raw smoke records need not enter the reducer.
- **perf stat, PMU-only and fail-closed**: runs only when the operator
  explicitly sets the `pmu_host` input true. A perf run fails the job if perf
  exits nonzero, any requested event is absent, its count is zero, or it is
  multiplexed (printed counting percentage below 100%) — validated per event.
- **Decision table** tied to the judge's SOURCE-EXACT labels:
  grow64 `post_last_allocation`, `post_last_free`, `window_end`;
  growmix `fill_complete`, `free_complete`, `window_end`;
  regrow `initial_fill`, `partial_free`, `second_fill`, `final_free`,
  `window_end`; wild/phase `mixed_ops_{from}_{to}` intervals at every 100k-op
  cadence point plus `final_free_all` and `window_end`, with the
  fill/release interval values JSON `null` plus a `reason` (never invented
  phases). The FIRST interval is `baseline -> first boundary` (baseline
  snapshot taken immediately before the timer). Fill-phase fault-cost and
  search-cost hypotheses with support/contradiction thresholds, and an
  explicit **"Declaration: none"** whenever the deltas or the PMU/Callgrind
  requirements cannot reconcile. No causal claim is made.
- **Metric disclaimer (binding)**: `phase_deltas` are cumulative
  PROCESS-counter deltas (getrusage boundary→boundary); they are NOT the
  clean paired `ns_per_op` metric. In grow64 the `post_last_free` interval
  includes the existing `/proc/self/smaps` sampler work, while P324
  `ns_per_op` EXCLUDES sampler time from the timed window.

## Legacy-source validation (separate, honest)

The P380 (`docs/perf/p380/results/paired/raw.jsonl.gz`) and P410
(`docs/perf/p410/results/guard-*/raw.jsonl`) records use a different schema:
they carry `arm`, `scenario`, `rep`, `seed`, `scale`, `ops`, `ns_per_op`,
`peak_rss`, `end_rss`, `checksum`, `user_ms`, `kernel_ms`, `faults`, and
campaign-specific counters — but NO `phase_deltas` field.
`p421_slot_tools.py validate-legacy` validates only those actual fields
(peaks positive, rates numeric, required keys present) and explicitly states
that no phase-delta claim is made about legacy records. Any legacy record
unexpectedly containing `phase_deltas` fails validation.

## Verification actually performed (no cargo build/test/run, no binaries, no measurement)

Honest status, corrected in this revision:

- **Earlier state (previous report overstated this part)**: legacy-record
  validation, YAML parse, `bash -n` on run blocks, Python compile checks and
  an ATTEMPTED capture run were performed, but the previous local sed capture
  attempt FAILED (GNU sed rejects the `s/^{/` expression in the local
  Windows shell — sed exits with "unterminated `s' command" on any
  expression containing `{`) and the FULL capture pipeline had NOT been run.
  That failure is not claimed as a pass anywhere anymore.
- **Full sed capture pipeline: NOT run.** The local sed attempt FAILED
  (GNU sed rejects the `s/^{/` expression in the local Windows shell —
  "unterminated `s' command" on any `{`-bearing expression). No successful
  end-to-end sed pipeline is claimed for this documentation task; on the
  GitHub ubuntu runner GNU sed handles the pattern normally, as proven in
  P415, and the slot YAML (`docs/perf/p418/p418_slot.yml`, `capture()`
  functions) uses the EXACT P415 sed pattern verbatim
  (`rec=$(grep -a '^{' "$raw" | sed "s/^{/{\"rep\":$rep,/")`) — the YAML
  itself was only parse-checked and `bash -n`-checked, not executed.
- **Python substitute actually executed (this revision), with one honest
  caveat:** the sed step was exercised via an exact `python -B -I`
  `str.replace('{', '{"rep":N,', 1)` substitute on two real inputs:
  - REAL P380 grow64/sefer record: substitute → `jq -e` rc=0; slot
    `validate` then FAILS it (rc=1) because the LEGACY record itself contains
    duplicate `scenario`/`arm` keys — the duplicate-key check behaves
    fail-closed as designed; legacy trees are validated by `validate-legacy`,
    not as slot records. The record was NOT passed as a p421 record anywhere.
  - fixture `docs/perf/p410/fixture/one.out`: its stored record is a verbatim
    P405 legacy record that ALREADY carries a root `"rep":1` key (the legacy
    driver writes `rep` mid-record; the CURRENT judge emits no `rep` key,
    verified in `examples/g1_wild_judge/enabled.rs`). Two replays were
    executed and both results are reported:
    - UNSTRIPPED replay (substitute applied directly, as the slot would do):
      the transformed line contains TWO `"rep"` keys; `jq -e '.rep == 3'`
      fails (rc=1, jq last-wins sees the legacy 1) and `p421_slot_tools.py
      validate` FAILS with rc=1: `duplicate JSON keys ['rep']` — fail-closed
      as designed. **The slot pipeline therefore must never be pointed at a
      legacy record that already has `rep`; it would fail, correctly.**
    - STRIPPED replay (fixture's legacy `"rep":1` removed first, then the
      exact substitute injects `{"rep":3,` as the first key): the transformed
      record contains EXACTLY ONE `rep` key, `jq -e '.rep == 3 and
      .peak_rss > 0'` rc=0, and `validate` rc=0
      (`OK: ... (clean, realloc_x2_warm/sefer rep=3)`).
      This strip is a FIXTURE-REPLAY accommodation only; the real slot needs
      no strip because the judge emits no `rep` key (verified above).
  - reducers exercised on a fixture set built from the stripped transformed
    record: `reduce-clean` rc=0 (20 paired growmix cells, checksums equal,
    median ratio printed), `reduce-diag` rc=0 with `diag_order.txt`
    (`{1: 'sefer', 2: 'mi'}`), `validate-diag` rc=0 on a diagnostic record.
  - `validate-legacy` passes on the REAL trees: 120 P380 records (2 files)
    and 642 P410 records (11 files), rc=0.
  - revised slot YAML parses (PyYAML, rc=0); all 6 `run:` blocks pass
    `bash -n`; all 3 embedded Python heredocs compile (rc=0).
- NO cargo build, NO binary executed, NO perf/valgrind, NO measurement of any
  kind was made for this documentation task, and none is claimed.
