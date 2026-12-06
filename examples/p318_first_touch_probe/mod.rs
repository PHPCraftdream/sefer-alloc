//! `p318_first_touch_probe` module root — RE-EXPORTS ONLY.
//!
//! Structure requirement (task #318 review): this file contains nothing
//! but re-export declarations; the path modules are declared in the
//! example-facing `examples/p318_first_touch_probe.rs` and surfaced here
//! under `probe::` for the flat `probe::cell::...` call style. One public
//! type per file: `cell.rs` -> `Cell`, `mapped.rs` -> `Mapped`.

pub(crate) use super::{cell, ffi, mapped, rusage, smaps, thp};
