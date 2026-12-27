# P688: page-fault counts of the Large regions on 64-bit Windows

Task #637. Rules: `P688_WINDOWS_REGION_COUNTS_PREREG.md`. Fork run 51749398040, tag
`measured/p688`, one machine (Xeon 6973P-C), three repeats. Counts only; the times of one
machine decide nothing.

**Result by the registered rule: between the bounds, so the coordinator decides. Decision
(2026-12-25): go on to the time series.** Both counts miss their "continue" bound: `four256` has
216,826 churn faults against 200,000, `one256` 72,850 against 70,000. Reasons to go on: against
the base `four256` loses 40 % of its churn faults (216,826 of 362,782) and 22 % of its peak memory
(1757 of 2249 MiB), `one256` 26 % of its churn faults, where it is now below mimalloc. The bounds
are not moved.

The model predicted 186,000 to 191,000 for `four256`; why the count is 14 % above it is not
known. Regions served every heap of the trial and none of the base.

The region tests and `try_discard` passed on Windows in the same run.

| cell | build | churn faults | all faults | peak MiB | peak commit MiB | churn us | wall us |
|---|---|--:|--:|--:|--:|--:|--:|
| four256 | base | 362782 (362784 362782 350382) | 631860 (631860 631866 619459) | 2249 (2249 2249 2243) | 2304 (2304 2304 2299) | 143161 (143161 141442 144552) | 207853 (206580 207853 213933) |
| four256 | head | 216826 (216826 216829 216825) | 485867 (485863 485870 485867) | 1757 (1757 1757 1757) | 2099 (2099 2102 2099) | 113817 (115383 113817 113684) | 170340 (170340 170016 186001) |
| four256 | mi | 160226 (150184 160226 174200) | 428314 (418279 428314 442296) | 1674 (1635 1674 1727) | 1755 (1717 1755 1812) | 124258 (121146 124258 133299) | 217116 (212100 217116 239305) |
| four256t8 | base | 401024 (401028 401019 401024) | 670969 (670969 670968 670974) | 2491 (2490 2491 2491) | 2541 (2541 2543 2541) | 151083 (151083 155943 143492) | 221262 (234893 221262 210550) |
| four256t8 | head | 263701 (263701 263696 263706) | 533599 (533746 533595 533599) | 2025 (2025 2025 2025) | 2352 (2352 2352 2352) | 124045 (128944 122537 124045) | 250440 (250440 227734 252760) |
| four256t8 | mi | 233804 (234054 209246 233804) | 502513 (502758 477952 502513) | 1963 (1964 1868 1963) | 2058 (2058 1978 2079) | 152718 (152718 140376 156120) | 241593 (241593 240749 265722) |
| one256 | base | 98782 (98782 98783 98782) | 167679 (167676 167681 167679) | 657 (657 655 657) | 675 (675 675 675) | 80107 (79580 80107 80888) | 118676 (118676 116856 119559) |
| one256 | head | 72850 (72850 72849 72850) | 141729 (141729 141728 141729) | 522 (522 522 522) | 561 (561 561 561) | 70906 (70906 71130 69275) | 104198 (104198 107936 103217) |
| one256 | mi | 89451 (89450 89451 89451) | 157998 (157999 157998 157998) | 620 (618 620 620) | 651 (653 651 651) | 113953 (111862 117046 113953) | 171637 (167267 174250 171637) |

Regions per heap (regions, runs carved):
- four256 basediag: [(0, 0), (0, 0), (0, 0), (0, 0)]
- four256 headdiag: [(2, 1005), (2, 1004), (2, 990), (2, 1028)]
- four256t8 basediag: [(0, 0), (0, 0), (0, 0), (0, 0)]
- four256t8 headdiag: [(3, 1025), (2, 1009), (2, 991), (2, 1032)]
- one256 basediag: [(0, 0)]
- one256 headdiag: [(2, 1028)]

Verdict: COORDINATOR DECIDES (four256 216826, one256 72850)
