//! P693 (task #693): the opt-in transparent-huge-page advice for the
//! PRIMORDIAL small segment, split out of `large_cache_config.rs` (the
//! `knobs/` convention of `peak_retention.rs` / `windows_64k_pages.rs`)
//! to keep that file under the repository 1000-line code-file guard.
//!
//! The ordinary small segments already carry the TH-1 advice
//! (`madvise(MADV_HUGEPAGE)` from the
//! [`huge_page_after_segments`](super::LargeCacheConfig::huge_page_after_segments)-th
//! reservation of the process on). The primordial mapping — the first 4 MiB
//! segment every fresh heap slot bootstraps, and the only small segment a
//! `P669`-shaped short thread ever touches — is deliberately NOT part of
//! TH-1: it is not an ordinary reservation, so TH-1's process-wide
//! reservation counter never reaches it. A short-lived thread therefore
//! faults its whole working set 4 KiB at a time (P693 attribution run:
//! 427 minor faults in the alloc phase against mimalloc's 1, one 2 MiB THP
//! fault). This knob lets a measured deployment opt the primordial into the
//! SAME advice the ordinary segments already get, at the SAME primitive
//! (`Reservation::advise_huge_pages`), trading memory for time:
//!
//! - Default **off**: `None` (and `false`) keeps the primordial on 4 KiB
//!   pages — the `production` behaviour is byte-for-byte unchanged.
//! - `true`: `bootstrap::primordial()` issues the advice right after the
//!   reservation and BEFORE the first header write, so both 2 MiB PMD
//!   windows of the segment are THP-eligible from the first touch — the
//!   metadata window included.
//! - Process-wide, **first config wins** (the same publication discipline
//!   as [`huge_page_after_segments`](super::LargeCacheConfig::huge_page_after_segments)):
//!   the first heap materialised with a config publishes the resolved flag
//!   (the default included) and a later differing value is ignored and
//!   counted as a process-config conflict. The publication happens BEFORE
//!   the first primordial reservation (`AllocCore::new_with_config_and_owner`),
//!   so the first materialisation honours it.
//! - No-op outside Linux/Android, under `numa-aware` (small-segment THP
//!   advice is excluded there, matching TH-1), in interpreted builds, and wherever the
//!   system's transparent-huge-page mode refuses the hint. The advice is
//!   advisory: pages stay correct 4 KiB pages when the kernel does not
//!   grant huge pages.
//!
//! Memory for time: a granted huge page is committed whole, so a fresh heap
//! slot that touches only part of a 2 MiB window holds up to 2 MiB more
//! resident RSS than 4 KiB pages would (< 4 MiB worst case per fresh slot:
//! both windows of the 4 MiB segment barely touched). Measured guidance:
//! TH-1/CF3 (docs/perf/G1_TH1_LINUX_THP.md, CF3_HUGE_PAGE_THRESHOLD.md) and
//! commit `1167b4311` ("a lightly touched hinted segment holds up to 2 MiB
//! more RSS"); the P693 wall numbers are still to be measured (see
//! docs/perf/P693_SHORT_THREAD_FIX.md).

use super::LargeCacheConfig;

impl LargeCacheConfig {
    /// Opt the PRIMORDIAL small segment of every fresh heap slot into the
    /// transparent-huge-page advice (Linux `madvise(MADV_HUGEPAGE)` over the
    /// whole 4 MiB mapping, issued at bootstrap before the first write).
    ///
    /// Why it exists: P669's `short` cell (one worker, 1024 blocks of 1-2 KiB)
    /// is 2.3-3.1x mimalloc's wall time on Linux, and the P693 attribution run
    /// showed Sefer taking 427 minor faults in the alloc phase against
    /// mimalloc's 1 — every touched 4 KiB base page of the never-advised
    /// primordial mapping, where mimalloc gets one 2 MiB THP fault. The
    /// ordinary small segments are already advised (TH-1, default threshold
    /// 1); the primordial is not an ordinary reservation and TH-1 never
    /// reaches it.
    ///
    /// * Default **off**: `None`/`false` — the `production` build keeps the
    ///   primordial on 4 KiB pages, byte-for-byte unchanged. Only opt in for
    ///   a measured short-thread workload whose RSS guard accepts the cost.
    /// * `true`: THP-eligible from the first touch. Cost: a granted huge
    ///   page is committed whole — up to 2 MiB extra resident RSS per
    ///   partially-touched 2 MiB window, < 4 MiB worst case per fresh heap
    ///   slot, per fresh slot in the process (a slot is materialised when a
    ///   thread first binds it and its primordial pages stay resident for
    ///   the slot's whole life — the primordial is never released or
    ///   decommitted at thread exit).
    /// * No-op on other non-Linux targets, under `numa-aware`, in interpreted builds,
    ///   and where THP is disabled by the system; the primordial's pages stay
    ///   correct 4 KiB pages wherever the kernel refuses.
    ///
    /// **Process-wide, first config wins**: the first heap materialised with
    /// a config publishes the resolved flag (default included) before its
    /// primordial reservation; a later differing value is ignored and counts
    /// as a process-config conflict (`AllocStats::process_config_conflicts`).
    /// Build the `SeferAlloc` static with this value.
    #[must_use]
    #[inline]
    pub const fn primordial_huge_page(mut self, on: bool) -> Self {
        self.primordial_huge_page = Some(on);
        self
    }

    /// Resolve the primordial THP flag: `false` when unset (the `production`
    /// default), else the configured value.
    #[must_use]
    #[cfg_attr(feature = "numa-aware", allow(dead_code))]
    #[inline]
    pub const fn resolved_primordial_huge_page(&self) -> bool {
        match self.primordial_huge_page {
            Some(on) => on,
            None => false,
        }
    }
}
