<!-- Task #253B — 2026-12-02 -->
# 253B — G1 metadata (class map) cache-miss research

Status legend: **OBSERVED** = read directly from the supplied Callgrind artifacts (`p327/g1-callgrind-46598078235`, cited by filename only) or from current repo source at the cited file:line. **INFERENCE** = derived by arithmetic/logic from observed facts. **ESTIMATE** = unmeasured figure.

All artifact figures come from the supplied run set (Callgrind scale `0.0625`, deterministic one-process runs, `examples/g1_wild_judge`, `--features production`). No local measurement was performed (forbidden; CI-only policy).

## 1. Measured G1 table (OBSERVED) and arithmetic

Raw `Collected` event rows (columns `Ir Dr Dw I1mr D1mr D1mw ILmr DLmr DLmw …`) from `grow1k-*.valgrind.txt`, `growmix-*.valgrind.txt`, `regrow-*.valgrind.txt`; ops from `*.stdout.txt`:

| scenario | arm | ops (stdout) | D1mr+D1mw | DLmr+DLmw | D1/op | LL/op | Ir |
|---|---|---|---|---|---|---|---|
| grow1k | sefer | 131072 | 164596+225770=390366 | 6820+206869=213689 | 2.978 | 1.630 | 22,983,451 |
| grow1k | mi | 131072 | 85713+145667=231380 | 2342+142254=144596 | 1.765 | 1.103 | 24,943,942 |
| growmix | sefer | 182842 | 600937+312577=913514 | 29229+239183=268412 | 4.996 | 1.468 | 49,745,450 |
| growmix | mi | 182842 | 411715+188696=600411 | 6496+171055=177551 | 3.284 | 0.971 | 44,746,034 |
| regrow | sefer | 136724 | 173556+213459=387015 | 15245+140042=155287 | 2.831 | 1.136 | 28,559,926 |
| regrow | mi | 136724 | 170242+126252=296494 | 6444+106063=112507 | 2.169 | 0.823 | 30,222,820 |

Ratios sefer/mi (OBSERVED arithmetic): D1 1.687 / 1.522 / 1.305; LL 1.478 / 1.512 / 1.381 (grow1k / growmix / regrow).
Excess per op (sefer − mi, INFERENCE): grow1k D1 **1.213**, LL **0.527**; growmix D1 **1.712**, LL **0.497**; regrow D1 **0.662**, LL **0.313**.
IR ratios (OBSERVED arithmetic): grow1k 0.921, growmix 1.112, regrow 0.945. Simulated-cycles ratios (prior script, quoted): 1.156 / 1.251 / 1.079.

### Promotion attribution (authoritative, user-supplied; OBSERVED as attribution of existing misses, NOT predicted savings)

- grow1k: **0.50 D1 / 0.50 LL per op**; growmix: **0.413 D1 / 0.402 LL** (both promote call sites); regrow: **0.280 / 0.269**.
- Cross-check against `grow1k-sefer.annotate.txt`: `ClassLeaves::promote` (16,384x) shows D1mw 65,731 and DLmw 65,692 — i.e. ~0.50 D1 and ~0.50 LL per op (65,731/131072 = 0.5015; 65,692/131072 = 0.5012). Consistent. (OBSERVED)
- **Distinction (required):** attribution of the miss events to promote call sites is an upper bound on what leaf-metadata work *touches*; it is not the savings from removing any one component. It cannot be decomposed into "zero-fill stores" vs "class-code Release stores" from the supplied aggregate data — the `write_bytes(256)` line and per-byte atomic stores are attributed together under `promote`/`try_carve_batch` in the srcline tables (see `grow1k-sefer.srcline.txt` lines for `leaf_classes.rs:try_carve_batch` and `leaf_classes.rs:promote`, and `core/src/ptr/mod.rs` under `promote` which carries the 278,528 Dw / 65,501 D1mw / 65,482 DLmw of the zero fill). Be honest: **the zero-fill-vs-class-store split is not resolvable from these artifacts alone**; only the ptr/mod.rs row cleanly isolates the bulk zeroing.
- A leaf covers 256 granules × 16 B = 4 KiB of payload (INFERENCE from `LEAF_GRANULES = 256` and `MIN_BLOCK = 16`), so **promote runs once per 4 KiB leaf**, not per granule: a 4 KiB-class block spans exactly one leaf (1 promote per issued block), a 2 KiB block 2 per leaf (1/2 promote per block), 1 KiB 4 per leaf (1/4), 256 B 16 per leaf (1/16), 64 B 64 per leaf (1/64). Granules (16 B) must not be confused with block bytes here. (INFERENCE arithmetic; corrects an earlier draft that claimed 1/256 per issued 4 KiB block — that figure counted granules, not blocks.)

