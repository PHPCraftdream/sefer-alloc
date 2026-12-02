<!-- Task #253C — 2026-12-02 -->
# 253C — flush-segment lookup cost research (FINAL BEST-EFFORT REPORT)

> **Deliverable steps 1–4 complete, with explicit limits.** All numeric
> figures are tagged OBSERVED (from source or the verified p375-audit run
> output), INFERRED (arithmetic on observed counts), or ESTIMATE (no direct
> measurement). **The p375 audit was run and its sibling artifacts were
> readable**; per-instruction figures below are transcribed from that run
> output. No source files, tests, or builds were touched; this report is the
> sole modified file. **No tests were run in producing this report (read-only
> research; verification is CI-only, deferred to §4).**

**Ranked option summary (ten lines):**
1. Option 1 (`bank_find` in flush): growmix +3.56…+4.74 Ir/op savings IF all
   4.772 own-cache misses hit the bank (unverified for flush); if none hit,
   the extra 9–13 Ir/miss is a REGRESSION of −3.86…−2.67 Ir/op. Net delta =
   0.06207×4.772×(25h−C), C≈9–13 (ESTIMATE); break-even bank-hit rate
   h = C/25 = 36–52%. Conditional, must measure h first.
2. Option 4 (flush-only second-way cache): hash-only ceiling 7.41 Ir/op
   (hash leg only); hit rate
   unknown; NET lower bound can be NEGATIVE (extra-way probe with no hit),
   not 0. Medium risk.
3. Option 2 (slot-carried root/u16): gross FULL-lookup ceiling **12.69
   Ir/op** (204.54 Ir/call × 0.06207, observed-range-derived; carrying
   root/index can skip own-cache/memo/hash probe); net unknown due to the
   push/store cost; footprint +1568 B
   (separate `[u16;16]`, Tcache 6664→8232 B; production HeapCore 7832→9400 B,
   72 B under the 49-class pin, but medium-classes reaches 10168 B = +696 over
   pin; root-pointer variant adds +6272 B → HeapCore 14104 B, 4632 B over the
   9472 pin — outright incompatible with the current pin; heap state
   out-of-line or pin redesign required, both out of scope and
   heap-level-memory-increasing);
   plus ~+0.5–1 Ir per magazine push (ESTIMATE) — net can be negative. Medium-high.
4. Option 6 (push-side grouping/tagging): same gross FULL-lookup ceiling
   **12.69 Ir/op** (batching pre-known roots can skip own-cache/memo/hash
   probe), plus extra store
   per push and magazine-order/ghost risk; **net unknown** (push/store cost
   not quantified), lower bound can
   be negative. High.
5. Option 5 (per-flush 2-key memo): hash-only upper 7.41, NET lower bound NEGATIVE
   (extra compare ≈ +0.5–1.0 Ir/op with no duplicates found); duplicates
   unknown. Low risk, unproven.
6. Option 3 (flush-side pre-grouping): growmix runs are length-1, so grouping
   saves only if duplicates are found (frequency unknown, likely none);
   adds a scratch/group pass ~40–100 Ir/flush (ESTIMATE) → likely pure
   overhead (grow64 is already one segment run). Rejected.
- Scope: flush-segment lookup in `flush_class_internal` only; all estimates
  per-op on the growmix 47.944 Ir/op function baseline unless stated.
- Acceptance basis: CI-only deterministic p375-style Callgrind re-run (§4);
  no local test/build executed in this research task.

## Status / provenance

- The p375-audit run **executed successfully** (sibling checkout, stdin;
  artifacts readable there, not copied into this worktree). Per-instruction
  counts below are transcribed from that run output — not a claim of missing
  data.
- **Corrected source mapping (retracts earlier drafts):** `62924 cmp %r13,%r9`
  (7.967/call) is the `last_key` memo compare, **not** L717. The `62910`
  compare loop (0.011-ish cmp count/call) is `recycled_bases.contains` at
  segment_table L717. Own-cache path: entry `6292d`, compare `62944` at
  7.864/call; root fetch `62a22`/`62a27` at 3.091/call; hash instructions
  `6294e..629bd` at 4.772/call = 119.31 Ir/call.

