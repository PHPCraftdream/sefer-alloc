impl ThpPolicyCell {
    fn publish_locked(&self, words: [u64; 6]) {
        b.seq.store(seq + 1, Ordering::Release);
        fence(Ordering::Acquire);
        b.w[0].store(words[0], Ordering::Relaxed);
        b.w[1].store(words[1], Ordering::Relaxed);
        b.w[2].store(words[2], Ordering::Relaxed);
        b.w[3].store(words[3], Ordering::Relaxed);
        b.w[4].store(words[4], Ordering::Relaxed);
        b.w[5].store(words[5], Ordering::Relaxed);
    }
}
