#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
use std::alloc::{GlobalAlloc, Layout};
#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
use std::hint::black_box;
#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
use std::time::Instant;

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
use sefer_alloc::alloc_core::policy::large_thp_runtime::{HugePagePolicyLoad, ThpPolicyRuntime};
#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
use sefer_alloc::{HugePagePolicy, LargeThpMode, SeferAlloc};

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
const SIZES: [usize; 2] = [1 << 20, 64 << 20];
#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
const POLICY_OPS: usize = 8;
#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
const FRESH_LOAD_OPS: usize = 10_000;
#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
static SEFER: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn fail(message: &str) -> ! {
    eprintln!("p367_huge_policy_cost_judge: {message}");
    std::process::exit(2)
}

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn policy(mode: &str) -> HugePagePolicy {
    match mode {
        "default" => HugePagePolicy::new(),
        "off" => HugePagePolicy::new().mode(LargeThpMode::Off),
        "always" => HugePagePolicy::new().mode(LargeThpMode::Always),
        _ => fail("policy arm must be default, off, or always"),
    }
}

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn valid_id(value: &str) -> bool {
    !value.is_empty()
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
}

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn allocator(arm: &str) -> &'static dyn GlobalAlloc {
    match arm {
        "sefer" => &SEFER,
        "mimalloc" => &MI,
        _ => fail("unknown allocator"),
    }
}

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn run_alloc(arm: &str, size: usize, path: &str, sample: u64, run_id: &str, attempt: &str) {
    let allocator_name = match (arm, path) {
        ("default" | "off" | "always", "fresh" | "hit") => "sefer",
        ("mimalloc", "reference") => "mimalloc",
        _ => fail("Sefer arms require fresh/hit; mimalloc requires reference"),
    };
    let ops = if size == 64 << 20 { 2 } else { 8 };
    if allocator_name == "sefer" && arm != "default" {
        SeferAlloc::set_huge_page_policy(policy(arm))
            .unwrap_or_else(|_| fail("setter rejected policy"));
    }
    let layout = Layout::from_size_align(size, 8).unwrap_or_else(|_| fail("invalid layout"));
    let mut blocks = Vec::with_capacity(ops);
    let mut checksum = 0_u64;

    if path == "hit" {
        let warm = unsafe { allocator(allocator_name).alloc(layout) };
        if warm.is_null() {
            fail("heap warmup allocation failed");
        }
        unsafe { allocator(allocator_name).dealloc(warm, layout) };
        for _ in 0..ops {
            let ptr = unsafe { allocator(allocator_name).alloc(layout) };
            if ptr.is_null() {
                fail("cache setup allocation failed");
            }
            blocks.push(ptr);
        }
        for ptr in blocks.drain(..) {
            unsafe { allocator(allocator_name).dealloc(ptr, layout) };
        }
    } else if allocator_name == "sefer" {
        SEFER.dbg_trim_current_thread();
    }

    let stats_before = if allocator_name == "sefer" {
        Some(SEFER.stats())
    } else {
        None
    };
    let hits_before = if allocator_name == "sefer" {
        Some(SEFER.dbg_current_p381_large_cache_hits())
    } else {
        None
    };
    let start = Instant::now();
    for i in 0..ops {
        let ptr = unsafe { allocator(allocator_name).alloc(black_box(layout)) };
        if ptr.is_null() {
            fail("timed allocation failed");
        }
        unsafe {
            *ptr = (i as u8).wrapping_add(17);
        }
        checksum = checksum
            .wrapping_add(u64::from(unsafe { *ptr }))
            .wrapping_add(i as u64);
        blocks.push(ptr);
    }
    let elapsed = start.elapsed().as_nanos();
    for ptr in blocks.drain(..) {
        unsafe { allocator(allocator_name).dealloc(ptr, layout) };
    }

    let (reserved_delta, hit_delta) = if allocator_name == "sefer" {
        let after = SEFER.stats();
        let hits_after = SEFER.dbg_current_p381_large_cache_hits();
        let before = stats_before.unwrap();
        let old_hits = hits_before.unwrap();
        if after.segments_reserved_total < before.segments_reserved_total || hits_after < old_hits {
            fail("activation counter underflow");
        }
        (
            after.segments_reserved_total - before.segments_reserved_total,
            hits_after - old_hits,
        )
    } else {
        (0, 0)
    };
    let activation_ok = match (allocator_name, path) {
        ("sefer", "fresh") => reserved_delta > 0 && hit_delta == 0,
        ("sefer", "hit") => reserved_delta == 0 && hit_delta == ops as u64,
        ("mimalloc", "reference") => true,
        _ => false,
    };
    if checksum == 0 || !activation_ok {
        fail("checksum or activation oracle failed");
    }
    let ns_per_op = elapsed as f64 / ops as f64;
    if !ns_per_op.is_finite() || ns_per_op <= 0.0 {
        fail("non-finite/zero timing");
    }
    let activation_reserved = if allocator_name == "sefer" {
        reserved_delta.to_string()
    } else {
        "null".to_owned()
    };
    let activation_hits = if allocator_name == "sefer" {
        hit_delta.to_string()
    } else {
        "null".to_owned()
    };
    let policy_snapshot = if allocator_name == "sefer" {
        Some(SeferAlloc::huge_page_policy())
    } else {
        None
    };
    let configuration = if let Some(snapshot) = policy_snapshot {
        format!(
            "{{\"version\":{},\"mode\":\"{}\",\"published\":{},\"profile\":\"release\"}}",
            snapshot.version(),
            format!("{:?}", snapshot.policy().mode_value()).to_lowercase(),
            snapshot.version() > 0
        )
    } else {
        "{\"allocator\":\"mimalloc\",\"sefer_activation\":false}".to_owned()
    };
    println!(
        "{{\"schema\":1,\"run_id\":\"{run_id}\",\"run_attempt\":\"{attempt}\",\"sample\":{sample},\"scenario\":\"alloc\",\"arm\":\"{arm}\",\"size_bytes\":{size},\"path\":\"{path}\",\"ops\":{ops},\"elapsed_ns\":{elapsed},\"ns_per_op\":{ns_per_op},\"checksum\":{checksum},\"validation\":true,\"host\":{{\"os\":\"linux\",\"arch\":\"x86_64\"}},\"configuration\":{configuration},\"activation\":{{\"segments_reserved_delta\":{activation_reserved},\"large_cache_hits_delta\":{activation_hits}}}}}"
    );
}

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn run_fresh_load(arm: &str, sample: u64, run_id: &str, attempt: &str) {
    if !matches!(arm, "fresh_load" | "control") {
        fail("fresh_load scenario arm must be fresh_load or control");
    }
    SeferAlloc::set_huge_page_policy(HugePagePolicy::new().mode(LargeThpMode::Always))
        .unwrap_or_else(|_| fail("fresh_load setup publication failed"));
    let published = SeferAlloc::huge_page_policy();
    if published.version() != 1 || published.policy().mode_value() != LargeThpMode::Always {
        fail("fresh_load preflight publication mismatch");
    }
    let expected = 2_u64;
    let mut checksum = 0_u64;
    let start = Instant::now();
    if arm == "fresh_load" {
        for _ in 0..FRESH_LOAD_OPS {
            match ThpPolicyRuntime::fresh_load() {
                HugePagePolicyLoad::Runtime(tuple, 1) if tuple.mode == LargeThpMode::Always => {
                    checksum = checksum.wrapping_add(1 + 1);
                }
                _ => fail("fresh_load did not return Runtime(Always, version=1)"),
            }
        }
    } else {
        for _ in 0..FRESH_LOAD_OPS {
            checksum = checksum.wrapping_add(black_box(expected));
        }
    }
    let elapsed = start.elapsed().as_nanos();
    if checksum != FRESH_LOAD_OPS as u64 * expected {
        fail("fresh_load checksum mismatch");
    }
    let ns_per_op = elapsed as f64 / FRESH_LOAD_OPS as f64;
    if !ns_per_op.is_finite() || ns_per_op <= 0.0 {
        fail("non-finite/zero timing");
    }
    println!(
        "{{\"schema\":1,\"run_id\":\"{run_id}\",\"run_attempt\":\"{attempt}\",\"sample\":{sample},\"scenario\":\"fresh_load\",\"arm\":\"{arm}\",\"size_bytes\":0,\"path\":\"published_always\",\"ops\":{FRESH_LOAD_OPS},\"elapsed_ns\":{elapsed},\"ns_per_op\":{ns_per_op},\"checksum\":{checksum},\"validation\":true,\"host\":{{\"os\":\"linux\",\"arch\":\"x86_64\"}},\"configuration\":{{\"version\":1,\"mode\":\"always\",\"published\":true,\"profile\":\"release\"}},\"activation\":{{\"segments_reserved_delta\":null,\"large_cache_hits_delta\":null}}}}"
    );
}

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn run_policy(which: &str, arm: &str, sample: u64, run_id: &str, attempt: &str) {
    if !matches!(arm, "default" | "off" | "always") {
        fail("public API arm must be default, off, or always");
    }
    let value = policy(arm);
    if which == "getter" && arm != "default" {
        SeferAlloc::set_huge_page_policy(value)
            .unwrap_or_else(|_| fail("getter setup publication failed"));
    }
    let expected_mode = match arm {
        "default" => LargeThpMode::Always,
        "off" => LargeThpMode::Off,
        "always" => LargeThpMode::Always,
        _ => unreachable!(),
    };
    let prior_version = SeferAlloc::huge_page_policy().version();
    let mut checksum = 0_u64;
    let start = Instant::now();
    if which == "setter" {
        for _ in 0..POLICY_OPS {
            checksum =
                SeferAlloc::set_huge_page_policy(value).unwrap_or_else(|_| fail("setter failed"));
        }
    } else if which == "tuple_getter" {
        for _ in 0..POLICY_OPS {
            let tuple = sefer_alloc::alloc_core::AllocCore::dbg_thp_tuple();
            checksum = checksum.wrapping_add(u64::from(tuple.mode == expected_mode));
        }
    } else {
        for _ in 0..POLICY_OPS {
            let snapshot = SeferAlloc::huge_page_policy();
            checksum = checksum.wrapping_add(u64::from(snapshot.version() == prior_version));
        }
    }
    let elapsed = start.elapsed().as_nanos();
    let snapshot = SeferAlloc::huge_page_policy();
    let valid = if which == "setter" {
        prior_version.checked_add(POLICY_OPS as u64) == Some(snapshot.version())
            && checksum == snapshot.version()
            && snapshot.policy().mode_value() == expected_mode
    } else if which == "tuple_getter" {
        checksum == POLICY_OPS as u64
            && snapshot.version() == 0
            && snapshot.policy().mode_value() == LargeThpMode::Always
            && sefer_alloc::alloc_core::AllocCore::dbg_thp_tuple().mode == LargeThpMode::Always
    } else {
        snapshot.version() == prior_version
            && snapshot.policy().mode_value() == expected_mode
            && checksum == POLICY_OPS as u64
    };
    if !valid {
        fail("public API post-timer validation failed");
    }
    let ns_per_op = elapsed as f64 / POLICY_OPS as f64;
    if !ns_per_op.is_finite() || ns_per_op <= 0.0 {
        fail("non-finite/zero timing");
    }
    let tuple_config = if which == "tuple_getter" {
        let tuple = sefer_alloc::alloc_core::AllocCore::dbg_thp_tuple();
        format!("{{\"control\":\"AllocCore::dbg_thp_tuple/ThpRuntime::current\",\"mode\":\"{}\",\"runtime_version\":0,\"first_config\":\"default\"}}", format!("{:?}", tuple.mode).to_lowercase())
    } else {
        let config_mode = format!("{:?}", snapshot.policy().mode_value()).to_lowercase();
        format!(
            "{{\"version\":{},\"mode\":\"{}\",\"published\":{},\"profile\":\"release\"}}",
            snapshot.version(),
            config_mode,
            snapshot.version() > 0
        )
    };
    let configuration = tuple_config;
    println!(
        "{{\"schema\":1,\"run_id\":\"{run_id}\",\"run_attempt\":\"{attempt}\",\"sample\":{sample},\"scenario\":\"{which}\",\"arm\":\"{arm}\",\"size_bytes\":0,\"path\":\"public_api\",\"ops\":{POLICY_OPS},\"elapsed_ns\":{elapsed},\"ns_per_op\":{ns_per_op},\"checksum\":{checksum},\"validation\":true,\"host\":{{\"os\":\"linux\",\"arch\":\"x86_64\"}},\"configuration\":{configuration},\"activation\":{{\"segments_reserved_delta\":null,\"large_cache_hits_delta\":null}}}}",
    );
}

