//! A permanent `mbind` refusal is remembered. Own binary: the memory is
//! process-wide and permanent.
#![cfg(all(numa_shim_mock, feature = "vmem-integration"))]

use numa_shim::{mock, reserve_preferred_on_node, NodeId, ReserveNumaError};

const SIZE: usize = 1 << 16;

fn raw_code(r: Result<aligned_vmem::Reservation, ReserveNumaError>) -> Option<i32> {
    match r {
        Err(ReserveNumaError::Os(e)) => e.raw_os_error(),
        other => panic!("expected an OS refusal, got ok={}", other.is_ok()),
    }
}

fn installs() -> usize {
    mock::drain()
        .into_iter()
        .filter(|c| matches!(c, mock::MockCall::InstallPolicy { .. }))
        .count()
}

#[test]
fn transient_refusal_is_retried_and_eperm_is_remembered() {
    let node = NodeId::new(1).expect("node");
    let _ = mock::drain();

    // ENOMEM says nothing about the next request.
    mock::set_policy_failure(1, std::io::Error::from_raw_os_error(12));
    assert_eq!(
        raw_code(reserve_preferred_on_node(SIZE, SIZE, node)),
        Some(12)
    );
    assert!(reserve_preferred_on_node(SIZE, SIZE, node).is_ok());
    assert_eq!(installs(), 2);

    mock::set_policy_failure(1, std::io::Error::from_raw_os_error(1));
    assert_eq!(
        raw_code(reserve_preferred_on_node(SIZE, SIZE, node)),
        Some(1)
    );
    assert_eq!(installs(), 1);
    assert_eq!(
        raw_code(reserve_preferred_on_node(SIZE, SIZE, node)),
        Some(1)
    );
    assert_eq!(installs(), 0, "no second reserve and mbind");
}
