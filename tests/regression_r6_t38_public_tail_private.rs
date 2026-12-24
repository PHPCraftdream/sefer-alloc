//! R6-T38 review fix — automated oracle for the compile-fail fixture at
//! `tests/compile_fail/r6_t38_public_tail_private/`.
//!
//! A compile-FAIL property cannot be asserted by a normal `#[test]`: a test
//! binary that fails to compile never runs, so the assertion "this code must
//! not compile" has to be made from a process that compiles fine and then
//! invokes `cargo build` on the fixture as a CHILD process — the same
//! out-of-process technique `tests/regression_r2_01_segment_bases_lifetime.rs`
//! established (see that file's own module doc for the full rationale).
//!
//! ## Why a standalone fixture crate, not a root `[[example]]`
//!
//! As with the R2-01 sibling fixture, this probe fails UNCONDITIONALLY once
//! `alloc-global` is enabled: there is no feature combination under which it
//! compiles. A standalone fixture crate under `tests/compile_fail/` — carrying
//! its own empty `[workspace]` table so Cargo's workspace/target discovery
//! never reaches it — is never part of `sefer-alloc`'s own target set, so no
//! `--all-targets`/`cargo test` invocation on the root crate ever touches it.
//!
//! This test pins the state for a build without `internals`: the root
//! `AllocCore` is the thin type, so each engine method the fixture names must
//! fail with **E0599** (no such method), and the fixture must not compile.
//! `RouteDirectory::register` is not probed: without `internals` the whole
//! `registry` module is private.

use std::path::PathBuf;
use std::process::Command;

fn fixture_manifest() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests")
        .join("compile_fail")
        .join("r6_t38_public_tail_private")
        .join("Cargo.toml")
}

#[test]
fn crate_tail_methods_not_externally_callable() {
    let manifest = fixture_manifest();
    assert!(
        manifest.is_file(),
        "compile-fail fixture missing from checkout: {}",
        manifest.display()
    );

    // Isolated child target dir (CARGO_TARGET_TMPDIR is a Cargo-provided,
    // per-test-binary temp dir — cached across runs, gitignored), mirroring
    // the established R2-01 runner pattern. RUSTFLAGS/CARGO_ENCODED_RUSTFLAGS
    // stripped so an inherited `--cfg loom` (or similar) cannot make this
    // fixture fail for the WRONG reason.
    let child_target = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("r6_t38_fixture");
    let cargo = std::env::var("CARGO").unwrap_or_else(|_| "cargo".to_string());
    let output = Command::new(&cargo)
        .args(["build", "--offline", "--manifest-path"])
        .arg(&manifest)
        .env("CARGO_TARGET_DIR", &child_target)
        .env_remove("RUSTFLAGS")
        .env_remove("CARGO_ENCODED_RUSTFLAGS")
        .env("CARGO_TERM_COLOR", "never")
        .output()
        .expect("failed to spawn `cargo build` for the R6-T38 fixture");

    let stderr = String::from_utf8_lossy(&output.stderr);

    assert!(
        !output.status.success(),
        "the R6-T38 fixture COMPILED — the engine's methods are still \
         externally callable without `internals`. stderr:\n{stderr}"
    );
    assert!(
        stderr.contains("E0599"),
        "the R6-T38 fixture failed to compile, but NOT with an E0599 \
         (\"no method\") diagnostic. stderr:\n{stderr}"
    );
    for method in ["segment_bases", "evict_all", "canonical_block_of"] {
        assert!(
            stderr.contains(&format!("no method named `{method}` found")),
            "`AllocCore::{method}` is still externally callable without \
             `internals`. stderr:\n{stderr}"
        );
    }
}
