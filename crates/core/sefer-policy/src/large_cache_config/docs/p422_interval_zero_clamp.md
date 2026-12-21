Shared P422 (idle-release) documentation for the `decay_interval_ms == 0`
clamp at config resolution, included by `decay_interval_ms`,
`release_after_idle`, and `resolved_decay_interval`.

## `decay_interval_ms == 0` resolution-time clamp semantics

An explicitly zero interval is **NOT rejected and does NOT panic** —
configuration is infallible by contract (the builder is `const` and this
crate has no config `Result`; the resolver
`resolved_decay_interval` is an ordinary,
infallible function). Under `LargeCacheMode::IdleRelease` a `0` must
**NOT** inherit Lazy's "tick on every event" meaning and accidentally return
every cached span; instead of a runtime-only conflict treatment it is
clamped FAIL-CLOSED at config resolution:
`resolved_decay_interval` replaces the
explicit `0` with [`DEFAULT_DECAY_INTERVAL_MS`] when the resolved mode is
`IdleRelease` — no panic, no `Result`, and no `config_conflicts_total`
increment.

- Configuration itself stays infallible: the builder is `const` and accepts
  `0`; the resolution-time clamp never mutates the shared
  `config_conflicts_total` counter (whose contract is re-claim/fallback
  policy mismatch only).
- The clamp happens inside the resolver — an ordinary, infallible
  `Duration`-returning function — so a normal config never reaches the
  runtime defensive interval-zero guard/counter, which is kept only for
  internal/test override (e.g. the `dbg_set_decay_config` debug seam),
  unreachable from a normal resolved config.
- Zero clamping is accurate for `LargeCacheMode::IdleRelease` only:
  `LargeCacheMode::Lazy` keeps its existing zero semantics unchanged
  (a resolved `Duration::ZERO` means "one step per eligible event").
