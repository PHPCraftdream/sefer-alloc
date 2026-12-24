// expect: expected 1 matching site(s), found 0
impl<'a> BitmapScan<'a> {
    pub(crate) fn next_cut(&mut self) -> Option<BitmapCut<'a>> {
        let pending = self.pending.next().unwrap();
        let bits = if pending.load(Ordering::Acquire) == 0 {
            0
        } else {
            pending.load(Ordering::Acquire)
        };
        crate::ghost::ghost_event!("sidecar/cut-bits", core::ptr::from_ref(pending).addr(), bits.count_ones());
        Some(BitmapCut { bits })
    }
}
