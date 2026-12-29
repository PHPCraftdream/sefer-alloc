//! The README example as a real test, and the README text checked against it.
#![allow(deprecated)]

use sefer_concurrent::EpochRegion;

#[test]
fn readme_quick_start() {
    let region = EpochRegion::with_capacity(1); // fixed: it never grows
    let handle = region.insert(42_u64).expect("one free slot");
    assert_eq!(region.get_with(handle, |v| *v), Some(42));
    assert!(region.remove(handle));
    assert_eq!(region.get_cloned(handle), None);
}

/// Rejects: a README example that differs from the test above.
#[test]
fn readme_shows_the_tested_code() {
    let code = |text: &str, from: &str| -> Vec<String> {
        text.lines()
            .map(str::trim)
            .skip_while(|line| !line.contains(from))
            .take(5)
            .map(str::to_owned)
            .collect()
    };
    let start = "let region = EpochRegion::with_capacity(1);";
    let tested = code(include_str!("readme_examples.rs"), start);
    assert_eq!(tested.len(), 5);
    assert_eq!(code(include_str!("../README.md"), start), tested);
}

#[test]
fn default_region_has_no_slots() {
    assert_eq!(EpochRegion::default().insert(7_u64), Err(7));
}
