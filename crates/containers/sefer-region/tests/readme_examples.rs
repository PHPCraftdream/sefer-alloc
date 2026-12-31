//! The README examples as real tests, and the README text checked against them.

#[test]
fn readme_region_example() {
    use sefer_region::{Handle, Region};

    let mut region = Region::new();
    let h: Handle<String> = region.insert("hello".to_string());

    // I1: fresh handle resolves to the inserted value.
    assert_eq!(region.get(h).map(String::as_str), Some("hello"));

    let v = region.remove(h).unwrap();
    assert_eq!(v, "hello");

    // I2 + I3: stale handle resolves to None.
    assert!(region.get(h).is_none());
}

#[cfg(feature = "std")]
#[test]
fn readme_sync_region_example() {
    use sefer_region::SyncRegion;
    use std::sync::Arc;

    let sr: Arc<SyncRegion<u32>> = Arc::new(SyncRegion::new());
    let reader = Arc::clone(&sr); // give a clone to every thread that uses it

    // One-shot convenience: no guard needed for single operations.
    let h = sr.insert(42u32);
    assert_eq!(sr.get_cloned(h), Some(42u32));
    assert_eq!(sr.len(), 1);

    // Multi-op transaction: hold the write guard for interleaving isolation
    // (serializes the critical section). Panics mid-transaction do NOT roll
    // back already-applied changes — all-or-nothing rollback is not provided.
    {
        let mut w = sr.write();
        let _ = w.insert(1u32);
        let _ = w.insert(2u32);
    } // guard dropped, lock released

    assert_eq!(reader.len(), 3);
}

/// The lines of a block without indentation, imports included.
fn lines(text: &str) -> Vec<String> {
    let mut lines: Vec<String> = text
        .lines()
        .map(str::trim)
        .filter(|line| !line.is_empty())
        .map(str::to_owned)
        .collect();
    // rustfmt orders the names of an import, the README need not.
    for line in lines.iter_mut().filter(|line| line.starts_with("use ")) {
        if let Some((path, names)) = line.split_once('{') {
            let Some(names) = names.strip_suffix("};") else {
                continue;
            };
            let mut names: Vec<_> = names.split(',').map(str::trim).collect();
            names.sort_unstable();
            *line = format!("{path}{{{}}};", names.join(", "));
        }
    }
    lines
}

/// Block `n` of the README is the body of test `n`, in this order.
fn check(readme: &str) -> Result<(), String> {
    let source = include_str!("readme_examples.rs").replace("\r\n", "\n");
    let readme = readme.replace("\r\n", "\n");
    let blocks: Vec<&str> = readme
        .split("```rust\n")
        .skip(1)
        .map(|rest| rest.split("```").next().unwrap())
        .collect();
    let tests = ["readme_region_example", "readme_sync_region_example"];
    if blocks.len() != tests.len() {
        return Err(format!("{} examples, {} tests", blocks.len(), tests.len()));
    }
    for (block, test) in blocks.into_iter().zip(tests) {
        let body = source
            .split_once(&format!("fn {test}() {{\n"))
            .and_then(|(_, rest)| rest.split_once("\n}\n"))
            .map(|(body, _)| body)
            .ok_or_else(|| format!("no test {test}"))?;
        if lines(block) != lines(body) {
            return Err(format!("{test}: not tested as shown:\n{block}"));
        }
    }
    Ok(())
}

/// Rejects: a README example that differs from the tests above.
#[test]
fn readme_shows_the_tested_code() {
    check(include_str!("../README.md")).unwrap();
}

/// Rejects: a check that does not see a wrong import, the first example shown
/// twice, or a changed line.
#[test]
fn a_changed_readme_example_is_refused() {
    let readme = include_str!("../README.md").replace("\r\n", "\n");
    let first = readme
        .split("```rust\n")
        .nth(1)
        .unwrap()
        .split("```")
        .next()
        .unwrap();
    let second = readme
        .split("```rust\n")
        .nth(2)
        .unwrap()
        .split("```")
        .next()
        .unwrap();
    for (from, to) in [
        (
            "use sefer_region::SyncRegion;",
            "use sefer_region::sync::SyncRegion;",
        ),
        (
            "use sefer_region::{Region, Handle};",
            "use sefer_region::{Region, Handle",
        ),
        ("use std::sync::Arc;\n", ""),
        (second, first),
        (
            "assert_eq!(reader.len(), 3);",
            "assert_eq!(reader.len(), 2);",
        ),
    ] {
        assert!(readme.contains(from), "{from}");
        assert!(
            check(&readme.replacen(from, to, 1)).is_err(),
            "{from} -> {to}"
        );
    }
}
