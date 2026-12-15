# P429 — Large-Dense Levers Slot: Design (task #427 judge/tooling portion)

Status: design + tooling only. NO measured data, NO results, and NO
default recommendation exist yet; this slot is a docs-tree one-shot
workflow copy-replacement of the measurement workflow (same activation
discipline as P426/P427), never referenced by `.github/workflows`.
Measurement-only for the default: **no default is changed by this slot.**
Source scope: the edited paths (`examples/**`, `docs/**`) match NO rows in
`docs/evidence/source_scope.csv`; no product paths were modified.

## 1. Scope

Two opt-in, opt-in-only lever arms on top of the unchanged baseline
`sefer` configuration are measured on scenario `large_dense` with a
sparse control (`large`), one job per scenario on one selected host:

| slot label | judge base arm | delta vs baseline |
|---|---|---|
| `sefer` | `sefer` | none (reference OFF sample) |
| `sefer_off_control` | `sefer` | none (identical OFF condition; second sample, repeatability/OFF-validity control only — no control env exists) |
| `sefer_prefault` | `sefer_prefault` | EXACTLY ONE new handle: populate/write the fresh large allocation range at reservation time (prefault) |
| `sefer_prefer_prefix` | `sefer_prefer_prefix` | EXACTLY ONE new handle: serve the first usable prefix from the used large-cache segment (prefer used prefix) |
| `mi` | `mi` | parity reference |
| `sys` | `sys` | parity reference |

Both lever arms are new judge arm names in
`examples/g1_wild_judge/arm.rs` (enum variants, fail-closed
`select_arm` availability gate, baseline-equal configs) and
`examples/g1_wild_judge/dispatch.rs` (alloc/dealloc/realloc routes),
patterned after the carve-first arms (`sefer_carve0`/`sefer_carve1`):
each fails closed with exit code 2 BEFORE the workload and before any
JSON when the required feature/handle is unavailable in the build.
IMPORTANT: the arms compile only under `feature = "large-dense-levers"`;
BOTH slot builds (clean AND diagnostic) must therefore add that feature
(`production internals large-dense-levers` / `production internals
bench-internals alloc-decommit large-dense-levers`). Without it, the
lever arm names fail their fail-closed gate and the slot aborts before
the series — a plain `production internals` clean build is NOT
sufficient. The lever arms are NOT config deltas of an existing arm:
each is a NEW judge arm whose config is the exact baseline `sefer`
config plus exactly one opt-in handle from the additive
`SeferDenseConfig` wrapper.

### 1.1 API (landed, reconciled)

The runtime worker LANDED the additive API mid-task; `arm.rs` now uses
it directly (the temporary assumption is resolved):

- `sefer_alloc::SeferDenseConfig::new().large_cache(<baseline>)
  .prefault_fresh_large(true)` / `.prefer_used_large_prefix(true)`
  passed to `SeferAlloc::with_dense_config` (no fields added to
  `LargeCacheConfig`/`SeferConfig`; wrapper type
  `src/global/sefer_alloc/sefer_config.rs` (same module as
  `SeferConfig`), constructor
  `with_dense_config` in `src/global/sefer_alloc/core.rs`).
- Feature gate: `large-dense-levers` (implies `alloc-global` +
  `alloc-decommit`); the arm `select_arm` availability gate fails
  closed with exit code 2 BEFORE the workload/JSON without it.
- Handles are default-off, first-config-wins, with a diagnostic
  readback (the cells live in
  `sefer_alloc_core::alloc_core::large_dense_flags` outside every heap
  struct and are read back under `bench-internals`), fully wired under
  `carve-first`: the dense-carve TLS-bind sibling and
  `fallback::with_heap_config_carve_dense` publish the dense handles
  on the carve-first cold chain (verified in
  `sefer_config.rs`/`core.rs`), so there is NO non-combination
  limitation. The P429 slot arms themselves never enable
  `carve-first`.
