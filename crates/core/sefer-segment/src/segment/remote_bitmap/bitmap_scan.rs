use super::{sidecar_bitmap::ClassMap, AtomicU64, BitmapCut, Ordering};
use crate::alloc_core::fatal::fatal;

// B4 production-branch RMW counter (docs/perf/B4_MT_COLLAPSE_DIAGNOSIS):
// counts the `swap(0, AcqRel)` executions of the production `next_cut`
// branch, so an integration test can prove the B4 load-gate actually skips
// the RMW on zero words. The readers are source-included integration tests,
// hence the `allow(dead_code)` below for lib builds with `bench-internals`.
#[cfg(feature = "bench-internals")]
std::thread_local! {
    static B4_PROD_SCAN_RMW: core::cell::Cell<Option<u64>> = const { core::cell::Cell::new(None) };
}

/// A fixed high-water scan. One cut is taken per word, including empty words.
#[must_use = "finish the fixed scan or persist the remaining cursor"]
/// P2.1 boundary: widened from pub(crate) to doc-hidden pub for the root allocator callers (sefer-alloc queries/scan); semantics unchanged. Logged in .rush/p21-widening-p21.csv.
#[doc(hidden)]
pub struct BitmapScan<'a> {
    pub(super) pending: core::slice::Iter<'a, AtomicU64>,
    pub(super) classes: ClassMap<'a>,
    pub(super) next_word: usize,
    pub(super) end_word: usize,
}

impl<'a> BitmapScan<'a> {
    /// B4: arm/disarm the production-branch RMW-swap counter (`B4_PROD_SCAN_RMW`).
    /// Returns the previous value; the counter is `Some(0)` while armed, `None`
    /// (inert) when disarmed.
    #[cfg(feature = "bench-internals")]
    #[allow(dead_code)]
    pub(crate) fn measure_rmw_swaps(enable: bool) -> u64 {
        B4_PROD_SCAN_RMW.with(|count| count.replace(enable.then_some(0)).unwrap_or(0))
    }

    pub(crate) fn next_cut(&mut self) -> Option<BitmapCut<'a>> {
        if self.next_word == self.end_word {
            return None;
        }
        let word = self.next_word;
        self.next_word += 1;
        let pending = self
            .pending
            .next()
            .unwrap_or_else(|| fatal(b"bitmap_scan: sidecar scan iterator exhausted early\n"));
        // B4 (docs/perf/B4_MT_COLLAPSE_DIAGNOSIS): a zero word can never yield
        // a record; read it plain and pay the RMW only when bits are present.
        // The discovery scan is one-pass, so a bit published after this read
        // was already outside this scan's reach under the unconditional swap —
        // it stays pending for the next discovery scan or strict trim. Release
        // is credit-gated (`dec_live_and_maybe_decommit`), so a skipped word is
        // never lost.
        let bits = if pending.load(Ordering::Acquire) == 0 {
            0
        } else {
            #[cfg(feature = "bench-internals")]
            B4_PROD_SCAN_RMW.with(|count| {
                if let Some(current) = count.get() {
                    count.set(Some(current + 1));
                }
            });
            pending.swap(0, Ordering::AcqRel)
        };
        // Ghost: the bits this cut consumed from the word (see `sidecar/published`).
        crate::ghost::ghost_event!(
            "sidecar/cut-bits",
            core::ptr::from_ref(pending).addr(),
            bits.count_ones()
        );
        Some(BitmapCut {
            classes: self.classes,
            word,
            bits,
        })
    }
}
