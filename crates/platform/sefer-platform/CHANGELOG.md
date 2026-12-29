# Changelog

All notable changes to `sefer-platform` are documented here.

## 0.1.0 (unreleased)

- `Segment::try_disable_transparent_huge_pages_range(offset, length)` — forwarder of the new aligned-vmem range-limited `MADV_NOHUGEPAGE` form (task #701; feature `large-realloc-growth-room`, off by default, forwarded to `aligned-vmem`'s same-named leaf): lets an enlarged reservation pin the no-THP policy on its ordinary usable-span prefix without widening it over the growth tail. Joins the retained whole-span `Segment::try_disable_transparent_huge_pages` forwarder, whose range is the whole usable span (`[0, len())`); the same vmem backend contract and typed errors apply.

- `0.1.0` — initial extraction from `sefer-alloc` by plan step P1.4
  (`docs/plans/2026-11-15-workspace-restructure-plan.md`): a pure move of
  `alloc_core::platform::{fatal, os}`'s SEGMENT-aligned OS aperture half and
  `global::process_exit` into this platform-seam crate. The root crate
  re-exports the whole surface through its `alloc_core::os` / `alloc_core::fatal`
  / `global::process_exit` conduits, so call-site paths are unchanged.
