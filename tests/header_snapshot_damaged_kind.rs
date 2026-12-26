//! Task #653: a header snapshot of a damaged `kind` byte holds no invalid enum
//! value; it decodes to `Unknown`.
//!
//! Red without the fix: the field is the enum itself, so this does not compile.
#![cfg(all(feature = "alloc-core", feature = "internals"))]

use core::mem::MaybeUninit;

use sefer_alloc::alloc_core::segment_header::{SegmentHeader, SegmentKind};

#[test]
fn a_damaged_kind_byte_is_read_as_unknown() {
    let mut storage = MaybeUninit::<SegmentHeader>::zeroed();
    let base = storage.as_mut_ptr().cast::<u8>();
    // SAFETY: the offset of a field inside the zeroed, aligned storage.
    unsafe {
        base.add(core::mem::offset_of!(SegmentHeader, kind))
            .write(7)
    };
    // SAFETY: zero is valid for every other field of this local header.
    let header = unsafe { SegmentHeader::read_at(base) };
    let byte: u8 = header.kind;
    assert_eq!(byte, 7);
    assert_eq!(header.kind(), SegmentKind::Unknown);
}