## 1. Observed baselines and per-call region table (all OBSERVED unless noted)

| Scenario | flush_class_internal calls | Ir | Ir/call | Ir/op |
|---|---|---|---|---|
| growmix | 45,376 | 35,047,826 | 772.39 | 47.944 (calls/op 0.06207) |
| wild | 699 | 193,046 | 276.18 | 0.276 |
| grow64 | 261,111 | 50,781,824 | 194.48 | 12.107 |
| phase | 5,554 | 1,201,670 | 216.36 | 0.2094 |
| regrow | 16,179 | 3,347,104 | 206.88 | 12.206 |
| grow1k | 16,317 | 3,178,112 | 194.77 | 12.124 (ops=262,144 OBSERVED from run stdout; 3,178,112 ÷ 262,144 = 12.123535 Ir/op) |

**growmix per-call region table (OBSERVED ranges from Callgrind instruction
counts; semantic attribution from code/disassembly is approximate — INFERRED
where labeled):**

| Range | Ir/call | Category (INFERRED attribution) |
|---|---|---|
| `62898..62924` | 132.49 | loop/key/prologue (outer-iteration + key setup; **not** lookup) |
| `62924..6294e` | 78.84 | memo compare + own-cache probe + run state (includes `62924` cmp 7.967, `6292d` probe 7.864, `62944` cmp) |
| `6294e..62a1d` | 119.31 Ir/call (hash-region instructions observed at `6294e..629bd`; hash probe-loop count = **4.772 probe iterations/call**, at 25.0 Ir/probe) | **hash lookup** — this is the lookup target |
| `62a1d..62a2b` | 6.39 | lookup result / branch tail (root fetch `62a22`/`62a27` at 3.091/call sits in the lookup path) |
| `62a2b..62a60` | 43.88 | run setup / list link work |
| `62a60..62a93` | 139.68 | inner-list free work / state update |
| `62a93..62afe` | 68.41 | counters / live / recycle |
| `62afe..62c1c` | 71.58 | counter + release / epilogue |

- **Lookup subtotal** from these ranges = 78.84 + 119.31 + 6.39 =
  **204.54 Ir/call = 25.67 Ir/outer** (204.54 ÷ 7.967); with outer/op =
  7.967 × (45,376 / 731,010) = 0.4945, the lookup subtotal is
  **12.69 Ir/op**, not 3.94 (observed-range-derived, INFERRED).
  The hash-only portion is 119.31 × 0.06207 = **7.41 Ir/op**.
- Listed-region sum: **660.58 Ir/call = 82.9 Ir/outer**; the remaining
  **111.81 Ir/call = 14.03 Ir/outer** is outside the listed regions; full
  function **772.39 Ir/call = 96.95 Ir/outer** (all from the p375 output —
  the data exists; the remainder is simply not in the listed ranges above).
  **Note: lookup-related ranges are NOT only 82.9 Ir/outer** — 82.9 is the
  total of *all* listed regions; the lookup-relevant subset is 204.54
  Ir/call (25.67 Ir/outer), and 14.03 Ir/outer is unattributed.
- **Per-outer partition of the measured 96.95 Ir/outer** (observed ranges
  ÷ 7.967; attribution approximate, INFERRED; rounding in last digit):
  lookup 25.67; loop/key/prologue 16.63; run setup 5.51; inner free-list/
  link/state 17.53; finalize/counters 8.59; release/live 8.98;
  unattributed 14.03. Full mean = 96.95 Ir/outer; the listed partition
  components sum to 96.94 — the 0.01 gap is a rounding residual in the last
  digit of the listed components, not missing attribution.
- **The prompt's "~90 Ir/outer" vs measured 96.95 Ir/outer:** the observed
  full mean is 96.95 (772.39 ÷ 7.967), so ~90 is ~7% low. **No precise
  "90 Ir" decomposition exists or is claimed** — the ~90 figure is
  approximate only and cannot be split into exact categories; the category
  breakdown below is INFERRED arithmetic on the region table (components
  come from the region table and arithmetic, **not** from exact
  disassembly source attribution), and those inferred categories happen to
  sum to the measured 96.95 (±0.01 rounding).
