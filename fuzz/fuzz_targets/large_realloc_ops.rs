#![no_main]
//! Task #614: `alloc`, `alloc_zeroed`, `realloc` and foreign frees over sizes
//! up to 12 MiB: the moves between small classes, the Large cache and the
//! shared regions of `production-fast`. Every page is written, so the density
//! gate opens.

use libfuzzer_sys::fuzz_target;
use sefer_alloc::SeferAlloc;
use std::alloc::{alloc, alloc_zeroed, dealloc, realloc, Layout};
use std::sync::mpsc;

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

const SLOTS: usize = 6;
const MAX_OPS: usize = 128;
const STEP: usize = 4096;

struct Block {
    ptr: *mut u8,
    layout: Layout,
    id: u64,
}

// SAFETY: the block is owned by whoever holds the value.
unsafe impl Send for Block {}

impl Block {
    /// Offsets of the checked words: one per page and the last whole word.
    fn offsets(size: usize) -> impl Iterator<Item = usize> {
        let last = size.checked_sub(8);
        (0..size)
            .step_by(STEP)
            .filter(move |&at| at + 8 <= size)
            .chain(last)
    }

    fn word(&self, at: usize) -> u64 {
        self.id.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ at as u64
    }

    fn new(size: usize, align: usize, id: u64, zeroed: bool) -> Self {
        let layout = Layout::from_size_align(size, align).unwrap();
        // SAFETY: nonzero size.
        let ptr = unsafe {
            if zeroed {
                alloc_zeroed(layout)
            } else {
                alloc(layout)
            }
        };
        assert!(!ptr.is_null() && ptr.addr() % align == 0);
        let block = Self { ptr, layout, id };
        if zeroed {
            for at in Self::offsets(size) {
                // SAFETY: inside the live block.
                assert_eq!(
                    unsafe { ptr.add(at).cast::<u64>().read_unaligned() },
                    0,
                    "at {at}"
                );
            }
        }
        block.fill();
        block
    }

    fn fill(&self) {
        for at in Self::offsets(self.layout.size()) {
            // SAFETY: inside the live block.
            unsafe {
                self.ptr
                    .add(at)
                    .cast::<u64>()
                    .write_unaligned(self.word(at))
            };
        }
    }

    /// Checks the pages both sizes share. The last word of the smaller size may
    /// overlap a page word, so only page offsets are compared after a resize.
    fn verify(&self, shared: usize) {
        for at in (0..shared).step_by(STEP).filter(|at| at + 16 <= shared) {
            // SAFETY: inside the live block.
            let got = unsafe { self.ptr.add(at).cast::<u64>().read_unaligned() };
            assert_eq!(got, self.word(at), "id {} at {at}", self.id);
        }
    }

    fn resize(mut self, size: usize) -> Self {
        let old = self.layout.size();
        // SAFETY: a live block with this layout; nonzero size below isize::MAX.
        let ptr = unsafe { realloc(self.ptr, self.layout, size) };
        assert!(!ptr.is_null());
        self.ptr = ptr;
        self.layout = Layout::from_size_align(size, self.layout.align()).unwrap();
        self.verify(old.min(size));
        self.fill();
        self
    }

    fn free(self) {
        self.verify(self.layout.size());
        if let Some(at) = self.layout.size().checked_sub(8) {
            // SAFETY: the last word of the live block.
            let got = unsafe { self.ptr.add(at).cast::<u64>().read_unaligned() };
            assert_eq!(got, self.word(at), "id {} at the end", self.id);
        }
        // SAFETY: live, freed once: `self` is consumed.
        unsafe { dealloc(self.ptr, self.layout) };
    }
}

fn size(scale: u8, raw: u16) -> usize {
    let raw = usize::from(raw) + 1;
    match scale % 4 {
        0 => raw.min(4096),
        1 => raw * 8,
        _ => raw * 192,
    }
}

fuzz_target!(|data: &[u8]| {
    let (tx, rx) = mpsc::sync_channel::<Block>(SLOTS);
    let worker = std::thread::spawn(move || rx.into_iter().for_each(Block::free));
    let mut slots: [Option<Block>; SLOTS] = [const { None }; SLOTS];
    for (op, chunk) in data.chunks_exact(4).take(MAX_OPS).enumerate() {
        let slot = &mut slots[usize::from(chunk[1] & 0x0f) % SLOTS];
        let size = size(chunk[1] >> 4, u16::from_le_bytes([chunk[2], chunk[3]]));
        let align = 1 << (chunk[0] >> 4).min(13);
        *slot = match (chunk[0] % 6, slot.take()) {
            (0 | 1, None) => Some(Block::new(size, align, op as u64 + 1, chunk[0] % 6 == 1)),
            (2 | 3, Some(block)) => Some(block.resize(size)),
            (4, Some(block)) => {
                block.free();
                None
            }
            (5, Some(block)) => {
                tx.send(block).expect("worker closed");
                None
            }
            (_, other) => other,
        };
    }
    slots.into_iter().flatten().for_each(Block::free);
    drop(tx);
    if let Err(payload) = worker.join() {
        std::panic::resume_unwind(payload);
    }
});
