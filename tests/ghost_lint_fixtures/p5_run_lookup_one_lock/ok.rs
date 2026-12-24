impl RouteDirectory {
    pub fn lookup(&self, ptr: *mut u8) -> Option<RoutePin> {
        let (addr, key) = (ptr.addr(), ptr.addr() & !(SEGMENT - 1));
        let guard = self.shards[Self::shard_index(key)].lock_unless_exiting(exiting, giveup)?;
        let (raw, key) = match guard.find(key) {
            Some(raw) => (raw, key),
            None => {
                let root = addr.wrapping_sub(4096);
                (guard.find(root)?, root)
            }
        };
        let pin = EntryHandle::pin_from_array(raw);
        drop(guard);
        Some(RoutePin { entry: pin })
    }
}
