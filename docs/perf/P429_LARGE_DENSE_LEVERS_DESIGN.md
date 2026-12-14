# P429 — Large-Dense Levers Slot: Design (task #427 judge/tooling portion)

Status: design + tooling only. NO measured data, NO results, and NO
default recommendation exist yet; this slot is a docs-tree one-shot
workflow copy-replacement of the measurement workflow (same activation
discipline as P426/P427), never referenced by `.github/workflows`.
Measurement-only for the default: **no default is changed by this slot.**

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
- Rotation: clean series = 20 rotated reps of the 6 labels (rep r
  leads `CLEAN_LABELS[(r-1) % 6]`); diagnostic series = 5 rotated
  repeats of the SAME SIX labels (sefer, sefer_off_control,
  sefer_prefault, sefer_prefer_prefix, mi, sys) — not a three-arm
  subset. Order files are emitted per job and validated.
- Same seed per rep across all labels; workload identity is validated
  per rep by checksum and seed.

## 3. Metrics

- OFFICIAL time: root `ns_per_op` of the CLEAN full-scenario build
  ONLY (large_dense and large).
- Memory: root `peak_rss` is in BYTES in every landed record (see
  P427 commit "P427 reducer reads the judge's peak_rss as bytes, not
  KiB"); the rule divides by 1,048,576 exactly once
  (`rss_mib` in `docs/perf/p429/p429_slot_tools.py`).
- Diagnostic windows: CURRENTLY UNAVAILABLE (zero-trust source check).
  The landed phase diagnostic `examples/g1_wild_judge/phase_diag.rs`
  (p468-owned) labels grow64/growmix-style boundaries (`fill_complete`,
  `free_complete`, `window_end`, ...) and supports ONLY the scenarios
  grow64 / growmix / regrow / wild / phase. It has NO
  alloc_window / write_window / free_window phase points and does NOT
  run for `large_dense` or `large`. The shape evidence
  `docs/perf/p427/results/growmix/judge_growmix_sefer_on_rep1.json` is
  a growmix record, NOT a P429 window source. The slot therefore
  treats diagnostic timing/rusage windows as UNAVAILABLE: the reducer
  reports `diag_windows: ["unavailable"]` and makes the diagnostic
  series unknown — it NEVER parses phase boundaries or silently
  invents windows. Nothing in `arm.rs`/`dispatch.rs` can append output
  keys or add phase hooks (record assembly and serialization live
  outside them), so no valid in-scope integration path exists; the
  windows must come from the p468-owned judge integration.
- NOT assumed: a root `phase_diag` key (does not exist in any landed
  record; its presence is rejected); `tail_phase_minflt` (exists only
  in the tail-diag build, `examples/g1_wild_judge/tail_diag.rs`, and
  only for `large_dense` with `G1_TAIL_DIAG=1`; the P429 slot does not
  use it).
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

## 5. Activation oracles (fail closed; CURRENT STATUS: ABSENT)

Integration status (zero-trust review finding): the LANDED judge does
NOT emit the `prefault_activation` / `prefer_prefix_activation`
objects. Integrating judge activation JSON requires changes to judge
record serialization (the `enabled.rs`/`diag.rs` telemetry path), which
is owned by p468 — this task's hard scope is `arm.rs`/`dispatch.rs`
only. NO valid integration path exists inside those two files: they
cannot append new root keys to the record (record assembly and the
serialization stream live outside them), so within the allowed scope
the activation objects cannot be produced. The slot therefore VALIDATES
AND INVALIDATES absence rather than pretending the objects exist:

- `oracle_status(rec)` reports "absent" when a diagnostic record
  carries no activation objects; the reducer records it per label and
  sets `usable_for_decision: false`, forcing EVERY lever family
  verdict to UNKNOWN (never a win). The slot MUST NOT be used for a
  decision until p468 lands the emission.
- When the objects ARE emitted, they are validated with exact key sets
  and non-negative-integer types. Any shape mismatch fails closed =>
  the affected family is UNKNOWN.
- Prefault ON: `populate_write_ranges == eligible_fresh_ranges` AND
  `> 0`; `populate_write_bytes == expected_populate_write_bytes`
  exactly; `populate_write_refusals == 0`.
- Prefault OFF (`sefer` / `sefer_off_control`): populate-write count
  must be 0.
- Prefix ON: `independent_hit_counter == lookup_hits` AND, on dense,
  `altered_selections > 0`.
- Prefix OFF control: `altered_selections == 0`.
- `mi`/`sys` diagnostic records are not oracle subjects.
- DECISION USABILITY: because BOTH the diagnostic timing/rusage windows
  AND the activation objects are currently absent from the judge, this
  one-shot slot CANNOT yield valid decision data. The reducer forces
  `usable_for_decision: false` and every lever family verdict to
  UNKNOWN until the p468-owned judge integration supplies these
  diagnostics; arm.rs/dispatch.rs cannot produce them.

## 6. Preregistration (verbatim, before any data)

> For each lever (`sefer_prefault`, `sefer_prefer_prefix`), pair the
> ON/OFF `ns_per_op` series over the 20 rotated clean reps and apply a
> two-sided t on logs with df = 19:
> - upper 95% CI <= 0.95 AND significant (p < 0.05) => at least 5% win;
> - lower CI > 0.95 => reject the >= 5% win;
> - CI crossing 0.95..1, invalid OFF control (the
>   `sefer_off_control`/`sefer` CI must be entirely within
>   [0.98, 1.02]), or an oracle failure => the family is UNKNOWN
>   (never a win).
> Parity is claimed only if the upper CI of ON/mi is <= 1.10 (the
> ON/OFF CI is NOT part of the parity condition; the OFF control is a
> separate band, entirely within [0.98, 1.02]).
> Median peak RSS (bytes / 1,048,576 once) against the OFF block
> blocks any recommendation if at least one lever cell exceeds BOTH
> 1.10x AND +64 MiB versus OFF.
> The sparse control requires ON/OFF upper CI <= 1.00 for every lever;
> otherwise the lever HARMS sparse.
> The dense decision does NOT generalize to G1. This is
> measurement-only for the default: no default is changed.

## 7. Preflight (mandatory before any dispatch; no build)

`docs/perf/p429/p429_shell_emul.py` (adapted from the P427 shell
emulation `.rush/stdin/p2391-p427-shell-emul.py` in the
`j13b-budget-20261106` worktree; no `.rush` file is written here)
extracts the `run:` blocks of the slot steps and executes them under
bash with a FAKE judge that prints realistic `RESULT ...` lines BEFORE
its one JSON line, whose clean shape is taken from the REAL P410
`large_dense` records and whose diagnostic shape is the REAL P427
growmix record KEPT AS-IS (its real growmix labels — the emul does NOT
rewrite them to alloc/write/free window labels, which the judge does
not emit). The fake judge emits NO activation objects, so the emul
exercises the fail-closed path: diagnostic windows reported as
"unavailable", activation status "absent", `usable_for_decision`
false, every family UNKNOWN. Negative examples assert the PRECISE
rejection reason (duplicate key, present-empty env, injected key
collision, oracle fail-closed, root `phase_diag` key), including an
`env -u WJ_P429_LABEL` absent case.

Research context: the P471/P472/P473 research worktrees
(`p471-ld-reuse`, `p472-ld-os-return`, `p473-ld-locality`) contained no
committed research documents at the time of writing (clean trees at
`442d0ffa8`); the lever hypotheses in §1 are therefore stated from the
slot's task definition and the landed P410/P427 evidence only.

## 8. Source links (repository-relative)

- `docs/perf/p429/p429_slot.yml` — slot definition
- `docs/perf/p429/p429_slot_tools.py` — loader/oracles/reducer
- `docs/perf/p429/p429_shell_emul.py` — bash preflight emulation
- `docs/perf/p426/p426_slot_tools.py`, `docs/perf/p427/p427_slot_tools.py`
  — imported strict loader / t-tooling
- `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`,
  `docs/perf/P427_FLUSH_ABLATION_DESIGN.md` — slot activation
  discipline this slot copies
- `docs/perf/p410/results/guard-large_dense-48497073815/raw.jsonl`,
  `docs/perf/p410/results/guard-large_dense-48497073815/smoke.txt` —
  real clean record shape and RESULT-before-JSON smoke sample
- `docs/perf/p427/results/growmix/judge_growmix_sefer_on_rep1.json` —
  real diagnostic `phase_deltas` shape (growmix labels; evidence of
  what the judge emits, NOT of P429 windows)
- `examples/g1_wild_judge/arm.rs`, `examples/g1_wild_judge/dispatch.rs`
  — the only judge files this task touches (lever arms)
- `examples/g1_wild_judge/phase_diag.rs`, `examples/g1_wild_judge/tail_diag.rs`
  — diagnostic producers (p468-owned, not modified): phase_diag.rs is
  the ACTUAL `phase_deltas` producer, but it supports only
  grow64/growmix/regrow/wild/phase with growmix-style labels — it is
  NOT a source of P429 alloc/write/free windows
- `docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md` — decision protocol
  context
