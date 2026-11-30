//! `IssueTransaction::commit` takes a witness that carries only an address token, so nothing in its
//! signature ties the witness to the table or to the mapping's lifetime. The contract therefore lives
//! on the function: it must stay `unsafe fn` with a `# Safety` section. A safe `pub fn commit` would let
//! safe code commit a witness against an arbitrary table. This reads the source because the property is
//! the signature itself; a call site that forgot its `unsafe` block already fails to compile.

use std::fs;
use std::path::PathBuf;

fn read(rel: &str) -> String {
    let mut p = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    p.push(rel);
    fs::read_to_string(&p).unwrap_or_else(|e| panic!("read {}: {e}", p.display()))
}

const FILE: &str =
    "crates/core/sefer-segment/src/segment/segment_table/impl_group/issue_transaction.rs";

#[test]
fn issue_transaction_commit_is_an_unsafe_fn_with_a_safety_contract() {
    let src = read(FILE);
    let at = src
        .find("fn commit(self, table: &SegmentTable)")
        .expect("IssueTransaction::commit signature");
    let sig = &src[at.saturating_sub(24)..at + "fn commit(self, table: &SegmentTable)".len()];
    assert!(
        sig.contains("pub unsafe fn commit(self, table: &SegmentTable)"),
        "IssueTransaction::commit must be `pub unsafe fn`, found: {sig:?}"
    );
    let docs = &src[at.saturating_sub(1400)..at];
    assert!(
        docs.contains("# Safety"),
        "IssueTransaction::commit must document a `# Safety` contract"
    );
    assert!(
        docs.contains("still mapped and registered"),
        "the contract must name the mapping lifetime and registration requirement"
    );
}

#[test]
fn small_impl_call_sites_keep_a_safety_comment_on_commit() {
    let src = read(
        "crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs",
    );
    let sites = src.matches("tx.commit(&self.table)").count();
    assert_eq!(sites, 2, "the two scalar issue paths commit a witness");
    for (i, _) in src.match_indices("tx.commit(&self.table)") {
        let before = &src[i.saturating_sub(420)..i];
        assert!(
            before.contains("// SAFETY:") && before.contains("unsafe {"),
            "every IssueTransaction::commit call must sit in an `unsafe` block with a SAFETY comment"
        );
    }
}
