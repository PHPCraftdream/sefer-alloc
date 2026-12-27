//! #664 `exit_trim` (Windows only): the claim-release trim at
//! `src/global/tls_heap.rs:297` drains sidecar ingress exactly once
//! (`dbg_sidecar_ingress_stats().0`, diag.rs oracle). `hits` is the
//! post-join counter minus the counter snapshot returned by the closure
//! — NOT a pre-spawn baseline, because the loaded claim itself trims —
//! asserted `0`/`1` before emit; `ns` is closure-end (the `Instant` the
//! closure returns) through post-join, `window_ns` is spawn through
//! post-join. One fresh producer process PER rep (`1..=5`), diagnostic
//! build only (`production internals bench-internals`).

pub(super) fn run(rep: usize) {
    for (seq, loaded) in [(rep * 2, false), (rep * 2 + 1, true)] {
        let spawn = std::time::Instant::now();
        let h = std::thread::spawn(move || {
            if loaded {
                // Bind the fresh loaded thread to explicit SeferAlloc
                // first (a warm block on its own heap); the control arm
                // must never bind. Released before the counter snapshot.
                let warm = super::take(super::size(0, 0));
                let _work_keeps = super::worker("short", 0);
                super::give(warm);
            }
            (
                super::GLOBAL.dbg_sidecar_ingress_stats().0,
                std::time::Instant::now(),
            )
        });
        let (in_counter, tail) = h.join().expect("worker thread");
        let ns = tail.elapsed().as_nanos();
        let window_ns = spawn.elapsed().as_nanos();
        let hits = super::GLOBAL.dbg_sidecar_ingress_stats().0 - in_counter;
        assert_eq!(hits, u64::from(loaded), "exit_trim drain not exactly once");
        super::p664::emit("exit_trim", rep, seq, hits, ns, window_ns);
    }
}
