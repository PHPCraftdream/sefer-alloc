//! `large-region` under an address-space limit (audit O-6): a mapping the
//! system refuses must not fail the request, and a smaller configured region is
//! still served. `setrlimit` binds the whole process, so every case runs in a
//! child of this program.
#![cfg(all(
    feature = "large-region",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened"),
    not(feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64",
    not(miri)
))]

use std::process::Command;

use sefer_alloc::{
    AllocCore, CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode,
};

const MIB: usize = 1 << 20;
const CHILD: &str = "SEFER_LARGE_REGION_ADDRESS_LIMIT_CHILD";
const RLIMIT_AS: i32 = 9;
/// Less than one default region mapping (256 MiB), more than a 64 MiB one.
const HEADROOM: usize = 128 * MIB;

#[repr(C)]
struct Rlimit(u64, u64);

extern "C" {
    fn getrlimit(resource: i32, limit: *mut Rlimit) -> i32;
    fn setrlimit(resource: i32, limit: *const Rlimit) -> i32;
}

fn layout() -> core::alloc::Layout {
    core::alloc::Layout::from_size_align(MIB + MIB / 4, 16).expect("run layout")
}

fn policy() -> LargeRegionConfig {
    LargeRegionConfig::new().mode(LargeRegionMode::Always)
}

fn address_space_bytes() -> usize {
    let status = std::fs::read_to_string("/proc/self/status").expect("status");
    let line = status
        .lines()
        .find_map(|l| l.strip_prefix("VmSize:"))
        .expect("VmSize");
    let kb: usize = line
        .split_whitespace()
        .next()
        .expect("value")
        .parse()
        .expect("number");
    kb * 1024
}

fn limit_address_space() {
    let cur = (address_space_bytes() + HEADROOM) as u64;
    let mut limit = Rlimit(0, 0);
    // SAFETY: valid out-pointer.
    assert_eq!(unsafe { getrlimit(RLIMIT_AS, &mut limit) }, 0);
    limit.0 = cur;
    // SAFETY: lowers only the soft limit of this process.
    assert_eq!(unsafe { setrlimit(RLIMIT_AS, &limit) }, 0);
}

/// Four live 1.25 MiB blocks under the limit; returns the runs carved from a region.
fn serve_under_limit(region: LargeRegionConfig) -> u64 {
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).large_region(region);
    let mut core = AllocCore::new_with_config(config).expect("primordial");
    limit_address_space();
    let blocks: Vec<*mut u8> = (0..4)
        .map(|_| {
            let p = core.alloc(layout());
            assert!(!p.is_null(), "the request must be served under the limit");
            // SAFETY: a live block of this size.
            unsafe { p.write_bytes(1, layout().size()) };
            p
        })
        .collect();
    let carved = core.dbg_large_region().runs_carved;
    for p in blocks {
        // SAFETY: a live block of this core with `layout()`.
        unsafe { core.dealloc(p, layout()) };
    }
    carved
}

fn in_child(name: &str, body: fn()) {
    if std::env::var_os(CHILD).is_some_and(|marker| marker == name) {
        body();
        return;
    }
    let out = Command::new(std::env::current_exe().expect("test program"))
        .args(["--exact", name])
        .env(CHILD, name)
        .output()
        .expect("child");
    let ok = out.status.success() && String::from_utf8_lossy(&out.stdout).contains("1 passed");
    assert!(ok, "{out:?}");
}

#[test]
fn a_refused_region_mapping_falls_back_to_own_mappings() {
    in_child(
        "a_refused_region_mapping_falls_back_to_own_mappings",
        || assert_eq!(serve_under_limit(policy()), 0),
    );
}

#[test]
fn a_smaller_region_size_is_served_under_the_same_limit() {
    in_child(
        "a_smaller_region_size_is_served_under_the_same_limit",
        || assert_eq!(serve_under_limit(policy().region_bytes(64 * MIB)), 4),
    );
}
