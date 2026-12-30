# Changelog

All notable changes to this project will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 0.1.0 (unreleased)

First release. Until now the tool was internal to the `sefer-alloc` repository.

### Added

- Command-line program with the commands `check`, `selftest` and `spans`.
- Library: `Catalog`, `CatalogSettings`, `check_tree`, `check_fixtures`, `spans`,
  `Violation`, `FixtureOutcome`.
- Ten kinds of rules, R1 to R10, described in the README.
- Catalog settings for the names of checking macros, the cfg that enables them,
  the source directories and the fixture directory.
- A misspelt field, an unknown rule kind, a value of the wrong type, an empty
  catalog and an unknown command-line option are errors, not silent success.
- `source_dirs` may be written `src`, `src/` or `./src`; rules name their files
  as `src/lib.rs` in every case. `selftest` reads only files named
  `mutant_*.rs`, so an editor's backup copy is not taken for a mutant.
