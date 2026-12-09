//! `ThpTuple` — the resolved large-THP configuration (mode, minimum block,
//! advised-byte budget, gradient) and its exact 5-word packed form.
//!
//! Packed layout (`pack`/`try_unpack`):
//! - `w0` = `FORMAT_TAG` (bits 56..64, never zero) | mode (bits 0..2) |
//!   curve (2..4) | down shift (4..9) | up shift (9..14) | mean shift (14..19)
//!   | extent (bit 19) | inverted origin-presence flags (bits 20..22)
//! - `w1` = anchor (high 32) | floor (low 32)
//! - `w2` = gain numerator (high 32) | gain denominator (low 32)
//! - `w3` = minimum block bytes, `w4` = budget bytes (0 = unlimited)
//!
//! Decoding rebuilds the gradient through the normalising
//! [`LargeThpGradient::custom`], so a decoded tuple is always valid.
//!
//! Publication: the heap lifecycle (`lifecycle.rs`) publishes the tuple
//! process-wide the first time a config with at least one explicit large-THP
//! knob is materialised; a config with zero THP fields publishes no tuple,
//! and a later config can never replace the published one.
//! Platform scope: policy code supports the Linux and Android cfg paths;
//! Linux is the only measured platform and Android's default is `Off`;
//! other targets are no-ops and `numa-aware` builds exclude the mechanism.

use crate::policy::large_thp::{LargeThpCurve, LargeThpGradient, LargeThpMode};
use crate::policy::large_thp_runtime::{ThpExtent, ThpOrigins};

/// Resolved large-THP tuple; see the module doc for the packed layout and
/// the "Large-THP handles" section in `LargeCacheConfig` for the mechanism,
/// defaults and measured guidance.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct ThpTuple {
    /// Advice policy (Off / Always / Auto); see `LargeThpMode`.
    pub mode: LargeThpMode,
    /// Requested-size minimum gate: smallest fresh Large block (bytes)
    /// eligible for advice; `0` makes every fresh Large block eligible. A
    /// fresh Large reservation below this gate gets `madvise(MADV_NOHUGEPAGE)`
    /// on Linux only when neither the smallest cache-compatible span of the
    /// minimum size nor the reserved capacity of the current mapping could
    /// serve the request; otherwise it is left untouched, so cache reuse and
    /// in-place growth never inherit a permanent no-THP policy (code-derived
    /// from `advise_fresh_large.rs` in `sefer-alloc-core`).
    pub min_bytes: usize,
    /// Bound on ADVISED bytes (not RSS); `0` = unlimited. Counts only bytes
    /// submitted to `madvise`, independent of the large-cache
    /// `budget_bytes`.
    pub budget_bytes: usize,
    /// Learning parameters used by `Auto` (default `CAUTIOUS`); unused by
    /// `Always`/`Off`.
    pub gradient: LargeThpGradient,
    /// Which byte range of the mapping the advice covers (default
    /// `PayloadPrefix`).
    pub extent: ThpExtent,
    /// Which allocator paths may advise (default `Both`).
    pub origins: ThpOrigins,
}

// Live under the decommit non-NUMA mechanism gate (publication cell, config
// resolvers, fresh-path budget) and behind the internals dbg_resolved_thp_tuple;
// the attribute keeps every other feature row warning-clean.
#[cfg_attr(
    not(any(feature = "alloc-decommit", feature = "internals")),
    allow(dead_code)
)]
impl ThpTuple {
    /// Format tag stored in the top byte of word 0; nonzero so a packed tuple
    /// is never an all-zero blank.
    pub const FORMAT_TAG: u64 = 0xA7;

    /// Default minimum block: 8 MiB. Measured trade-off of lowering it:
    /// 2/4 MiB gates helped dense `large_dense` time but violated the
    /// per-cell RSS owner rule on sparse `large` (thp2/b median ratio
    /// 1.2896–1.2898, thp4/b 1.1874–1.1876, all runs) and thp2 on `wild`
    /// (P353 report, guard-outcome paragraph and `p353_board.md`).
    pub const DEFAULT_MIN_BYTES: usize = 8 * 1024 * 1024;

    /// The process default tuple, and the fallback each unset
    /// `LargeCacheConfig` knob resolves to.
    ///
    /// Mode: `Always` ONLY on supported Linux (`target_os = "linux"` with
    /// `alloc-decommit` and without `numa-aware`); `Off` on every other
    /// target, including Android (supported by cfg, unmeasured). Other
    /// fields: minimum 8 MiB (`DEFAULT_MIN_BYTES`), advised-byte budget
    /// `0` = unlimited, `LargeThpGradient::CAUTIOUS` (used only by explicit
    /// `Auto`), `ThpExtent::PayloadPrefix`, `ThpOrigins::Both`.
    ///
    /// Publication: before any publication, reads use this default tuple. A
    /// config with at least one explicit large-THP knob publishes the whole
    /// tuple process-wide; a config with zero THP fields publishes none, and
    /// the first published tuple can never be replaced (see `lifecycle.rs`).
    /// A mapping advised earlier keeps the policy it got.
    pub const DEFAULT: Self = Self {
        mode: if cfg!(all(
            target_os = "linux",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        )) {
            LargeThpMode::Always
        } else {
            LargeThpMode::Off
        },
        min_bytes: Self::DEFAULT_MIN_BYTES,
        budget_bytes: 0,
        gradient: LargeThpGradient::CAUTIOUS,
        extent: ThpExtent::PayloadPrefix,
        origins: ThpOrigins::Both,
    };

    const TAG_SHIFT: u32 = 56;

