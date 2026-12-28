//! T715 dense ingress/copy latency probe.

#[cfg(all(feature = "production-fast", not(feature = "numa-aware")))]
#[path = "t715/driver.rs"]
mod driver;

#[cfg(all(feature = "production-fast", not(feature = "numa-aware")))]
fn main() -> std::process::ExitCode {
    driver::main()
}

#[cfg(not(all(feature = "production-fast", not(feature = "numa-aware"))))]
fn main() {
    eprintln!("t715_ingress requires production-fast and does not support numa-aware");
}
