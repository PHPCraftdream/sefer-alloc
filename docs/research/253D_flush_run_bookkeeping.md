<!-- Task #253D — 2026-12-02 -->
# 253D — flush-run bookkeeping cost research (REV 2, corrected)

> Scope: bookkeeping cost of `flush_class_internal` / `flush_run`
> (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`,
> `flush_class_internal` at :654, `flush_run` at :762) — everything OUTSIDE the
> segment lookup (`253C_flush_segment_lookup.md`, cited, not redesigned).
> Tags: OBSERVED = re-derived by this revision from the p375 audit set
> (`cg-<scenario>-sefer.stdout.txt`, `cg-<scenario>-sefer.out.gz`,
> `g1.objdump.gz`, `g1.nm.gz`, `g1.sha256`) joined per-instruction with the
> audit parser ([`p375-audit.mjs`](_artifacts/p258/helpers/p375-audit.mjs), run as
> `node docs/research/_artifacts/p258/helpers/p375-audit.mjs <p375-audit-dir> <scenario> 1
> flush_class_internal`); INFERRED = arithmetic on OBSERVED numbers; ESTIMATE
> = no direct measurement. **No tests/builds/benchmarks were run** (read-only;
> verification is CI-only, §6). This file is the sole modified file.
>
> REV 2 corrections vs the first draft: inner-walk arithmetic fixed
> (163.581 Ir/call, not 155.5); blocks/outer is **1.011**, not 0.886
> (`8.058 / 7.967`, blocks are body executions, not `8.058 − 1`);
> `62a78..62a8b` is SEVEN instructions; prologue is 21 Ir/call (not 22 — the
> first draft double-counted `62840..62896` against an overlapping 7-instruction
> push leg); own-cache probe is EIGHT instructions ×7.864 = 62.91 Ir/call
> (not 7 × 7.864 = 55.05); grow64 blocks/call is **8.032** (one run), not 7.03;
> option-B hoist arithmetic corrected for the first iteration
> (`3 × (7.967 − 1)`, not `3 × 7.967`); the `recycled_bases` zero-init is
> separated from the frame and re-assessed as a `MaybeUninit` candidate (§3.1);
> option ranking re-reconciled (§5).

## 1. Measured profile and per-outer-iteration breakdown (growmix)

### 1.1 Function-level baselines (all OBSERVED: parser joins; ops from `cg-*-sefer.stdout.txt`)

| Scenario | ops | calls | Ir/call | outers/call | blocks/call | Ir/op | calls/op | flush Ir/op |
|---|---|---|---|---|---|---|---|---|
| growmix | 731,010 | 45,376 | 772.39 | 7.967 | 8.058 | 47.94 | 0.06207 | 47.94 |
| grow64 | 4,194,304 | 261,111 | 194.48 | 1.000 | 8.032 | 12.107 | 0.06227 | 12.11 |
| wild | 699,371 | 699 | 276.15 | 2.569 | 4.811 | 0.276 | 0.000999 | 0.28 |
| phase | 5,738,717 | 5,554 | 216.39 | 1.444 | 6.976 | 0.209 | 0.000968 | 0.21 |
| regrow | 274,218 | 16,179 | 206.89 | 1.140 | 8.168 | 12.21 | 0.05900 | 12.21 |
| grow1k | 262,144 | 16,317 | 194.77 | 1.002 | 8.033 | 12.12 | 0.06225 | 12.12 |

- `outers/call` = executions/call of `62898 mov (%rdx,%rax,8),%r14` (outer-loop
  head), OBSERVED per scenario. grow1k = 1.002 is now OBSERVED (REV 1 had it
  inferred at 1.003).
- `blocks/call` = executions/call of `62a78 inc %rbp` (walk-body entry =
  one linked block), OBSERVED per scenario. Cross-check (INFERRED, identity):
  head executions = blocks + outers − 1; growmix `8.058 + 7.967 − 1 = 15.025`
  = OBSERVED head count at `62a60`. The same identity holds for every scenario
  (grow64 `8.032 + 1.000 − 1 = 8.032` ✓; wild `4.811 + 2.569 − 1 = 6.381` =
  OBSERVED wild head count ✓; phase `6.976 + 1.444 − 1 = 7.420` ≈ 7.419 ✓;
  regrow `8.168 + 1.140 − 1 = 8.308` ✓; grow1k `8.033 + 1.002 − 1 = 8.035` ✓).
  **Blocks are NOT `body-count − 1` and NOT `head − outers`; mean run length =
  blocks / outers** (growmix 1.011, grow64 8.032, wild 1.873, phase 4.831,
  regrow 7.165, grow1k 8.017 — INFERRED divisions).
- Measured binary is a production (non-misuse-check) build: the per-block
  state-byte write compiles to nothing
  (`crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:151-162` — the
  write body is `#[cfg(any(misuse-checks, debug_assertions))]`-gated, `let _`
  otherwise; OBSERVED source + OBSERVED absence of any state-byte store in the
  loop body). None of the per-block figures apply to misuse-check builds.

### 1.2 growmix per-instruction classification (all counts OBSERVED; ÷7.967 = per outer; source attribution INFERRED where marked)

