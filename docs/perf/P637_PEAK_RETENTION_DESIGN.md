# P637: `peak-retention`, bounded retention up to the recent peak (opt-in code, measured only as part of `production-fast`)

Status: implemented as the opt-in feature `peak-retention`, part of
`production-fast`. `production` is unchanged. Measured only as part of
`production-fast` by P638 (`P638_G1_PRODUCTION_FAST_CONFIRMATION_RESULTS.md`),
before the setting below existed and with the same default. The share of this
feature in that result is not separated, so no speedup is claimed for it alone.

## What it does

A heap keeps freed memory up to its own recent peak instead of returning it at
the `production` limits.

1. Small pool: the adaptive target stops at the adaptive ceiling plus the
   limit in segments, 256 instead of 64 with the defaults. Each
   8 segments above 64 need a 32 MiB share.
2. Large cache: the extension slots that the learned policy has not opened may
   hold a span, on a share, while the cached bytes stay within
   `max(headroom + learned extra, recent peak of live Large bytes)`. When the
   sidecar is created, the Large spans already live are counted from the
   segment table.

Most of the expected gain is a delayed return of memory: the program frees and
allocates again, or frees at the end and exits, and the reservations are not
released and re-created in between. mimalloc also keeps the memory at that
point. The evidence for the idea is a throwaway build (commit `0cfbba990`,
feature `lever-m`) with no bound, not this code.

It is on only for `CachedPayloadDecommit::Keep` with no explicit `budget_bytes`
and no explicit small-pool knob (baseline or adaptive), and with a headroom not
below 256 MiB. Explicit user settings win.

## Bound

One process-wide ledger (`PeakRetentionBudget`, a second static of the THP
ledger type), charged in whole 32 MiB steps against the limit of the charging
heap, 768 MiB by default. The shares of all heaps never exceed the largest
configured limit. Every byte held above the `production` limits is covered by a
share: pooled segments above 64, and cached Large spans in slots `production`
would not have open. A refused charge means the `production` behaviour.

## Setting

`LargeCacheConfig::peak_retention_bytes`: how many bytes the process may keep
above the `production` limits. `None` means 768 MiB; the value is rounded down
to 32 MiB and is at most 8160 MiB (a heap stores it as a `u8` count of steps);
`0` switches the retention off. Without the feature it does nothing.

One number, not several. The speed of return already follows
`decay_interval_ms`, and the 32 MiB step is internal.

1. The ledger stays one per process. Each heap charges it against its own
   limit, so a heap never raises the total above its limit, and the total never
   exceeds the largest configured one. Heaps with a small limit get nothing
   while others hold more than that.
2. The pool limit of a heap is the adaptive ceiling plus `limit / 4 MiB`,
   at most the segment table capacity minus one.
3. `Release`, an explicit `budget_bytes` or small-pool knob, or a headroom
   below 256 MiB still switch the retention off.
4. The value is resolved when the heap is created.

A larger limit makes a full budget take longer to return (up to 128 MiB per
interval from each half). The Large cache cannot use more than its slots hold.
The adaptive target scan walks the segment table (at most 4096 entries) on an
empty edge while the target is below the limit and the table has more segments
than target and pool together.

## Return

A share is returned only after the memory it covered was released.

1. Each decay interval (1 s) the pool releases up to 128 MiB of segments above
   64, and the Large cache up to 128 MiB of charged spans, oldest first. A full
   budget of the default size held by one heap is therefore back in about 6
   intervals.
2. The ticks are event-driven. They run on the small and the Large cold paths.
3. Trim, thread exit and `Drop` release everything. An OS refusal of a
   reservation releases the pool and the charged Large spans before the retry.
4. A share of memory that was reused (no longer cached) is returned by the next
   tick.

A thread that makes no allocator call keeps its share until it exits or calls
`trim_current_thread()`. A heap released during process shutdown keeps it.

## Worst case

| | `production` | `production-fast` |
|---|---|---|
| Per thread, idle | 256 MiB of pool + Large headroom 256 MiB + learned extra | the same plus at most the limit (768 MiB by default) |
| Process, N threads | N times the line above | the same plus at most the largest limit in total |

The base 8 Large slots have no byte bound, as in `production`. On Windows the
retained memory is committed memory. Threads that arrive after the budget is
used up get the `production` limits until a share is returned.

## Not measured

This feature alone; the setting at any value but the default; Windows;
multi-threaded loads; the effect of competing heaps on the budget. The older
judge arm `sefer` sets explicit pool knobs, so the feature is off there;
`sefer_default` is the arm that has it.
