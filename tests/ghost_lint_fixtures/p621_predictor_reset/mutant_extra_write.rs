// expect: not in the catalog table
// MUTANT: a second last_clear_cause store in note_reset.
use core::sync::atomic::{AtomicU8, Ordering};

struct HeapState {
    all_carve_streak: [AtomicU8; 1],
    last_clear_cause: AtomicU8,
}

static PREDICTOR: [HeapState; 1] = [HeapState {
    all_carve_streak: [AtomicU8::new(0)],
    last_clear_cause: AtomicU8::new(0),
}];

fn note_reset(heap_id: u32, cause: u8) {
    let idx = heap_id as usize;
    let heap = &PREDICTOR[idx];
    heap.last_clear_cause.store(cause, Ordering::Relaxed);
    heap.last_clear_cause.store(cause, Ordering::Relaxed);
    let mut cleared = false;
    for streak in &heap.all_carve_streak {
        if streak.load(Ordering::Relaxed) != 0 {
            streak.store(0, Ordering::Relaxed);
            cleared = true;
        }
    }
    if cleared {
        crate::registry::carve_first_flag::note_cond_streak_reset();
    }
}
