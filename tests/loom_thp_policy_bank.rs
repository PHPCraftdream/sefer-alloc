//! Actual-source model of the Stage B v1 process-wide runtime huge-page
//! policy cell, compiled onto Loom atomics (no stubbed cell logic).
//! Run with the Loom feature/configuration documented in the repository.
//!
//! Bounded-model note: each publisher call has a fixed, small atomic footprint
//! (one writer-lock CAS attempt, bounded bank/descriptor loads and stores, and
//! six payload stores); each snapshot attempt has bounded descriptor/sequence
//!/payload loads. The two-publication cases use at most two publisher calls
//! per writer and preemption_bound <= 2. This keeps schedules small enough for
//! the Loom CI timeout; the bound is about explored preemption, not runtime
//! progress. The delayed-reader case deliberately uses a rendezvous; the two
//! new race models below do not gate reads until writes finish.
#![cfg(loom)]

use loom::sync::Arc;
use loom::thread;

pub(crate) use loom::hint::spin_loop;
pub(crate) use loom::sync::atomic::{fence, AtomicU64, Ordering};

#[path = "../crates/core/sefer-policy/src/policy/large_thp_runtime/state/runtime_policy/thp_policy_cell.rs"]
mod thp_policy_cell;

use thp_policy_cell::ThpPolicyCell;

/// Each field derives from a payload tag, not from its publication version.
fn payload_for_tag(tag: u64) -> [u64; 6] {
    [
        0xA700 + tag,
        0x1111_1111 + tag * 3,
        0x2222_2222 + tag * 5,
        8 * 1024 * 1024 + tag * 7,
        tag * 1024 * 1024,
        tag * 4096,
    ]
}

/// Decode only the bounded set of tags used in this model.
fn decode_payload(payload: [u64; 6]) -> Option<u64> {
    [101, 201, 202, 203, 301, 302, 401, 402, 403, 501, 502]
        .into_iter()
        .find(|tag| payload == payload_for_tag(*tag))
}

const VERSIONS: u64 = 3;

fn read_snapshot(cell: &ThpPolicyCell) -> Option<(u64, [u64; 6])> {
    let read = cell.read();
    if let Some((version, payload)) = &read {
        assert!((1..=VERSIONS).contains(version));
        assert!(
            decode_payload(*payload).is_some(),
            "payload fields must match one complete tag"
        );
    }
    read
}

#[test]
fn first_publication_descriptor_always_names_complete_bank() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(2);
    builder.check(|| {
        let cell = Arc::new(ThpPolicyCell::new());
        let w_cell = Arc::clone(&cell);
        let writer = thread::spawn(move || {
            assert_eq!(w_cell.publish(payload_for_tag(101)).unwrap(), 1);
        });
        let r_cell = Arc::clone(&cell);
        let reader = thread::spawn(move || {
            let descriptor = r_cell.read_descriptor();
            if descriptor != 0 {
                assert_eq!(
                    r_cell.read_bank_snapshot(descriptor),
                    Some((1, payload_for_tag(101))),
                    "published descriptor must name a complete first bank"
                );
            }
        });
        writer.join().unwrap();
        reader.join().unwrap();
    });
}

#[test]
fn delayed_reader_rejects_reused_bank_then_reads_latest() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(2);
    builder.check(|| {
        let cell = Arc::new(ThpPolicyCell::new());
        assert_eq!(cell.publish(payload_for_tag(201)).unwrap(), 1);
        let (captured_tx, captured_rx) = loom::sync::mpsc::channel();
        let (published_tx, published_rx) = loom::sync::mpsc::channel();
        let r_cell = Arc::clone(&cell);
        let reader = thread::spawn(move || {
            let descriptor = r_cell.read_descriptor();
            assert_eq!(descriptor, (1 << 1) | 1);
            captured_tx.send(descriptor).unwrap();
            published_rx.recv().unwrap();
            assert!(r_cell.read_bank_snapshot(descriptor).is_none());
            read_snapshot(&r_cell)
        });
        let w_cell = Arc::clone(&cell);
        let writer = thread::spawn(move || {
            assert_eq!(captured_rx.recv().unwrap() >> 1, 1);
            assert_eq!(w_cell.publish(payload_for_tag(202)).unwrap(), 2);
            assert_eq!(w_cell.publish(payload_for_tag(203)).unwrap(), 3);
            published_tx.send(()).unwrap();
        });
        writer.join().unwrap();
        assert_eq!(reader.join().unwrap(), Some((3, payload_for_tag(203))));
    });
}

