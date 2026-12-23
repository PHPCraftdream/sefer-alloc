# P665 probe preregistration: how much does returning memory at a free cost `large_dense`?

Written 2026-12-23 before any run, task #589.

- **Why:** T3b left `large_dense` at 1.0044 of mimalloc, slower on EPYC. The regions return about 634 MiB to the system
  while blocks are being freed, inside the timed window (`purged_bytes` of the diagnostic record); mimalloc delays its
  return by 1000 ms. If that is where the time goes, delaying our return would win it.
- **Builds:** base `b03de41fb5fbf5ea16f23af457ef6d167f11f664`, head `46dd52eea0a49382aa5f73a482efce10b30c8ad6`, which
  returns nothing at a free; both `production-fast large-region`; six Linux hosts, `large_dense` only. **The head is no
  product**: it keeps more than its budget allows.
- **Rule, on head/base:** upper bound at most 0.985: a delayed return is worth designing. Point at or above
  0.995: dropped. In between: one more run, then dropped if still in between.
- **Activation:** `purged_bytes` about 634 MiB in the base and 0 in the head.
- **What a product would have to keep:** the peak (not above the recent peak of live bytes), return within one
  decay interval, and an honest statement that for that interval a heap may hold more than its share of the budget.
