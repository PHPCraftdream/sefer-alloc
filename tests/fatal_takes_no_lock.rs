//! Task #610: `fatal` ends the process even while another thread holds std's
//! stderr lock for good, and its message still arrives.
//!
//! Red without the fix: `fatal` waits for the lock and the child never ends.
#![cfg(all(feature = "alloc-core", any(unix, windows), not(miri)))]

#[path = "support/child_process.rs"]
mod child_process;

use std::io::Read;
use std::process::Stdio;
use std::time::{Duration, Instant};

const CHILD: &str = "SEFER_610_FATAL_CHILD";
const NAME: &str = "fatal_ends_the_process_while_stderr_is_locked";

#[test]
fn fatal_ends_the_process_while_stderr_is_locked() {
    if std::env::var_os(CHILD).is_some() {
        let (locked, wait) = std::sync::mpsc::channel();
        std::thread::spawn(move || {
            let _lock = std::io::stderr().lock();
            locked.send(()).unwrap();
            loop {
                std::thread::park();
            }
        });
        wait.recv().unwrap();
        sefer_platform::fatal::fatal(b"fatal_takes_no_lock: message\n");
    }
    let mut child = child_process::child_process()
        .args(["--exact", NAME, "--nocapture"])
        .env(CHILD, "1")
        .stderr(Stdio::piped())
        .stdout(Stdio::null())
        .spawn()
        .unwrap();
    let start = Instant::now();
    let status = loop {
        if let Some(status) = child.try_wait().unwrap() {
            break status;
        }
        if start.elapsed() > Duration::from_secs(30) {
            child.kill().unwrap();
            panic!("fatal waits for the stderr lock");
        }
        std::thread::sleep(Duration::from_millis(10));
    };
    assert!(!status.success());
    let mut text = String::new();
    child
        .stderr
        .take()
        .unwrap()
        .read_to_string(&mut text)
        .unwrap();
    assert!(text.contains("fatal_takes_no_lock: message"), "{text}");
}
