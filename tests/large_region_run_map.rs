//! `large-region`: `RunMap` against a naive model (P654 design section 5).
#![cfg(all(feature = "large-region", feature = "internals"))]

use proptest::prelude::*;
use sefer_alloc::alloc_core::RunMap;

const SLOTS: usize = 192;
const PAGE: usize = RunMap::PAGE_SLOTS;

/// One entry per slot: the start of the owning run, and the dirty flag.
struct Model {
    owner: [Option<usize>; SLOTS],
    dirty: [bool; SLOTS],
}

impl Model {
    fn new() -> Self {
        Self {
            owner: [None; SLOTS],
            dirty: [false; SLOTS],
        }
    }

    /// Shortest maximal free range that holds `len` off a boundary.
    fn best_fit(&self, len: usize) -> Option<(usize, usize)> {
        let mut found: Vec<(usize, usize)> = Vec::new();
        for from in 0..SLOTS {
            if self.owner[from].is_some() || (from > 0 && self.owner[from - 1].is_none()) {
                continue;
            }
            let free = self.owner[from..]
                .iter()
                .take_while(|o| o.is_none())
                .count();
            let start = from + usize::from(from.is_multiple_of(RunMap::BOUNDARY_SLOTS));
            if start + len <= from + free {
                found.push((free, start));
            }
        }
        found.into_iter().min().map(|(free, start)| (start, free))
    }

    fn run_len(&self, start: usize) -> Option<usize> {
        (start < SLOTS && self.owner[start] == Some(start))
            .then(|| self.owner.iter().filter(|&&o| o == Some(start)).count())
    }

    fn take(&mut self, start: usize, from: usize, to: usize) -> bool {
        let clean = !self.dirty[from..to].iter().any(|&d| d);
        for slot in from..to {
            assert_eq!(self.owner[slot], None, "two runs overlap at {slot}");
            self.owner[slot] = Some(start);
            self.dirty[slot] = true;
        }
        clean
    }

    fn runs(&self) -> Vec<usize> {
        (0..SLOTS).filter(|&s| self.owner[s] == Some(s)).collect()
    }
}

fn agree(map: &RunMap, model: &Model) {
    let free = model.owner.iter().filter(|o| o.is_none()).count();
    assert_eq!(map.free_slots(), free);
    for slot in 0..SLOTS {
        assert_eq!(map.is_start(slot), model.owner[slot] == Some(slot));
        assert_eq!(map.run_len(slot), model.run_len(slot), "slot {slot}");
    }
    let mut idle = 0;
    for page in 0..map.pages() {
        let range = page * PAGE..(page + 1) * PAGE;
        let live = model.owner[range.clone()].iter().any(Option::is_some);
        let dirty = model.dirty[range].iter().any(|&d| d);
        assert_eq!(map.page_live(page), live, "page {page}");
        assert_eq!(map.page_dirty(page), dirty, "page {page}");
        assert_eq!(map.page_purgeable(page), dirty && !live, "page {page}");
        idle += usize::from(dirty && !live);
    }
    assert_eq!(map.idle_pages(), idle);
    for len in [1, 2, 31, 32, 63, 64, 65, 100] {
        assert_eq!(map.best_fit(len), model.best_fit(len), "best fit of {len}");
    }
}

#[derive(Clone, Debug)]
enum Op {
    Take(usize),
    Free(usize),
    Grow(usize, usize),
    Shrink(usize, usize),
    Clean(usize),
}

fn op() -> impl Strategy<Value = Op> {
    prop_oneof![
        4 => (1..=70usize).prop_map(Op::Take),
        2 => any::<usize>().prop_map(Op::Free),
        1 => (any::<usize>(), 1..=40usize).prop_map(|(i, n)| Op::Grow(i, n)),
        1 => (any::<usize>(), 1..=40usize).prop_map(|(i, n)| Op::Shrink(i, n)),
        1 => (0..SLOTS / PAGE).prop_map(Op::Clean),
    ]
}