- growmix counters (OBSERVED): memo cmp 7.967/call (`62924`); own-cache
  probes 7.864/call; hits 3.091/call (`62a22`/`62a27`); misses **4.772/call**
  (60.7%); hash `6294e..629bd` **119.31 Ir/call → 25.00 Ir/miss** (INFERRED
  division). grow64 hash-region count is **zero** (memo hits only).

Lane disassembly (p375 output) — **source-codegen for the lane lookup path
only, NOT flush**: `0x6c667..0x6c6a6` bank check ≈10 instructions,
`0x6c6b8..0x6c6db` memo/own_cache write ≈8 instructions. Used only as an
order-of-magnitude model for flush-side bank probe cost; **no flush-side
disassembly exists — all flush bank figures are ESTIMATE.**

## 2. Candidate options (all six, ranked, each with low/reasonable/high where measurable — some values are UNKNOWN and labeled as such)

**Option 1 — `bank_find` in flush (Rank 1).**
Mechanism: after own-cache miss, in `flush_class_internal` only, probe the
owning bank read-only via `bank_find` (never `bank_probe_arm`, which mutates
shared caches); on bank hit bypass the hash loop (saves ~25 Ir/miss).
`bank_find` performs an **exact match against the stored bank entry** — the
slot stores `(!key, root)` and the hit condition is `stored == !key &&
root.addr() == key` (`crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs:84-96`) —
so a hit **returns the stored canonical root pointer**, not a root derived
or reconstructed from the key. Flush must use that stored root as-is.
Arithmetic (INFERRED from OBSERVED counts + ESTIMATE model): 119.31 Ir/call
÷ 4.772 = **25.0 Ir/miss**; `bank_find` modeled ≈ **9–13 Ir/probe (ESTIMATE,
from lane codegen only)**. Per-op miss count = 4.772 × 0.06207 = 0.29627.
Expected net delta = **0.29627 × (25·h − C) Ir/op**, C≈9–13 (ESTIMATE):
- All misses hit (h=1): net savings **+3.56…+4.74 Ir/op**.
- No miss hits (h=0): the added probe cost is a **REGRESSION of
  −3.86…−2.67 Ir/op** (probe adds cost, then hash fallback still runs).
- **Break-even bank-hit rate h = C/25 = 36–52%.**
There is **no 0 lower bound**: the honest worst case is negative (the probe
runs and then the hash loop anyway). Midpoint of the all-hit case ≈ **4.15**;
theoretical upper bound **7.41** only if probe cost were zero. **"Realistic"
≈3.6–4.7 must not be quoted without the all-misses-bank-hit qualifier.**
Scenario impacts (ESTIMATE): growmix as above, conditional on h; wild —
**h unknown; per §6's h=1 formula 9.65665/25 = 0.3863 misses/call ×
(699/699,371) = 0.0046–0.0062 Ir/op (all ESTIMATE)**, and possible NEGATIVE
if bank-probe cost exceeds savings (C≈9–13 is itself an ESTIMATE); phase/regrow/grow1k region-specific savings
**unavailable** — only absolute ceiling ≤ their function Ir/op; precise ≤0.1
figures are unsupported. **grow64:** hash probe counts are zero, so the
change is **likely zero-effect PROVIDED the bank-probe path never fires**;
if a bank probe fires for any reason there, the added 9–13 Ir/probe can
REGRESS grow64 (conditional, not guaranteed-0).

**Option 2 — root/u16 segment index carried in magazine slot (Rank 3).**
Footprint (source-derived arithmetic, NOT measured cache misses):
`PerClass` is `repr(C)` with `slots: [*mut u8; 16]` = 128 B plus an 8 B
header = **136 B per class** (inferred from the exact offset/array width and
confirmed by the `Tcache` source comment of **49×136 = 6664 B**; repr/offset
to be verified in CI if this baseline matters). **49 production classes**
(`SMALL_CLASS_COUNT` from `size_classes`, not `table_constants`).
- Separate `[u16;16]` array adds 32 B/class × 49 = **+1568 B**; Tcache
  6664 → **8232 B**, i.e. **+1568 B = 24.5 64-byte lines** (~0.5 line/class);
  production `HeapCore` 7832 → 9400 B, **72 B under the 9472 pin**
  (current production), but
  medium-classes (55 classes, current pin doc 8408 B) add 1760 →
  **10168 > 9472 by 696 B** (over pin). If the tag pair is an inline struct,
  alignment may pad to 16 B/slot and the cost equals the root case — a
  **separate `u16` array is required** for the +1568 B figure.