#[cfg(all(
    not(feature = "numa-aware"),
    target_os = "linux",
    target_arch = "x86_64"
))]
fn main() {
    let mut args = std::env::args().skip(1);
    let scenario = args.next().unwrap_or_else(|| fail("scenario required"));
    let arm = args.next().unwrap_or_else(|| fail("arm required"));
    let size = args
        .next()
        .and_then(|v| v.parse::<usize>().ok())
        .unwrap_or_else(|| fail("size required"));
    let path = args.next().unwrap_or_else(|| fail("path required"));
    let sample = args
        .next()
        .and_then(|v| v.parse::<u64>().ok())
        .filter(|n| *n > 0)
        .unwrap_or_else(|| fail("positive sample required"));
    let run_id = args.next().unwrap_or_else(|| fail("run_id required"));
    let attempt = args.next().unwrap_or_else(|| fail("run_attempt required"));
    if args.next().is_some() || !valid_id(&run_id) || !valid_id(&attempt) {
        fail("invalid identifiers or extra arguments");
    }
    match scenario.as_str() {
        "alloc" => {
            if !SIZES.contains(&size) {
                fail("size must be 1 MiB or 64 MiB");
            }
            run_alloc(&arm, size, &path, sample, &run_id, &attempt);
        }
        "fresh_load" => {
            if arm != "fresh_load" && arm != "control" {
                fail("fresh_load requires fresh_load/control arm");
            }
            if size != 0 || path != "published_always" {
                fail("fresh_load requires size 0 and published_always path");
            }
            run_fresh_load(&arm, sample, &run_id, &attempt);
        }
        "tuple_getter" => {
            if arm != "default" || size != 0 || path != "public_api" {
                fail("tuple getter requires default arm, size 0 and public_api path");
            }
            run_policy(&scenario, &arm, sample, &run_id, &attempt);
        }
        "setter" | "getter" => {
            if size != 0 || path != "public_api" {
                fail("public API requires size 0 and public_api path");
            }
            run_policy(&scenario, &arm, sample, &run_id, &attempt);
        }
        _ => fail("scenario must be alloc, setter, getter, fresh_load, or tuple_getter"),
    }
}

#[cfg(any(
    feature = "numa-aware",
    not(all(target_os = "linux", target_arch = "x86_64"))
))]
fn main() {
    eprintln!("P367 requires Linux x86_64; refusing before measurement work");
    std::process::exit(2);
}
