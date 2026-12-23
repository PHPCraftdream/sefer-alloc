//! [`RunMap`]: which 64 KiB slots of one region are taken. Safe and pure.

/// Storage words per bitmap.
const WORDS: usize = RunMap::MAX_SLOTS / 64;

/// The slot bitmaps of one region. A *run* is the slots of one block; a free
/// run is a maximal range of free slots, so neighbours merge by themselves.
///
/// Fixed storage of `3 * 2 KiB + 8` bytes for any region size up to 1 GiB, so
/// it needs no heap; all-zero bytes are a valid map of zero slots. A *page*
/// is 32 slots (2 MiB). No run starts on a multiple of 64 slots (4 MiB).
pub struct RunMap {
    /// Slot belongs to a live run.
    used: [u64; WORDS],
    /// Slot is the first of a live run.
    starts: [u64; WORDS],
    /// Slot was handed out since its page was last cleaned.
    dirty: [u64; WORDS],
    slots: u32,
    free: u32,
}

/// Bits `from..to` of word `word`, clipped to the word.
const fn mask(word: usize, from: usize, to: usize) -> u64 {
    let base = word * 64;
    let lo = from.saturating_sub(base);
    let hi = if to - base < 64 { to - base } else { 64 };
    (u64::MAX >> (64 - (hi - lo))) << lo
}

/// The word indices that bits `from..to` (`from < to`) touch.
const fn words(from: usize, to: usize) -> core::ops::Range<usize> {
    from / 64..(to - 1) / 64 + 1
}

fn get(bits: &[u64; WORDS], i: usize) -> bool {
    bits[i / 64] & (1 << (i % 64)) != 0
}

fn any(bits: &[u64; WORDS], from: usize, to: usize) -> bool {
    from < to && words(from, to).any(|w| bits[w] & mask(w, from, to) != 0)
}

fn set(bits: &mut [u64; WORDS], from: usize, to: usize) {
    if from < to {
        words(from, to).for_each(|w| bits[w] |= mask(w, from, to));
    }
}

fn clear(bits: &mut [u64; WORDS], from: usize, to: usize) {
    if from < to {
        words(from, to).for_each(|w| bits[w] &= !mask(w, from, to));
    }
}

impl RunMap {
    /// Bytes of one slot.
    pub const SLOT_BYTES: usize = 64 << 10;
    /// Slots of one 2 MiB page.
    pub const PAGE_SLOTS: usize = 32;
    /// No run starts on a multiple of this many slots (4 MiB).
    pub const BOUNDARY_SLOTS: usize = 64;
    /// Slots of the largest region (1 GiB).
    pub const MAX_SLOTS: usize = 16384;

    /// A map of zero slots.
    #[must_use]
    pub const fn new() -> Self {
        Self {
            used: [0; WORDS],
            starts: [0; WORDS],
            dirty: [0; WORDS],
            slots: 0,
            free: 0,
        }
    }

    /// Make this the map of a fresh region: all slots free and clean.
    /// `slots` is rounded down to a multiple of 64 and capped at
    /// [`MAX_SLOTS`](Self::MAX_SLOTS).
    pub fn reset(&mut self, slots: usize) {
        let slots = slots.min(Self::MAX_SLOTS) / 64 * 64;
        self.used = [0; WORDS];
        self.starts = [0; WORDS];
        self.dirty = [0; WORDS];
        self.slots = slots as u32;
        self.free = slots as u32;
    }

    /// Number of slots.
    #[must_use]
    pub fn slots(&self) -> usize {
        self.slots as usize
    }

    /// Number of free slots.
    #[must_use]
    pub fn free_slots(&self) -> usize {
        self.free as usize
    }

    /// First slot at or after `from` whose bit is set in `word(w)`; the slot
    /// count if there is none.
    fn next(&self, from: usize, word: impl Fn(usize) -> u64) -> usize {
        let slots = self.slots();
        let mut i = from;
        while i < slots {
            let bits = word(i / 64) & (u64::MAX << (i % 64));
            if bits != 0 {
                return (i / 64 * 64 + bits.trailing_zeros() as usize).min(slots);
            }
            i = (i / 64 + 1) * 64;
        }
        slots
    }

    /// Where to put a run of `len` slots: the shortest free run that holds it,
    /// the lowest address on a tie. Returns `(start, free run length)`; the
    /// length ranks the answers of several maps. Nothing is taken.
    #[must_use]
    pub fn best_fit(&self, len: usize) -> Option<(usize, usize)> {
        if len == 0 || len > self.free_slots() {
            return None;
        }
        let mut best: Option<(usize, usize)> = None;
        let mut i = 0;
        while i < self.slots() {
            let from = self.next(i, |w| !self.used[w]);
            if from >= self.slots() {
                break;
            }
            let to = self.next(from, |w| self.used[w]);
            i = to;
            let start = from + usize::from(from.is_multiple_of(Self::BOUNDARY_SLOTS));
            if start + len <= to && best.is_none_or(|(_, free)| to - from < free) {
                best = Some((start, to - from));
                // Nothing can be shorter.
                if to - from == len {
                    break;
                }
            }
        }
        best
    }

