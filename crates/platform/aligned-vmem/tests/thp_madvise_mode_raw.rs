//! `thp_madvise_mode` reads the mode without `std::fs`, so that it cannot
//! allocate on an allocator path. The absence of an allocation is not
//! observable for this short path, hence the source check.

const SOURCE: &str = include_str!("../src/api/residency/thp_madvise_mode.rs");

#[test]
fn source_does_not_use_std_io() {
    assert!(!SOURCE.contains("std::fs"));
    assert!(!SOURCE.contains("std::io"));
}

#[test]
fn answer_matches_the_sysfs_file() {
    let expected = cfg!(all(target_os = "linux", not(miri)))
        && std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled")
            .is_ok_and(|s| s.contains("[madvise]"));
    assert_eq!(aligned_vmem::thp_madvise_mode(), expected);
}
