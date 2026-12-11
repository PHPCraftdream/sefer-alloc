mod capture;
mod ledger;
mod replay;

pub use replay::{AdviceReplay, AdviceReplaySnapshot, AdviceWindowSnapshot};

pub use capture::AdviceCapture;
// Task #391 stage 2: the cause-tag surface is exported only when the crate's
// EMPTY `large-cache-idle-release` mirror feature is on (forwarded from the
// owner's own idle-release feature); idle OFF → no new public API.
#[cfg(feature = "large-cache-idle-release")]
pub use capture::AdviceReleaseCause;
mod snapshot;
mod stream;

pub use stream::{
    AdviceCaptureSnapshot, AdviceEvent, AdviceEventLog, AdviceReleaseMarker, AdviceReleaseScope,
};

pub use ledger::AdviceLifetimeLedger;
pub use snapshot::AdviceLifetimeSnapshot;