| Address range | insns | Ir/call | Ir/outer | Category | Source |
|---|---|---|---|---|---|
| `62840..62849,6284a` | 7 | 7.0 | 0.88 | **frame entry leg**: 6×`push` + `sub $0xb8,%rsp` (184-byte stack reservation) | frame setup |
| `62851` | 1 | 1.0 | 0.13 | spill store of `class_idx` | :654 arg |
| `62856..62885` | 9 | 9.0 | 1.13 | **setup-initialization**: `xorps` + 8×`movaps` zeroing `[recycled_bases;16]` (16 pointers = 128 B) | :692-693 |
| `6288a..62896` | 4 | 4.0 | 0.50 | own-cache address materialization (`lea 0x30(%rdi)`, store), `recycled_n`/index zeroing | :693-694, :719 (INFERRED) |
| `62898..628d3` | 11 | 87.64 | 11.00 | **outer loop head**: `blocks[i]` load, `cmp $0x10` bound, base mask, spill store, jmp | :697-703 |
| `628ae..628c7` (5 of the above) | 5 | 39.84 | 5.00 | **5 field reloads** `0x230/0x240/0x258/0x20/0x238(%rdi)` — lookup state, see §4 | :719 inlined `canonical_base_of` prologue (INFERRED mapping, unconfirmed) |
| `628e9..628ff` | 6 | 47.80 | 6.00 | null test + base mask + first-iteration test | :699, :703, :717 |
| `62901..62922` | 6 | 0.063 | 0.008 | recycled-bases linear scan (cold; mean length ≈ 0) | :717 |
| `62924,62927` | 2 | 15.93 | 2.00 | **lookup**: memo compare (`last_key`) | :787 segment_table_impl.rs |
| `6292d..62948` | 8 | 62.91 | 7.90 | **lookup**: own-cache probe (8 insns × 7.864) | :790-794 segment_table_impl.rs |
| `6294e..629bd` | 25 | 119.30 | 14.97 | **lookup**: hash leg (25 insns × 4.772) | `hash_find` (253C scope — cited) |
| `62a1d,62a20` + `62a22,62a27` | 4 | 6.39 | 0.80 | lookup hit tails (memo root 0.206 + own-cache root 6.18) | :788, :793 |
| `62a2b..62a52` | 9 | 71.70 | 9.00 | **run setup**: spill reload, `bt.head(class_idx)` load (`0x1400(%rbx,%rsi,4)`), ptr/offset materialization, `FREE_LIST_NULL` sentinel cmov chain, **multi-prefix nop at `62a52`** | :805 `head`, :812-816 `prev_ptr` |
| `62a60..62a76` | 7 | 105.18 | 13.20 | **walk head** (executes 15.025×/call): `blocks[]` load, null test, base compare | :826-829 |
| `62a78..62a8b` | 7 | 56.41 | 7.08 | **walk body** (executes 8.058×/call = linked blocks): `inc`, `ptr−base`, `Node::deref` `lea`, `Node::write_next` store, prev update, backedge | :832-833, :862, :873, :884 |
| `62a8d,62a90` | 2 | 2.0 | 0.25 | walk tail (final prev/head materialization) | :886, :893 |
| `62a93..62ab9` | 9 | 71.70 | 9.00 | **accepted-count + `set_head`**: `sub`, spill reload, `0x1400` store, sentinel compare | :886, :890-894 `set_head` |
| `62abb..62afb` | 16 | 0.72 | 0.09 | `publish_nonempty` directory bitmap (0.045×/call: old_head was NULL) | :898-905 |
| `62afe..62b1b` | 9 | 71.70 | 9.00 | **live counter + eligibility**: load `0x14(%rbx)`, copy, sub, underflow check (`jb`), store + 4 empty-segment tests | :911-912 `sub_live`, :913-924 |
| `62b21..62c0f` | 48 | ≈0.05 | 0.006 | **cold release/pool leg** (0.002×/call; only `call`s in the function: `clear_slot` `62b8e`, `invalidate_class_cursor_for_slot` `62bc1`, indirect `62bce`) | :916-924 |
| `62c1c..62c22` | 3 | 23.90 | 3.00 | outer backedge (`mov/cmp/jb`) | :697 loop close |
| `62c28..62c39` | 8 | 8.0 | 1.00 | **frame exit leg**: `add $0xb8,%rsp` + 6×`pop` + `ret` | frame teardown |

Arithmetic reconciliation (INFERRED sums of the OBSERVED counts above):
21 (prologue incl. frame entry 7) + 135.44 (outer head `62898..628d3` +
`628e9..628ff` = 17 insns × 7.967) + 0.06 + 15.93 + 62.91 + 119.30 + 6.39 +
71.70 + 163.58 (walk, §1.3) + 71.70 + 0.72 + 71.70 + 0.05 + 23.90 + 8.0
(epilogue) = **772.39 Ir/call = OBSERVED total**; ÷7.967 = **96.95 Ir/outer**.
No residual is hidden: the table above is exhaustive over the listed
instructions of the function.

Frame distinctions (precise): the parser's `isFrame` predicate
(`docs/research/_artifacts/p258/helpers/p375-audit.mjs` line 21) counts `push`/`pop`, `sub/add $imm,%rsp`,
and `lea -0x..(%rsp)` — it **excludes `ret`** (separate `isRet`, line 23). So:
frame Ir/call (parser `frame` column) = 7 entry + 7 exit = **14**; total
executed entry/exit machine instructions including `ret` = **15** (15 × 1.000 /
call = 1.88 Ir/outer = 15 × 0.06207 = 0.93 Ir/op). The `sub $0xb8` is a
184-byte **stack reservation** (spill slots + the 128-byte `recycled_bases`
array), not "184 bytes of local array" — the array itself is 16 × 8 B = 128 B
(`alloc_core_small_magazine.rs:692-693`).

### 1.3 Inner walk anatomy (growmix; OBSERVED counts)

