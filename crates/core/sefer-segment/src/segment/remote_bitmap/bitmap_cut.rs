use super::{sidecar_bitmap::ClassMap, BitmapRecord};
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::size_classes::{MIN_BLOCK, SMALL_CLASS_COUNT};

/// Detached bits must be consumed or persisted before the backing is freed.
#[must_use = "consume or persist every detached bit before releasing the segment"]
pub(crate) struct BitmapCut<'a> {
    pub(super) classes: ClassMap<'a>,
    pub(super) word: usize,
    pub(super) bits: u64,
    /// Run-coded starts of this word, decoded after its bits were taken.
    #[cfg(feature = "class-run-records")]
    pub(super) runs: super::sidecar_bitmap::RunCut,
}

impl BitmapCut<'_> {
    pub(crate) const fn is_empty(&self) -> bool {
        self.bits == 0
    }

    /// Read class before reclaim/reissue. Invalid class aborts before the
    /// bit is cleared; no panic or recoverable error can discard its credit.
    /// Do not discard a valid record before ledger/reclaim commit.
    // Inline hint: with the tile probe in `encoded` the default no-LTO inline decision
    // refuses this body, which costs the drain loop two calls per record.
    #[inline]
    pub(crate) fn pop(&mut self) -> Option<BitmapRecord> {
        if self.bits == 0 {
            return None;
        }
        let bit = self.bits.trailing_zeros() as usize;
        let granule = self.word * 64 + bit;
        #[cfg(not(feature = "class-run-records"))]
        let encoded = self.classes.encoded(granule);
        #[cfg(feature = "class-run-records")]
        let encoded = match self.runs.code(bit) {
            0 => self.classes.encoded(granule),
            code => code,
        };
        if encoded == 0 || usize::from(encoded) > SMALL_CLASS_COUNT {
            fatal(b"bitmap_cut: invalid sidecar class encoding\n");
        }
        self.bits &= self.bits - 1;
        Some(BitmapRecord {
            offset: (granule * MIN_BLOCK) as u32,
            class: encoded - 1,
        })
    }
}
