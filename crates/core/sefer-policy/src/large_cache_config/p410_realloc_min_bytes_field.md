Task #364 (P410 policy/config plumbing only): the opt-in realloc-move
minimum, in bytes, carried in the resolved tuple's
`huge_page_realloc_min_bytes` field until the allocator call sites land.
`None` = unset (the default — the tuple field stays `None` and behavior is
byte/decision-identical to the pre-#364 five-word default); `Some(0)` is a
VALID zero minimum, deliberately distinct from unset, so there is no
validation error for it at build or resolution time. No clamping or
rounding: conversion/truncation follow the existing tuple codec (`usize`
-> `u64` on pack, saturating `to_usize` on unpack).

**First-wins semantics**: setting this knob (alone or with others) makes
[`has_explicit_thp_knob`](Self::has_explicit_thp_knob) true, so the first
heap materialised with it publishes the whole resolved tuple — including
this value — process-wide; a config with zero THP knobs (this one unset)
publishes nothing; a later config never replaces the first publication.
The runtime setter (`HugePagePolicy::huge_page_realloc_min_bytes`) carries
the same `Option<usize>` and supersedes the first-config tuple wholesale
via the versioned seqlock publication. New public field (source-breaking
for exhaustive `LargeCacheConfig` struct literals — see the struct-level
note above). This field also joins the public `ThpTuple` struct, whose
field-complete literals and full destructuring patterns (no `..`) break
for it the same way.

```text
// Compile-shaped illustration, NOT a runnable doctest: the knob is exactly
// `huge_page_realloc_min_bytes` (no aliases exist).
//
// First-config tuple route: 1 MiB dedicated minimum for ReallocMove
// destinations; ordinary Alloc destinations keep the global
// `huge_page_block_min_bytes` minimum. Publishing this config fixes the
// whole write-once tuple process-wide, including this value.
const CONFIG: LargeCacheConfig =
    LargeCacheConfig::new().huge_page_realloc_min_bytes(1 << 20);
//
// Stage B runtime setter route (opt-in): the same `Option<usize>` travels
// in the versioned `HugePagePolicy`; publishing this policy supersedes the
// first-config tuple wholesale for NEW fresh Large reservations.
let policy = HugePagePolicy::new().huge_page_realloc_min_bytes(1 << 20);
```