proptest! {
    #![proptest_config(ProptestConfig {
        cases: if cfg!(miri) { 4 } else { 64 },
        failure_persistence: None,
        ..ProptestConfig::default()
    })]

    /// Rejects: a free that returns one slot too few, an overlapping take,
    /// first fit or a last-address tie instead of best fit, a run length that
    /// ignores the next start, and page queries off by one page.
    #[test]
    fn behaves_like_the_naive_model(
        ops in prop::collection::vec(op(), 1..if cfg!(miri) { 12 } else { 60 }),
    ) {
        let mut map = RunMap::new();
        map.reset(SLOTS);
        let mut model = Model::new();
        for op in ops {
            let runs = model.runs();
            let pick = |i: usize| runs.get(i % runs.len().max(1)).copied();
            match op {
                Op::Take(len) => {
                    let found = map.best_fit(len);
                    prop_assert_eq!(found, model.best_fit(len));
                    if let Some((start, _)) = found {
                        let clean = model.take(start, start, start + len);
                        prop_assert_eq!(map.take(start, len), Some(clean));
                    }
                }
                Op::Free(i) => {
                    let Some(start) = pick(i) else { continue };
                    let len = model.run_len(start);
                    prop_assert_eq!(map.free(start), len);
                    model.owner[start..start + len.unwrap()].fill(None);
                    prop_assert_eq!(map.free(start), None);
                }
                Op::Grow(i, by) => {
                    let Some(start) = pick(i) else { continue };
                    let end = start + model.run_len(start).unwrap();
                    let fits = end + by <= SLOTS
                        && model.owner[end..end + by].iter().all(Option::is_none);
                    let want = fits.then(|| model.take(start, end, end + by));
                    prop_assert_eq!(map.grow(start, end - start + by), want);
                }
                Op::Shrink(i, by) => {
                    let Some(start) = pick(i) else { continue };
                    let len = model.run_len(start).unwrap();
                    let want = (by < len).then_some(by);
                    prop_assert_eq!(map.shrink(start, len.wrapping_sub(by)), want);
                    if let Some(by) = want {
                        model.owner[start + len - by..start + len].fill(None);
                    }
                }
                Op::Clean(page) => {
                    let range = page * PAGE..(page + 1) * PAGE;
                    let free = model.owner[range.clone()].iter().all(Option::is_none);
                    prop_assert_eq!(map.clean_page(page), free);
                    if free {
                        model.dirty[range].fill(false);
                    }
                }
            }
            agree(&map, &model);
        }
    }
}

fn map(slots: usize) -> RunMap {
    let mut map = RunMap::new();
    map.reset(slots);
    map
}

/// Rejects: the 4 MiB boundary rule removed, in `best_fit` or in `take`.
#[test]
fn no_run_starts_on_a_four_mib_boundary() {
    let mut map = map(192);
    assert_eq!(map.best_fit(1), Some((1, 192)));
    assert_eq!(map.take(0, 1), None);
    assert_eq!(map.take(64, 1), None);
    assert_eq!(map.take(1, 63), Some(true));
    // The free range starts on a boundary: the run starts one slot later.
    assert_eq!(map.best_fit(1), Some((65, 128)));
    // One slot short once the boundary slot is skipped.
    assert_eq!(map.best_fit(128), None);
    assert_eq!(map.best_fit(127), Some((65, 128)));
}

/// Rejects: a run length that runs on into the next run.
#[test]
fn length_ends_at_the_next_start_or_free_slot() {
    let mut map = map(192);
    assert_eq!(map.take(60, 8), Some(true));
    assert_eq!(map.take(68, 4), Some(true));
    assert_eq!(map.run_len(60), Some(8));
    assert_eq!(map.run_len(68), Some(4));
    assert_eq!(map.run_len(61), None);
}

/// Rejects: the start bit left set by `free`, and dirt lost or kept wrongly.
#[test]
fn a_second_free_is_refused_and_freed_slots_stay_dirty() {
    let mut map = map(128);
    assert_eq!(map.take(1, 40), Some(true));
    assert_eq!(map.free(1), Some(40));
    assert_eq!(map.free(1), None);
    assert_eq!(map.free_slots(), 128);
    assert_eq!(map.idle_pages(), 2);
    assert_eq!(map.take(1, 4), Some(false));
    assert!(!map.clean_page(0), "a live page must not turn clean");
    assert!(map.clean_page(1));
    assert_eq!(map.take(40, 4), Some(true));
}

/// Rejects: growth that skips the free test on the right neighbours.
#[test]
fn growth_never_enters_a_live_neighbour() {
    let mut map = map(128);
    assert_eq!(map.take(1, 4), Some(true));
    assert_eq!(map.take(8, 4), Some(true));
    assert_eq!(map.grow(1, 8), None);
    assert_eq!(map.run_len(1), Some(4));
    assert_eq!(map.grow(1, 7), Some(true));
    assert_eq!(map.run_len(8), Some(4));
    assert_eq!(map.grow(8, 121), None);
}

/// Rejects: a fixed storage too small for a 1 GiB region, and a slot past the
/// end accepted.
#[test]
fn the_largest_region_ends_at_its_last_slot() {
    let mut map = map(RunMap::MAX_SLOTS);
    let last = RunMap::MAX_SLOTS - 1;
    assert_eq!(map.pages(), 512);
    assert_eq!(map.take(1, last), Some(true));
    assert_eq!(map.run_len(1), Some(last));
    assert_eq!(map.best_fit(1), None);
    assert_eq!(map.take(last + 1, 1), None);
    assert_eq!(map.shrink(1, 1), Some(last - 1));
    assert_eq!(map.free_slots(), RunMap::MAX_SLOTS - 1);
}
