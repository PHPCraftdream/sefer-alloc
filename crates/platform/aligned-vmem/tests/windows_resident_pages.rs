//! `resident_pages` on 64-bit Windows (`K32QueryWorkingSetEx`).
#![cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(aligned_vmem_mock)
))]

use aligned_vmem::{mostly_resident, page_size, reserve_aligned, resident_pages, Reservation};

const MIB: usize = 1 << 20;
const SPAN: usize = 8 * MIB;

fn span() -> Reservation {
    reserve_aligned(SPAN, 1 << 16).expect("reserve")
}

/// Write one byte into pages `from..to`.
fn touch(r: &Reservation, from: usize, to: usize) {
    for i in from..to {
        // SAFETY: inside the committed span.
        unsafe { r.as_ptr().add(i * page_size()).write_volatile(1) };
    }
}

fn query(r: &Reservation, len: usize) -> (usize, usize) {
    resident_pages(r.as_ptr().addr(), len).expect("query")
}

/// Mutants: the query touches the pages; it counts committed pages.
#[test]
fn untouched_pages_are_absent_and_stay_absent() {
    let r = span();
    let pages = SPAN / page_size();
    assert_eq!(query(&r, SPAN), (0, pages));
    assert_eq!(query(&r, SPAN), (0, pages));
}

/// Mutants: only the first batch of 128 is asked or counted; a later batch
/// repeats the first one's addresses; `all` is a sample count.
/// Windows may bring in a few neighbours of a touched page (412 for 400 seen).
#[test]
fn touched_pages_are_counted_across_batches() {
    let r = span();
    let pages = SPAN / page_size();
    touch(&r, 100, 500);
    let (resident, all) = query(&r, SPAN);
    assert_eq!(all, pages);
    assert!((400..=432).contains(&resident), "{resident}");
    touch(&r, 0, pages / 2);
    let (resident, _) = query(&r, SPAN);
    assert!(
        (pages / 2..=pages / 2 + 32).contains(&resident),
        "{resident}"
    );
    touch(&r, 0, pages);
    assert_eq!(query(&r, SPAN), (pages, pages));
    // A length that is no page multiple counts its last page.
    assert_eq!(query(&r, page_size() + 1), (2, 2));
}

/// Mutants: a missing argument check; an unaligned address rounded silently.
#[test]
fn invalid_arguments_are_none() {
    let r = span();
    let addr = r.as_ptr().addr();
    assert_eq!(resident_pages(addr + 1, page_size()), None);
    assert_eq!(resident_pages(addr, 0), None);
    assert_eq!(resident_pages(addr, SPAN + 1), None);
    assert_eq!(resident_pages(usize::MAX - page_size() + 1, SPAN), None);
}

/// Mutants: the probe answers `true` alone (one page in every stride, or a
/// quarter of the range, reads as dense); the probe looks at the start only;
/// half resident reads as sparse.
#[test]
fn mostly_resident_agrees_with_the_full_count() {
    let pages = SPAN / page_size();
    let ask = |r: &Reservation| {
        let (resident, all) = query(r, SPAN);
        let answer = mostly_resident(r.as_ptr().addr(), SPAN).expect("query");
        assert_eq!(answer, resident * 2 >= all, "{resident} of {all}");
        answer
    };
    let r = span();
    assert!(!ask(&r), "untouched");
    for i in (0..pages).step_by(16) {
        touch(&r, i, i + 1);
    }
    assert!(!ask(&r), "one page in 16");
    let r = span();
    touch(&r, 0, pages * 3 / 8);
    assert!(!ask(&r), "three eighths");
    let r = span();
    touch(&r, pages / 2, pages);
    assert!(ask(&r), "the upper half");
    let r = span();
    for i in (0..pages).step_by(2) {
        touch(&r, i, i + 1);
    }
    assert!(ask(&r), "every second page");
    // Not above one call: counted in full.
    let r = span();
    touch(&r, 0, 64);
    let addr = r.as_ptr().addr();
    assert_eq!(mostly_resident(addr, 128 * page_size()), Some(true));
    assert_eq!(mostly_resident(addr + 1, page_size()), None);
    assert_eq!(mostly_resident(addr, 0), None);
    assert_eq!(mostly_resident(addr, SPAN + 1), None);
}

/// Mutant: on a span asked to use 64 KiB pages only the addressed 4 KiB of a
/// large page is counted wrongly (fewer than what was written).
#[cfg(feature = "windows-64k-pages")]
#[test]
fn a_span_on_64k_pages_reports_at_least_what_was_written() {
    let r = aligned_vmem::try_reserve_aligned_prefer_64k_pages(SPAN, 1 << 22).expect("reserve");
    let pages = SPAN / page_size();
    assert_eq!(query(&r, SPAN), (0, pages));
    let step = (1 << 16) / page_size();
    for i in (0..pages).step_by(step) {
        touch(&r, i, i + 1);
    }
    // Windows may map some of them with 4 KiB pages: between one page in
    // `step` and all.
    let (resident, all) = query(&r, SPAN);
    assert_eq!(all, pages);
    assert!(resident >= pages / step && resident <= pages, "{resident}");
}
