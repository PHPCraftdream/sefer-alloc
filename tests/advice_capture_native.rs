//! `AdviceCapture` against the kernel calls of a real allocator: every fresh
//! mapping, advice and release is recorded once, in each mode, through the cache,
//! a move, a remote free and failed releases.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit",
    feature = "alloc-stats",
    feature = "internals",
    feature = "bench-internals",
    feature = "lazy-commit-fault-injection",
    not(feature = "numa-aware")
))]

#[cfg(any(miri, not(any(target_os = "linux", target_os = "android"))))]
#[test]
fn native_advice_capture_rejects_unsupported_hosts_before_payload_claims() {
    let before = sefer_alloc::AllocCore::dbg_thp_advised_bytes_total();
    assert_eq!(
        aligned_vmem::AdviceCapture::begin_native().unwrap_err(),
        "advice lifetime capture requires native Linux/Android"
    );
    assert_eq!(
        sefer_alloc::AllocCore::dbg_thp_advised_bytes_total(),
        before
    );
}

#[cfg(all(not(miri), any(target_os = "linux", target_os = "android")))]
#[test]
fn actual_native_capture_closes_modes_cache_realloc_remote_and_release_failures() {
    const NAME: &str =
        "actual_native_capture_closes_modes_cache_realloc_remote_and_release_failures";
    const ENV: &str = "ADVICE_CAPTURE_CASE";
    if !aligned_vmem::AdviceCapture::native_available() {
        assert_eq!(
            aligned_vmem::AdviceCapture::begin_native().unwrap_err(),
            "advice lifetime capture requires native Linux/Android"
        );
        return;
    }
    let case = match std::env::var(ENV) {
        Ok(case) => case,
        Err(std::env::VarError::NotPresent) => {
            for case in [
                "concurrent",
                "always",
                "budget",
                "auto",
                "off",
                "advice-pre",
                "release-pre",
                "release-backend",
                "off-legacy",
            ] {
                let status = std::process::Command::new(
                    std::env::current_exe().expect("own test executable"),
                )
                .args(["--exact", NAME, "--nocapture"])
                .env(ENV, case)
                .status()
                .expect("isolated configuration child");
                assert!(status.success(), "native child failed: {case}");
            }
            return;
        }
        Err(std::env::VarError::NotUnicode(_)) => panic!("native fixture case is not UTF-8"),
    };
    run_native_case(&case);
}

