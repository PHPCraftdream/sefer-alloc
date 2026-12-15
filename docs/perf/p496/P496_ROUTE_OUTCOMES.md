# P496 route-outcome diagnostic — generated results

Status: **observed diagnostic counters; timing not measured**. The successful run and job identities below are supplied context for run `49465303354`, not facts inferable from the archived records. The table is reducer-generated from all 12 archived records; do not edit it by hand.

Scope: `own_heap_pure_readonly_before_every_free_in_targeted_free_window`. `free_count` counts frees inside the targeted window; the observer was called immediately before each free (`probes == free_count`). `mi` and `sys` publish `p496_route: null` (not applicable) and are omitted from this Sefer-only table. Preregistered seed: 1001; scenarios: `grow64`, `growmix`; scales: 1 and 0.125. The reducer validates the full scenario × scale × arm matrix, independent expected free counts, and count identities. Slot provenance stated for run `49465303354` is supplied context and is not inferable from the archived records.

Each outcome cell shows `count (count/free_count; count/memo_misses)`.

<!-- P496 ROUTE OUTCOMES:BEGIN -->
| Scenario | Scale | Arm | free_count | memo_hits | memo_misses | own_only (count/free; count/misses) | bank_only (count/free; count/misses) | both (count/free; count/misses) | neither (count/free; count/misses) |
|---|---:|---:|---:|---:|---:|---|---|---|---|
| grow64 | 0.125 | sefer | 2097152 | 2097117 | 35 | 0 (0/2097152; 0/35) | 35 (35/2097152; 35/35) | 0 (0/2097152; 0/35) | 0 (0/2097152; 0/35) |
| grow64 | 1 | sefer | 16777216 | 16776916 | 300 | 26 (26/16777216; 26/300) | 248 (248/16777216; 248/300) | 0 (0/16777216; 0/300) | 26 (26/16777216; 26/300) |
| growmix | 0.125 | sefer | 182251 | 4515 | 177736 | 0 (0/182251; 0/177736) | 60838 (60838/182251; 60838/177736) | 116898 (116898/182251; 116898/177736) | 0 (0/182251; 0/177736) |
| growmix | 1 | sefer | 1459665 | 4607 | 1455058 | 17346 (17346/1459665; 17346/1455058) | 1152818 (1152818/1459665; 1152818/1455058) | 128477 (128477/1459665; 128477/1455058) | 156417 (156417/1459665; 156417/1455058) |
<!-- P496 ROUTE OUTCOMES:END -->