- Root pointer field alongside each slot adds 8 B × 16 = **+128 B/class**
  × 49 = **+6272 B**; Tcache 6664 → **12936 B**, i.e. **+6272 B = 98 64-byte
  lines** (2 lines/class), plus an extra root store on every magazine push
  ≈ **+0.5–1 Ir/store (ESTIMATE)** — a possible net slowdown, not free.
  **HeapCore impact: the +6272 B carrier lands on HeapCore, so production
  HeapCore grows 7832 → 14104 B, exceeding the 9472 B pin by 4632 B — this
  variant is outright incompatible with the current pin unless heap state
  moves out-of-line or the pin design changes (both out of scope, and moving
  heap state out-of-line itself increases heap-level memory).**
All footprint numbers above are **byte/line arithmetic from struct layout,
not measured cache-miss behavior**; L1 footprint effect is unmeasured. Gate impacts
(ESTIMATE): every magazine push gets ≈ +1 extra store Ir →
`dealloc_own_thread_body_only_16b` (benches/perf_gate_iai.rs:816)
**+1 Ir/op**; `small_churn_16b` (benches/perf_gate_iai.rs:166)
**+0.5 Ir per alloc+free pair**; exact denominators as named, actual
instruction change unknown; only benches whose frees enter the magazine are
affected. `aligned_churn_640b_a128` (benches/perf_gate_iai.rs:2197) is
likely **not** on the small-magazine path — **likely no move, unverified**.
Risk: **stale-reference danger** — a `u16` index reused after segment
recycle is dangerous unless invalidated or generation-enforced; the extra
root pointer likewise must **not permit dereference after recycle**.

**Option 3 — pre-group blocks by segment before lookup (Rank 6, rejected).**
Current run detection groups only **contiguous** runs; growmix run length is
one per block in the observed mix, so reordering saves **only if duplicates
exist, whose frequency is unknown (likely none)**. NET lower bound is
NEGATIVE (the pass costs 40–100 Ir/flush with no savings found);
grow64 is already a single segment run, so grouping there is **likely pure
overhead**. Additionally, any grouping pass **must preserve per-segment
block order**: magazine order is LIFO free-list semantics, so a non-stable
reorder of blocks can change the resulting free-list order and the
half-flush compaction order; only **stable** grouping (equal keys keep
their relative order) is acceptable. Likely no-go.

**Option 4 — flush-only second-way own_cache (Rank 2).**
Converts some of the 4.772 misses/call into ~7 Ir-probe hits instead of 25 Ir
hash iterations. Ceiling (gross, all second-way hits; **hash-only** — this
option targets only the 119.31 Ir/call hash leg) **7.41 Ir/op**; hit
rate **unknown and must not be invented**; **NET lower bound can be
NEGATIVE** (extra-way probe that misses adds cost before hash fallback),
not 0. grow64: likely no slowdown only if no own-cache miss occurs there
(flush-only table, no second-way probe fires); wild ≤ 0.276; phase/regrow ≤
their function Ir/op.

**Option 5 — per-flush 2-key memo (Rank 5).**
Gross upper 7.41 Ir/op; **NET lower bound NEGATIVE**: extra compare cost ≈
1–2 Ir/probe × 7.967/call × 0.06207 ≈ **+0.5–1.0 Ir/op** on all scenarios,
and if no duplicate alternation exists the memo is pure added cost;
duplicate-alternation frequency unknown.

