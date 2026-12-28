# T712 — `aligned-medium-classes` in the `production-fast` bundle: preregistration

Task #709, card 311, written before the runs. The option met its target on
Windows on both processor classes (T698D, T707). Joining the bundle needs the
bundle not to get worse elsewhere, on both systems.

Base `production-fast`, head `production-fast aligned-medium-classes`, corrected
slot. Scenarios: the seven G1 ones, `large_dense`, `vecgrow`, `realloc_x2_cold`,
`realloc_x2_warm`, `realloc_x1p25`, `aligned_128`, `aligned_64k`.

Rule (kind `runtime`): `aligned_64k` head/base at most 1.00; every other scenario
at most 1.015 at its point and upper bound; no memory breach. Judged on EPYC 7763
and 9V74 (Linux), EPYC 7763 and 9V45 (Windows); one run and one top-up each.

Known before the run: under the old slot T707 read `aligned_128` at 1.02 and
`large` and `realloc_x2_cold` at 1.01 on Windows. Reading: GO on both systems
puts the option into `production-fast`; NO-GO on either keeps it out and names
the scenario; UNDECIDED keeps it out and goes to the owner with the numbers.
