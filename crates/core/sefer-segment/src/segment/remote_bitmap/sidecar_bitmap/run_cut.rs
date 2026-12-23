//! `class-run-records`: a page's run word decoded once for the 64 granules of
//! one pending word, so a drain tests a mask bit instead of a load, a range
//! search and a multiply per block.
//!
//! Protocol: decode after the cut's `swap(0, AcqRel)`; the issue of every bit
//! taken happens before its publish, hence before this read. The snapshot holds
//! for the whole cut: a stored code never changes, and the only clearing write
//! (retained reset) needs `live == 0`, which unconsumed bits prevent.
//! A granule outside the masks is answered by `ClassLeaves::encoded`.

use super::run_word::RunWord;
use crate::alloc_core::size_classes::{SizeClasses, MIN_BLOCK, SMALL_CLASS_COUNT};

#[derive(Clone, Copy)]
struct Stride {
    /// Block size in granules.
    step: u32,
    /// `ceil(2^64 / step)`, wrapping to 0 for `step == 1` (fastmod).
    inverse: u64,
    /// Bits `0, step, 2 * step, ..` below 64.
    every: u64,
}

const STRIDES: [Stride; SMALL_CLASS_COUNT] = {
    let mut out = [Stride {
        step: 1,
        inverse: 0,
        every: 0,
    }; SMALL_CLASS_COUNT];
    let mut class = 0;
    while class < SMALL_CLASS_COUNT {
        let step = SizeClasses::block_size(class) / MIN_BLOCK;
        let mut every = 0u64;
        let mut bit = 0;
        while bit < 64 {
            every |= 1 << bit;
            bit += step;
        }
        out[class] = Stride {
            step: step as u32,
            inverse: (u64::MAX / step as u64).wrapping_add(1),
            every,
        };
        class += 1;
    }
    out
};

/// Run-coded block starts of one pending word, per descriptor, with its code.
#[derive(Clone, Copy)]
pub(crate) struct RunCut {
    starts: [u64; 2],
    codes: [u8; 2],
}

impl RunCut {
    pub(crate) const EMPTY: Self = Self {
        starts: [0; 2],
        codes: [0; 2],
    };

    /// `run` is the run word of the page holding pending word `word`.
    #[inline]
    pub(crate) fn new(run: RunWord, word: usize) -> Self {
        let bytes = run.0.to_le_bytes();
        let base = word as u32 * 64;
        // Window start within its 256-granule page.
        let first = base % 256;
        let mut cut = Self::EMPTY;
        for (slot, s) in [0, 3].into_iter().enumerate() {
            let code = bytes[s];
            let (lo, hi) = (u32::from(bytes[s + 1]), u32::from(bytes[s + 2]));
            if code == 0 || hi < first || lo > first + 63 {
                continue;
            }
            let from = lo.saturating_sub(first);
            let to = (hi - first).min(63);
            let range = (u64::MAX << from) & (u64::MAX >> (63 - to));
            let stride = STRIDES[usize::from(code - 1)];
            // Starts are multiples of the stride from the segment base:
            // `phase = -base mod step`.
            let low = stride
                .inverse
                .wrapping_mul(u64::from(base + stride.step - 1));
            let rem = ((u128::from(low) * u128::from(stride.step)) >> 64) as u32;
            let phase = stride.step - 1 - rem;
            cut.starts[slot] = stride.every.checked_shl(phase).unwrap_or(0) & range;
            cut.codes[slot] = code;
        }
        cut
    }

    /// Class code of the window's granule `bit`; 0 = not a run-coded start.
    /// Run ranges are disjoint, so at most one mask holds the bit.
    #[inline]
    pub(crate) fn code(self, bit: usize) -> u8 {
        let mask = 1u64 << bit;
        if self.starts[0] & mask != 0 {
            self.codes[0]
        } else if self.starts[1] & mask != 0 {
            self.codes[1]
        } else {
            0
        }
    }
}