**Option 6 — push-side grouping/tagging (Rank 4).**
Must actually reorder the magazine or tag keys; gross FULL-lookup ceiling
**12.69 Ir/op** (204.54 Ir/call × 0.06207; actually batching pre-known roots
can skip own-cache/memo/hash probe — gross per-workload lookup ceiling only);
cost = extra store or push bookkeeping (≈ option 2's
+0.5–1 Ir/store ESTIMATE or more) plus careful LIFO/magazine-order
preservation; **net UNKNOWN due to push/store cost, lower bound can be
NEGATIVE**; no data for net.

Cost ordering (implementation): 1 < 5 < 4 < 3 < 2 < 6.

## 3. Recommendation

Prototype **option 1** (`bank_find`, read-only, only after own-cache miss,
only inside `flush_class_internal`, hash loop bypassed on bank hit). Its
growmix net is **+3.56…+4.74 Ir/op ONLY IF all 4.772 misses/call hit the
bank (unverified)**; the honest worst case is a **−3.86…−2.67 Ir/op
regression** (probe added, hash still runs); net formula
0.29627×(25h−C), break-even h=36–52%. Do not present 3.6 as "realistic"
without that qualifier, and do not present 0 as a lower bound. Do not use
`bank_probe_arm` in flush. Option 3 is rejected (contiguous-only run
detection; likely pure overhead). First implementation step: measure the
flush-path bank hit rate h (a counter), since every net estimate scales
with it. Ir savings remain an upper bound on user-time gain; wild/phase
flush cost is negligible per op regardless.

## 4. CI verification plan (CI-only; no local runs)

- **Harness:** deterministic CI-only p375-style Callgrind job, head + base,
  scenarios growmix / grow64 / wild / phase / regrow / grow1k. (Exact job
  name to be confirmed by owner from CI config; none located from here.)
- **Assertions:** the changed-instruction function must be
  `flush_class_internal` (deterministic CI target). Expected growmix net
  **+3.56…+4.74 Ir/op savings at h=1**; for a measured hit rate h the
  expected reduction is **0.29627×(25h−C) Ir/op** (C≈9–13, ESTIMATE);
  assert (a) hash-lookup range instruction counts fall, (b) own-cache miss
  count is unchanged, and (c) function Ir/op changes within the band derived
  from the **measured** h (CI must measure h first — the assertion target is
  tied to that h, not assumed 1); additionally guard against regression:
  fail if function Ir/op worsens beyond ~1 Ir/op (indicates h below
  break-even 36–52%).
- Hot benches must show **no >±10 raw Ir churn** (project convention):
  `dealloc_own_thread_body_only_16b`, `small_churn_16b`, `small_churn_16b_2n`,
  `aligned_churn_640b_a128`, etc. Expected hot-bench deltas (numeric
  formulas, ESTIMATE): options 2/6 — gate delta ≈ (magazine pushes per gate
  op) × (0.5–1 Ir/store); option 1 — gate delta ≈ (flush ops per gate op) ×
  (misses/flush = 4.772/7.967 per outer) × h × (25−C) Ir with C≈9–13;
  no gate-specific event counts are known, so these stay formulas.
- **Benches in scope:** `dealloc_flush_class_only_16b`, `_prefix`,
  `dealloc_flush_all_tcache_16b`, `dealloc_batch_fresh_*`, macro multiseg,
  small-churn suites.
- **No code edits or test runs were performed in this research task**; all
  verification above is deferred to CI.

## 5. Pin risks, tests, ghost scope

- **Invalidation (source, exact):** `own_cache_clear` invokes `bank_clear`
  and then loops the own cache and memo
  (`crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs:822-837`);
  unregister calls `hash_remove` then clear at **487-494**; recycle similarly
  at **641-650**. Bank access is owner-only.
