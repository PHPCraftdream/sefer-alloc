//! Checks Rust sources against a catalog of rules about atomic orderings and
//! the order of operations. Load a [`Catalog`], then call [`check_tree`]; the
//! catalog format is described in the crate's README.

#![forbid(unsafe_code)]
#![warn(missing_docs)]

mod catalog;
mod facts;
mod repo;
mod rules;
mod selftest;

use std::collections::BTreeMap;
use std::path::Path;

pub use catalog::{Catalog, CatalogSettings};
pub use rules::Violation;
pub use selftest::Outcome as FixtureOutcome;

/// Checks every catalog rule against Rust sources found beneath `root`.
pub fn check_tree(root: impl AsRef<Path>, catalog: &Catalog) -> Result<Vec<Violation>, String> {
    let repo = repo::Repo::from_disk(
        root.as_ref(),
        BTreeMap::new(),
        catalog.rules.clone(),
        catalog.settings(),
    );
    Ok(catalog
        .rules()
        .iter()
        .flat_map(|rule| rules::check(rule, &repo))
        .collect())
}

/// Checks every fixture case against the catalog.
pub fn check_fixtures(
    fixtures: impl AsRef<Path>,
    catalog: &Catalog,
) -> Result<FixtureOutcome, String> {
    selftest::run(fixtures.as_ref(), catalog.rules(), catalog.settings())
}

/// Returns `(rule id, first line, last line)` for every place in `file` that a
/// rule protects. `file` is relative to `root`; `contents` replaces its text.
pub fn spans(
    root: impl AsRef<Path>,
    catalog: &Catalog,
    file: &str,
    contents: Option<String>,
) -> Vec<(String, usize, usize)> {
    let overrides = contents
        .map(|contents| BTreeMap::from([(file.to_string(), contents)]))
        .unwrap_or_default();
    let repo = repo::Repo::from_disk(
        root.as_ref(),
        overrides,
        catalog.rules.clone(),
        catalog.settings(),
    );
    catalog
        .rules()
        .iter()
        .flat_map(|rule| {
            let id = rule
                .get("id")
                .and_then(serde_json::Value::as_str)
                .unwrap_or("?");
            rules::spans(rule, file, &repo)
                .into_iter()
                .map(move |(first, last)| (id.to_string(), first, last))
        })
        .collect()
}