- HeapCore-preserving representation fix (post-landing, task #427
  follow-up): `CachedLarge` is 48 B without and 56 B WITH
  `large-dense-levers`, while `Option<CachedLarge>` uses the `NonNull`
  niche and is the same size as `CachedLarge`; the feature therefore
  costs +0 bytes per base cache slot versus the prior 56 B `Option`,
  and `HeapCore` remains under its 9472-byte pin.

## 2. Slot mechanics

Structure is derived from the landed P426/P427 slots:

- Slot file: `docs/perf/p429/p429_slot.yml` — docs-tree one-shot
  copy-replacement of `.github/workflows/g1-leafpool-paired.yml` (the
  file the P426 slot used), on a one-shot branch only.
- Matrix: `scenario: [large_dense, large]`, ONE job per scenario, ONE
  host per job; records are per-job, host-tagged, never pooled.
- Two distinct builds with separate `CARGO_TARGET_DIR`s (P404/P410
  lesson), BOTH with `large-dense-levers` enabled: CLEAN
  (`production internals large-dense-levers`, `WJ_PHASE_DIAG`
  explicitly unset at build time) supplies the official time series;
  DIAG (`WJ_PHASE_DIAG=1` at build time + `production internals
  bench-internals alloc-decommit large-dense-levers`) supplies the
  diagnostic window series and the oracle status. The diagnostic
  series is NEVER called "clean".
- Diagnostic series: exactly 5 rotated repeats of the SAME SIX labels
  as the clean series (sefer, sefer_off_control, sefer_prefault,
  sefer_prefer_prefix, mi, sys), per scenario, same base-arm mapping
  (`sefer`/`sefer_off_control` invoke base arm `sefer`).
- Every judge invocation exports `WJ_P429_LABEL=<slot_arm>`; the label
  env is REQUIRED and NONEMPTY. Absent and present-empty are distinct
  conditions; present-empty is rejected (slot shell guard + loader
  `check_env_label`).
- Rotation: TRUE SIX-POSITION CYCLIC, `labels[(rep - 1 + k) % 6]` for
  k = 0..5, modeled after P428. The journals `clean_order.txt` (20 lines)
  and `diag_order.txt` (5 lines) record EVERY actual invocation order as
  one COMPLETE sequence per rep, `rep label1 ... label6`; the reducer
  rejects duplicate rep lines, missing/extra reps, wrong arity, and any
  deviation from the exact expected cyclic sequence (filenames are never
  trusted as proof of order).
- Same seed per rep across all labels (`BASE_SEED + rep`, for BOTH
  series). Workload identity is CHECKED, not merely collected: for every
  rep the reducer requires identical `checksum`, `seed`, and `scale`
  across all six labels (clean records and diagnostic records alike),
  plus `ops` when the record reports it; clean and diagnostic records of
  the SAME rep MUST have equal seeds (the slot supplies `BASE_SEED + rep`
  to both series, so a seed mismatch is a hard failure, never two
  unrelated runs). When the seeds match, `checksum`/`scale`/`ops` must
  also match between the two builds. Any difference is a hard failure.

## 3. Metrics

- OFFICIAL time: root `ns_per_op` of the CLEAN full-scenario build
  ONLY (large_dense and large).
