# P686 — preregistration: the array of top blocks in `production`

Written after P685 and before the first dispatch (tasks #590, #634). The array was measured only
in `production-fast`; `production` has the same magazine code with 16 slots and no issue
prefetch, where the array costs one more load per `alloc`.

**Series.** `p651_pair.yml`, `production` on both sides, the seven G1 scenarios, 10 hosts per
system, one run each. Base: `main` at `907aba906c3fe7d0e64e35599e2c02614459f937`. Head: the same with the
array, tag `measured/p686` (`ad3b840c856996290faad0e4e97afdeab6e6e817`). Entry point: direct
`GlobalAlloc` calls on a static `SeferAlloc`.

**Decision by the pooled `head/base` time.** `production` gets the array only if the owner accepts it
for `production-fast` and, on both systems, `wild` has an upper bound below 1.000 and no scenario
has a point above 1.010, with memory within the rule of P651. Otherwise the array is compiled only
with `small-lane-batch`, that is in `production-fast`, and `production` stays as it is. No second
run in either case.
