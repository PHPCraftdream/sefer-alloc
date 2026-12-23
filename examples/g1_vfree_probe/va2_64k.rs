//! P644 S0 (measurement only): 4 MiB-aligned reserve+commit by
//! `VirtualAlloc2` with `MEM_64K_PAGES` against today's plain path.
//!
//! Documented rules of the flag (Microsoft Learn, `VirtualAlloc2`):
//! - a HINT to map with 64K pages (64 KiB, virtually and physically contiguous
//!   and aligned), "if possible"; memory is pageable and allocated on demand;
//! - if physical memory is too fragmented, all or part may be mapped with
//!   non-contiguous small pages (only the NONPAGED attribute makes it fail);
//! - `Size` and `BaseAddress` must be multiples of 64K (`BaseAddress` may be NULL);
//! - a non-NULL `BaseAddress` needs all-zero `MEM_ADDRESS_REQUIREMENTS`;
//! - the value is `MEM_LARGE_PAGES | MEM_PHYSICAL`; no privilege, OS build,
//!   fault granularity or partial-decommit rule is documented for it.
//!
//! Output: JSON lines on stdout. This process never enables a privilege.

use std::time::Instant;

const MEM_COMMIT: u32 = 0x1000;
const MEM_RESERVE: u32 = 0x2000;
const MEM_DECOMMIT: u32 = 0x4000;
const MEM_RELEASE: u32 = 0x8000;
const MEM_RESET: u32 = 0x80000;
const MEM_64K_PAGES: u32 = 0x2040_0000;
const PAGE_READWRITE: u32 = 0x04;
const PAGE: usize = 4096;
const BIG: usize = 64 << 10;
const ALIGN: usize = 4 << 20;
const MIB: usize = 1 << 20;

#[link(name = "kernel32")]
extern "system" {
    fn VirtualAlloc(addr: *mut u8, size: usize, kind: u32, protect: u32) -> *mut u8;
    fn VirtualFree(addr: *mut u8, size: usize, kind: u32) -> i32;
    fn GetModuleHandleA(name: *const u8) -> *mut u8;
    fn GetProcAddress(module: *mut u8, name: *const u8) -> *mut u8;
    fn GetLastError() -> u32;
    fn VirtualQuery(addr: *const u8, info: *mut MemoryInfo, len: usize) -> usize;
    fn GetCurrentProcess() -> *mut u8;
    fn K32GetProcessMemoryInfo(process: *mut u8, counters: *mut Counters, cb: u32) -> i32;
}

#[repr(C)]
#[derive(Default, Clone, Copy)]
struct Counters {
    cb: u32,
    page_fault_count: u32,
    peak_working_set: usize,
    working_set: usize,
    quota_peak_paged: usize,
    quota_paged: usize,
    quota_peak_non_paged: usize,
    quota_non_paged: usize,
    pagefile: usize,
    peak_pagefile: usize,
}

/// `MEMORY_BASIC_INFORMATION` (64-bit layout).
#[repr(C)]
#[derive(Default)]
struct MemoryInfo {
    base: usize,
    allocation_base: usize,
    allocation_protect: u32,
    partition: u32,
    region_size: usize,
    state: u32,
    protect: u32,
    kind: u32,
}

/// Is the page at `addr` committed (so that reading it cannot fault)?
fn committed(addr: *const u8) -> bool {
    let mut info = MemoryInfo::default();
    let len = core::mem::size_of::<MemoryInfo>();
    // SAFETY: `info` is writable for `len` bytes; `addr` is only queried.
    let n = unsafe { VirtualQuery(addr, &mut info, len) };
    n != 0 && info.state == MEM_COMMIT
}

#[repr(C)]
struct AddressRequirements {
    lowest: *mut u8,
    highest: *mut u8,
    alignment: usize,
}
#[repr(C)]
struct ExtendedParameter {
    kind: u64,
    pointer: *mut AddressRequirements,
}
type VirtualAlloc2Fn = unsafe extern "system" fn(
    *mut u8,
    *mut u8,
    usize,
    u32,
    u32,
    *mut ExtendedParameter,
    u32,
) -> *mut u8;

fn counters() -> Counters {
    let mut c = Counters::default();
    let cb = core::mem::size_of::<Counters>() as u32;
    // SAFETY: `c` is a writable PROCESS_MEMORY_COUNTERS of `cb` bytes.
    let ok = unsafe { K32GetProcessMemoryInfo(GetCurrentProcess(), &mut c, cb) };
    assert!(ok != 0, "GetProcessMemoryInfo");
    c
}

fn last_error() -> u32 {
    // SAFETY: reads the calling thread's last-error value.
    unsafe { GetLastError() }
}

fn resolve() -> Option<VirtualAlloc2Fn> {
    // SAFETY: NUL-terminated names; NULL results are checked; the symbol has
    // the documented `VirtualAlloc2` signature.
    unsafe {
        let m = GetModuleHandleA(c"kernelbase.dll".as_ptr().cast());
        if m.is_null() {
            return None;
        }
        let p = GetProcAddress(m, c"VirtualAlloc2".as_ptr().cast());
        (!p.is_null()).then(|| core::mem::transmute::<*mut u8, VirtualAlloc2Fn>(p))
    }
}

