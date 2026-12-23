//! `thp_madvise_mode` — whether huge pages are given only where advised, the
//! precondition for reading residency as what the program touched.

/// `true` iff the host's transparent-huge-page mode reads `[madvise]`; `false`
/// for `always`, `never`, unreadable, miri, and every target but Linux (Android
/// included). Does not allocate.
#[must_use]
pub fn thp_madvise_mode() -> bool {
    #[cfg(all(target_os = "linux", not(miri)))]
    {
        use std::io::Read;
        let mut text = [0u8; 64];
        let Ok(mut file) = std::fs::File::open("/sys/kernel/mm/transparent_hugepage/enabled")
        else {
            return false;
        };
        let Ok(n) = file.read(&mut text) else {
            return false;
        };
        text[..n].windows(9).any(|w| w == b"[madvise]")
    }
    #[cfg(not(all(target_os = "linux", not(miri))))]
    {
        false
    }
}
