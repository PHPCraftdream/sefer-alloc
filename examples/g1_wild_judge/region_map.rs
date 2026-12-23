//! P646 stage 0: occupancy bitmap of one region (safe, pure). Best fit over
//! maximal free runs; neighbours merge because a run is a run of zero bits.

/// Upper bound of units per region (256 MiB / 64 KiB).
pub const MAX_UNITS: usize = 4096;
const WORDS: usize = MAX_UNITS / 64;

pub struct RunMap {
    used: [u64; WORDS],
    units: usize,
    /// No run starts at a multiple of this (0 = no rule): keeps a 64 KiB-unit
    /// block off the 4 MiB boundaries, as plan stage 1 needs.
    skip: usize,
}

impl RunMap {
    pub fn new(units: usize, skip: usize) -> Self {
        assert!(units > 0 && units <= MAX_UNITS);
        Self {
            used: [0; WORDS],
            units,
            skip,
        }
    }

    pub fn is_free(&self, i: usize) -> bool {
        self.used[i / 64] & (1 << (i % 64)) == 0
    }

    /// First index at or after `i` whose used bit equals `set`; `units` if none.
    fn next_bit(&self, i: usize, set: bool) -> usize {
        let mut i = i;
        while i < self.units {
            let w = if set {
                self.used[i / 64]
            } else {
                !self.used[i / 64]
            };
            let w = w & (u64::MAX << (i % 64));
            if w != 0 {
                return (i / 64 * 64 + w.trailing_zeros() as usize).min(self.units);
            }
            i = (i / 64 + 1) * 64;
        }
        self.units
    }

    /// The smallest free run that holds `need` units: `(start, run length)`,
    /// lowest address on a tie.
    pub fn best_fit(&self, need: usize) -> Option<(usize, usize)> {
        let mut best: Option<(usize, usize)> = None;
        let mut i = 0;
        while i < self.units {
            let s = self.next_bit(i, false);
            if s >= self.units {
                break;
            }
            let e = self.next_bit(s, true);
            i = e;
            let start = if self.skip != 0 && s.is_multiple_of(self.skip) {
                s + 1
            } else {
                s
            };
            if start + need <= e && best.is_none_or(|(_, len)| e - s < len) {
                best = Some((start, e - s));
            }
        }
        best
    }

    pub fn mark(&mut self, start: usize, n: usize) {
        for i in start..start + n {
            assert!(self.is_free(i), "unit {i} taken twice");
            self.used[i / 64] |= 1 << (i % 64);
        }
    }

    pub fn clear(&mut self, start: usize, n: usize) {
        for i in start..start + n {
            assert!(!self.is_free(i), "unit {i} freed twice");
            self.used[i / 64] &= !(1 << (i % 64));
        }
    }

    pub fn all_free(&self, start: usize, n: usize) -> bool {
        start + n <= self.units && self.next_bit(start, true) >= start + n
    }

    /// Whether freeing `[start, start + n)` joins a free neighbour.
    pub fn has_free_neighbour(&self, start: usize, n: usize) -> bool {
        (start > 0 && self.is_free(start - 1))
            || (start + n < self.units && self.is_free(start + n))
    }
}
