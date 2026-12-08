// expect: rule requires ["Relaxed"]
// excerpt of thp_runtime.rs for the ghost lint fixture
impl ThpRuntime {
    /// Record a control observation declined because its saved policy
    /// version differs from the current runtime-policy version (task #343
    /// Stage B training rule). Diagnostic only.
    #[allow(dead_code)]
    pub fn note_stale_policy_observation() {
        STALE_POLICY_OBSERVATIONS.fetch_add(1, Ordering::Acquire);
    }

    /// Diagnostic counter of policy-version-stale observations (one Relaxed
    /// load). Independent, never gating allocator behavior.
    #[allow(dead_code)]
    pub fn stale_policy_observations() -> u64 {
        STALE_POLICY_OBSERVATIONS.load(Ordering::Relaxed)
    }

}
