//! xmalloc workload module split out of enabled.rs (behavior-preserving, #323).
use super::affinity::pin_worker;
use super::*;

/// Producer-side completion: `queue` stores the computed value; `local` frees.
pub(super) fn producer_complete<const ORACLE: bool>(
    cli: &Cli,
    tables: &Tables,
    c: &mut Counters,
    batch: &[u32; BATCH],
) {
    for &id in &batch[..] {
        let size = x_size(cli, id as usize);
        if cli.variant == Variant::Queue {
            let v = fold_value(cli.seed, id as usize, size);
            tables.value[id as usize].store(v, Ordering::Relaxed);
            // Queue moves IDs only: the computed value IS completion.
            if ORACLE {
                c.units += 1;
            }
        } else {
            // SAFETY: ownership returned exactly once via the return lane; the
            // swap takes back the raw pointer with provenance intact.
            let p = tables.ptr[id as usize].swap(null_mut(), Ordering::Relaxed);
            assert!(
                !p.is_null(),
                "local return for payload {id} has no live pointer"
            );
            a_dealloc(cli.arm, p, size, ALIGN);
            if ORACLE {
                c.free += 1;
                c.units += 1;
            }
        }
    }
}
/// `too_many_arguments` is allowed here: the eight parameters are the judge's
/// fixed worker contract (harness config, shared tables, both lane pairs,
/// barriers, per-thread counters, worker index); bundling them into a context
/// struct would only move the same reads/writes behind a field-access layer
/// with no clarity gain in this behavior-critical workload.
#[allow(clippy::too_many_arguments)]
pub(super) fn xmalloc_worker<const ORACLE: bool>(
    cli: &Cli,
    tables: &Tables,
    fwd: &[Lane],
    ret: &[Lane],
    ready: &Barrier,
    start: &Barrier,
    end: &Barrier,
    c: &mut Counters,
    worker: usize,
) {
    let pin = pin_worker(worker);
    tables.pin.lock().unwrap()[worker] = pin;
    // Harness scratch (fixed 1 KiB `ids` stack array; `live`/`returned` never
    // exceed pre-set capacities; `seen` proves each owned batch ordinal returns
    // exactly once) is all pre-set before the timed window: no heap allocation
    // inside the timed phase.
    let mut ids = [0u32; BATCH];
    let mut live: Vec<(*mut u8, usize)> = Vec::with_capacity(BATCH);
    let mut returned: Vec<WorkBatch> = Vec::with_capacity(BATCHES);
    let mut seen = [0u64; BATCHES / 64];
    let fill_ids = |ids: &mut [u32; BATCH], base: usize| {
        for (i, x) in ids.iter_mut().enumerate() {
            *x = (base + i) as u32;
        }
    };
    // Signal setup complete (incl. affinity pin), then hold until the
    // coordinator releases everyone through `start` — no worker enters
    // measured work before t1 is taken.
    ready.wait();
    start.wait();
    if cli.threads == 1 {
        // Serial local baseline: producer then consumer phase per batch.
        for b in 0..BATCHES {
            fill_ids(&mut ids, b * BATCH);
            permute(&mut Rng::new(cli.seed, 0x1_0000 + b as u64), &mut ids);
            if cli.variant != Variant::Queue {
                live.clear();
                for &id in &ids {
                    let size = x_size(cli, id as usize);
                    let p = a_alloc(cli.arm, size, ALIGN);
                    assert!(!p.is_null(), "xmalloc alloc failed");
                    // SAFETY: fresh block of `size` bytes from this arm...
                    let w = unsafe { write_payload(p, cli.seed, id as usize, size) };
                    // SAFETY: ...written by `write_payload` just above.
                    let v = unsafe { read_payload(p, size) };
                    tables.value[id as usize].store(v, Ordering::Relaxed);
                    live.push((p, size));
                    if ORACLE {
                        c.alloc += 1;
                        c.write_ops += w as u64;
                    }
                }
                assert!(live.len() <= BATCH);
                for (p, size) in live.drain(..) {
                    a_dealloc(cli.arm, p, size, ALIGN);
                    if ORACLE {
                        c.free += 1;
                        c.units += 1;
                    }
                }
            }
            // Queue moves IDs only: the computed value IS completion. The
            // `local`/read path already stored the actual `read_payload`
            // result above and must not be overwritten with the synthetic
            // fold (nor pay for an empty loop in the timed window).
            if cli.variant == Variant::Queue {
                for &id in &ids {
                    let v = fold_value(cli.seed, id as usize, x_size(cli, id as usize));
                    tables.value[id as usize].store(v, Ordering::Relaxed);
                    if ORACLE {
                        c.units += 1;
                    }
                }
            }
        }
    } else {
        let p_count = (cli.threads / 2).max(1);
        let c_count = cli.threads - p_count;
        if worker < p_count {
            // Producer.
            let my_batches = (0..BATCHES).filter(|b| b % p_count == worker).count();
            let mut done = 0usize;
            for b in 0..BATCHES {
                if b % p_count != worker {
                    continue;
                }
                fill_ids(&mut ids, b * BATCH);
                permute(&mut Rng::new(cli.seed, 0x1_0000 + b as u64), &mut ids);
                let mut batch = WorkBatch {
                    ids: [0u32; BATCH],
                    producer: worker,
                    ordinal: b,
                };
                if cli.variant == Variant::Queue {
                    batch.ids.copy_from_slice(&ids);
                } else {
                    for (k, &id) in ids.iter().enumerate() {
                        let size = x_size(cli, id as usize);
                        let ptr = a_alloc(cli.arm, size, ALIGN);
                        assert!(!ptr.is_null(), "xmalloc alloc failed");
                        // SAFETY: fresh block of `size` bytes from this arm.
                        let w = unsafe { write_payload(ptr, cli.seed, id as usize, size) };
                        batch.ids[k] = id;
                        // Ownership of `ptr` transfers to the consumer with the
                        // ID batch: published BEFORE the mutex-synchronized lane
                        // push; the producer does not touch the payload again
                        // until the return lane hands ownership back.
                        tables.ptr[id as usize].store(ptr, Ordering::Relaxed);
                        if ORACLE {
                            c.alloc += 1;
                            c.write_ops += w as u64;
                        }
                    }
                }
                fwd[b % c_count].push(batch);
                if cli.variant != Variant::Remote {
                    // Interleaved non-blocking drain: bounded-lane deadlock guard.
                    ret[worker].try_drain_into(&mut returned);
                    while let Some(batch) = returned.pop() {
                        assert!(
                            batch.producer == worker,
                            "return lane routed to wrong producer"
                        );
                        let o = batch.ordinal;
                        assert!(
                            o < BATCHES && seen[o / 64] & (1 << (o % 64)) == 0,
                            "batch ordinal {o} returned twice"
                        );
                        seen[o / 64] |= 1 << (o % 64);
                        done += 1;
                        producer_complete::<ORACLE>(cli, tables, c, &batch.ids);
                    }
                    assert!(returned.len() <= BATCHES);
                }
            }
            if cli.variant != Variant::Remote {
                while done < my_batches {
                    let batch = ret[worker].pop();
                    assert!(
                        batch.producer == worker,
                        "return lane routed to wrong producer"
                    );
                    let o = batch.ordinal;
                    assert!(
                        o < BATCHES && seen[o / 64] & (1 << (o % 64)) == 0,
                        "batch ordinal {o} returned twice"
                    );
                    seen[o / 64] |= 1 << (o % 64);
                    done += 1;
                    producer_complete::<ORACLE>(cli, tables, c, &batch.ids);
                }
                // a producer owns the batches b % p_count == worker: exactly those must have returned, once each
                let mut want = [0u64; BATCHES / 64];
                for b in (0..BATCHES).filter(|b| b % p_count == worker) {
                    want[b / 64] |= 1 << (b % 64);
                }
                assert!(seen == want, "not every owned batch returned exactly once");
            }
        } else {
            // Consumer.
            let ci = worker - p_count;
            let mine = (0..BATCHES).filter(|b| b % c_count == ci).count();
            for _ in 0..mine {
                let batch = fwd[ci].pop();
                for &id in &batch.ids {
                    if cli.variant == Variant::Queue {
                        continue;
                    }
                    let (size, ptr) = (
                        x_size(cli, id as usize),
                        tables.ptr[id as usize].load(Ordering::Relaxed),
                    );
                    assert!(
                        !ptr.is_null(),
                        "payload {id} reached consumer with no pointer"
                    );
                    // SAFETY: ownership arrived with the synchronizing lane pop;
                    // the block was filled before the push, unfreed since; the
                    // load returns the raw pointer with provenance preserved.
                    let v = unsafe { read_payload(ptr, size) };
                    tables.value[id as usize].store(v, Ordering::Relaxed);
                    if cli.variant == Variant::Remote {
                        // Consumer frees a producer-owned block: the foreign
                        // free, counted at the call site; remote_free ⊆ free.
                        a_dealloc(cli.arm, ptr, size, ALIGN);
                        tables.ptr[id as usize].store(null_mut(), Ordering::Relaxed);
                        if ORACLE {
                            c.free += 1;
                            c.remote_free += 1;
                            c.units += 1;
                        }
                    }
                }
                if cli.variant != Variant::Remote {
                    // Route by the batch's explicit producer metadata (b %
                    // p_count), never from ID bits.
                    ret[batch.producer].push(batch);
                }
            }
        }
    }
    end.wait();
}