    /// Make `start..start + len` a live run and mark it dirty. `None`, with
    /// nothing changed, unless the slots exist, are free and `start` is off
    /// the 4 MiB boundaries. `Some(true)` if all of them were clean.
    pub fn take(&mut self, start: usize, len: usize) -> Option<bool> {
        if len == 0
            || start.is_multiple_of(Self::BOUNDARY_SLOTS)
            || start >= self.slots()
            || len > self.slots() - start
            || any(&self.used, start, start + len)
        {
            return None;
        }
        set(&mut self.starts, start, start + 1);
        Some(self.occupy(start, start + len))
    }

    fn occupy(&mut self, from: usize, to: usize) -> bool {
        let clean = !any(&self.dirty, from, to);
        set(&mut self.used, from, to);
        set(&mut self.dirty, from, to);
        self.free -= (to - from) as u32;
        clean
    }

    fn release(&mut self, from: usize, to: usize) {
        clear(&mut self.used, from, to);
        self.free += (to - from) as u32;
    }

    /// Whether a live run starts at `slot`.
    #[must_use]
    pub fn is_start(&self, slot: usize) -> bool {
        slot < self.slots() && get(&self.starts, slot)
    }

    /// Length of the live run at `start`, up to the next start or free slot;
    /// `None` if no run starts there.
    #[must_use]
    pub fn run_len(&self, start: usize) -> Option<usize> {
        if !self.is_start(start) {
            return None;
        }
        Some(self.next(start + 1, |w| self.starts[w] | !self.used[w]) - start)
    }

    /// Free the run at `start` and return its length; `None` if no run starts
    /// there (a second free). The slots stay dirty.
    pub fn free(&mut self, start: usize) -> Option<usize> {
        let len = self.run_len(start)?;
        clear(&mut self.starts, start, start + 1);
        self.release(start, start + len);
        Some(len)
    }

    /// Grow the run at `start` to `len` slots using its free right
    /// neighbours. `None`, with nothing changed, if there is no run, `len` is
    /// shorter than it or a needed slot is taken or missing. `Some(true)` if
    /// all added slots were clean.
    pub fn grow(&mut self, start: usize, len: usize) -> Option<bool> {
        let old = self.run_len(start)?;
        if len < old || len > self.slots() - start || any(&self.used, start + old, start + len) {
            return None;
        }
        Some(self.occupy(start + old, start + len))
    }

    /// Shrink the run at `start` to `len` slots and return the number of slots
    /// freed; `None` if there is no run or `len` is `0` or longer than it.
    pub fn shrink(&mut self, start: usize, len: usize) -> Option<usize> {
        let old = self.run_len(start)?;
        if len == 0 || len > old {
            return None;
        }
        self.release(start + len, start + old);
        Some(old - len)
    }

    /// Number of 2 MiB pages.
    #[must_use]
    pub fn pages(&self) -> usize {
        self.slots() / Self::PAGE_SLOTS
    }

    /// Bits of `page` within its word.
    fn page_of(bits: &[u64; WORDS], page: usize) -> u64 {
        (bits[page / 2] >> (page % 2 * Self::PAGE_SLOTS)) & u64::from(u32::MAX)
    }

    /// Whether a live run has a slot in `page`.
    #[must_use]
    pub fn page_live(&self, page: usize) -> bool {
        page < self.pages() && Self::page_of(&self.used, page) != 0
    }

    /// Whether `page` may hold resident memory.
    #[must_use]
    pub fn page_dirty(&self, page: usize) -> bool {
        page < self.pages() && Self::page_of(&self.dirty, page) != 0
    }

    /// Whether a purge of `page` may run and would return something.
    #[must_use]
    pub fn page_purgeable(&self, page: usize) -> bool {
        self.page_dirty(page) && !self.page_live(page)
    }

    /// Number of purgeable pages: the idle memory in 2 MiB units. Reads two
    /// words per 4 MiB of region.
    #[must_use]
    pub fn idle_pages(&self) -> usize {
        (0..self.pages())
            .filter(|&page| self.page_purgeable(page))
            .count()
    }

    /// Mark `page` clean, after the system confirmed the purge. Refused, and
    /// `false`, if the page has a live slot or does not exist.
    pub fn clean_page(&mut self, page: usize) -> bool {
        if page >= self.pages() || self.page_live(page) {
            return false;
        }
        let from = page * Self::PAGE_SLOTS;
        clear(&mut self.dirty, from, from + Self::PAGE_SLOTS);
        true
    }
}

impl Default for RunMap {
    fn default() -> Self {
        Self::new()
    }
}
