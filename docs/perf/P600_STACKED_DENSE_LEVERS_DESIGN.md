# P600 — Stacked dense levers: design and preregistration

**Status: design + actual manual-only workflow + cargo-free shell emulation + strict reducer/selftest. Not run; no measurements or results.** Everything is a **RESULT UNDER FLAG**; no default change is authorized. The workflow remains in the docs tree and is not GitHub-linked. There is no shipped product behavior/API/Cargo/`.github` change; P600 judge/example sources, P600 docs, and `docs/perf/OPEN_ITEMS.md` item 162 preregistration status note are touched; no measurements.

## Question, arms, and rationale

P600 asks whether a stack of existing opt-in flags benefits `large_dense` and whether effects are additive. Arms, in preregistered order: `sefer`, `sefer_control`, `sefer_thp2`, `sefer_prefault`, `sefer_stack_a`, `sefer_stack_b`, `sefer_stack_c`, `mi`. Scenarios: `large_dense` primary; `large`, `wild`, `phase` guards. One job and one host per scenario; never pool hosts.

`sefer_control` duplicates baseline configuration for repeatability. `sefer_thp2` is the existing 2 MiB THP threshold; `sefer_prefault` enables fresh-large prefault. Stack A combines THP2 and prefault. Stack B adds 2 GiB cache budget/headroom while retaining stack A's THP tuple. Stack C adds used-prefix preference. `mi` is parity reference.

P455 §6 row 3 says to perform exactly one diagnosis-selected retention/granularity contrast. P600 intentionally deviates because P463 observes 4 KiB replacement faults dominate the measured phase accounting; this study instead attacks three already-existing flags (THP2, prefault, cache/prefix retention). The sole new question is additivity of their combined effect. This does not assert those faults' cause or authorize a new retention policy.

## Manual protocol and record contract

The runnable workflow is `docs/perf/p600/p600_slot.yml`, retained only in the docs tree and never linked from `.github/workflows`. For a real collection, an owner must copy this exact file to a disposable workflow path on a one-shot branch, dispatch it manually, and never merge the workflow copy or branch. It has no PR trigger; each scenario is a separate single-host matrix job. The cargo-free shell protocol can be exercised offline with `python -B -I docs/perf/p600/p600_shell_emul.py <repo_root> <scratch_dir> <bash>`; it extracts the workflow's named shell blocks and uses synthetic fixtures/fake judges only.

Build separate binaries in separate target directories using exactly:

- Clean: `cargo build --release --example g1_wild_judge --features "production internals large-dense-levers"`
- Diagnostic: `cargo build --release --example g1_wild_judge --features "production internals bench-internals alloc-decommit large-dense-levers"`

Only clean `ns_per_op` supplies timing. Diagnostic wall time is never used. Per scenario, collect 20 clean repeats and 5 diagnostic repeats, every arm once per repeat. ABBA order is cyclic left shift by `floor((r-1)/2)` for one-based repeat `r`; reverse shifted order on even repeats. Preserve the actual sequence and validate it. Preserve raw stdout, exit status, command metadata, reducer output, and a `host.txt` identity record. Each record must include scenario and arm identity, seed, scale, ops and checksum; clean and diagnostic identity must agree within repeat. Inject only `rep`, `slot_arm`, and `host`; strict JSON duplicate-key checks and key-collision rejection apply. There must be exactly one job/host per scenario and no cross-host merge.

Run reducer and selftest with isolated Python, no external dependency:

```text
python -B -I docs/perf/p600/p600_slot_tools.py --selftest
python -B -I docs/perf/p600/p600_slot_tools.py reduce --clean CLEAN.jsonl --diag DIAG.jsonl --scenario SCENARIO --host-file HOST.txt
```

The reducer imports `strict_json_loads` from P426 and `paired_stats` / `tcrit_975` from P427; it does not copy implementations. `paired_stats` is given exactly 20 paired samples. Student-t 95% CIs are on log ratios (df=19). The additivity contrast is computed directly per repeat in log space, with `tcrit_975(19)`.

## Actual evidence layers and schema

**Clean.** Root judge record includes `scenario, arm, seed, scale, ops, ns_per_op, peak_rss, checksum`. `thp_config` (where emitted for the Sefer THP labels) has exact keys `requested`, `resolved`, `process`, `config_conflicts_delta`, `tuple_conflicts_delta`, `advised_bytes_delta`, `charged_bytes_delta`. The three tuples must agree; both conflict deltas are zero. Validate each arm's expected tuple (THP2 and stacks request 2 MiB; other Sefer THP arms use their registered default). Dense-handle publication/readback is proven by clean `p600_stack` for stack arms only, exact keys `requested`, `publication`, `resolved`; all maps agree with the label's expected prefault/prefix booleans. Clean emits neither P429 activation nor P429 windows; do not invent clean publication fields for non-stack arms. Clean time and peak RSS are the only wall-clock/memory evidence.