    /// Word-0 extent field: `w0` bit 19, `0` = `PayloadPrefix`.
    const EXTENT_SHIFT: u32 = 19;
    /// Word-0 origin field: `w0` bits 20..22, INVERTED presence flags —
    /// bit 0 set = fresh-allocation origin ABSENT, bit 1 set = realloc-move
    /// origin ABSENT; zero bits mean `Both`. `0b11` (no origin at all) is
    /// invalid and rejected on decode.
    const ORIGINS_SHIFT: u32 = 20;
    /// Inclusive-exclusive upper bound of the word-0 policy fields.
    const POLICY_END_SHIFT: u32 = 22;

    const fn extent_code(extent: ThpExtent) -> u64 {
        match extent {
            ThpExtent::PayloadPrefix => 0,
            ThpExtent::UsablePrefix => 1,
        }
    }

    const fn origins_code(origins: ThpOrigins) -> u64 {
        match origins {
            ThpOrigins::Both => 0b00,
            ThpOrigins::AllocOnly => 0b10,
            ThpOrigins::ReallocMoveOnly => 0b01,
        }
    }

    const fn extent_from(code: u64) -> Option<ThpExtent> {
        match code {
            0 => Some(ThpExtent::PayloadPrefix),
            1 => Some(ThpExtent::UsablePrefix),
            _ => None,
        }
    }

    const fn origins_from(code: u64) -> Option<ThpOrigins> {
        match code {
            0b00 => Some(ThpOrigins::Both),
            0b01 => Some(ThpOrigins::ReallocMoveOnly),
            0b10 => Some(ThpOrigins::AllocOnly),
            _ => None,
        }
    }

    const fn mode_code(mode: LargeThpMode) -> u64 {
        match mode {
            LargeThpMode::Off => 0,
            LargeThpMode::Always => 1,
            LargeThpMode::Auto => 2,
        }
    }

    const fn curve_code(curve: LargeThpCurve) -> u64 {
        match curve {
            LargeThpCurve::Generous => 0,
            LargeThpCurve::Linear => 1,
            LargeThpCurve::Strict => 2,
        }
    }

    const fn mode_from(code: u64) -> Option<LargeThpMode> {
        match code {
            0 => Some(LargeThpMode::Off),
            1 => Some(LargeThpMode::Always),
            2 => Some(LargeThpMode::Auto),
            _ => None,
        }
    }

    const fn curve_from(code: u64) -> Option<LargeThpCurve> {
        match code {
            0 => Some(LargeThpCurve::Generous),
            1 => Some(LargeThpCurve::Linear),
            2 => Some(LargeThpCurve::Strict),
            _ => None,
        }
    }

    /// Pack into the five-word form (exact for every valid tuple).
    #[must_use]
    pub const fn pack(&self) -> [u64; 5] {
        let g = self.gradient;
        let w0 = (Self::FORMAT_TAG << Self::TAG_SHIFT)
            | Self::mode_code(self.mode)
            | (Self::curve_code(g.curve()) << 2)
            | ((g.down_shift() as u64) << 4)
            | ((g.up_shift() as u64) << 9)
            | ((g.mean_shift() as u64) << 14)
            | (Self::extent_code(self.extent) << Self::EXTENT_SHIFT)
            | (Self::origins_code(self.origins) << Self::ORIGINS_SHIFT);
        let w1 = ((g.anchor_raw() as u64) << 32) | g.floor_raw() as u64;
        let w2 = ((g.gain_num() as u64) << 32) | g.gain_den() as u64;
        [w0, w1, w2, self.min_bytes as u64, self.budget_bytes as u64]
    }

    /// Decode a packed tuple; `None` for an unknown format tag, mode or curve.
    /// Min/budget saturate to `usize::MAX` on targets narrower than 64 bits.
    #[must_use]
    pub const fn try_unpack(w: [u64; 5]) -> Option<Self> {
        let w0 = w[0];
        if (w0 >> Self::TAG_SHIFT) != Self::FORMAT_TAG {
            return None;
        }
        let mode = match Self::mode_from(w0 & 0b11) {
            Some(m) => m,
            None => return None,
        };
        let curve = match Self::curve_from((w0 >> 2) & 0b11) {
            Some(c) => c,
            None => return None,
        };
        let extent = match Self::extent_from((w0 >> Self::EXTENT_SHIFT) & 1) {
            Some(e) => e,
            None => return None,
        };
        let origins = match Self::origins_from((w0 >> Self::ORIGINS_SHIFT) & 0b11) {
            Some(o) => o,
            None => return None,
        };
        // Strict: the remaining reserved policy bits (22..56) must be zero.
        if (w0 >> Self::POLICY_END_SHIFT) & ((1 << (Self::TAG_SHIFT - Self::POLICY_END_SHIFT)) - 1)
            != 0
        {
            return None;
        }
        let gradient = LargeThpGradient::custom(
            ((w0 >> 4) & 0x1F) as u32,
            ((w0 >> 9) & 0x1F) as u32,
            ((w0 >> 14) & 0x1F) as u32,
            (w[1] >> 32) as u32,
            w[1] as u32,
            (w[2] >> 32) as u32,
            w[2] as u32,
            curve,
        );
        Some(Self {
            mode,
            min_bytes: Self::to_usize(w[3]),
            budget_bytes: Self::to_usize(w[4]),
            gradient,
            extent,
            origins,
        })
    }

    /// Decode a packed tuple, returning [`DEFAULT`](Self::DEFAULT) when
    /// [`try_unpack`](Self::try_unpack) rejects it.
    #[must_use]
    pub const fn unpack(w: [u64; 5]) -> Self {
        match Self::try_unpack(w) {
            Some(t) => t,
            None => Self::DEFAULT,
        }
    }

    const fn to_usize(v: u64) -> usize {
        if v > usize::MAX as u64 {
            usize::MAX
        } else {
            v as usize
        }
    }
}
