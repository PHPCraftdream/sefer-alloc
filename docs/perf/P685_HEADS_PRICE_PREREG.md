# P685 — preregistration: the full price of the array of top blocks

Written after P683 and before the first dispatch (tasks #590, #634). P683 failed its rule on one
bound, so the change does not ship by measurement; the owner may still accept it as an
exception. P683 covered three scenarios on Windows. This series gives the owner the rest and
**adopts nothing by itself, whatever it shows**.

- **Change:** tag `measured/p682-m` against `main` at `a643e939566765d04578c1405930dcb2388e1a67`,
  `production-fast` on both sides, `p651_pair.yml`, one run per system, no further runs.
- **Linux:** the seven G1 scenarios, 10 hosts.
- **Windows:** `grow1k growmix regrow large`, 10 hosts.
- **Reported:** `head/base` and `head/mimalloc` of every scenario, pooled and per processor, and
  peak memory.
- **Recommendation, fixed now:** the exception is proposed to the owner only if no scenario on
  either system has a pooled point above 1.020, and no scenario that is within 1.10 of mimalloc
  (upper bound, processors with at least three machines) leaves it.