## 2. Per-size cache-line inventory (OBSERVED design from source; line math INFERENCE)

Source: `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs` — `LEAF_GRANULES = 256` (line 27), leaf = 256 AtomicU8 = 256 bytes = 4 × 64B lines; leaf index `granule / 256` (line 73); promotion `promote` (line 226) zeroes via `core::ptr::write_bytes(fresh, 0, 256)` (line 241) or per-slot `AtomicU8::new(0)` (line 248), publishes leaf pointer Release (line 250) then `present` word Release `fetch_or` (line 255); class issue stores `class + 1` with `Ordering::Release` at `issue_local` (line 371) and `issue_in` (lines 385–386), and the owner direct store (line 403); read side `encoded` (line 407) does pointer Acquire (via `mixed`) then leaf byte Acquire (line 416). Cache line = 64 B (confirmed by Callgrind LL warning line in `grow1k-sefer.valgrind.txt`).

At block payload offset `x`: `g = x/16`; leaf `floor(g/256)`; class byte slot `leaf_slot_base + (g%256)`; one 64B line holds 64 class bytes.

| size | granules/block (stride) | block starts per 64B code-line group | slot-byte offsets of starts within the group (aligned-base) |
|---|---|---|---|
| 64 B | 4 | 16 | 0, 4, 8, …, 60 (16 starts, 4 AtomicU8 entries apart) |
| 256 B | 16 | 4 | 0, 16, 32, 48 (starts 16 entries apart) |
| 1 KiB | 64 | 1 | 0, 64, 128, 192 |
| 2 KiB | 128 | 1 | 0, 128 |
| 4 KiB | 256 | 1 | 0 of each distinct leaf slot |

**Alignment caveat (required, INFERENCE):** these are *slot-byte offsets* relative to the leaf slot base, not physical cache-line ids. The leaf slot base comes from `Layout::array::<AtomicU8>()`-style allocation with **alignment 1** (the storage is `[AtomicU8; N]`, align 1), so the leaf slot base is **not guaranteed 64 B aligned**. Consequences:
- For **≥1 KiB** the stride between consecutive block starts is ≥ 64 bytes, so **no two neighboring block starts can share a physical 64 B line, independent of the base alignment** (definitive).
- For **1 KiB / 2 KiB** the number of distinct line groups per leaf (4 / 2) is definitive regardless of alignment; only the exact physical line at the base needs the address alignment to name.
- For **64 B and 256 B** the counts above are *nominal aligned-base group sizes*: if a 64 B boundary falls inside the leaf slot, a group can straddle it and the per-line grouping shifts by the misalignment of the base (unknown without the runtime address).
- For the 64 B class, each block start is 4 AtomicU8 entries apart and every 16 consecutive starts span exactly 64 slot bytes; for 256 B, starts are 16 entries apart and each 64-slot-byte window groups 4 starts *absent a boundary*.

