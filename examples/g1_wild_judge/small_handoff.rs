//! Task #671: `small_handoff` — narrow opt-in producer-consumer scenario for
//! the G1 wild judge (audited arms only). One producer (the judge thread)
//! allocates seeded mixed 64/128/256-byte payloads, writes one sentinel byte,
//! and sends each block directly over a bounded channel; one consumer
//! validates the sentinel, frees remotely, and reports freed count and
//! checksum. The full window runs through the remote frees and the join — no
//! scenario-own clock, no timing exception, no sampling.
//! Exactly 2 worker threads. Oracles are address- and timing-independent.

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
use super::scenarios::Rng;
use super::Run;

/// Seeded payload size mix; the drawn index also seeds the sentinel byte.
const SIZES: [usize; 3] = [64, 128, 256];

/// Task #671: small seeded mixed-size producer-consumer hand-off, full
/// window through join. `run.ops` is set from the VALIDATED completed
/// lifecycles (alloc -> remote validated free); nothing else enters the
/// per-op denominator.
pub(super) fn small_handoff<A: ArmAlloc>(run: &mut Run, r: &mut Rng, scale: f64) {
    assert!(
        matches!(run.arm, Arm::SeferDefault | Arm::Mi),
        "small_handoff: arm not audited for cross-thread frees"
    );
    let steps = ((20_000.0 * scale) as usize).max(1);
    let (give, take) = std::sync::mpsc::sync_channel::<(usize, usize, u8)>(64);
    let consumer = std::thread::spawn(move || {
        let mut freed = 0usize;
        let mut checksum = 0u64;
        for (addr, size, sentinel) in take {
            // SAFETY: `addr` is the exposed provenance of a live `size`-byte
            // block the producer sent exactly once and never touches again;
            // this consumer is the sole owner until the free below, and the
            // producer wrote the first byte before the send.
            let p: *mut u8 = core::ptr::with_exposed_provenance_mut(addr);
            assert!(
                // SAFETY: initialized by the producer before the send.
                unsafe { p.read() } == sentinel,
                "small_handoff: payload corruption (sentinel)"
            );
            // SAFETY: sole owner; `size` is the exact allocation size.
            A::dealloc(p, size);
            freed += 1;
            checksum = checksum.wrapping_add(u64::from(sentinel) * size as u64);
        }
        (freed, checksum)
    });
    for _ in 0..steps {
        let k = r.below(SIZES.len());
        let size = SIZES[k];
        let sentinel = k as u8 ^ 0xA5;
        let p = A::alloc(size);
        assert!(!p.is_null(), "small_handoff allocation failed");
        // SAFETY: write of the first byte of the fresh live block.
        unsafe {
            p.write(sentinel);
        }
        // Ownership transfers here: `p` is never touched by the producer
        // again (the allocator cannot return this still-live block).
        give.send((p.expose_provenance(), size, sentinel)).unwrap();
        run.sum = run.sum.wrapping_add(u64::from(sentinel) * size as u64);
    }
    drop(give);
    let (freed, checksum) = consumer.join().unwrap();
    // Oracles: every handed-off block was freed remotely exactly once, and
    // the consumer's fold equals the producer's (sentinel, size) expectation
    // — no addresses, no timing.
    assert_eq!(
        freed, steps,
        "small_handoff: freed {freed} != {steps} steps"
    );
    assert_eq!(run.sum, checksum, "small_handoff: checksum mismatch");
    run.ops += freed as u64;
}
