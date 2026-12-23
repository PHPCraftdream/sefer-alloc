//! [`LargeRegionMode`].

/// Whether a heap places Large blocks inside shared huge-page regions.
///
/// In progress: no mode has any effect yet.
#[non_exhaustive]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum LargeRegionMode {
    /// Never. The default until `Auto` works.
    #[default]
    Off,
    /// Only while the heap's fresh Large blocks turn out to be densely
    /// written. Accepted and resolved, but has no effect yet.
    Auto,
    /// Every eligible block, however the program uses it.
    Always,
}
