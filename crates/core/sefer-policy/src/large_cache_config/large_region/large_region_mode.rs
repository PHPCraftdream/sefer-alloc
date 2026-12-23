//! [`LargeRegionMode`].

/// Whether a heap places Large blocks inside shared huge-page regions.
#[non_exhaustive]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum LargeRegionMode {
    /// Never.
    Off,
    /// Only while the heap's fresh Large blocks turn out to be densely
    /// written: the default.
    #[default]
    Auto,
    /// Every eligible block, however the program uses it.
    Always,
}
