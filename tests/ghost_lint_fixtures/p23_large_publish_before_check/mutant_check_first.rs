// expect: is not preceded
impl RoutePin {
    pub unsafe fn publish_large(self) -> bool {
        self.entry.after_publish();
        self.entry
            .large_state()
            .is_some_and(|state| state.publish_pending())
    }
}
