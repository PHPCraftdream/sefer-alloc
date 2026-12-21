// expect: not in the catalog table
// MUTANT: the last_clear_cause store ordering changed Relaxed -> Release.
use core::sync::atomic::{AtomicU8, Ordering};

struct HeapState {
    all_carve_streak: [AtomicU8; 1],
    last_clear_cause: AtomicU8,
}

static PREDICTOR: [HeapState; 1] = [HeapState {
    all_carve_streak: [AtomicU8::new(0)],
    last_clear_cause: AtomicU8::new(0),
}];

fn observe_refill_result(heap_id: u32, class: usize, saw_reuse: bool) {
    let idx = heap_id as usize;
    if class >= 1 {
        return;
    }
    let heap = &PREDICTOR[idx];
    if saw_reuse {
        heap.all_carve_streak[class].store(0, Ordering::Relaxed);
        heap.last_clear_cause.store(1, Ordering::Release);
        crate::registry::carve_first_flag::note_cond_reuse_refill();
    } else {
        let prev = heap.all_carve_streak[class].load(Ordering::Relaxed);
        let next = prev.saturating_add(1);
        heap.all_carve_streak[class].store(next, Ordering::Relaxed);
        crate::registry::carve_first_flag::note_cond_all_carve_refill();
    }
}