- **Flush ordering to preserve:** `flush_run`
  (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:802-924`)
  keeps `old_head` → block link / state FREE → `set_head` →
  `publish_nonempty` → `sub_live` → pool/release order; the **L-4**
  repeated-base stale/unmapped skip lives at **655-739**.
- **Ghost:** a strictly read-only bank lookup with no ordering or protected
  span mutation needs **no ghost**; any addition to magazine provenance or
  reorder (options 2/6) can invoke the ghost check.
- **Tests:** bank clear on unregister/recycle; collisions + misses; hash
  probe preserved when bank misses; repeated flush same segment;
  non-adjacent duplicate / recycle L-4 (existing
  `tests/regression_batch_flush.rs:649-677`); half flush count + virgin mask
  shift; `dealloc_batch`; Miri (CI only) if unsafe/provenance changes.

## 6. Gate-bench expected changes (all ESTIMATE) and unknowns

- **Options 2/6:** ≈ +0.5–1 Ir/free in free-only gates, ≈ +0.5 Ir per
  alloc+free pair (ESTIMATE); named gates: `dealloc_own_thread_body_only_16b`
  (`benches/perf_gate_iai.rs:816`), `small_churn_16b`
  (`benches/perf_gate_iai.rs:166`), `aligned_churn_640b_a128`
  (`benches/perf_gate_iai.rs:2197`, likely bypass / not affected —
  uncertain).
- **Zero-cost-hash-probe absolute ceilings (observed-region-derived, NOT
  option net savings)** — the full hash cost removable per scenario, from
  region data (formula: hash-region Ir/call × calls/op):
  growmix 119.31 × 0.06207 = **7.41 Ir/op**; wild 9.65665 ×
  (699/699,371) = **0.00965 Ir/op**; grow64 **0**; phase **0**; regrow
  0.217875 × (16,179/274,218) = **0.01286 Ir/op**; grow1k **0** hash region
  observed (ops=262,144 OBSERVED; no region-level normalized split
  available for grow1k — conditional estimate).
  These ceilings assume the entire hash loop disappears at zero added cost;
  they are not net option savings.
- **Option 1 net estimates (all misses hit, h=1; savings 12–16 Ir/miss;
  all ESTIMATE, actual net = 0.29627×(25h−C) with unknown h):** growmix
  **3.56–4.74 Ir/op**; wild 9.65665/25 = 0.3863 misses/call × (699/699,371)
  = **0.0046–0.0062 Ir/op**; regrow 0.217875/25 = 0.008715 misses/call ×
  (16,179/274,218) = **0.0062–0.0082 Ir/op**; grow64/phase/grow1k **zero
  only if no own-cache miss/bank-probe path fires** there — otherwise the
  extra probe can regress. All of these assume h=1; if h < 1 the net scales
  down and can go negative below h≈36–52%.
- **Wild/phase (options 2–6):** per-function normalized data is
  insufficient to quantify any option's effect there — impact is **unknown**;
  only the absolute function Ir/op ceiling applies (wild 0.276,
  phase 0.2094). No exact per-option effect is claimed; the scenario data
  (region-level Callgrind breakdown per option mechanism) is missing, which
  is why wild/phase/grow64 per-option effects cannot be stated.

## 7. Unknowns / limits (explicit — what is unconfirmed)

- **Flush-path bank hit rate h unmeasured** — every option-1 net figure is
  conditional; worst case is a −3.86…−2.67 Ir/op regression, not 0.
- wild/phase/regrow region-level data unknown (totals OBSERVED); grow1k
  totals OBSERVED (ops=262,144, stdout) but no region-level normalized
  split is available for grow1k.
- No flush-side disassembly; all bank-probe costs are ESTIMATEs from lane
  codegen (~9–13 Ir access, net 12–16 Ir/converted miss); exact added/removed
  x86 instruction counts for the hypothetical flush-side bank code cannot be
  stated without a variant disassembly — only estimates are provided.
- Option 5 alternation rate unmeasured; option 4 second-way hit rate
  unmeasured; option 3 duplicate frequency unmeasured.
- Semantic assignment of address ranges to source lines is approximate
  (ranges measured from Callgrind counts); the 111.81 Ir/call outside listed
  regions is unattributed by category.
- Option 2 magazine-path membership of `aligned_churn_640b_a128` unverified;
  PerClass 136 B baseline inferred from slot width/offset + Tcache size
  comment, not from repr inspection.
- Phase/wild/grow64 per-option effects (options 2–6) unknown — only absolute
  function Ir/op ceilings available; normalized per-function region data
  insufficient.
- **No tests were run** — this research is read-only; verification is
  CI-only per §4.
