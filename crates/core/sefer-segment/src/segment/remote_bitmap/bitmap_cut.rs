use super::{sidecar_bitmap::ClassMap, BitmapRecord};
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::size_classes::{MIN_BLOCK, SMALL_CLASS_COUNT};
use core::sync::atomic::{AtomicU64, Ordering};

static UNISSUED_DROPS: AtomicU64 = AtomicU64::new(0);

/// Detached bits must be consumed or persisted before the backing is freed.
#[must_use = "consume or persist every detached bit before releasing the segment"]
pub(crate) struct BitmapCut<'a> {
    pub(super) classes: ClassMap<'a>,
    pub(super) word: usize,
    pub(super) bits: u64,
}

impl BitmapCut<'_> {
    #[cfg(test)]
    #[allow(dead_code)]
    pub(crate) fn unissued_drops() -> u64 {
        UNISSUED_DROPS.load(Ordering::Relaxed)
    }

    pub(crate) const fn is_empty(&self) -> bool {
        self.bits == 0
    }

    // Inline hint: with the tile probe in `encoded` the default no-LTO inline decision
    // refuses this body, which costs the drain loop two calls per record.
    /// Read each class before reclaim/reissue. Zero-class bits are dropped;
    /// nonzero out-of-range codes abort before clearing their bit. Do not
    /// discard a valid record before ledger/reclaim commit.
    #[inline]
    pub(crate) fn pop(&mut self) -> Option<BitmapRecord> {
        while self.bits != 0 {
            let bit = self.bits.trailing_zeros() as usize;
            let granule = self.word * 64 + bit;
            let encoded = self.classes.encoded(granule);
            if usize::from(encoded).wrapping_sub(1) >= SMALL_CLASS_COUNT {
                self.drop_invalid_class(encoded);
                continue;
            }
            self.bits &= self.bits - 1;
            return Some(BitmapRecord {
                offset: (granule * MIN_BLOCK) as u32,
                class: encoded - 1,
            });
        }
        None
    }

    #[cold]
    fn drop_invalid_class(&mut self, encoded: u8) {
        if encoded == 0 {
            UNISSUED_DROPS.fetch_add(1, Ordering::Relaxed);
            self.bits &= self.bits - 1;
            return;
        }
        fatal(b"bitmap_cut: invalid sidecar class encoding\n");
    }
}
