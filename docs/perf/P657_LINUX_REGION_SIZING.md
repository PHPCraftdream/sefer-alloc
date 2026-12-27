# Task #657: size of the Linux `large-region` mapping (2026-12-26)

**Question.** A region maps `region_bytes` (default 256 MiB) at once. Should the mapping follow the demand instead,
so that strict overcommit and `mlockall` see less?

**Result: not adopted.** Demand-sized mappings (growth steps of 4 MiB windows, then of 32 MiB and whole runs) were
written and reviewed four times. Each version reserved more than the single mapping for some load: the 4 MiB
alignment pad is paid per mapping, and a small mapping loses whole runs at its edges. No measurement was run.

**What holds today.** A mapping the system refuses falls back to a mapping per block
(`tests/large_region_address_limit.rs`), so an address-space, commit or lock limit does not fail a request.
`LargeRegionConfig::region_bytes` (64 MiB to 1 GiB) bounds what one mapping takes, and `max_bytes = 0` switches
regions off.

**Trigger to reopen.** A user for whom 64 MiB per heap is still too much under strict overcommit or `mlockall`.
