impl RoutePin {
    pub unsafe fn publish_large(self) -> bool {
        let published = self
            .entry
            .large_state()
            .is_some_and(|state| state.publish_pending());
        if published {
            self.entry.after_publish();
        }
        published
    }
}