- For ≥1 KiB **no neighboring blocks share a class-code line** (INFERENCE from stride ≥ 64 bytes): every class store for these sizes is a distinct line touch; a one-line steady-state cost per issued block is irreducible by neighbor packing. Batching/prefetch (§4d) cannot reduce the distinct line count.
- A promoted leaf's `write_bytes(256)` touches exactly 4 lines; but each 4 KiB payload leaf carries 4/2/1/1 block starts at 1/2/4 KiB (INFERENCE from `LEAF_GRANULES=256` vs stride), so per-issued-block amortized code-line count is 1 (4KiB), 1/2 (2KiB), 1/4 (1KiB) of a line-touch each — i.e. growmix/grow1k dominantly see the 1 KiB (4 starts per leaf → 1 miss per 4 blocks) pattern, consistent with the D1mw-heavy profile. First-touch of the leaf's 4 code lines happens on the first store into each 64B group; "start/first-touch" nuances depend only on this grouping, not absolute VA (INFERENCE).
- StateByte is addressed `base + Layout::state_byte_off() + g` with line `floor((state_byte_off + g) / 64)` (`crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:3–7`; `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:32`) — but see §3: no production read/write.
- The logical class byte for granule `g` is at slot-byte `leaf_slot[L] + (g % 256)` (`leaf_classes.rs:216–219`), i.e. leaf-local line `floor((g % 256) / 64)` **relative to the leaf slot base**; the physical line requires the (unguaranteed) base alignment per the caveat above.
- Header/free-list accesses: the block-body intrusive next pointer lives at a fixed offset inside the block and the `BinTable` head is a separate metadata field; both share cache lines with whatever metadata fields sit at the same addresses. This report states only that they are same-field/same-root accesses and does **not** assign exact absolute line numbers without knowing each field's absolute address.
- Segment metadata (headers, `pending` words, `present` words, RoutePin structures) and block-body (payload) accesses are distinct accesses and are NOT attributed to the class map here; the numbers in §1 §4 concern only leaf class bytes and the leaf zero fill, except where noted. The 4 KiB payload block itself is user memory, not allocator metadata, and is never counted here.

### 2a. Release hot path: who actually touches leaf class bytes (OBSERVED from source; counts INFERENCE)

The class code is **not** read on the same-thread free path. The local G1 free push/flush operates on the magazine, flush/free-list, block body, and owner header only; `StateByte` writes are a no-op in release (§3). Magazine pop itself does not read `ClassLeaves`; only a fresh bump carve prepares/issues class bytes. The exact readers of the sidecar class code are foreign remote-side paths: `SidecarBitmap::publish → ClassLeaves::encoded` (`sidecar_bitmap.rs:118–123`) and `BitmapCut::pop → ClassMap::encoded` (`bitmap_cut.rs:27–34`) — remote publication/drain readers, not the local own-free path. On allocation from a freelist, the run drain does **not** re-store class codes; prior codes persist (`alloc_core_small_impl.rs:528–540`, "G1-K1: the run is built for its once-per-batch route guards only … drain does not re-store it").

Leaf-slot class-byte line touches per operation (counts are nominal aligned-base groups per §2 caveat; ESTIMATE/INFERENCE):