**Diagnostic.** Existing P429 `p429_activation` is validated only where the P429 diagnostic is active (`large_dense`, `large`), exact keys `{applicable,requested,publication,resolved,independent_p381_large_cache_hits_delta,config_conflicts_delta,counters,supported_kernel}`. `mi` is explicit N/A (`applicable:false`, all other fields null). Sefer request/publication/resolution identity, counter shapes and non-decreasing deltas are strict. `p429_windows`, when present, has the existing exact phase contract and is validated; diagnostic phase time is not used as performance evidence. For the other scenarios, reject unexpected P429 objects rather than assuming them.

P600 stack diagnostic object has exact keys `requested`, `publication`, `resolved`, `p381_large_cache_hits_delta`, `sefer_large_cache_used_post`, `p481_deltas`; first three maps exactly match the stack's requested knobs. P481 deltas are six nonnegative values, checked for any decrease by the judge and validated for conflict=0 and arm-appropriate prefault/prefix activation. For stack C, prefix hits and deviations are positive, deviations <= hits, and its independent P381 delta equals P481 prefix hits. The stack object and root P381/used gauges must agree.

`large_cache_config` is present only for `sefer` and stack arms. Validate its actual exact shape: raw requested budget/headroom, expected decay/reuse, saved/effective budget, resolved headroom/decay/reuse, slots, cached-used bytes, and config-conflict delta. Baseline `sefer` requests no explicit budget/headroom; stack A likewise keeps the default. Stack B/C require explicit 2 GiB raw budget/headroom and resolved saved/effective/headroom values. THP2 and prefault arms must not be required to have cache config. Root `p381_large_cache_hits_delta`, `sefer_large_cache_used_post`, and `thp_advised_bytes_delta` are checked according to the emitted Sefer/non-Sefer nullability; non-Sefer nulls are not coerced to zero. P600 stack has no diagnostic `thp_config`; stack THP tuple is checked against the P429/THP configuration evidence emitted by the diagnostic judge. For stack A, advised-byte delta must be positive. Prefault ON requires eligible > 0, accepted=eligible, refusals=0 on supported kernels; unsupported kernel is UNKNOWN, never a win.

Retention is ACTIVE only when stack `sefer_large_cache_used_post` exceeds the baseline `sefer` record's `large_cache_config.resolved_headroom_bytes`. If baseline headroom or used evidence is absent/null, or used <= headroom, report `UNKNOWN`; do not infer retention from cache configuration alone. The per-arm mechanism oracle is printed for all arms, separate from timing.

## Registered analyses and decisions

Report each paired ratio, geometric mean, and two-sided 95% CI. Evaluate, print, and retain each criterion independently:

- Each stack arm vs `mi` on `large_dense`: parity iff upper 95% CI <= 1.10.
- Each stack arm vs `sefer` on `large_dense`: >=5% win iff upper 95% CI <= 0.95.
- Each guard arm vs `sefer` on `large`, `wild`, and `phase`: upper 95% CI <= 1.00 is within guard; otherwise print exactly **“price, remains flag”**, not failure.
- Memory: compare each arm's CLEAN median peak RSS to `mi`'s CLEAN median per scenario. Breach iff ratio > 1.10 AND absolute delta > 64 MiB (bytes; conversion only for display).
- `sefer_control/sefer`: CI wholly in [0.98,1.02]; otherwise timing conclusion is UNKNOWN.
- Additivity: paired per-repeat `log(stack_a)-log(thp2)-log(prefault)+log(sefer)`, report every contrast and its two-sided 95% t CI. It tests the only new inferential question and does not authorize default changes.

All arithmetic is asserted: values must be finite/positive where ratios or logs require it; CI bounds must be finite and ordered. Missing/extra records, duplicate JSON keys, wrong identity, missing activation, counter decreases, malformed exact shapes, or collision fail closed.

## Limits and risks

No measurements have been collected and no binary was run for this design. Counters do not establish page residency, address-level reuse, fault causality, or prefault byte volume. Cache-used accounting is not physical retention. Diagnostics can perturb execution, so their wall time is excluded. Single-host outcomes do not generalize. Flag interactions, RSS, kernel THP support, and guard costs remain risks. This design makes no root-cause, win, parity, product-suitability, or default-change claim; all evidence remains RESULT UNDER FLAG pending valid collection and owner review.
