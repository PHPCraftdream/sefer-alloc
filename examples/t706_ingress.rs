//! T706 benchmark entry point. The implementation is isolated from all-targets.

#[cfg(all(feature = "production", not(feature = "numa-aware")))]
#[path = "t706/driver.rs"]
mod driver;

#[cfg(all(feature = "production", not(feature = "numa-aware")))]
fn main() -> std::process::ExitCode {
    driver::main()
}

#[cfg(not(all(feature = "production", not(feature = "numa-aware"))))]
fn main() {
    eprintln!("t706_ingress requires production and does not support numa-aware");
}
