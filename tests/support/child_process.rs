//! This test program as a child process.

use std::process::Command;

/// A command that starts the current test program. Cargo gives the runner of a
/// cross target (qemu on aarch64) to the test program itself, not to a child it
/// starts.
pub fn child_process() -> Command {
    let exe = std::env::current_exe().expect("test program");
    if cfg!(all(target_os = "linux", target_arch = "aarch64")) {
        if let Ok(runner) = std::env::var("CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_RUNNER") {
            let mut words = runner.split_ascii_whitespace();
            let mut command = Command::new(words.next().expect("empty target runner"));
            command.args(words).arg(exe);
            return command;
        }
    }
    Command::new(exe)
}
