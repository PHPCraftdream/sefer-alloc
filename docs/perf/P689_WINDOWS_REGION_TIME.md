# P689: time of the Large regions on 64-bit Windows

Task #637. Rules: `P689_WINDOWS_REGION_TIME_PREREG.md`. Fork runs 51751420217 (part A, 20
machines) and 51751421232 (part B, 10 machines), head tag `measured/p689`.

**Result by the registered rules: not adopted in this form.** Rule 1 fails: four heaps stand at
1.1337 [1.0883; 1.1811] of mimalloc over all hosts (the code before: 1.0766), 1.2227 on EPYC 7763.
Rules 2 and 3 fail too: `one1024` takes 1.5448 of the base's time, `large_dense` 1.4031, `vecgrow`
1.1409 (peak memory of `vecgrow` 1.1133). The seven other scenarios never use a region and tie.
Peak memory of the dense cells falls to 0.77 to 0.87 of the base.

**Where the time goes: into giving memory back, nowhere else.** On EPYC 7763 the final frees of
`one1024` take 170 ms against 12.6 ms before, in the kernel, without page faults: the
regions discard idle pages with `DiscardVirtualMemory`. The rest of the run is faster than
before. `one256` and the stream 0 of the four heaps stay under the idle limit, return nothing, and gain
15 % and more.

The four heaps without the final frees (fill and churn, geometric mean of the five streams of the
ratios of medians over the hosts of a class; computed after the fact, decides nothing):

| class | head / mimalloc | head / base |
|---|--:|--:|
| EPYC 7763 | 0.898 | 0.864 |
| EPYC 9V45 | 0.844 | 0.854 |
| EPYC 9V74 | 0.851 | 0.856 |
| Xeon 8573C | 0.719 | 0.846 |

**Next:** a second trial, with its own preregistration: idle pages are decommitted and committed
again before reuse, and the destination of a `realloc` keeps today's span with room to grow.

Tables: `P689_WINDOWS_REGION_TIME_DIGEST.md`; raw: `p689/cells/`, `p689/windows/`.