#[derive(Clone, Copy)]
enum Mode {
    /// Over-reserve, release, reserve+commit at the aligned address.
    Plain,
    Va2,
    Va2Big,
}

impl Mode {
    fn name(self) -> &'static str {
        match self {
            Mode::Plain => "plain",
            Mode::Va2 => "va2_4k",
            Mode::Va2Big => "va2_64k",
        }
    }
}

/// 4 MiB-aligned committed region, or the `GetLastError` value.
fn alloc(mode: Mode, va2: Option<VirtualAlloc2Fn>, size: usize) -> Result<*mut u8, u32> {
    if let Mode::Plain = mode {
        for _ in 0..64 {
            // SAFETY: reserve-only probe, released before the re-reserve; NULL
            // and release results are checked.
            unsafe {
                let r = VirtualAlloc(
                    core::ptr::null_mut(),
                    size + ALIGN,
                    MEM_RESERVE,
                    PAGE_READWRITE,
                );
                if r.is_null() {
                    return Err(last_error());
                }
                let w = r.add(r.align_offset(ALIGN));
                assert!(VirtualFree(r, 0, MEM_RELEASE) != 0);
                let p = VirtualAlloc(w, size, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
                if !p.is_null() {
                    return Ok(p);
                }
            }
        }
        return Err(last_error());
    }
    let mut req = AddressRequirements {
        lowest: core::ptr::null_mut(),
        highest: core::ptr::null_mut(),
        alignment: ALIGN,
    };
    // Type 1 = MemExtendedParameterAddressRequirements.
    let mut param = ExtendedParameter {
        kind: 1,
        pointer: &mut req,
    };
    let big = if let Mode::Va2Big = mode {
        MEM_64K_PAGES
    } else {
        0
    };
    let f = va2.expect("caller skips va2 modes when absent");
    // SAFETY: one valid extended parameter; `size` is a multiple of 64 KiB.
    let p = unsafe {
        f(
            core::ptr::null_mut(),
            core::ptr::null_mut(),
            size,
            MEM_RESERVE | MEM_COMMIT | big,
            PAGE_READWRITE,
            &mut param,
            1,
        )
    };
    if p.is_null() {
        Err(last_error())
    } else {
        assert!(
            (p as usize).is_multiple_of(ALIGN),
            "VirtualAlloc2 alignment"
        );
        Ok(p)
    }
}

fn release(p: *mut u8) {
    // SAFETY: `p` is the base of a region returned by `alloc`.
    assert!(unsafe { VirtualFree(p, 0, MEM_RELEASE) } != 0);
}

/// Writes one byte at `0, stride, 2 * stride, ..` below `size`.
fn touch(p: *mut u8, size: usize, stride: usize) {
    for o in (0..size).step_by(stride) {
        // SAFETY: `o < size` inside a committed read-write region.
        unsafe { p.add(o).write_volatile(1) };
    }
}

struct Sample {
    mode: Mode,
    size: usize,
    rep: usize,
    alloc_ns: u128,
    touch_ns: u128,
    faults: u32,
    release_ns: u128,
}

fn timed(mode: Mode, va2: Option<VirtualAlloc2Fn>, size: usize, rep: usize) -> Option<Sample> {
    let t = Instant::now();
    let p = alloc(mode, va2, size).ok()?;
    let alloc_ns = t.elapsed().as_nanos();
    let before = counters().page_fault_count;
    let t = Instant::now();
    touch(p, size, PAGE);
    let touch_ns = t.elapsed().as_nanos();
    let faults = counters().page_fault_count.wrapping_sub(before);
    let t = Instant::now();
    release(p);
    Some(Sample {
        mode,
        size,
        rep,
        alloc_ns,
        touch_ns,
        faults,
        release_ns: t.elapsed().as_nanos(),
    })
}

/// Partial decommit / recommit / reset inside a touched 4 MiB region.
fn semantics(mode: Mode, va2: Option<VirtualAlloc2Fn>) {
    let Ok(p) = alloc(mode, va2, ALIGN) else {
        return;
    };
    for (op, offset, len) in [
        ("decommit", BIG + PAGE, PAGE),
        ("decommit", 4 * BIG, BIG),
        ("reset", 8 * BIG + PAGE, PAGE),
    ] {
        touch(p, ALIGN, PAGE);
        let ws = counters().working_set as isize;
        // SAFETY: `offset + len < ALIGN`: inside the committed region.
        let (ok, error) = unsafe {
            let at = p.add(offset);
            let ok = if op == "decommit" {
                VirtualFree(at, len, MEM_DECOMMIT) != 0
            } else {
                !VirtualAlloc(at, len, MEM_RESET, PAGE_READWRITE).is_null()
            };
            (ok, if ok { 0 } else { last_error() })
        };
        let ws_delta = counters().working_set as isize - ws;
        // A decommit wider than asked would take the neighbours with it.
        let neighbours_kept = [offset - PAGE, offset + len].into_iter().all(|o| {
            // SAFETY: `o < ALIGN`, and the page is read only if committed.
            let at = unsafe { p.add(o) };
            // SAFETY: a committed, readable page of this region.
            committed(at) && unsafe { at.read_volatile() } == 1
        });
        let (mut recommit_ok, mut zero) = (false, false);
        if ok && op == "decommit" {
            // SAFETY: recommit of the range just decommitted, then read it.
            unsafe {
                let at = p.add(offset);
                recommit_ok = !VirtualAlloc(at, len, MEM_COMMIT, PAGE_READWRITE).is_null();
                zero = recommit_ok && at.read_volatile() == 0;
            }
        }
        println!(
            "{{\"kind\":\"semantics\",\"mode\":\"{}\",\"op\":\"{op}\",\"offset\":{offset},\"len\":{len},\"ok\":{ok},\"error\":{error},\"neighbours_kept\":{neighbours_kept},\"recommit_ok\":{recommit_ok},\"reads_zero\":{zero},\"working_set_delta\":{ws_delta}}}",
            mode.name()
        );
    }
    release(p);
}

/// Touches one 4 KiB page in every 64 KiB of 64 MiB.
fn sparse(mode: Mode, va2: Option<VirtualAlloc2Fn>, rep: usize) {
    let size = 64 * MIB;
    let c0 = counters();
    let Ok(p) = alloc(mode, va2, size) else {
        return;
    };
    let c1 = counters();
    touch(p, size, BIG);
    let c2 = counters();
    release(p);
    println!(
        "{{\"kind\":\"sparse\",\"mode\":\"{}\",\"rep\":{rep},\"region_bytes\":{size},\"touched_pages\":{},\"commit_delta\":{},\"working_set_delta\":{},\"faults\":{}}}",
        mode.name(),
        size / BIG,
        c1.pagefile as isize - c0.pagefile as isize,
        c2.working_set as isize - c1.working_set as isize,
        c2.page_fault_count.wrapping_sub(c1.page_fault_count)
    );
}

/// One 64 MiB region of `mode`, every 4 KiB page touched once, for a caller
/// that counts ETW fault events inside the printed address range.
pub fn touch_once(mode: &str) {
    let m = [Mode::Plain, Mode::Va2, Mode::Va2Big]
        .into_iter()
        .find(|m| m.name() == mode)
        .expect("mode: plain | va2_4k | va2_64k");
    let size = 64 * MIB;
    let va2 = resolve();
    if va2.is_none() && !matches!(m, Mode::Plain) {
        println!("{{\"mode\":\"{mode}\",\"ok\":false,\"error\":0}}");
        return;
    }
    match alloc(m, va2, size) {
        Err(e) => println!("{{\"mode\":\"{mode}\",\"ok\":false,\"error\":{e}}}"),
        Ok(p) => {
            let before = counters().page_fault_count;
            touch(p, size, PAGE);
            let faults = counters().page_fault_count.wrapping_sub(before);
            println!(
                "{{\"mode\":\"{mode}\",\"ok\":true,\"pid\":{},\"base\":{},\"size\":{size},\"page_fault_count\":{faults}}}",
                std::process::id(),
                p as usize
            );
            release(p);
        }
    }
}

pub fn run(reps: usize) {
    let va2 = resolve();
    println!(
        "{{\"kind\":\"support\",\"virtual_alloc2\":{}}}",
        va2.is_some()
    );
    let mut modes = vec![Mode::Plain];
    if va2.is_some() {
        modes.extend([Mode::Va2, Mode::Va2Big]);
    }
    modes.retain(|&m| match alloc(m, va2, ALIGN) {
        Ok(p) => {
            release(p);
            println!(
                "{{\"kind\":\"alloc_check\",\"mode\":\"{}\",\"ok\":true,\"error\":0}}",
                m.name()
            );
            true
        }
        Err(e) => {
            println!(
                "{{\"kind\":\"alloc_check\",\"mode\":\"{}\",\"ok\":false,\"error\":{e}}}",
                m.name()
            );
            false
        }
    });
    let mut samples = Vec::with_capacity(reps * 2 * modes.len());
    for size in [ALIGN, 32 * MIB] {
        for rep in 0..reps {
            // Rotated and mirrored order: each mode follows every other.
            let mut order = modes.clone();
            order.rotate_left(rep % modes.len());
            if (rep / modes.len()) % 2 == 1 {
                order.reverse();
            }
            samples.extend(order.iter().filter_map(|&m| timed(m, va2, size, rep)));
        }
    }
    for s in &samples {
        println!(
            "{{\"kind\":\"sample\",\"mode\":\"{}\",\"size_bytes\":{},\"rep\":{},\"alloc_ns\":{},\"touch_ns\":{},\"faults\":{},\"release_ns\":{}}}",
            s.mode.name(),
            s.size,
            s.rep,
            s.alloc_ns,
            s.touch_ns,
            s.faults,
            s.release_ns
        );
    }
    for &m in &modes {
        semantics(m, va2);
        for rep in 0..3 {
            sparse(m, va2, rep);
        }
    }
}