- Walk head `62a60..62a76`: 7 instructions, 15.025 execs/call = 105.18
  Ir/call. Walk body `62a78..62a8b`: **7** instructions (`inc %rbp`,
  `sub %ebx,%esi`, `lea`, store `(%rbx,%rsi,1)`, `mov %r9,%r10`,
  `cmp %rbp,%rcx`, `jne`), 8.058 execs/call = 56.41 Ir/call. Tail
  `62a8d,62a90`: 2 execs/call.
- **Walk total = 7×15.025 + 7×8.058 + 2 = 163.581 Ir/call = 20.53 Ir/outer**
  (INFERRED divisions of OBSERVED counts; REV 1's 155.5 / 19.51 were wrong).
- Blocks walked = body executions = 8.058/call = **1.011 blocks/outer**
  (INFERRED: `8.058 / 7.967`). The head count 15.025 satisfies
  blocks + outers − 1 (§1.1 identity). `8.058 − 1 = 7.058` is NOT the block
  count. The mean 1.011, together with the provided observed length
distribution (mostly length-1 runs with occasional longer runs), indicates
growmix runs are mostly length-1 or empty — this is an INFERENCE from the
mean plus the observed lengths, not a claim that the mean alone proves each
run has length 1 (consistent with 253C's run-length-1 observation).
- Per linked block: walk total / blocks = 163.581 / 8.058 = **20.30 Ir/block**
  (INFERRED), of which 7 Ir is the body; the head's null/base checks amortize
  to (15.025 − outers + ... ) — precisely, head execs per block =
  15.025 / 8.058 = 1.865, so head cost ≈ 13.2 × 1.865 / 1.865 ≈ 13.2 Ir per
  head pass; a terminating head pass per run does the final null-test.

### 1.4 Parent hypotheses, re-verdicted

| Parent hypothesis | Verdict |
|---|---|
| "~29 fixed bookkeeping Ir/outer" | **Supported as one grouping, ≈30 not exactly 29 (INFERRED):** run setup 9.0 + accepted/`set_head` 9.0 + live-counter/eligibility 9.0 + outer backedge 3.0 = **30.0** Ir/outer (9 + 9 + 9 + 3, all OBSERVED insn counts × 7.967/call ÷ 7.967 outers/call). The parent's "~29" grouping is therefore supported as ≈30 under this grouping (the ~29 figure is a rounding/definition difference — which instructions count as "bookkeeping" is definitional: adding the walk head (13.2) or the lookup hit tails gives different totals). The ≈30 grouping is consistent, not unique. |
| "~64 nonlookup Ir/block" | **Not supported.** Nonlookup = 96.95 − 25.68 (lookup: 2.00 + 7.90 + 14.97 + 0.80 + 0.008 scan) = 71.27 Ir/outer; ÷1.011 blocks/outer = **70.5 Ir/block** (INFERRED). No grouping yields 64. |
| "six pushes / 184 B frame" | **Confirmed per CALL** (OBSERVED): 6×`push` + `sub $0xb8` once/call; 14 frame Ir/call (isFrame excludes `ret`), 15 executed entry/exit instructions incl. `ret`. |
| "7.97 outer reloads" | **Refined:** 7.967 is outers/call. Per outer iteration there are 5 field reloads (`628ae..628c7`, 7.967 execs each = 39.84 Ir/call = 5.0 Ir/outer) + 1 `blocks[i]` load. See §4 for why they are re-loaded and what a hoist may/cannot remove. |
| "whole hot path inlined" | **Confirmed** (OBSERVED): the only `call` instructions execute ≤0.002/call (cold release leg `62b8e/62bc1/62bce`). |

## 2. Fixed per-call cost, exactly

- Prologue (setup + initialization, `62840..62896`): **21 instructions/call**
  (7 frame-entry + 1 spill + 9 zero-init + 4 address/zero setup), 21 Ir/call =
  2.64 Ir/outer = 21 × 0.06207 = 1.30 Ir/op growmix. The zero-init alone is
  9 Ir/call = 1.13 Ir/outer = **0.559 Ir/op growmix, 0.560 Ir/op grow64**
  (INFERRED: 9 × calls/op).
- Epilogue + ret: 8 Ir/call. Fixed call overhead (prologue+epilogue): the 29
  Ir/call INCLUDES the frame instructions — 7 frame-entry in the 21-instruction
  prologue and 7 `isFrame`-counted exit instructions plus `ret` in the
  8-instruction epilogue (29 = 21 + 8, each instruction counted exactly once;
  no "frame excluded" subtraction). It covers frame entry/exit, the
  zero-init, spill stores, and `ret`. Note the parser's frame count is 14
  (`isFrame` excludes `ret`) while all executed entry/exit instructions
  including `ret` number 15 (§1.2); neither is subtracted here. 29 Ir/call =
  3.64 Ir/outer =
  **1.80 Ir/op growmix / 1.81 grow64 / 1.71 regrow** (INFERRED: 29 × calls/op).
- Run setup `62a2b..62a52` = **9 instructions/outer** including the
  multi-prefix nop at `62a52` (71.70 / 7.967 = 9.00), OBSERVED count ÷ count.
- Live-counter + eligibility `62afe..62b1b` = **9 Ir/outer**: 5 instructions
  for load `0x14(%rbx)` / copy / sub / underflow-check `jb` / store, plus 4
  zero/empty tests (`test`, `je`, `cmp`, `jne`). Source:
  `sub_live` at `alloc_core_small_magazine.rs:911-912`
  (`segment_header_meta_fields.rs:85-88` underflow fatal) and eligibility
  :913-924. The update is already **per run**, not per block
  (`flush_run` retires `accepted_count` once after `set_head`, :908-912);
  with mean run length 1.011 there is no `(N−1)` per-segment batching win
  left on this call pattern — see §5 option C.
- Head/counter stores per run: `bt.head` load (`62a30`, 7.967/call) and
  `set_head` store (`62aad`, 7.967/call) — exactly once per run, OBSERVED.

## 3. Frame vs `recycled_bases` zero-init; `MaybeUninit` prefix design

### 3.1 The missed candidate: remove the 9-instruction zero-init

OBSERVED: `recycled_bases` is `let mut recycled_bases: [*mut u8; 16] =
[null_mut(); 16]` (`alloc_core_small_magazine.rs:692-693`); codegen zeroes it
with `xorps` + 8×`movaps` = 9 Ir/call (§1.2), i.e. 0.559 Ir/op growmix and
0.560 Ir/op grow64 — and it is pure overhead when `recycled_n` stays 0, which
it does on 45,376 − 0.045/call-scale occasions ≈ always (the array is only
written at :723 under `recycled_now`, whose cold leg executes 0.002/call).

Soundness of the `MaybeUninit` prefix design (source-verified):
- The only read is `recycled_bases[..recycled_n].contains(&candidate)`
  (:717) — **prefix only**.
- `recycled_n` starts 0 (:694) and increments only *after* the element store
  (:723-724), so `..recycled_n` never names an uninitialized element.
- Capacity guard `recycled_n < RECYCLED_CAP` precedes the store (:722).
  Therefore a `MaybeUninit` array written via `ptr::write`/`core::ptr::addr_of_mut`
  and read via `MaybeUninit::slice_assume_init_ref(..recycled_n)` never exposes
  uninitialized memory. The proof obligations are local to `flush_class_internal`
  (design suggestion only — no code changed here).
- Extra costs/risks (INFERRED/ESTIMATE): the `as_mut_ptr` cast is free; the
  indexed store likely keeps its bounds check (already guarded); `contains`
  over the prefix keeps its `cmp` loop; the main risk is review/unsafe-surface
  cost, not Ir. Removal of the 9 `movaps`/`xorps` should also let the 184-byte
  reservation shrink by the array in principle, but **stack reservation removal
  is a codegen claim — unverified**; assume the `sub $0xb8` remains unless a
  built variant proves otherwise.
- Precedent that LLVM does NOT elide this zero-init:
  `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_batch.rs:246-257`
  (R24-8) documents the identical finding for `stage: [*mut u8; 512]` — the
  4096-byte zero-init was LLVM-IR-proven NOT elided and cost ~4,065 Ir/call;
  the fix there was reducing `STAGE_CAP` to 64 (:256-257). `MaybeUninit` is the
  stronger fix that keeps capacity.

### 3.2 What stays

The 6 pushes, the `sub $0xb8` reservation, and the spill stores remain (frame
= 14 Ir/call). Do not book the zero-init under "frame": it is
setup-initialization, and it is separately removable (§3.1).

## 4. Option B re-evaluated: what the compiler can and cannot hoist

OBSERVED: the outer head re-loads 5 fields per iteration (`628ae..628c7`,
7.967 execs each). The loop body (inlined `flush_run`) contains the cold
`call`s; LLVM must assume they can mutate `self.table`, so it re-loads the
lookup state every iteration. The five offsets are INFERRED to map to the
`canonical_base_of` inputs (`segment_table_impl.rs:783-796`: memo `last_key`/
`last_root`, `own_cache[idx]`, then `hash_find`'s slots/capacity) — the exact
offset→field mapping is **unconfirmed** and must not be relied on.

Which loads are genuinely invariant? Source-verified mutation sites of the
lookup state:
- `own_cache_clear` (`segment_table_impl.rs:822-837`) writes `bank_clear`,
  `own_cache` slots, and the memo (`last_key`/`last_root`). Its callers are
  `unregister` (:494) and `recycle` (:650) — i.e. **every table recycle or
  unregister invalidates memo AND own-cache**.
- Hash removal/recycle mutates bucket slots (and potentially capacity).
- The cold release leg inside this very function performs an indirect call
  (`62bce`) whose target chain reaches the release path
  (`alloc_core_small_pool_impl.rs:204+` `release_or_pool_empty_segment`);
  whether that chain reaches `unregister`/`recycle` in this binary is
  **UNVERIFIED** — but `flush_class_internal`'s own doc (:667-675) states the
  release leg "NULLs the table slot".

Consequences (correcting REV 1):
1. **No lookup field is provably invariant across the release/recycle leg.**
   Snapshotting memo/own-cache/bucket state before the `while` and *never*
   re-loading after a leg that may call `clear_slot`/release would read stale
   cache/table state — unsound (this is what REV 1 implicitly recommended for
   `0x20/0x230/0x238`). Any cold-split design must **reload the invalidated
   cache/table fields before the next lookup**, and that reload cost belongs
   in the accounting (≈1 load × 7.965 remaining outers × per-load cost if done
   once per leg; the leg itself executes 0.002/call, so the reload is nearly
   free in expectation — but omitting it is a correctness bug, not an
   optimization).
2. Corrected gross arithmetic. Hoisting N loads out of the loop does **not**
   remove the first iteration's loads (they become the snapshot loads).
   Gross repeated-load removal = N × (outers − 1) Ir/call:
   - N = 3 (memo key, memo root, one slots base — the three REV 1 claimed
     invariant): 3 × (7.967 − 1) = **20.901 Ir/call**; per op:
     20.901 × (45,376 / 731,010) = **1.297 Ir/op growmix** (not 1.48).
   - N = 5 (all five reloads — the upper, only sound if the reload-on-cold-leg
     split is implemented): 5 × (7.967 − 1) = 34.835 Ir/call =
     **2.16 Ir/op growmix** gross.
   - grow64: 3 × (1.000 − 1) = **0 Ir/call** — hoisting saves nothing at one
     outer per call. REV 1's "+0.19 Ir/op grow64" was the same first-iteration
     error. Net grow64 effect ≈ 0 (minus any spill risk).
3. Net is unquantifiable: 3–5 more long-lived registers across the walk loop
   may force spills into the 184 B frame; ESTIMATE only, lower bound 0.
4. What the compiler *can* hoist today, it already did: `blocks.len()`
   (bound compare uses `$0x10` at `6289c` against `%r12`, len kept in `%rcx`),
   the own-cache address (`6288a`, hoisted to the stack slot), `class_idx`
   spill. The five reloads are exactly what it *cannot* prove invariant.
   No codegen claim beyond these OBSERVED facts.

## 5. All requested options, with arithmetic (numerators/denominators inline)

Denominators (OBSERVED §1.1): growmix calls/op = 45,376/731,010 = 0.06207,
outers/op = 7.967 × 0.06207 = 0.4945, blocks/op = 8.058 × 0.06207 = 0.5002;
grow64 calls/op = 0.06227. Lookup-side options remain 253C/E territory — cited,
not re-ranked.

- **O1. `MaybeUninit` zero-init removal (§3.1)** — gross = 9 Ir/call (9
  removable instructions ÷ 1 call) → 9 × 0.06207 = **0.559 Ir/op growmix**,
  0.560 grow64, ≈0 wild/phase (calls/op ~0.001). Net ≈ gross (added cost ≈ 0,
  ESTIMATE). Lower = 0 if codegen substitutes an equivalent init (unlikely,
  per the R24-8 precedent). Risk: low (local unsafe, prefix proof above).
- **O2. Option B reload hoist / cold split (§4)** — gross 20.901 Ir/call
  (3 loads × (7.967 − 1)) = 1.297 Ir/op growmix; upper 34.835 Ir/call = 2.16
  Ir/op (5 loads, requires reload-on-cold-leg split); grow64 = 0. Net
  **unquantifiable** (spills). Risk: medium-high (stale-snapshot soundness).
- **O3. Run-length-1 direct push** — mechanism: before the walk, probe
  `blocks[i+1]`; if the run has length 1, link the single block without the
  generic loop. OBSERVED baseline: walk = 163.581 Ir/call over 8.058 blocks.
  **Probe cost (INFERRED, added):** 2 Ir per run × 7.967 outers/call
  × (45,376 / 731,010) calls/op = **0.99 Ir/op growmix added** if no gross
  work is removed (ESTIMATE; the probe is a `load blocks[i+1]` + compare —
  no variant disassembly exists, so 2 Ir/run is an ESTIMATE and alternative
  codegen could make the probe cheaper or share the current walk's loads —
  unknown). Gross removable per run ≈ the second head pass + loop backedge
  ≈ 7–9 Ir/run (ESTIMATE — no codegen exists); runs/call ≈ outers/call =
  7.967. **Net ESTIMATE** = (7−2) … (9−2) Ir/run × 7.967 runs/call
  × 0.06207 calls/op = **+2.47 … +3.47 Ir/op growmix** — i.e. the probe's
  own cost is already inside the (gross − 2) subtraction. A defensible
  **lower bound if the savings prove nil is −0.99 Ir/op growmix** (the probe
  alone). **The −0.12 figure applies to grow64 only** (2 Ir × 0.06227
  calls/op = 0.12): grow64 runs are 8.032 blocks long, the branch never
  qualifies, and only the probe is paid. Do NOT use the gross walk ceiling
  (163.581 × 0.06207 = 10.15 Ir/op) as a net upper — it mixes a gross
  ceiling into a net estimate. wild/phase/regrow between. Risk: medium.
- **O4. Wrapper-chain inline (`free_magazine_full_fast` → `park` →
  `full` → `flush_class_internal`)** — inline-model ESTIMATE over the whole
  chain, using the audit edge model (call+ret = 2, plus callee frame):
  - `full -> flush`: (call+ret 2 + callee frame 14) × 45,376/731,010
    = 16 × 0.06207 = **0.993 Ir/op growmix** (1.00 grow64:
    16 × 0.06227).
  - `park -> full`: (2 + 12) × 0.06207 = **0.869 Ir/op growmix**
    (0.872 grow64).
  - `full_fast -> park`: (2 + 10) × 0.06207 = **0.745 Ir/op growmix**
    (0.747 grow64).
  - **Total inline-model = 2.607 Ir/op growmix / 2.616 Ir/op grow64**
    (ESTIMATE — every link is the script's inline model, not a guaranteed
    saving: larger code and call/ret bookkeeping mean no guarantee of actual
    improvement). This is the *inline-model potential* (a ceiling under the
    model), not a measured effect. The model covers the call/ret/frame
    overhead of the three links only; argument-shuffling savings are
    explicitly unknown and cannot create a numeric upper bound, so actual net
    is **unquantifiable beyond the model** (lower bound 0 actual savings;
    real inlining may also be blocked by `#[inline]`/size limits —
    unquantifiable here). Risk: low.
    Note the direct fast path already receives the root
    (`dealloc_fast.rs:91`, `:202` `free_magazine_full_fast(c, root, block)`).
- **O5. FLUSH_N / batch-size policy** — `FLUSH_N = TCACHE_CAP / 2` = 8
  (`crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs:153`;
  `TCACHE_CAP = 16`). Steady state (source-derived, conditional): a half
  flush drains 8 slots, the 8 survivors compact, then 8 are pushed back, so
  with `FLUSH_N = 8` an overflow park happens every 8 frees; a larger
  `FLUSH_N` (allowed sweep values per the bench comment block are 4, 8, 12,
  16) shifts retained magazine/free-list residency; `FLUSH_N = 16` drains all
  16 and the subsequent overflow then lands every 16 frees instead of every
  8 — but it may reduce magazine hit-reuse, increase refill work, and raise
  the magazine's average retained memory. Measure in IAI.
  Fixed per-CALL cost only: 29 Ir/call (§2) × 0.06207 calls/op =
  **1.80 Ir/op growmix**; if call frequency halves (conditional on fill rate,
  NOT observed — magazines must still fill to the new batch size) the half is
  ≈ 0.90 Ir/op per 2× (29/2 × 0.06207). Note: a FLUSH_N sweep cannot yield
  the 2× effect while `TCACHE_CAP` stays 16 unless `FLUSH_N = 16` — at 12
  the retained residency shifts but the cap still bounds the batch.
  grow64 no-worse gate: grow64 already runs 1 outer/call with 8.032-block
  runs; larger batches reduce only call count, not per-run cost — gate: grow64
  flush Ir/op must not worsen.
- **O6. Push-time same-memo direct free / per-class staging / grouping /
  segment-run flush** — policy-side. **Hard constraint (source-verified):**
  the just-freed block's body may not be written while its dealloc frame is
  active (`dealloc_own_base.rs:750-757`), so a push-time free cannot directly
  link the current `block` (its `next` body write would be R1-01 UB); it can
  only stage it as MAG pending a later flush. Existing staging callers lack
  the metadata: `dealloc_batch.rs` stages up to 64 raw pointers with **no
  segment roots** (`STAGE_CAP = 64` at :256, `flush_class_internal(c,
  &stage[..staged])` at :396 and :411), and `tcache_flush.rs:218-229` feeds
  full parked magazines (`mag`, :219-229) — a push-side grouping redesign must
  re-derive roots per block or carry them, neither cost measurable here.
  If runs are grouped/reordered, the redesign **must preserve stable
  per-segment input order** to keep the scalar LIFO chain and half-flush
  compaction semantics. Bookkeeping-only formula: each ELIMINATED outer
  (merged into another run) removes its lookup (25.68) + run setup (9.0) +
  counters (18.0) + outer head share (≈ 11.0 non-reload head + 3.0 backedge)
  ≈ **66–73 Ir**, but adds its block to the surviving run's walk (+7 body Ir).
  ΔIr/op = (outers eliminated / call) × ~70 × 0.06207 calls/op — **no
  empirical eliminated-run count exists** (unquantifiable). Scenario
  precision: grow64 already has one run per call (nothing to merge); for
  wild/phase/regrow only the absolute function Ir/op ceilings and calls/op
  are in §1 (0.276/0.209/12.21 Ir/op; 0.000999/0.000968/0.05900 calls/op) —
  no per-scenario merge costs are invented here.
- **O7. Live-counter merge/removal — rejected, no numeric positive
  estimate.** The "(runs − 1) × 2 Ir ≈ 14 Ir/call" merge model from the
  earlier draft is **not supported**: different runs are generally different
  segments, and `sub_live` acts on one segment per run — there is nothing to
  merge within a run (the flush already batches each same-segment run:
  `accepted_count` is committed once per run, :908-912). Mean run length 1.011
  therefore yields **no within-run counter savings**. Cross-run merging only
  helps if the same base recurs in consecutive runs; that rate is not
  measured. Deferring the release decision across runs is unsafe without a
  protocol redesign: potential recycle/stale-base between runs breaks the
  deferred test. On the observed workload the expected count-merge gain is
  **unquantifiable / likely zero**; removing the credit decrement outright is
  unsafe because decommit/retirement/pool-release tests consume `live_count`
  (`sub_live` :911-912 → `dec_live_batch_and_maybe_decommit` →
  `release_or_pool_empty_segment` :916-924, `alloc_core_small_pool_impl.rs:204+`;
  owner-only P10 accounting). **Rejected; no positive estimate claimed.**
- **O8. Head layout: pointer head instead of compact u32 offsets** — source:
  `BinTable` stores one `u32` offset per class, 160 B/segment, sentinel
  `FREE_LIST_NULL = u32::MAX`
  (`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/descriptors.rs:154-168,214-238`).
  Current code loads once/run (`62a30`), materializes the pointer (`62a38
  lea`), and handles the sentinel with an immediate/cmp/cmov chain
  (`62a3c/62a42/62a4b`) — that is the 6-instruction setup sequence
  `62a30/38/3c/42/45/4b`. The pointer-to-offset conversion for `set_head` is
  NOT at `62a93/62a96` (`62a96 sub %rax,%r9` calculates `accepted_count`);
  the final pointer-to-offset subtraction is `62aa5 sub %ebx,%r10d`.
  Gross removable with a pointer head and null sentinel (ESTIMATE, codegen
  unproven): a direct pointer load replaces the 6-setup-instruction sequence
  (gross 5 setup instructions) and removes the final subtract at `62aa5`
  (1) = **6 instructions total** — this is how the gross figure is
  reconciled: 6 × 7.967 = 47.80 Ir/call × 0.06207 calls/op = **2.97 Ir/op
  growmix gross** (5 + 1 = 6; explicitly an ESTIMATE — codegen of the
  variant unproven; the
  scalar `dealloc_small` path shares `head`/`set_head` and must change in
  lockstep; footprint doubles the table 160→320 B/segment; `init_in_place`
  and the dbg seams change). Rejected: protocol/footprint cost and
  cross-path coupling outweigh an unproven ≤3 Ir/op.
- **O9. Wrapper `Node::write_next` format / P10 counters** — preserved as
  invariants, not options: `Node::write_next` sequence is byte-identical to
  the scalar path (:869-873) and must stay so; the P10 credit-retire ghost rule
  allows exactly `SegmentMeta::dec_live` + `AllocCore::flush_run`
  (`docs/verification/ghost-rules.json`, `owner-drain/credit-retire` scope,
  `allowed` list at its `:4948` region — line numbers as of this worktree).
- **Constraint on any "push the current block" variant:** the direct free
  path may not push the block whose `Box::drop`/dealloc frame is still active
  — `flush_run` writes `next` into the block body (`Node::write_next`,
  :873), which is R1-01 UB while the frame is live
  (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:750-757`);
  MAG blocks are still live credits and cannot be released while magazine
  references are pending (same source; P10 discipline).

## 6. Re-ranked recommendation and CI

### 6.1 Ten-row ranked summary (Ir/op; every figure carries its numerator/denominator in §5)

| # | Option | growmix est. Ir/op (lower/est/upper) | grow64 | Uncertainty |
|---|---|---|---|---|
| 1 | O1 `MaybeUninit` zero-init removal (**the only recommended design**) | 0 / 0.559 / 0.559 (9 Ir/call × 0.06207) | 0 / 0.560 / 0.560 | gross exact; net ESTIMATE (needs CI codegen) |
| 2 | O4 wrapper-chain inline (full 3-link chain; candidate only) | 0 / 2.607 / 2.607 model ceiling (0.993+0.869+0.745); net unquantifiable | 0 / 2.616 model ceiling | inline-model ESTIMATE, not guaranteed |
| 3 | O2 reload hoist (sound 3-load subset; deferred) | 0 / — / 1.297 | 0 | gross exact; net unquantifiable; **defer/unverified** |
| 4 | O3 run-length-1 direct push | −0.99 / +3.0 / +3.47 | −0.12 probe-only | ESTIMATE; no variant disassembly |
| 5 | O5 FLUSH_N = 16 | 0 / +0.90 per call-freq halving / — | no-worse gate | fill-rate conditional, unobserved |
| 6 | O6 staging/grouping/segment-run | formula only (× ~70 × 0.06207) | — | unquantifiable (no eliminated-run count) |
| 7 | O8 pointer head | rejected (≤2.97 gross upper, high risk) | — | — |
| 8 | O7 live-counter merge | rejected, no positive estimate | — | unquantifiable / likely zero |
| 9 | O9 `write_next` format / P10 invariants | invariant, not an option | — | — |
| 10 | O2 five-load cold-split variant (deferred with O2) | 0 / — / 2.16 | 0 | deferred with O2 |

(Two O2 rows — the 3-load and 5-load variants — are intentional: they are
the two subsets of §5 O2 with different gross bounds. Only O1 is a
recommended design; O4 is a candidate; O2 is deferred.)

### 6.1.1 Detail table (reconciled to §5 arithmetic)

| Option | growmix Ir/op (lower/est/upper) | grow64 Ir/op | Quantified? |
|---|---|---|---|
| O1 MaybeUninit zero-init | 0 / 0.559 / 0.559 | 0 / 0.560 / 0.560 | gross exact; net ESTIMATE |
| O2 reload hoist (3-load subset) | 0 / — / 1.297 | 0 / 0 / 0 | gross exact; net unquantifiable — **defer/unverified** |
| O4 wrapper-chain inline | 0 / 2.607 / 2.607 model ceiling | 0 / 2.616 / 2.616 model ceiling | ESTIMATE (inline model, whole chain); actual net unquantifiable (argument shuffling unknown; lower = 0 actual savings) |
| O3 run-length-1 direct push | −0.99 / +3.0 / +3.47 | −0.12 / −0.12 / −0.12 | ESTIMATE; no variant disassembly |
| O5 FLUSH_N policy | 0 / +0.90 per call-halving / — | fill-rate-limited, no-worse gate | unquantifiable (fill rate) |
| O6 staging/grouping/segment-run | formula only | — | unquantifiable |
| O7 live counters | rejected — no numeric positive estimate | — | — |
| O8 pointer head | rejected (≤2.97 gross, high risk) | — | — |

Recommendation, with what is recommended vs what only needs a variant:
- **Recommended (design only): O1 `MaybeUninit` prefix**
  (`alloc_core_small_magazine.rs:692-694`, :717, :722-724). It is the
  clearest measurable target, but this is a **design** — actual codegen (does
  the `sub $0xb8` shrink? does LLVM substitute an equivalent init?) requires
  a CI variant run. Tests needed for O1 (CI-only, none executed here): the
  ordinary path with no recycle (prefix stays empty, `recycled_n = 0`); a
  duplicate same-base after empty/release exercising the skip/recycle path
  (`recycled_bases[..recycled_n].contains`); and the capacity guard
  `recycled_n < RECYCLED_CAP` (:722) with the prefix never reading uninit
  elements. Add CI feature rows because the `MaybeUninit` array itself is
  safe to hold; only the initialized-prefix extraction
  (`slice_assume_init_ref`) carries the unsafe contract.
- **Deferred / unverified: O2.** The report's offset→field mapping is
  INFERRED/unconfirmed (§4, §7) and the release-call mutability question is
  UNVERIFIED — therefore O2 is **not a recommendation**; the 3-load subset
  above is a candidate only. Before any O2 change: re-derive the exact
  offset mapping at source level, prove which release-call chain can mutate
  the lookup state, and test: repeated-base L-4, segment release followed by
  a different next lookup, and memo/own-cache invalidation after
  `unregister`/`recycle`.
- **O4:** candidate only (whole-chain inline-model ESTIMATE 2.607/2.616
  Ir/op); needs a built variant and is not guaranteed (code growth,
  call/ret). Optional, ranked above O2 only because its estimate is larger
  and its model covers all three links.
- O3/O5/O6/O7/O8 not adopted on this evidence.

### 6.2 Ghost rules (read, no changes required for this document)

- `depot/flush-reloads-parked` (`docs/verification/ghost-rules.json`, scope id
  at line 3110): kind R3, protocol P12, file
  `crates/core/sefer-registry/src/registry/heap_core/state/tcache_flush.rs`,
  fn `HeapCore::flush_all_tcache`, `before` = `flush_class_internal`, `after`
  = `depot_reload`. Any rename/move of `flush_class_internal` must keep this
  before-name resolvable.
- P10 credit-retire rule (`owner-drain/credit-retire`, line 4963): `allowed`
  = `SegmentMeta::dec_live`, `AllocCore::flush_run`. O1/O2/O4 add no atomic,
  no ordering span, no protected-span change → **no ghost scope change needed
  for this document**; actual implementation of ordering spans would require
  scopes/trail edits per the rules above (out of scope here).

### 6.3 Deterministic CI verification

- Harness: p375-style Callgrind job, head vs base, scenarios
  growmix/grow64/wild/phase/regrow/grow1k; per-instruction join as in §1.
  Assert the changed function is exactly `flush_class_internal`.
- Baselines (OBSERVED §1.1): flush Ir/op 47.94 / 12.11 / 0.28 / 0.21 / 12.21 /
  12.12; calls/op 0.06207 / 0.06227 / 0.000999 / 0.000968 / 0.05900 / 0.06225
  — **call counts must be UNCHANGED** (call-frequency guard; a variant that
  alters flush calls/op is a different design, not an optimization).
- Changed-function instruction gates (per option, on the joined listing):
  - O1: `xorps`+8×`movaps` (`62856..62885`) executions drop 9 → 0 per call;
    `sub $0xb8` may shrink (not asserted); flush Ir/op growmix −0.56 ± 0.15,
    grow64 −0.56 ± 0.15.
  - O2: `628ae..628c7` per-call executions drop by N×(outers − 1); assert
    reloads/outer ≤ 2 (from 5) only if the 5-load variant is built; flush
    Ir/op growmix within [−2.16, 0]; grow64 within [−0.1, +0.1] (hard
    non-regression gate: fail if grow64 flush Ir/op worsens by > 0.3).
  - O4: caller-chain Ir/op −2.6 ± 1.0 on growmix and grow64 (whole-chain
    inline model: 0.993 + 0.869 + 0.745, see §5 O4).
  - O3: growmix within [−0.99, +3.47] Ir/op; grow64 hard non-regression gate:
    fail if grow64 flush Ir/op worsens by more than 0.12 + tolerance.
  These are variant acceptance thresholds measured against the **changed
  function in the variant run**, never a static baseline number reinterpreted
  as a threshold.
- Hot perf-gate benches (names → `benches/perf_gate_iai.rs` lines):
  `dealloc_flush_class_only_16b_prefix` (:1072) and
  `dealloc_flush_class_only_16b` (:1113) — the pair isolates `flush_class`'s
  own cost; `dealloc_flush_all_tcache_16b_prefix` (:1157) /
  `dealloc_flush_all_tcache_16b` (:1179); `dealloc_own_thread_body_only_16b`
  (:816); `small_churn_16b` (:166) and its `2N` sibling (:189); the FLUSH_N
  sweep section (:1568+, comment block noting `FLUSH_N` currently 8).
- Expected per-bench movement: flush-only gates move by (flush calls per gate
  op) × (ΔIr/call) — for the `dealloc_flush_class_only_16b` pair, one gate op
  is one `flush_class(&slots[0..FLUSH_N])` call (its doc, :1049-1052), so
  movement ≈ ΔIr/call directly; churn gates (`small_churn_16b`) ≈ 0 unless the
  magazine-overflow/park path fires; the same applies to its `2N` sibling
  (:189) — in both, the overflow event ratio (events per op) can move with
  O4/O5, but the size of that movement is **unquantifiable without a measured
  flush rate** from the artifacts. Gate ops whose flush-call counts are not
  encoded in the bench source are marked **unquantifiable** (formula only).

## 7. What cannot be determined

- Net codegen of O2/O3/O4/O8 (register allocation, branch layout) — needs a
  built variant; only bounds/ESTIMATEs stated.
- Exact offset→field mapping for `0x20/0x230/0x238/0x240/0x258(%rdi)` —
  INFERRED from inlined `canonical_base_of` (`segment_table_impl.rs:783-796`);
  re-derive at source level before implementing O2.
- Whether the release leg's indirect call (`62bce`) reaches
  `unregister`/`recycle`/`own_cache_clear` in this binary (governs O2
  soundness split).
- Cache-miss/cycle effects (artifacts are Ir-only).
- FLUSH_N fill rates per scenario.
- Whether the memo (`last_key`) is written by any path outside this binary's
  flush; affects O2's field-level argument only.
- 253C's open items (bank hit rate h, second-way hit rate) — out of scope.
