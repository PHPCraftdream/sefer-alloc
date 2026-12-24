//! Cross-thread free routing for [`HeapCore`](crate::registry::HeapCore):
//! terminal sidecar-ingress drain and the foreign-thread dealloc routing protocol.
//! Methods of the routed frees.
//! Mechanical split of `heap_core.rs` (task R4-10), extended with the
//! per-thread route pin cache used by `routing.rs` (task b4-r1).

mod routing;
mod sidecar_drain;
