//! [`LargeRegionMode`].

/// Whether a heap places Large blocks inside shared huge-page regions.
///
/// In progress: `Auto` behaves as `Off` so far.
#[non_exhaustive]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum LargeRegionMode {
    /// Never. The default until `Auto` works.
    #[default]
    Off,
    /// Only while the heap's fresh Large blocks turn out to be densely
    /// written. Accepted and resolved, but behaves as `Off` so far.
    Auto,
    /// Every eligible block, however the program uses it.
    Always,
}
