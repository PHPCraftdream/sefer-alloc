//! Crate-local self-test for the ghost macros and the shadow table:
//! a `ghost_assert!` invoked through the crate boundary expands to the
//! crate's own `fail`/`record` (the `$crate` paths), events land in the
//! shadow table, and `reset` clears it. Ghost builds only:
//! `RUSTFLAGS="--cfg sefer_ghost" cargo test -p sefer-ghost`.
#![cfg(any(loom, miri, kani, sefer_ghost))]

use sefer_ghost::ghost::{count, overflowed, reset};
use sefer_ghost::ghost::{ghost_assert, ghost_event};

#[test]
fn shadow_table_collisions_identity_and_macros() {
    reset();
    // These distinct pairs have the same old (FNV(rule) ^ key*constant)|1 key.
    ghost_event!("ghost/a", 0, 2);
    ghost_event!("ghost/b", 3_346_733_786_309_627_893_u64, 5);

    assert_eq!(count("ghost/a", 0), 2);
    assert_eq!(count("ghost/b", 3_346_733_786_309_627_893_u64), 5);
    assert_eq!(overflowed(), 0);

    static RULE_A: &str = "ghost/shared-content";
    static RULE_B: &str = "ghost/shared-content";

    reset();
    // Separate static declarations with identical contents have value identity.
    sefer_ghost::ghost::record(RULE_A, 17, 2);
    sefer_ghost::ghost::record(RULE_B, 17, 3);
    assert_eq!(count(RULE_A, 17), 5);
    assert_eq!(overflowed(), 0);

    reset();
    assert_eq!(count("ghost/probe", 1), 0);
    ghost_event!("ghost/probe", 1, 2);
    ghost_assert!("ghost/probe", true, "never fires");
    assert_eq!(
        count("ghost/probe", 1),
        2,
        "ghost_event! recorded via $crate"
    );
    ghost_assert!("ghost/probe", 1 + 1 == 2);
    let r = std::panic::catch_unwind(|| ghost_assert!("ghost/assert", false));
    assert!(r.is_err(), "a false ghost_assert! must panic");
    assert_eq!(
        count("ghost/probe", 1),
        2,
        "a passing assert records nothing"
    );
    assert_eq!(overflowed(), 0);
    reset();
    assert_eq!(count("ghost/probe", 1), 0, "reset clears the table");
}
