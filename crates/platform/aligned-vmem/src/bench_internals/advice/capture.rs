//! Native diagnostic namespace; emitter wiring is separate from pure log mechanics.
#![forbid(unsafe_code)]
use super::stream::{
    AdviceCaptureSnapshot, AdviceEvent, AdviceEventLog, AdviceReleaseMarker, AdviceReleaseScope,
};

#[cfg(feature = "large-cache-idle-release")]
use core::cell::Cell;

/// P422/task #391 — owner release-cause tags for RELEASED events (three-bit
/// tag space, `AdviceEvent::RELEASE_CAUSE_SHIFT`). Bench-internals diagnostic
/// attribution ONLY: a tag never changes a native outcome, a retry, or any
/// allocator policy. `0` = unspecified (every release that is not explicitly
/// tagged by a cause-recording call site, including all legacy call sites).
/// Gated on the crate's EMPTY `large-cache-idle-release` mirror feature
/// (forwarded from the owner's own idle-release feature only): with the idle
/// feature OFF, this type, the pending-tag storage and every tagged event
/// site do not exist and the capture path is code-identical to version 1.
#[cfg(feature = "large-cache-idle-release")]
pub struct AdviceReleaseCause;
#[cfg(feature = "large-cache-idle-release")]
impl AdviceReleaseCause {
    pub const UNSPECIFIED: u8 = 0;
    /// P416 §4.2 idle policy: one FIFO-oldest whole cached span released by
    /// the opt-in owner-idle-release mode after a full quiet interval.
    pub const IDLE_RELEASE: u8 = 1;
    /// Admission-pressure FIFO eviction: the byte-budget/slot-capacity
    /// evict-and-retry loop on a Large deposit (P416 §4.2 rule 4).
    pub const FIFO_ADMISSION: u8 = 2;
    /// Existing Lazy-decay step release (`run_decay_step`/`evict_at_least`).
    pub const LAZY_DECAY: u8 = 3;
    /// Full-cache teardown/trim release (`evict_all` / full trim paths).
    pub const TRIM: u8 = 4;
}

// Pending cause tag for the NEXT release attempt on this thread. Exactly-once
// discipline: armed only by `set_release_tag` while capture is running, and
// cleared (reset to unspecified) by whichever happens first of (a) the
// consuming `release_begin` — which reads it before any early return — or
// (b) a declined `large_release_scope` while capture is inactive. Thus a tag
// can never survive to be misattributed to a later, unrelated release.
// Thread-affine
// scalar `Cell`, mirroring `AdviceReleaseScope`'s storage discipline: no
// atomics, no cross-thread publication, single-writer owner-thread usage.
// `thread_local!` (not a bare `static Cell`, which is `!Sync` and cannot
// compile): the tag MUST stay thread-affine — a tag armed by one thread
// must never be consumed by another thread's release.
#[cfg(feature = "large-cache-idle-release")]
std::thread_local! {
    static PENDING_RELEASE_TAG: Cell<(u8, usize)> = const { Cell::new((0, 0)) };
}

static EVENTS: AdviceEventLog<65536> = AdviceEventLog::new();

/// One append-only capture per disposable native child. The controller starts it
/// before any payload allocation and quiesces/joins producers before reading.
/// No API here proves those premises or authenticates caller-supplied events.
/// Collection uses the process allocator; the judge must keep it on System.
pub struct AdviceCapture;

impl AdviceCapture {
    pub const fn native_available() -> bool {
        cfg!(all(
            any(target_os = "linux", target_os = "android"),
            not(miri),
            not(aligned_vmem_mock)
        ))
    }

