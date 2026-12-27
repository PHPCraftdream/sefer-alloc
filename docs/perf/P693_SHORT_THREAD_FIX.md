# P693: the short-thread fix — opt-in THP advice for the primordial segment

Attribution: [P693_SHORT_THREAD_RESULTS.md](P693_SHORT_THREAD_RESULTS.md)
(one worker, 1024 blocks of 1-2 KiB, `production`, hosted Ubuntu, commit
`eb7dae7a7`). Fix behind `LargeCacheConfig::primordial_huge_page`, **default
off** — `production` is byte-for-byte unchanged.

## 1. Mechanism, from source

**Fresh heap slot (thread start).** The claim materialises a `HeapCore` whose
bootstrap reserves the 4 MiB primordial segment
(`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs:88-114`;
one anonymous RW `mmap` on Linux, demand-zero pages). Ordinary small segments
get `madvise(MADV_HUGEPAGE)` from the FIRST ordinary reservation of the
process on (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs:416-430`,
`huge_page_after_segments` default 1 since commit `1167b4311`; the primitive is
`Reservation::advise_huge_pages`, `crates/platform/aligned-vmem/src/api/reserve.rs:107-127`).
The primordial is deliberately NOT part of TH-1 — "the primordial mapping is
not an ordinary reservation and is never advised" (`reserve.rs:33-37`;
`1167b4311`: "The primordial mapping ... stays 4 KiB"). The `short` worker's
1024 blocks are all primordial blocks (65 bump refills), so every touched
4 KiB base page faults separately: 427 minor faults in the alloc phase
(metadata + ~1.5 MiB payload ≈ 427 pages) against mimalloc's 1 (one 2 MiB THP
window; its page size was not read in that run).

**Recycled heap slot (thread exit).** `LeaseReleaseGuard::drop` trims before
the `LIVE → FREE` CAS (`src/global/tls_heap.rs:329-370`): tcache flush, then
`trim_cold_retention`
(`crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs:100-115`)
- `drain_small_pool` — `munmap`s every pooled segment
  (`.../alloc_core_small_pool/alloc_core_small_pool_impl.rs:827-869`);
- `release_empty_current_small_for_trim` — releases/pools the current empty
  ORDINARY segment and resets the carve cursor to the primordial base
  (`alloc_core_small_pool_impl.rs:899-946`);
- `evict_all` — releases every cached Large span.
The primordial segment is given back NOWHERE: `kind != Small` excludes it from
the release/pool/decommit decisions (`alloc_core_small_pool_impl.rs:904-907`
and `:70-86` — "NEVER decommit the PRIMORDIAL segment"), so its pages stay
mapped and resident for the slot's whole life. **Therefore P669's successive
threads do NOT re-fault the primordial payload on a recycled slot** (they
re-serve the freed blocks from its free lists); they only re-fault ORDINARY
segments' pages, which the exit `munmap`s and the next thread's reservation
re-`mmap`s (advised, so ~1 fault per 2 MiB window). The `short` cell — a fresh
process, one worker, no ordinary segment ever reserved — is exactly the
fresh-slot case above; that is where the P669 wall gap lives.

## 2. Fix

Reuse TH-1's own primitive and publication pattern at the narrowest layer:

- `LargeCacheConfig::primordial_huge_page(bool)` (`sefer-policy`,
  `crates/core/sefer-policy/src/large_cache_config/knobs/primordial_thp.rs`;
  field `:309-317` of `large_cache_config.rs`), `None`/`false` = off.
- Process-wide first-wins flag `PRIMORDIAL_THP` (`reserve.rs:70-97`),
  published in `AllocCore::new_with_config_and_owner` BEFORE `new_inner`
  (`lifecycle.rs:297-311`) — every `alloc-decommit` materialisation goes
  through it, so the flag is in force before the first primordial reservation;
  a differing later value is inert and counts as a process-config conflict.
- `bootstrap.rs:115-132`: right after the reservation and BEFORE the first
  header write, advise the whole 4 MiB span (`segment.advise_huge_pages()`)
  when the flag is on. Advice must precede the first touch: the kernel only
  forms a THP on an untouched 2 MiB window, and the metadata + first payload
  share window 0.
- Gated `alloc-decommit` (no config path exists without it) and
  `not(numa-aware)` (small-segment THP advice is excluded there, matching
  TH-1); no-op off Linux/Android and under miri, advisory everywhere.
- `THP_HINTED_PRIMORDIAL` attempt counter (`reserve.rs:100-109`) + reader
  `AllocCore::dbg_thp_hinted_primordial_segments()`
  (`alloc_core_core_diag/totals.rs:162-175`), separate from TH-1's
  `THP_HINTED_SMALL_SEGMENTS` so its threshold oracles stay exact.

Regression tests (`tests/`, counter-based, no timing):
- `p693_primordial_huge_page_hint.rs` — opt-in advises exactly once at
  bootstrap (fails if the advice call or the publication is reverted);
- `p693_primordial_huge_page_default_off.rs` — the default never advises
  (fails if the advice becomes unconditional);
- `p693_primordial_huge_page_first_wins.rs` — off → on → on: the first
  published config wins (fails on a last-wins or always-advise mutant).

## 3. Cost

Off by default: the only added cost in `production` is one Relaxed load per
fresh primordial reservation. With the knob on, a granted huge page is
committed whole, so residency rounds up to 2 MiB per touched PMD window:

| | extra resident RSS |
|---|---|
| per fresh heap slot | up to 2 MiB per partially-touched 2 MiB window; < 4 MiB absolute (both windows of the 4 MiB segment barely touched); typically well under 1 MiB for a `short`-shaped worker |
| per process | < 4 MiB × fresh materialised slots (a slot is materialised when a thread first binds it; `MAX_HEAPS` = 4096, `crates/core/sefer-registry/src/registry/bootstrap/chunk.rs:13` — the 16 GiB pathological bound needs every slot partially touched and never trimmed; realistic churn pays ~+2 MiB per short worker's slot, and a recycled slot keeps it because exit never gives the primordial back) |

Same direction as the committed measurement in `1167b4311`: "a lightly
touched hinted segment holds up to 2 MiB more RSS".

## 4. What still needs measuring

- Wall time and per-phase minor faults of `p669_churn short` with the knob on
  vs off (and mimalloc), clean builds, fork run — does the opt-in close the
  2.28-3.09x gap, and how much of it?
- Kernel acceptance on the run hosts: THP mode (`madvise`/`always`),
  `AnonHugePages`/`mincore` THP bits for the advised primordial, refusal rate
  under fragmentation (the counter measures attempts, not grants).
- The RSS delta on the `churn` cell and on the G1 sparse shapes (`wild`,
  `phase`) before considering any default change — the P669 `churn` cell is
  FASTER than mimalloc today, so a default flip has to beat that, too.
- Windows: the advice is a no-op there (P669 `short` is already faster than
  mimalloc on Windows); nothing changes.