- Memory: root `peak_rss` is in BYTES in every landed record (see
  P427 commit "P427 reducer reads the judge's peak_rss as bytes, not
  KiB"); the rule divides by 1,048,576 exactly once
  (`rss_mib` in `docs/perf/p429/p429_slot_tools.py`).
- Diagnostic windows: the coordinated judge contract (this tooling does
  NOT implement the judge) supplies a NEW root object `p429_windows`,
  exactly `{alloc, write, free}`; each phase is `{ns, count, bytes}`
  with non-negative integers. `bytes` NEVER means an actual write volume
  in general (as emitted by `examples/g1_wild_judge/p429_diag.rs`):
  - `alloc.bytes` / `free.bytes` = the SUM OF THE REQUESTED alloc/free
    PAYLOAD SIZES represented by the operations (the judge adds each
    operation's requested size); they are NOT bytes written to memory.
  - `write.bytes` = the ACTUAL one-byte page stores of the `touch_pages`
    phase, so on `large_dense` `write.count == write.bytes` (exactly one
    written byte at each touched 4 KiB page); `large` has no such phase
    and is EXACTLY zero ns/count/bytes.
  Invariant pairs enforced by the reducer on EVERY diagnostic record:
  `alloc.count == free.count`, `alloc.bytes == free.bytes` (both
  scenarios free every allocation), and `write.bytes == write.count`.
  `alloc` includes the allocator call plus the `Run::alloc` first/last
  canary writes; `free` includes `Run::free`. These are
  DIAGNOSTIC-series-only records: the reducer validates the exact shape
  and types on EVERY diagnostic record (including `mi`/`sys`) and fails
  closed (exit 1) on a missing or ill-shaped object. IMPOSSIBLE ZERO
  windows are rejected: both scenarios allocate AND free their large
  objects, so `alloc.count > 0` and `free.count > 0` on EVERY record;
  `large_dense` additionally requires `write.count > 0` and
  `write.bytes > 0` (the `touch_pages` phase always stores at least one
  byte). The `large` write phase stays EXACTLY zero ns/count/bytes. An
  all-zero window therefore fails closed even though it would satisfy
  the equality invariants.
- Judge emission is IMPLEMENTED: `examples/g1_wild_judge/
  p429_diag.rs` appends `p429_activation`/`p429_windows` and
  `independent_p381_large_cache_hits_delta`, and is wired through
  `examples/g1_wild_judge/enabled.rs`. The reducer still fails closed if
  a record lacks either object, and the tooling NEVER invents windows or
  phase labels. The NEW
  `independent_p381_large_cache_hits_delta` field is emitted by the
  judge (the #381 BENCH-ONLY `P381_LARGE_CACHE_HITS` per-process delta
  over the timed region, read via `dbg_current_p381_large_cache_hits`;
  JSON null for `mi`/`sys`); the exact-key-set check fails closed if it
  is absent — the tooling never synthesizes the value.
- NOT assumed: a root `phase_diag` key; `tail_phase_minflt` (tail-diag
  build only, `examples/g1_wild_judge/tail_diag.rs`, not used here);
  the real growmix `phase_deltas` labels are NOT re-read as P429 windows.
  Every diagnostic-only root key is rejected on CLEAN records.
- CLEAN record shape evidence: real P410 entries in
  `docs/perf/p410/results/guard-large_dense-48497073815/raw.jsonl` and
  the RESULT-before-JSON smoke sample
  `docs/perf/p410/results/guard-large_dense-48497073815/smoke.txt`:
  root keys `scenario, arm, seed, scale, ops, ns_per_op, peak_rss,
  end_rss, checksum, smaps_errors, sampling_ns, ns_per_op_raw, ...,
  user_ms, kernel_ms, faults, ...`; NO `phase_deltas`, NO
  `tail_phase_minflt`, NO `flush_ablation` in the clean series.

## 4. Strict loading and slot keys

`docs/perf/p429/p429_slot_tools.py` imports — no code copies:
- `strict_json_loads` (duplicate JSON keys are an error, never
  last-wins) and `Fail` from `docs/perf/p426/p426_slot_tools.py`;
- `paired_stats` / `tcrit_975` (two-sided Student t on log ratios,
  df = n - 1) from `docs/perf/p427/p427_slot_tools.py`.

Record ingestion: the judge may print `RESULT ...` lines BEFORE its
single JSON line (as in the P410 smoke sample); only the ONE JSON line
is parsed (`parse_judge_stdout`), the RESULT lines are preserved
verbatim under the NEW key `result_lines`. `rep` and `slot_arm` are
injected as NEW root keys only; a collision with an existing judge key
is a hard failure.

## 5. Activation contract (fail closed; emitted by the P429 judge)

The judge emits the root object `p429_activation` from
`examples/g1_wild_judge/p429_diag.rs` (wired through
`examples/g1_wild_judge/enabled.rs`); the reducer validates it and fails
closed if it is absent. The contract is:

- Sefer arms (`sefer`, `sefer_off_control`, `sefer_prefault`,
  `sefer_prefer_prefix`): `applicable: true`;
  `requested`, `publication`, and `resolved` are each the exact map
  `{prefault_fresh_large: bool, prefer_used_large_prefix: bool}`;
  `config_conflicts_delta` is a non-negative integer;
  `independent_p381_large_cache_hits_delta` is a non-negative integer
  (NEW field, coordinated with the judge: the per-process delta of the
  #381 BENCH-ONLY `P381_LARGE_CACHE_HITS` counter over the timed region
  — the INDEPENDENT cache-hit oracle, its own population, never derived
  from the P481 counters);
  `counters` is the exact map
  `{prefault_eligible_calls, prefault_kernel_accepted,
  prefault_refusals, prefix_hits, prefix_deviations}` of non-negative
  integer deltas; `supported_kernel` is a boolean.
- `mi` / `sys`: the SAME root object with `applicable: false` and
  `requested`, `publication`, `resolved`,
  `independent_p381_large_cache_hits_delta`, `config_conflicts_delta`,
  `counters`, and `supported_kernel` all JSON null (explicitly N/A,
  NEVER zero).
- Label -> requested configuration: `sefer` and `sefer_off_control`
  false,false; `sefer_prefault` true,false; `sefer_prefer_prefix`
  false,true; `mi`/`sys` N/A.
- Validation (exact key sets/types; any violation is a hard Fail):
  request identity equals the label; `publication == resolved ==
  requested`; `config_conflicts_delta == 0`;
  `independent_p381_large_cache_hits_delta` is a non-negative integer;
  missing activation fails closed.
- Independent oracle pairing: on the prefix-enabled label
  (`sefer_prefer_prefix`, BOTH scenarios) the reducer REQUIRES
  `independent_p381_large_cache_hits_delta == counters.prefix_hits`.
  A disagreement is a hard Fail — such a record is a counterfactual
  (mutated) fixture, never data. On the other Sefer labels the field is
  type-checked only: baseline large-cache hits are expected there and
  are not part of the criterion. This is the independent cache-hit
  oracle paired to the P381 counter (the P481 `prefix_hits` population
  is corroborated by a counter with a separate increment path).
- Diagnostic `arm` identity: the diagnostic loader validates the ACTUAL
  `arm` equals `BASE_ARM[label]` (exactly as the clean loader already
  does); a permuted arm record is a hard failure.
- Prefault ON: `prefault_eligible_calls > 0`,
  `prefault_eligible_calls == prefault_kernel_accepted`,
  `prefault_refusals == 0` on a SUPPORTED kernel (refusals > 0 on a
  supported kernel is rejected). On an UNSUPPORTED kernel
  (`supported_kernel: false`) the prefault family is classified UNKNOWN
  with an explicit reason - never a false win.
- Prefault OFF: eligible/accepted/refusals are all zero.
- Prefix ON: on dense, `prefix_hits > 0` AND `prefix_deviations > 0`
  (at least one changed selection); `prefix_deviations <= prefix_hits`
  everywhere; the sparse control requires no deviation minimum.
- Prefix OFF: `prefix_hits == prefix_deviations == 0`.
- `p429_windows` is validated on EVERY diagnostic record (including
  `mi`/`sys`) as described in §3, including the invariant pairs
  `alloc.count == free.count`, `alloc.bytes == free.bytes`, and
  `write.bytes == write.count`; absent or ill-shaped windows fail
  closed.
- Workload identity is CHECKED per rep (see §2): `checksum`, `seed`, and
  `scale` must match across all labels of the rep in each series (plus
  `ops` when reported), the clean/diag seeds of the same rep MUST match
  (mismatch is a hard failure), and when they match `checksum`, `scale`,
  and `ops` (when reported) must also match.

### 5.1 BLOCKING limitation: populate bytes are not cross-checked

**BLOCKING.** The P481 counter readback exposes eligible attempts,
accepted activations, and refusals, but it carries NO
`MADV_POPULATE_WRITE` BYTE count. The landed P429 diagnostic record
therefore has no byte volume for the populate work: the number of
populated bytes can never be cross-checked against the requested
allocation sizes, and no tooling-side re-derivation exists.

Exact conclusion (preregistered wording):

> байты populate не сверяются: нужен счётчик байтов в продукте или согласованное изменение критерия

Consequences, enforced in the reducer output:

- every activation verdict is capped at
  `PLAUSIBLE/INSUFFICIENT по байтам` (global AND per family), never
  higher;
- `activation_go` is ALWAYS `false` and no result may be reported as a
  GO for activation;
- the reducer carries a BLOCKING blocker
  (`активация: байты populate не сверяются: ...`) so a GO can never be
  assembled from the shape checks alone;
- this blocker limits `activation_go` only; it does NOT make the clean
  wall-clock evidence unsuitable for decision (`usable_for_decision`).
  That field is computed after the mandatory checks and is false if the
  OFF-control CI is not entirely within [0.98, 1.02] or the prefault ON
  family is UNKNOWN on an unsupported kernel. In those cases the affected
  wall-clock verdict(s) are UNKNOWN and `unusable_reasons` explains why.
  An invalid OFF control therefore cannot coexist with a usable result or
  a non-UNKNOWN verdict.
- the wall-clock paired statistics (`verdict_5pct`, parity, sparse
  harm, RSS) remain a SEPARATE section: they are reported exactly as
  preregistered and are never promoted into an activation GO;
- the P381-vs-P481 independent-hit equality (§5) corroborates the hit
  POPULATION only; it does not restore a byte-level check;
- this limitation is a criterion/tooling fact and does NOT permit
  modifying PRODUCT code to solve it: no PRODUCT allocator source, PRODUCT
  counter, or product-behaviour judge arm is modified to close it. A
  separate read-only P381 hits counter (the #381 BENCH-ONLY
  `P381_LARGE_CACHE_HITS` per-process delta) was added to the JUDGE
  OUTPUT as `independent_p381_large_cache_hits_delta` (judge diagnostics,
  not product; §5) as the independent hit oracle; it corroborates the hit
  population only and does NOT close the populate-byte limitation. It is
  closed only by a product byte counter or by an agreed criterion change.

## 6. Preregistration (verbatim, before any data)

Criteria before decision (structural checks, applied BEFORE the numeric
criteria; they introduce NO new thresholds): exact `p429_activation` /
`p429_windows` key sets and types on every diagnostic record (mi/sys
explicit N/A nulls); request identity equals the label; publication ==
resolved == requested; config conflicts delta == 0; the independent
P381 large-cache-hit delta is a non-negative integer equal to
`counters.prefix_hits` on the prefix-enabled label (type check only on
the other Sefer labels); the diagnostic `arm` equals `BASE_ARM[label]`
(no permuted arm records); prefault ON
eligible > 0, eligible == accepted, refusals == 0 on a supported
kernel (unsupported kernel => prefault family UNKNOWN with an explicit
reason); prefault OFF all zero; prefix ON dense hits > 0 and deviations
> 0 with deviations <= hits; prefix OFF zero; `large` write phase
exactly zero; window invariant pairs (`alloc.count == free.count`,
`alloc.bytes == free.bytes`, `write.bytes == write.count`);
impossible zero windows rejected (`alloc.count > 0`, `free.count > 0`,
and on `large_dense` `write.count > 0` and `write.bytes > 0`); per-rep
workload identity (checksum/seed/scale, plus `ops` when reported)
across all labels and across clean/diag, whose seeds MUST match
(checksum/scale, plus `ops` when reported, must also match when they
do); missing
activation/windows fails closed. These checks
gate the families below; they are not numeric decision criteria.

> For each lever (`sefer_prefault`, `sefer_prefer_prefix`), pair the
> ON/OFF `ns_per_op` series over the 20 rotated clean reps and apply a
> two-sided t on logs with df = 19:
> - upper 95% CI <= 0.95 AND significant (p < 0.05) => at least 5% win;
> - lower CI > 0.95 => reject the >= 5% win;
> - CI crossing 0.95..1, invalid OFF control (the
>   `sefer_off_control`/`sefer` CI must be entirely within
>   [0.98, 1.02]), or a structural criteria failure (see "criteria
>   before decision"; hard contract failures abort the reduction, and
>   a prefault ON record on an unsupported kernel is UNKNOWN) => the
>   family is UNKNOWN (never a win).
> Parity is claimed only if the upper CI of ON/mi is <= 1.10 (the
> ON/OFF CI is NOT part of the parity condition; the OFF control is a
> separate band, entirely within [0.98, 1.02]).
> Median peak RSS (bytes / 1,048,576 once) against the OFF block
> blocks any recommendation if at least one lever cell exceeds BOTH
> 1.10x AND +64 MiB versus OFF.
> The sparse control requires ON/OFF upper CI <= 1.00 for every lever;
> otherwise the lever HARMS sparse.
> Wall-clock verdicts are reported SEPARATELY from activation: the
> activation qualification is capped at
> `PLAUSIBLE/INSUFFICIENT по байтам` (BLOCKING populate-bytes
> limitation, §5.1) and `activation_go` is always `false`; no result
> may be reported as a GO for activation.
> The dense decision does NOT generalize to G1. This is
> measurement-only for the default: no default is changed.

## 7. Preflight (mandatory before any dispatch; no build)

`docs/perf/p429/p429_shell_emul.py` (adapted from the P427 shell
emulation `.rush/stdin/p2391-p427-shell-emul.py` in the
`j13b-budget-20261106` worktree; no `.rush` file is written here)
extracts the `run:` blocks of the slot steps (rotation journals, guard,
clean series, diagnostic series, strict collect, activation precheck,
reduce) and executes them under bash with a FAKE judge that prints
realistic `RESULT ...` lines BEFORE its one JSON line. ALL fake
records, activation objects, and windows are SYNTHETIC fixtures built
to the judge contract emitted by `examples/g1_wild_judge/p429_diag.rs` —
they are clearly not measurement results. The emulator still exercises
only the shell steps with fake judges: it NEVER runs an allocator binary
or a slot dispatch. Because the fixtures carry valid `p429_activation` /
`p429_windows`, the emul exercises the VALID path for both scenarios:
activation accepted, windows validated, `usable_for_decision: true`,
and preregistered verdicts COMPUTED from the synthetic clean series.
The dense window fixture mirrors the emitted schema exactly
(`write.count == write.bytes == 5`, one byte per touched page;
`alloc.bytes == free.bytes == 4096`, summed requested payload sizes) and
is asserted ACCEPTED under that rule. The emulator runs BOTH scenarios
(`large_dense` and `large`) through the clean, diagnostic, collect,
activation-precheck, and reduce shell steps, asserting
`usable_for_decision: true`, computed preregistered verdicts, accepted
activation, and the sparse `large` write phase exactly zero. Slot-text
assertions (no binary) verify: every judge invocation site in BOTH
series loops clears `WJ_SPLIT`/`WJ_PROF` explicitly
(`env -u WJ_SPLIT -u WJ_PROF WJ_P429_LABEL=...`, with the parent env
deliberately carrying both and a negative-control uncleared call
rejected by the fake judge's fail-closed gate with exit 2); the label
env guard rejects present-empty and the `env -u` absent case is distinct;
the artifact name is scenario-parameterised and expands to DISTINCT
names for the two scenarios (no constant `p429-out`); the `OUT`
directory is scenario-parameterised and expands to DISTINCT paths; and
the matrix scenarios match. The synthetic activation fixtures emit
`independent_p381_large_cache_hits_delta` as shape-valid values (integer
for Sefer arms, tied to `counters.prefix_hits` on
`sefer_prefer_prefix`, null for `mi`/`sys`), and the emulator FAILS if
the reducer contract does not know that field. Negative examples assert
the PRECISE fail-closed reasons (duplicate key, absent env label,
present-empty env label, `rep` and `slot_arm` key collisions, missing
activation, prefault refusals, requested/resolved mismatch, nonzero
conflicts delta, unsupported-kernel classification, missing windows,
nonzero `large` write phase, dense `write.bytes != write.count`,
workload identity seed/checksum mismatch across labels, mi N/A zero),
including an `env -u WJ_P429_LABEL` absent case. `--selftest`
(`docs/perf/p429/p429_slot_tools.py --selftest`) runs the same
contract on synthetic fixtures (valid input, missing activation,
eligible==0, refusals>0, request/resolved mismatch, conflict delta>0,
unsupported-kernel classification, the three window invariant pairs
`alloc.count == free.count` / `alloc.bytes == free.bytes` /
`write.bytes == write.count`, impossible all-zero windows for
`large_dense` and `large`, a permuted diagnostic `arm` record, an
independent `independent_p381_large_cache_hits_delta` != P481
`prefix_hits` record, the same record with a zero independent delta as
a COUNTERFACTUAL mutated fixture (rejected by the validator), a missing
independent field (exact key set), the activation ceiling with
`activation_go: false` and the populate-bytes blocker, and workload
identity mismatches:
diag checksum, diag seed, clean seed, and clean-vs-diag checksum).
NOTE: the shell emulator's synthetic activation fixtures always emit
the coordinated `independent_p381_large_cache_hits_delta` field as-is,
and the emulator FAILS if the reducer contract does not know the field:
exact coordinated contract only, no compatibility rewriting.

Research context: the P471/P472/P473 research worktrees
(`p471-ld-reuse`, `p472-ld-os-return`, `p473-ld-locality`) contained no
committed research documents at the time of writing (clean trees at
`442d0ffa8`); the lever hypotheses in §1 are therefore stated from the
slot's task definition and the landed P410/P427 evidence only.

## 8. Source links (repository-relative)

- `docs/perf/p429/p429_slot.yml` — slot definition
- `docs/perf/p429/p429_slot_tools.py` — loader / p429_activation + p429_windows validation / reducer / `--selftest`
- `docs/perf/p429/p429_shell_emul.py` — bash preflight emulation
- `docs/perf/p429/p429_selftest.py` — reducer selftest fixtures (reached
  lazily from `p429_slot_tools.py --selftest`)
- `docs/perf/p426/p426_slot_tools.py`, `docs/perf/p427/p427_slot_tools.py`
  — imported strict loader / t-tooling
- `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`,
  `docs/perf/P427_FLUSH_ABLATION_DESIGN.md` — slot activation
  discipline this slot copies
- `docs/perf/p410/results/guard-large_dense-48497073815/raw.jsonl`,
  `docs/perf/p410/results/guard-large_dense-48497073815/smoke.txt` —
  real clean record shape and RESULT-before-JSON smoke sample
- `docs/perf/p427/results/growmix/judge_growmix_sefer_on_rep1.json` —
  real diagnostic `phase_deltas` shape (growmix labels; evidence only,
  NOT a P429 window source; the reducer never re-reads it as windows)
- `examples/g1_wild_judge/arm.rs`, `examples/g1_wild_judge/dispatch.rs`
  — judge lever-arm files (not modified by the docs/tooling portion)
- `examples/g1_wild_judge/phase_diag.rs`, `examples/g1_wild_judge/tail_diag.rs`
  — pre-existing diagnostic producers (not modified by this task):
  phase_diag.rs is the ACTUAL `phase_deltas` producer for
  grow64/growmix/regrow/wild/phase with growmix-style labels — it is
  NOT a source of P429 alloc/write/free windows.
- `examples/g1_wild_judge/p429_diag.rs`, `examples/g1_wild_judge/enabled.rs`
  — P429 diagnostic producer: emits `p429_activation` / `p429_windows`
  and is integrated into the judge record path by `enabled.rs`.
- `docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md` — decision protocol
  context