    fn native() -> Result<(), &'static str> {
        if Self::native_available() {
            Ok(())
        } else {
            Err("advice lifetime capture requires native Linux/Android")
        }
    }

    pub fn begin_native() -> Result<(), &'static str> {
        Self::native()?;
        EVENTS.begin()
    }

    /// Allocation-free inert event recording; never return a diagnostic failure
    /// into allocator policy, change a native outcome or retry a native operation.
    pub fn record(event: Result<AdviceEvent, &'static str>) {
        if Self::native_available() {
            EVENTS.record(event);
        }
    }

    pub(crate) fn context_lost() {
        Self::record(Err("release source context unavailable"));
    }

    /// Inert thread-affine classification at the real Large release boundary.
    /// The guard changes no mapping, policy or release outcome.
    pub fn large_release_scope(reservation: usize, len: usize) -> Option<AdviceReleaseScope> {
        if !Self::native_available() || !EVENTS.is_started() {
            // Defensive: drop any pending cause tag so it cannot leak into a
            // later release once capture resumes. With capture inactive this
            // tag was already unreachable (`set_release_tag` refuses to arm
            // then); if capture stopped between an arm and this call, the
            // associated release is not being captured either, so clearing
            // never loses an attributed event.
            #[cfg(feature = "large-cache-idle-release")]
            let _ =
                PENDING_RELEASE_TAG.try_with(|slot| slot.set((AdviceReleaseCause::UNSPECIFIED, 0)));
            return None;
        }
        match AdviceReleaseScope::enter(reservation, len) {
            Ok(scope) => Some(scope),
            Err(_) => {
                Self::context_lost();
                None
            }
        }
    }

    /// P422/task #391: arm the release-cause tag consumed by the NEXT release
    /// attempt on this thread. Best-effort inert recording: never returns a
    /// failure into the caller, never affects release outcome, and is reset
    /// to unspecified by the consuming `release_begin` regardless of whether
    /// an event is ultimately recorded. The tag and usable size are stored
    /// distinctly from the captured mapping length. Reserved tags (`> 4`)
    /// are rejected: the tag is silently downgraded to unspecified.
    ///
    /// The tag is armed ONLY while a capture is actually running
    /// (`EVENTS.is_started()`). When capture is inactive no `release_begin`
    /// on this thread can ever record a tagged event, so arming then could
    /// leave a stale tag that a later, unrelated capture release would
    /// misattribute; refusing to arm closes that path at the source.
    #[cfg(feature = "large-cache-idle-release")]
    pub fn set_release_tag(cause: u8, usable_size: usize) {
        if Self::native_available() && EVENTS.is_started() && cause <= AdviceReleaseCause::TRIM {
            let _ = PENDING_RELEASE_TAG.try_with(|slot| slot.set((cause, usable_size)));
        }
    }

    /// Capture before the actual release attempt, while its original key is live.
    #[cfg(feature = "large-cache-idle-release")]
    pub fn release_begin(reservation: usize, len: usize) -> Option<AdviceReleaseMarker> {
        // Consume the pending tag FIRST so an unrecorded early return below
        // still clears it — no stale tag may leak into a later, unrelated
        // release event. `try_with` failure (thread-local torn down) degrades
        // to unspecified exactly like `AdviceReleaseScope`'s semantics.
        let tag = PENDING_RELEASE_TAG
            .try_with(|slot| slot.replace((AdviceReleaseCause::UNSPECIFIED, 0)))
            .unwrap_or((AdviceReleaseCause::UNSPECIFIED, 0));
        if Self::native().is_err() {
            return None;
        }
        let begin = EVENTS.release_begin_hint()?;
        match AdviceReleaseScope::matches(reservation, len) {
            Ok(large) => Some(AdviceReleaseMarker {
                begin,
                large,
                cause: tag.0,
                usable_size: tag.1,
            }),
            Err(_) => {
                Self::context_lost();
                None
            }
        }
    }

    /// Capture before the actual release attempt, while its original key is live.
    /// Legacy (idle feature OFF): byte-for-byte the pre-tagging path — no
    /// pending-tag access, no extra marker fields, version-1 encoding.
    #[cfg(not(feature = "large-cache-idle-release"))]
    pub fn release_begin(reservation: usize, len: usize) -> Option<AdviceReleaseMarker> {
        if Self::native().is_err() {
            return None;
        }
        let begin = EVENTS.release_begin_hint()?;
        match AdviceReleaseScope::matches(reservation, len) {
            Ok(large) => Some(AdviceReleaseMarker { begin, large }),
            Err(_) => {
                Self::context_lost();
                None
            }
        }
    }

    /// Capture after the actual release attempt; tagged (idle feature ON).
    #[cfg(feature = "large-cache-idle-release")]
    pub fn release_end(
        marker: Option<AdviceReleaseMarker>,
        reservation: usize,
        len: usize,
        confirmed: bool,
    ) {
        if let Some(marker) = marker {
            let event = if marker.large {
                AdviceEvent::large_released_at_tagged(
                    reservation,
                    len,
                    confirmed,
                    marker.begin,
                    marker.usable_size,
                    marker.cause,
                )
            } else {
                AdviceEvent::released_at_tagged(
                    reservation,
                    len,
                    confirmed,
                    marker.begin,
                    marker.usable_size,
                    marker.cause,
                )
            };
            Self::record(event);
        }
    }

    /// Legacy (idle feature OFF): version-1 untagged RELEASED encoding,
    /// code-identical to before this task.
    #[cfg(not(feature = "large-cache-idle-release"))]
    pub fn release_end(
        marker: Option<AdviceReleaseMarker>,
        reservation: usize,
        len: usize,
        confirmed: bool,
    ) {
        if let Some(marker) = marker {
            let event = if marker.large {
                AdviceEvent::large_released_at(reservation, len, confirmed, marker.begin)
            } else {
                AdviceEvent::released_at(reservation, len, confirmed, marker.begin)
            };
            Self::record(event);
        }
    }

    pub fn boundary() -> Result<u64, &'static str> {
        Self::native()?;
        EVENTS.boundary()
    }

    /// Caller keeps producers quiescent throughout collection. Scalar publication
    /// checks cannot prove the absence of future writers or external allocator work.
    pub fn snapshot() -> Result<AdviceCaptureSnapshot, &'static str> {
        let boundary = Self::boundary()?;
        let count = usize::try_from(boundary).map_err(|_| "capture count conversion overflow")?;
        let mut records = Vec::new();
        records
            .try_reserve_exact(count)
            .map_err(|_| "capture metadata allocation failed")?;
        for index in 0..boundary {
            records.push(EVENTS.read(index, boundary)?);
        }
        if Self::boundary()? != boundary {
            return EVENTS.changed_boundary();
        }
        Ok(AdviceCaptureSnapshot {
            encoding_version: AdviceEvent::ENCODING_VERSION,
            records,
            boundary,
            slot_storage_bytes: AdviceEventLog::<65536>::slot_storage_bytes(),
            total_storage_bytes: AdviceEventLog::<65536>::total_storage_bytes(),
            tls_context_bytes_per_thread: AdviceReleaseScope::scalar_storage_bytes_per_thread(),
        })
    }
}