#[cfg(all(not(miri), any(target_os = "linux", target_os = "android")))]
fn run_native_case(case: &str) {
    use std::alloc::{GlobalAlloc, Layout};

    use aligned_vmem::{
        AdviceCapture as Capture, AdviceCaptureSnapshot, AdviceEvent as Event,
        AdviceLifetimeSnapshot as Totals, AdviceReplay, AdviceReplaySnapshot,
    };
    use sefer_alloc::{AllocCore, LargeCacheConfig, LargeThpMode, SeferAlloc};
    const MIB: usize = 1024 * 1024;
    // Advice ends at the 2 MiB floor of the block's end, so a block must reach
    // 2 MiB to be advised at all; the minimum stays 1 MiB (request group 1).
    const BLOCK: usize = 2 * MIB;

    fn raw() -> AdviceCaptureSnapshot {
        Capture::snapshot().expect("closed native capture")
    }
    fn inspect() -> AdviceReplaySnapshot {
        let capture = raw();
        assert_eq!(capture.encoding_version, Event::ENCODING_VERSION);
        assert_eq!(capture.slot_storage_bytes, 4 * MIB);
        assert!(capture.total_storage_bytes > capture.slot_storage_bytes);
        assert_eq!(
            capture.tls_context_bytes_per_thread,
            2 * core::mem::size_of::<usize>()
        );
        assert_eq!(
            u64::try_from(capture.records.len()).unwrap(),
            capture.boundary
        );
        let replay = AdviceReplay::from_capture(&capture).expect("native ordered lifecycle");
        let snapshot = replay
            .snapshot()
            .expect("readable native ownership evidence");
        assert_eq!(
            snapshot.advice.process[Totals::TOTAL],
            AllocCore::dbg_thp_advised_bytes_total()
        );
        snapshot
    }
    /// One live allocation, freed on drop by whichever thread holds it.
    struct Block<'a> {
        allocator: &'a SeferAlloc,
        ptr: *mut u8,
        layout: Layout,
    }
    // SAFETY: the only handle of a live block, which any thread may free.
    unsafe impl Send for Block<'_> {}
    impl<'a> Block<'a> {
        fn new(allocator: &'a SeferAlloc, bytes: usize) -> Self {
            let layout = Layout::from_size_align(bytes, 8).unwrap();
            // SAFETY: nonzero layout.
            let ptr = unsafe { allocator.alloc(layout) };
            assert!(!ptr.is_null(), "{bytes} bytes");
            Self {
                allocator,
                ptr,
                layout,
            }
        }
        /// Write one byte per page of the first `bytes`.
        fn touch(&mut self, bytes: usize) {
            for at in (0..bytes).step_by(aligned_vmem::page_size()) {
                // SAFETY: inside the live block.
                unsafe { self.ptr.add(at).write_volatile(0x5a) };
            }
        }
        fn grow(&mut self, bytes: usize) {
            // SAFETY: the live block of this layout, a nonzero new size.
            let ptr = unsafe { self.allocator.realloc(self.ptr, self.layout, bytes) };
            assert!(!ptr.is_null(), "{bytes} bytes");
            self.ptr = ptr;
            self.layout = Layout::from_size_align(bytes, 8).unwrap();
        }
    }
    impl Drop for Block<'_> {
        fn drop(&mut self) {
            // SAFETY: the live block of this layout, freed once.
            unsafe { self.allocator.dealloc(self.ptr, self.layout) };
        }
    }
    struct ResetFaults;
    impl Drop for ResetFaults {
        fn drop(&mut self) {
            aligned_vmem::fault_injection::arm_fail_next_release(0);
            aligned_vmem::fault_injection::arm_fail_next_release_backend_result(0);
            aligned_vmem::fault_injection::arm_fail_next_advise_range(0);
        }
    }
    let _reset = ResetFaults;
    let (mode, budget) = match case {
        "always" | "concurrent" => (LargeThpMode::Always, 0),
        "auto" => (LargeThpMode::Auto, 0),
        "off" | "off-legacy" => (LargeThpMode::Off, 0),
        "budget" | "advice-pre" | "release-pre" | "release-backend" => {
            (LargeThpMode::Always, 8 * MIB)
        }
        _ => panic!("unknown native capture fixture case"),
    };
    assert_eq!(
        AllocCore::dbg_thp_advised_bytes_total(),
        0,
        "arm capture before any payload advice"
    );
    Capture::begin_native().expect("one native process-wide capture");
    let cache_budget = if case == "concurrent" { 0 } else { 8 * MIB };
    let allocator = SeferAlloc::with_config(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .budget_bytes(cache_budget)
            .huge_page_mode(mode)
            .huge_page_block_min_bytes(MIB)
            .huge_page_budget_bytes(budget),
    );
    let page = aligned_vmem::page_size();

    if case == "concurrent" {
        // Capture concurrency, not the documented PUBLISHING conflict race.
        assert_eq!(allocator.dbg_current_large_cache_budget(), Some(0));
        assert_eq!(AllocCore::dbg_thp_tuple().mode, LargeThpMode::Always);
        assert_eq!(AllocCore::dbg_thp_tuple().min_bytes, MIB);
        assert_eq!(AllocCore::dbg_thp_tuple().budget_bytes, 0);
        assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);
        std::thread::scope(|scope| {
            for _ in 0..4 {
                scope.spawn(|| {
                    for _ in 0..16 {
                        Block::new(&allocator, BLOCK).touch(BLOCK / 4);
                    }
                    assert_eq!(allocator.dbg_current_large_cache_budget(), Some(0));
                });
            }
        });
        let end = inspect();
        assert_eq!(end.requests[1], [64, 64, 64]);
        assert_eq!(end.outstanding_fresh, 0);
        assert!(end.advice.process[Totals::TOTAL] > 0);
        assert_eq!(end.advice.process[Totals::NOW], 0);
        assert_eq!(
            end.advice.process[Totals::TOTAL],
            end.advice.process[Totals::RELEASED]
        );
        assert_eq!(AllocCore::dbg_thp_ledger_used(), 0);
        assert_eq!(allocator.stats().config_conflicts, 0);
        eprintln!(
            "[advice-capture] case=concurrent joined-lifetimes PASS canonical={}",
            end.canonical_releases
        );
        return;
    }

    if case == "advice-pre" {
        aligned_vmem::fault_injection::arm_fail_next_advise_range(1);
    }
    let mut first = Block::new(&allocator, BLOCK);
    first.touch(first.layout.size());
    assert_eq!(allocator.dbg_current_large_cache_budget(), Some(8 * MIB));
    assert_eq!(AllocCore::dbg_thp_tuple().mode, mode);
    assert_eq!(AllocCore::dbg_thp_tuple().min_bytes, MIB);
    assert_eq!(AllocCore::dbg_thp_tuple().budget_bytes, budget);
    let live = inspect();
    assert_eq!(
        live.requests[1],
        [1, 1, u64::from(mode != LargeThpMode::Off)]
    );
    assert_eq!(live.outstanding_fresh, 1);

    if case == "advice-pre" {
        assert_eq!(live.advice.process, [0; 4]);
        assert_eq!(AllocCore::dbg_thp_ledger_used(), 0);
        assert!(AllocCore::dbg_thp_charged_total() > 0);
        assert_eq!(
            AllocCore::dbg_thp_charged_total(),
            AllocCore::dbg_thp_returned_total()
        );
        drop(first);
        allocator.dbg_trim_current_thread();
        assert_eq!(inspect().outstanding_fresh, 0);
        eprintln!("[advice-capture] case={case} pre-syscall-advice-zero PASS");
        return;
    }

    if case == "release-pre" || case == "release-backend" {
        assert!(live.advice.process[Totals::NOW] > 0);
        drop(first);
        allocator.dbg_trim_current_thread();
        assert_eq!(inspect().advice.process[Totals::NOW], 0);
        let (charged, before) = std::thread::scope(|scope| {
            scope
                .spawn(|| {
                    let mut owned = Block::new(&allocator, BLOCK);
                    owned.touch(owned.layout.size());
                    assert_eq!(allocator.dbg_current_large_cache_budget(), Some(8 * MIB));
                    let active = inspect();
                    let charged = AllocCore::dbg_thp_ledger_used();
                    assert!(charged > 0);
                    assert_eq!(
                        u64::try_from(charged).unwrap(),
                        active.advice.process[Totals::NOW]
                    );
                    drop(owned);
                    assert_eq!(
                        inspect().advice.process[Totals::NOW],
                        active.advice.process[Totals::NOW]
                    );
                    let before = raw().boundary;
                    if case == "release-pre" {
                        aligned_vmem::fault_injection::arm_fail_next_release(1);
                    } else {
                        aligned_vmem::fault_injection::arm_fail_next_release_backend_result(1);
                    }
                    allocator.dbg_trim_current_thread();
                    (charged, before)
                })
                .join()
                .expect("failed-release owner exits before final capture")
        });
        assert_eq!(
            AllocCore::dbg_thp_ledger_used(),
            charged,
            "unproven release retains charge"
        );
        let capture = raw();
        let refused: Vec<_> = capture
            .records
            .iter()
            .enumerate()
            .filter(|(index, event)| {
                u64::try_from(*index).unwrap() >= before
                    && event.kind() == Event::RELEASED
                    && !event.confirmed_release()
            })
            .collect();
        assert_eq!(refused.len(), 1);
        let key = refused[0].1.words()[Event::RESERVATION];
        drop(refused);
        assert!(
            AdviceReplay::from_capture(&capture).is_err(),
            "unknown outcomes cannot be canonicalized into success"
        );
        assert_eq!(
            capture
                .records
                .iter()
                .enumerate()
                .filter(|(index, event)| u64::try_from(*index).unwrap() >= before
                    && event.kind() == Event::RELEASED
                    && event.words()[Event::RESERVATION] == key)
                .count(),
            1,
            "no retry after owner-thread teardown"
        );
        let mut replay = AdviceReplay::new();
        let mut failed = false;
        for (index, event) in capture.records.into_iter().enumerate() {
            if replay.push(u64::try_from(index).unwrap(), event).is_err() {
                failed = true;
                break;
            }
        }
        assert!(failed);
        assert!(
            replay.snapshot().is_err(),
            "unproven native outcome cannot become zero evidence"
        );
        assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);
        assert_eq!(allocator.stats().config_conflicts, 0);
        eprintln!("[advice-capture] case={case} unproven-no-retry PASS");
        return;
    }

    if mode == LargeThpMode::Off {
        assert_eq!(live.advice.process, [0; 4]);
    } else if mode == LargeThpMode::Always {
        assert!(live.advice.process[Totals::NOW] > 0);
        if budget == 0 {
            assert_eq!(
                AllocCore::dbg_thp_ledger_used(),
                0,
                "unlimited accepted advice has zero charge"
            );
        }
    }
    let initial_records = raw();
    let original = initial_records
        .records
        .iter()
        .find(|event| {
            event.kind() == Event::FRESH
                && event.words()[Event::REQUESTED] == u64::try_from(BLOCK).unwrap()
        })
        .expect("actual original reservation")
        .words();
    drop(first);
    let cached = inspect();
    assert_eq!(cached.advice, live.advice, "deposit does not retire advice");
    assert_eq!(cached.outstanding_fresh, 1);
    let hits = allocator.stats().large_cache_hits;
    let mut reused = Block::new(&allocator, BLOCK);
    reused.touch(reused.layout.size());
    assert!(
        allocator.stats().large_cache_hits > hits,
        "actual cache-hit activation"
    );
    assert_eq!(
        inspect().requests,
        cached.requests,
        "cache hit is not a fresh event"
    );
    assert_eq!(
        inspect().advice,
        cached.advice,
        "cache hit neither re-advises nor re-charges"
    );
    let target = usize::try_from(original[Event::RESERVATION_LEN])
        .unwrap()
        .checked_mul(2)
        .unwrap();
    assert!(target <= 128 * MIB);
    reused.grow(target);
    reused.touch(reused.layout.size());
    let grown = inspect();
    assert!(
        grown.requests.iter().map(|row| row[0]).sum::<u64>()
            > cached.requests.iter().map(|row| row[0]).sum::<u64>()
    );
    drop(reused);
    allocator.dbg_trim_current_thread();
    assert_eq!(inspect().outstanding_fresh, 0);
    assert_eq!(inspect().advice.process[Totals::NOW], 0);

    // A remote free, then the drain by the owner; both threads trim and exit.
    let (send, receive) = std::sync::mpsc::channel();
    let (freed, was_freed) = std::sync::mpsc::channel();
    let allocator_ref = &allocator;
    std::thread::scope(|scope| {
        scope.spawn(move || {
            drop(Block::new(allocator_ref, 32));
            let mut block = Block::new(allocator_ref, BLOCK);
            block.touch(BLOCK);
            send.send(block).unwrap();
            was_freed.recv().unwrap();
            drop(Block::new(allocator_ref, 32));
            allocator_ref.dbg_trim_current_thread();
        });
        scope.spawn(move || {
            drop(Block::new(allocator_ref, 32));
            let mut block: Block<'_> = receive.recv().unwrap();
            block.touch(BLOCK);
            drop(block);
            freed.send(()).unwrap();
            allocator_ref.dbg_trim_current_thread();
        });
    });
    allocator.dbg_trim_current_thread();
    let end = inspect();
    assert_eq!(end.outstanding_fresh, 0);
    assert_eq!(end.advice.process[Totals::NOW], 0);
    assert_eq!(
        end.advice.process[Totals::TOTAL],
        end.advice.process[Totals::RELEASED]
    );
    assert_eq!(AllocCore::dbg_thp_ledger_used(), 0);
    if mode == LargeThpMode::Off {
        assert_eq!(end.advice.process, [0; 4]);
    }

    if case == "off-legacy" {
        let block = Block::new(&allocator, BLOCK);
        drop(block);
        aligned_vmem::fault_injection::arm_fail_next_release(1);
        allocator.dbg_trim_current_thread();
        assert_eq!(
            inspect().outstanding_fresh,
            0,
            "legacy path must retain its original native call"
        );
        let probe =
            aligned_vmem::try_reserve_aligned(page, page).expect("separate checked FI witness");
        assert!(
            probe.try_release().is_err(),
            "legacy release must not consume checked-release FI"
        );
        assert_eq!(inspect().advice.process, [0; 4]);
    }
    assert_eq!(AllocCore::dbg_thp_tuple_conflicts(), 0);
    assert_eq!(allocator.stats().config_conflicts, 0);
    eprintln!(
        "[advice-capture] case={case} lifecycle PASS events={} accepted={} peak={} released={}",
        end.events,
        end.advice.process[Totals::TOTAL],
        end.advice.process[Totals::PEAK],
        end.advice.process[Totals::RELEASED]
    );
}