| operation | class-byte lines touched | notes |
|---|---|---|
| (i) fresh carve/refill (per block) | 1 group for ≥1 KiB; 1/4 group (64 B class, 16 starts/line) or 1/4 (256 B) amortized per start | first touch of the group; zero-fill at promote already touched all 4 leaf lines earlier |
| (i) fresh carve over a whole 4 KiB leaf | 4 lines (all of the leaf's code bytes) | `promote`'s `write_bytes(256)` provides the zero-fill first touch of all 4 lines (`leaf_classes.rs:241`); the class stores then re-touch them |
| (ii) magazine pop | 0 | pop reads no leaf class byte; class code already present from carve (`alloc_core_small_impl.rs:528–540`) |
| (iii) own-free magazine push | 0 | free path reads/writes magazine, free-list link, block body, owner header; no `encoded` call; StateByte write is a release-profile no-op (§3) |
| (iv) flush to owner free list | 0 | same fields as (iii); no class-map access |

Pointer/presence sidecar fields touched at prepare/promote (once per leaf, not per block; shared at ≥ leaf-slot granularity): `mixed[L]` pointer entry (1 AtomicPtr slot, formula `&mixed[leaf]`, store Release at `leaf_classes.rs:250`), `present[L/64]` (one AtomicU64 word per 64 leaves, Release `fetch_or` at `leaf_classes.rs:255`), `chunks[...]` owner slab chunk pointer (`leaf_classes.rs:110`, consumed at `next_leaf_slot` 193–219), and one `promoted` counter (`leaf_classes.rs:113`). These are a handful of lines per leaf chunk, not the observed ~0.5 D1/LL-per-op fresh-leaf misses — those are dominated by the 256-byte leaf body itself (zero fill + class stores).

## 3. CRITICAL: state bytes are dead in the production profile (OBSERVED) — removed from the ranked explanation

- Profile feature set: `.github/workflows/g1-wild-judge.yml` runs `node scripts/g1_wild_judge.mjs`; `scripts/g1_wild_judge.mjs` line 29 builds `cargo build --release --example g1_wild_judge --features production` (OBSERVED). `Cargo.toml` line 470: `production = ["alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory", "primordial-lazy-commit", "large-cache-adaptive"]` — **no `misuse-checks`**; `--release` implies no `debug_assertions` (OBSERVED).
- `StateByte::write` (`crates/core/sefer-segment/src/segment/bitmap/state_byte.rs:152`): the real `Node::write_u8` is under `#[cfg(any(feature = "misuse-checks", debug_assertions))]` (line 153); the `#[cfg(not(...))]` arm is `let _ = (off, class_idx, state);` (line 158). Same pattern in `write_granule` (line 199, cfg arms at 200/202). The read side is likewise gated (`read_granule` line 180, `read` line 137; caller gate at line 172–175).
- `dealloc_fast.rs` (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs` around line 68): the free-validation `bytes.read_granule(g) != tag.byte()` check is `#[cfg(any(feature = "misuse-checks", debug_assertions))]` — gated off in production (OBSERVED).
- Annotation check: `rg state_byte` over `*sefer.srcline.txt` / `*.annotate.txt` in the artifact dir returns **zero** rows — no state-byte read/write appears in the G1 line annotations (OBSERVED).
- **Conclusion (INFERENCE, firm):** state bytes cannot explain any part of the measured production D1/LL gap. They are explicitly removed from the ranked miss mechanisms below.

## 4. Ranked concrete mechanisms

### Rank 1 — (a) Skip/limit leaf zeroing only for provably OS-fresh leaves
- What changes: `promote` (`leaf_classes.rs:226`, `write_bytes` at 241) currently zero-fills all 256 leaf bytes. For a leaf chunk that is provably fresh from the OS (never recycled), the zero fill is redundant.
- Why "only provably fresh": the chunk pool returns recycled chunks and stores the intrusive free-list link in the chunk's first word (`crates/core/sefer-segment/src/support/facade/leaf_slab.rs:4–5, 63–67`: "`give` ... first word becomes the free-list link"; `take` at 32). Pool-sourced chunks are **not** OS-fresh, so skipping cannot apply blindly; freshness must be carried (e.g. a provenance flag from the System allocation path) or proven.
- Miss savings estimate (ESTIMATE, carefully bounded): the raw Callgrind `ptr/mod.rs` bulk-zero row in grow1k (278,528 Dw; 65,501 D1mw; 65,482 DLmw, ≈ 0.500 D1/LL per op) is miss events attributed to the zero-fill instruction itself, so skipping zeroing could avoid those *measured* misses. However: (1) zero fill may still be semantically required — OS-fresh anonymous pages are already zero, but slab-recycled leaves carry stale codes, so skipping needs explicit fresh/no-recycle certification or selective zeroing of reused leaves; (2) on the exact run ordering, `prepare_range` promotes all leaves first and the class stores follow, so each first-touched line is needed by a class store anyway and Callgrind counts the miss only at the first access — if the zero-fill store is that first access, the miss moves to the later class store once the line was evicted, or is saved only if the class store hits. Safe range for saved D1/LL: **lower estimate 0** (subsequent code store pays the miss after eviction); **upper bound the measured `ptr/mod.rs` `write_bytes` attribution ≈ 0.50 D1/LL per op on grow1k**; a realistic figure is a subset of that and needs a deterministic re-measure to pin down (ESTIMATE, not OBSERVED savings).
- Ir effect: upper bound can use observed promote Irs (`grow1k-sefer.srcline.txt`: `leaf_classes.rs:promote` 543,753 Ir + `ptr/mod.rs` 278,528 + `sync/atomic.rs` 125,337 + others ≈ 1.0 M Ir ≈ 7.6% of grow1k Ir) — **flagged as attribution, not direct zero-fill-only evidence** (ESTIMATE).
- Risks/orderings: zero-before-Release-publication of the leaf pointer (`promote` line 250) and `present` Release (line 255) must be preserved; `encoded` (line 407, byte Acquire at 416) must never observe stale non-zero codes on a recycled leaf — the freshness proof must be part of the publication invariant.
- Tests (named, not run locally): source-including Loom actual-sidecar test `tests/loom_sidecar_bitmap_actual.rs`; Miri publication test `tests/class_leaves_publication_miri.rs`; ghost-catalog scope per `CLAUDE.md` (ghost checks + `docs/verification/ghost-rules.json` / `ghost-lint`) at the publication sites (inventory as in Rank 2's ordering-site list). Sibling issues (issue A; root-cache changes) are out of scope for these recommendations.

### Rank 2 — (b) Class code via block-slot indexing for ≥1KiB, or co-location with StateByte
- What changes: for ≥1 KiB each issued block start occupies its own 64B code line, so ~1 D1mw + up to 1 DLmw per issued block in the class map is a per-block steady cost. Encoding the class into a per-slot index (or into the already-present per-granule sidecar/state storage) would remove the separate leaf array touch.
- Producer's need (OBSERVED): the producer must reject interior offsets — `SidecarBitmap::publish` (`crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs:118`) receives only an offset and calls `classes.encoded(granule)` (line 123); `encoded` (`leaf_classes.rs:407–416`) returns 0 on interior granules (codes exist only at start granules because only starts are stored). **Owner-free does not read the class map** (§2a: the free path's validation read in `dealloc_fast.rs` is cfg-gated off; the local push/flush never calls `encoded`). A new index/layout must retain exact-start rejection and route class semantics end-to-end.
- Estimate (ESTIMATE): upper bound = the ≥1KiB class-store miss share. With 16,384 promoted leaves in grow1k and 1KiB-class patterns, per-block steady class stores are a subset of the ~1.0–1.2 D1/op growmix excess; no artifact isolates class-store misses from zero-fill first touches, so only the attribution upper bounds (growmix 0.413 D1 / 0.402 LL per op across both promote call sites; regrow 0.280/0.269) apply. Ir effect unquantified (ESTIMATE).
- Risks/orderings (must list exact readers): `SidecarBitmap::publish` reads `encoded` (Acquire) **before** the terminal pending `SeqCst fetch_or` (`sidecar_bitmap.rs:123→129`); `BitmapCut::pop` reads the code via `encoded` after the cut (`crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_cut.rs:27–34`); `BitmapScan::next_cut` uses the pending `swap(0, AcqRel)` (`crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_scan.rs:94, 99, 118`); `RoutePin` keeps the sidecar alive across the reader window (`sidecar_bitmap.rs` comment ~101–112). Any layout change re-orders at most the class-byte publication vs pending publication ordering — the leaf-pointer Release before `present` Release chain (`leaf_classes.rs:250, 255`) is the ordering that a slot-indexed design must reproduce or prove unnecessary.
- Tests (named, not run locally): source-including Loom actual-sidecar test `tests/loom_sidecar_bitmap_actual.rs`; Miri publication test `tests/class_leaves_publication_miri.rs`. Ordering-site inventory these fixtures must keep covering: mixed pointer store `Release` (`leaf_classes.rs:250`) / `Acquire` read inside `encoded` (`leaf_classes.rs:407–416`); issue class store `Release` (`leaf_classes.rs:371, 385–386, 403`); leaf presence `fetch_or(Release)` (`leaf_classes.rs:255`) touched only on the owner Drop path; `publish` reads the code with `Acquire` **before** the pending `fetch_or(SeqCst)` (`sidecar_bitmap.rs:123→129`); `BitmapScan::next_cut` pending `swap(0, AcqRel)` (`bitmap_scan.rs:94, 99, 118`); `BitmapCut::pop` obtains the code with `Acquire` (`bitmap_cut.rs:27–34`); `RoutePin` lifetimes pin the sidecar across the reader window (`sidecar_bitmap.rs:101–112`). Per `CLAUDE.md`, every ordering-site change requires the ordering-site inventory, ghost rule/site fixture updates (`tests/ghost_lint_fixtures/class_leaves_issue_local/`, `tests/ghost_lint_fixtures/p8_uses_class_leaves/`), and the CI ghost-guard. State memory model: `StateByte` is an owner-exclusive plain byte with **no atomic ordering** (owner-only reads/writes; `state_byte.rs:13–15`).

### Rank 3 — (c) Run/range descriptors replacing per-block class codes
- What changes: store one descriptor per uniform run of same-class blocks instead of per-block bytes; the leaf array collapses to ≤ few entries per run.
- Must preserve: encoded class for terminal `BitmapCut::pop` (`bitmap_cut.rs:27–34`) and the exact-start check in `publish` (`sidecar_bitmap.rs:118–129`, whose `encoded(granule)==0` interior/exact-start discrimination is load-bearing).
- Estimate (ESTIMATE): same upper bounds as (b); no artifact separates run-shaped vs per-block miss costs — likely high-risk design (writer-side run splitting on mixed-class fills would add Ir and possibly misses). **Do not adopt without a prototype; only the attribution upper bound is measurable today.**

### Rank 4 — (d) Batching stores / prefetching — **not supported by artifacts**
- For ≥1KiB, starts live in distinct 64B lines (§2): batching cannot reduce distinct line count; prefetch only hides latency and shows as neither D1 nor LL nor Ir savings in Callgrind's counters. No arithmetic supports recommending this. (INFERENCE from §2 line math.)

### Rank 5 — (e) Layout placement/co-location near payload/header
- Possible but unquantified: co-locating class data with segment header lines could save one TLB/line-grouping effect, but no supplied data distinguishes class-data lines from payload lines at allocation time. **No claim of saved misses without arithmetic; none is currently derivable.** (INFERENCE.)

## 5. Explicit limits

- The profiles do not isolate individual carved blocks' leaf/state cache lines, do not identify line bases/sets, and do not give exact alloc-vs-free ordering at line granularity beyond source reading and aggregate attribution. Logs are a historical production profile; no prototype was measured; local measurement is forbidden (CI only).
- The promote attribution (§1) cannot be decomposed into zero-fill vs class-store misses from the supplied aggregate data; only the `ptr/mod.rs` bulk-zero row is cleanly separable.
- The G1 performance workflow itself is manual (`workflow_dispatch`, hosted runner) — no CI was run for this investigation.

### CI verification recommendation
Add a deterministic Callgrind job/artifact from the same release profile (`--release --example g1_wild_judge --features production`), same G1 binary and scenarios, comparing D1/LL/Ir per op plus exact `promote` / zero-fill line events (the srcline/annotate rows cited above), preserving binary checksums (artifact dir already carries `bin.sha256`). Correctness gates for any proposed code: the named Loom/Miri tests and ghost-lint fixtures in §4a/§4b, plus ghost-catalog scopes at every touched atomic site per `CLAUDE.md`.

## 6. Evidence commands used (read-only)

- `ls <artifacts>/p327/g1-callgrind-46598078235` (located via `rg --files` for `grow1k-sefer`)
- `rg "Collected" <artifacts>/{grow1k,growmix,regrow}-{sefer,mi}.valgrind.txt` — event totals
- `cat <artifacts>/{grow1k,growmix,regrow}-sefer.stdout.txt` — ops
- `rg -n "promote|leaf_classes|state_byte|write_bytes" <artifacts>/grow1k-sefer.srcline.txt` and `.../grow1k-sefer.annotate.txt` — attribution rows; `rg -c state_byte <artifacts>/*sefer.*` — zero rows (state bytes absent)
- `rg -n "MIN_BLOCK|LEAF_GRANULES|write_bytes|Release|issue_local|issue_in|encoded|promote" crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs`
- `rg -n "pub unsafe fn (read|write|read_granule|write_granule)" crates/core/sefer-segment/src/segment/bitmap/state_byte.rs` + sed of cfg arms
- `sed -n '55,80p' crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs`
- `cat .github/workflows/g1-wild-judge.yml`; `rg -n "production|misuse-checks" Cargo.toml`; `sed -n '25,35p' scripts/g1_wild_judge.mjs`
- `rg -n "encoded|fetch_or|publish|RoutePin" crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs`; `rg -n "encoded|pop" .../bitmap_cut.rs`; `rg -n "next_cut|swap" .../bitmap_scan.rs`
- `rg -n "intrusive|free-list link" crates/core/sefer-segment/src/support/facade/leaf_slab.rs`
- `rg -n "LEAF_GRANULES|write_bytes|Ordering::Release|fn encoded|fn promote|leaf_slot" crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs` — hot-path/line math (re-verified this revision)
- `rg -n "encoded|ClassMap|classes" crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs` + `sed -n '520,545p'` of the same file — G1-K1 drain does not re-store class codes
- `rg -n "mixed|present|chunks|promoted" crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs` — sidecar field inventory
- `rg -n "state_byte_off" crates/core/sefer-segment/src -g '*.rs'` — StateByte addressing formula
