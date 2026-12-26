//! Bounded `EINTR` retry decision; declared in `lib.rs`.

/// Bound on consecutive EINTR retries for one `open(2)`/`read(2)`
/// progress step in the Linux platform's `read_cpumap_into` (task
/// #1319, sixteenth review P2; relocated here target-independently by
/// task #1327, seventeenth review P3-1). Bounded rather than unbounded
/// so a pathological signal storm (a profiler or interval timer firing
/// faster than the syscall can complete) cannot spin the `OnceLock`
/// topology initializer forever -- every thread hitting
/// `current_node()` blocks on that initializer, so an unbounded retry
/// would trade the permanent-`None` availability bug for a hang. 16 is
/// far above what a healthy-but-signal-busy process produces per
/// progress step (one stray signal clears on the first retry; each
/// retry is one cheap re-issued syscall on a <=4 KiB kernel-backed
/// sysfs file), while capping worst-case init delay at ~16 syscall
/// re-issues per step. The streak resets on any forward progress, so
/// this bounds CONSECUTIVE interruptions, not total retries across the
/// read loop.
pub const EINTR_RETRY_LIMIT: u32 = 16;

/// Pure retry decision for task #1319: given the error of a failed
/// `open`/`read` (captured by the caller before any cleanup FFI call,
/// per task #1306's errno-timing contract) and the number of
/// consecutive EINTR retries already spent without progress, may the
/// caller re-issue the identical syscall?
///
/// Interruption is detected via `err.kind() == std::io::ErrorKind::Interrupted`
/// (task #1327, seventeenth review P3-1) rather than a raw errno comparison:
/// std's own `decode_error_kind` maps `EINTR` to `Interrupted` on every Unix,
/// portable by construction, with no `libc`-crate dependency (this
/// crate deliberately has none). On the real call path --
/// `std::io::Error::last_os_error()` on Linux -- `EINTR` is the ONLY
/// errno that decodes to `Interrupted`, so the retry set is
/// byte-for-byte identical to the pre-#1327 `raw_os_error() ==
/// Some(4)` check. Every other error kind fails closed exactly as
/// before the fix.
pub fn should_retry_eintr(err: &std::io::Error, consecutive_eintr: u32) -> bool {
    err.kind() == std::io::ErrorKind::Interrupted && consecutive_eintr < EINTR_RETRY_LIMIT
}
