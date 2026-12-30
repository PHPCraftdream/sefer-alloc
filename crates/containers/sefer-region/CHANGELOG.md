# Changelog

All notable changes to `sefer-region` are documented here.

## 0.2.1 (unreleased)

### Fixed

- README: the install lines name version 0.2 (0.2.0 was published with 0.1) and
  the homepage link points at the crate's current directory.
- Documentation of the capacity errors and panics is shorter and exact. No API
  or behaviour change.
- Documentation: creating a region may already allocate (it said the opposite);
  what a lock guard held across `.await` really blocks; the iteration ratios in
  the README are 1.7 and 7.4, as its own table gives them. The numbers for
  creating regions from eight threads are those of the cited report.

## 0.2.0

Published in August 2026. Its changes are in the root `CHANGELOG.md` and
`docs/changelog/2026-08.md` of the repository.