/// A racing pair may publish in either order. The oracle records the exact
/// tag returned by each call, then checks every version against its publisher.
#[test]
fn racing_writers_publish_exact_payloads_and_final_version_two_tag() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(2);
    builder.check(|| {
        let cell = Arc::new(ThpPolicyCell::new());
        let a_cell = Arc::clone(&cell);
        let a = thread::spawn(move || (a_cell.publish(payload_for_tag(301)).unwrap(), 301));
        let b_cell = Arc::clone(&cell);
        let b = thread::spawn(move || (b_cell.publish(payload_for_tag(302)).unwrap(), 302));
        let a_result = a.join().unwrap();
        let b_result = b.join().unwrap();
        assert!(
            (a_result.0 == 1 && b_result.0 == 2) || (a_result.0 == 2 && b_result.0 == 1),
            "both consecutive versions are returned in either order"
        );
        let published = [a_result, b_result];
        assert_eq!(a_result.1, 301);
        assert_eq!(b_result.1, 302);
        let (version, payload) = read_snapshot(&cell).expect("settled cell is published");
        assert_eq!(version, 2);
        let version_two_tag = published.iter().find(|(v, _)| *v == 2).unwrap().1;
        assert_eq!(payload, payload_for_tag(version_two_tag));
    });
}

/// The v1 descriptor is captured before the worker starts its snapshot read;
/// that read overlaps v2/v3 publication without a gate that waits for writes.
#[test]
fn captured_old_descriptor_snapshot_races_two_publications() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(2);
    builder.check(|| {
        let cell = Arc::new(ThpPolicyCell::new());
        assert_eq!(cell.publish(payload_for_tag(401)).unwrap(), 1);
        let descriptor = cell.read_descriptor();
        assert_eq!(descriptor, (1 << 1) | 1);
        let r_cell = Arc::clone(&cell);
        let reader = thread::spawn(move || r_cell.read_bank_snapshot(descriptor));
        let w_cell = Arc::clone(&cell);
        let writer = thread::spawn(move || {
            assert_eq!(w_cell.publish(payload_for_tag(402)).unwrap(), 2);
            assert_eq!(w_cell.publish(payload_for_tag(403)).unwrap(), 3);
        });
        let snapshot = reader.join().unwrap();
        writer.join().unwrap();
        assert!(snapshot.is_none() || snapshot == Some((1, payload_for_tag(401))));
    });
}

/// Full `read()` races two publications; no rendezvous forces it to run only
/// after both. A result must be None or one complete pair actually published.
#[test]
fn read_races_two_publications_without_write_handshake() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(2);
    builder.check(|| {
        let cell = Arc::new(ThpPolicyCell::new());
        let a_cell = Arc::clone(&cell);
        let a = thread::spawn(move || (a_cell.publish(payload_for_tag(501)).unwrap(), 501));
        let b_cell = Arc::clone(&cell);
        let b = thread::spawn(move || (b_cell.publish(payload_for_tag(502)).unwrap(), 502));
        let r_cell = Arc::clone(&cell);
        let reader = thread::spawn(move || read_snapshot(&r_cell));
        let a_result = a.join().unwrap();
        let b_result = b.join().unwrap();
        let observed = reader.join().unwrap();
        if let Some(pair) = observed {
            assert!(
                pair == (a_result.0, payload_for_tag(a_result.1))
                    || pair == (b_result.0, payload_for_tag(b_result.1)),
                "read must return an exact version/payload pair published by one writer"
            );
        }
    });
}
