//! NUMA reservation fallback regression under the `numa-shim` mock backend.
#![cfg(all(feature = "numa-aware-mock", feature = "internals", numa_shim_mock))]

use std::alloc::Layout;

use numa_shim::{mock, NO_NODE};
use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::{CachedPayloadDecommit, SegmentLayout};

struct MockCleanup;

impl Drop for MockCleanup {
    fn drop(&mut self) {
        mock::clear_policy_failure();
        mock::set_current_node(NO_NODE);
        let _ = mock::drain();
    }
}

fn allocate_aligned_and_writable(
    core: &mut AllocCore,
    layout: Layout,
    marker: u8,
) -> (bool, u64, Vec<mock::MockCall>) {
    let reserved_before = AllocCore::dbg_segments_reserved_total();
    let ptr = core.alloc(layout);
    let calls = mock::drain();
    let allocation_valid = if ptr.is_null() {
        false
    } else {
        let aligned = (ptr as usize).is_multiple_of(layout.align());
        let writable = unsafe {
            // SAFETY: `ptr` is the live allocation returned for `layout`.
            ptr.write_volatile(marker);
            ptr.read_volatile() == marker
        };
        unsafe {
            // SAFETY: `ptr` is live and is deallocated once with its layout.
            core.dealloc(ptr, layout);
        }
        aligned && writable
    };
    let reserved_delta = AllocCore::dbg_segments_reserved_total() - reserved_before;
    (allocation_valid, reserved_delta, calls)
}

#[test]
fn numa_policy_failure_falls_back_for_fresh_segment() {
    let _cleanup = MockCleanup;
    mock::clear_policy_failure();
    mock::set_current_node(NO_NODE);
    let _ = mock::drain();

    let layout = Layout::from_size_align(SegmentLayout::SMALL_MAX + 1, SegmentLayout::SEGMENT)
        .expect("valid large aligned layout");

    // First fresh AllocCore: a node-3 policy failure must fall back to a plain
    // reservation, then satisfy a real allocation with the requested alignment.
    mock::set_current_node(3);
    let mut node_core = AllocCore::new(CachedPayloadDecommit::Keep).expect("fresh node core");
    mock::set_policy_failure(3, std::io::Error::from_raw_os_error(12));
    let _ = mock::drain();
    let failed_before = AllocCore::dbg_segments_reserve_failed_total();
    let (node_alloc_valid, node_reserved_delta, policy_calls) =
        allocate_aligned_and_writable(&mut node_core, layout, 0xA7);
    let failed_after = AllocCore::dbg_segments_reserve_failed_total();

    assert!(
        node_alloc_valid,
        "fallback allocation must be aligned and writable"
    );
    assert_eq!(
        node_reserved_delta, 1,
        "allocation must reserve a fresh segment"
    );
    assert_eq!(
        policy_calls
            .iter()
            .filter(|call| matches!(
                call,
                mock::MockCall::ReservePreferredOnNode { .. }
                    | mock::MockCall::InstallPolicy { .. }
            ))
            .count(),
        2,
        "one reservation and one policy attempt on any node: {policy_calls:?}"
    );
    assert_eq!(
        policy_calls
            .iter()
            .filter(|call| matches!(call, mock::MockCall::ReservePreferredOnNode { node: 3, .. }))
            .count(),
        1,
        "a fresh allocation must make one NUMA reservation attempt for node 3"
    );
    assert_eq!(
        policy_calls
            .iter()
            .filter(|call| matches!(
                call,
                mock::MockCall::InstallPolicy {
                    node: 3,
                    succeeded: false,
                    ..
                }
            ))
            .count(),
        1,
        "the scripted policy attempt must be refused"
    );
    assert_eq!(
        policy_calls
            .iter()
            .filter(|call| matches!(call, mock::MockCall::PolicyFailureRelease { node: 3 }))
            .count(),
        1,
        "the refused NUMA reservation must be observed released exactly once"
    );
    assert_eq!(
        failed_after, failed_before,
        "policy refusal followed by a successful fallback is not a failed segment reservation"
    );

    // Second fresh AllocCore: NO_NODE must reserve through the plain path, with
    // the total-reservation delta proving this allocation did not reuse storage.
    mock::set_current_node(NO_NODE);
    let mut no_node_core = AllocCore::new(CachedPayloadDecommit::Keep).expect("fresh NO_NODE core");
    mock::set_policy_failure(3, std::io::Error::from_raw_os_error(12));
    let _ = mock::drain();
    let failed_before_no_node = AllocCore::dbg_segments_reserve_failed_total();
    let (no_node_alloc_valid, no_node_reserved_delta, no_node_calls) =
        allocate_aligned_and_writable(&mut no_node_core, layout, 0x5C);
    let failed_after_no_node = AllocCore::dbg_segments_reserve_failed_total();

    assert!(
        no_node_alloc_valid,
        "NO_NODE allocation must be aligned and writable"
    );
    assert_eq!(
        no_node_reserved_delta, 1,
        "NO_NODE allocation must reserve a fresh segment"
    );
    assert_eq!(
        no_node_calls
            .iter()
            .filter(|call| matches!(call, mock::MockCall::ReservePreferredOnNode { .. }))
            .count(),
        0,
        "NO_NODE must not attempt a NUMA policy reservation"
    );
    assert_eq!(
        no_node_calls
            .iter()
            .filter(|call| matches!(call, mock::MockCall::InstallPolicy { .. }))
            .count(),
        0,
        "NO_NODE must not attempt policy installation"
    );
    assert_eq!(
        failed_after_no_node, failed_before_no_node,
        "a successful NO_NODE reservation must not increase failed-reservation count"
    );
}
