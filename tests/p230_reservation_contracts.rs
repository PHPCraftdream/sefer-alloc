#![cfg(feature = "alloc-core")]

#[cfg(not(feature = "numa-aware"))]
use sefer_platform::os::release_segment;
use sefer_platform::os::{Segment, SEGMENT, SEGMENTS_RESERVE_FAILED_TOTAL};
use std::sync::atomic::Ordering;

#[test]
fn reserve_rejects_huge_requests_without_counting_os_failures() {
    let before = SEGMENTS_RESERVE_FAILED_TOTAL.load(Ordering::Relaxed);
    assert!(Segment::reserve(usize::MAX).is_none());
    // Largest multiple of SEGMENT: rounding succeeds, then vmem rejects the
    // impossible reservation length as an invalid argument.
    let max_segment_multiple = usize::MAX - (SEGMENT - 1);
    assert!(Segment::reserve(max_segment_multiple).is_none());
    assert_eq!(
        SEGMENTS_RESERVE_FAILED_TOTAL.load(Ordering::Relaxed),
        before,
        "invalid reservation lengths must not be counted as OS reservation failures"
    );

    #[cfg(not(feature = "numa-aware"))]
    biased_reservation_contracts();
}

#[cfg(not(feature = "numa-aware"))]
fn biased_reservation_contracts() {
    let page = aligned_vmem::page_size();
    let useful = page * 4;
    let committed = page;
    let metadata = page;
    let invalid = [
        (useful, committed, 0, metadata),
        (useful, committed, page + 1, metadata),
        (useful, committed, page / 2, metadata),
        (useful, committed, page, metadata + 1),
        (useful, committed + 1, page, metadata),
        (useful, useful + page, page, metadata),
    ];

    let before = SEGMENTS_RESERVE_FAILED_TOTAL.load(Ordering::Relaxed);
    for (useful, committed, align, metadata) in invalid {
        assert!(
            Segment::reserve_biased(useful, committed, align, metadata).is_none(),
            "invalid tuple must be rejected: useful={useful}, committed={committed}, align={align}, metadata={metadata}"
        );
    }
    assert_eq!(
        SEGMENTS_RESERVE_FAILED_TOTAL.load(Ordering::Relaxed),
        before,
        "argument rejection must not be counted as an OS reservation failure"
    );

    let align = SEGMENT * 2;
    let metadata = page;
    let useful = page * 4;
    let committed = page * 2;
    let (root, token, len) = Segment::reserve_biased(useful, committed, align, metadata)
        .expect("valid OS reservation must succeed");

    assert_eq!(
        (root.addr() + metadata) % align,
        0,
        "payload aligned to align"
    );
    assert_eq!(root.addr() % page, 0, "root page-aligned");
    // SAFETY: `token` is the raw reservation base returned by `reserve_biased`,
    // paired with its exact full reservation length (release_segment contract).
    unsafe { release_segment(token.as_ptr(), len) };
}
