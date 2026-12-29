# T717 — `production-max` against `production-fast`: preregistration

Task #717, written before any run and after seeing T712, T714, T715 and T716. The three
options of `production-max` were measured one at a time. This study measures them
together and decides whether the bundle can be merged into `production-fast`.

Commit: `0f327542dc0560a0af6493e9c030c82568aea627`, the landing commit of
`production-max`, on both sides. Base `production-fast`,
head `production-max`, P651 slot, order `role-rotated`, ten hosts per run.

| series | system | scenarios |
|---|---|---|
| `t717/single_linux_{a,b}`, `t717/single_windows_{a,b}` | both | the seven G1 ones, `large_dense`, `vecgrow`, `small_handoff`, `frag_mix`, `realloc_x2_cold`, `realloc_x2_warm`, `aligned_64k` |
| `t717/exchange_linux_{a,b}`, `t717/exchange_windows_{a,b}` | both | `exchange_fixed64_t4`, `exchange_fixed64_t8`, `exchange_mixed_t4`, `exchange_mixed_t8` |

`a` and `b` are two series with the same content, dispatched together, so that each pair
gives twenty hosts. No top-up is used.

`realloc_x1p25` is left out: half of its jobs fail their control (T713).

## Rule

The tool judges each processor class by itself (kind `opt-in`, head/base at most 1.05, a
memory breach is a NO-GO). In T712, T714 and T716 that left the question open again and
again, because hosted runners hand out processor classes at random. The decision here
therefore rests on all valid jobs together, and this is fixed before the data:

- a scenario counts with at least eight valid jobs over both series of its pair;
- G1 scenarios: pooled point at most 1.015 and upper bound at most 1.03;
- other scenarios: pooled upper bound at most 1.05;
- no processor class with three or more valid jobs may read above 1.05 at its point;
- no memory breach;
- the targets keep their gain: pooled upper bound below 1.00 for `realloc_x2_cold` and
  `realloc_x2_warm` on Linux and for `aligned_64k` on Windows.

The numbers of this rule come from `docs/perf/t717/decide.py`, which reads the valid jobs
of both series of a pair through the judge's own loader. It was run on the T712, T714 and T716
data before the first dispatch:

| earlier data | valid jobs per scenario | outcome of this rule |
|---|---|---|
| T714, four series of twenty hosts | 9 to 20 | holds |
| T712 Windows (`aligned-medium-classes`), twenty hosts, target `aligned_64k` | 13 to 20 | holds |
| T712 Linux (`t712b/linux`, `aligned-medium-classes` before it became Windows-only), ten hosts | 4 to 10 | rejected on `aligned_64k` |
| T716 chain (`production` to `production-fast`), twenty hosts | 16 to 18 | rejected |
| T714 equal builds, ten hosts | 7 to 10 | two scenarios one job short |
| T716 room, ten hosts, targets `realloc_x2_*` | 7 to 10 | `realloc_x2_cold` one job short, the rest hold |

The rule accepts what showed no cost and rejects both known costs. Ten hosts can leave a
scenario short of jobs, twenty did not; hence two series per pair.

**Amendment, 2026-12-29, before any result was read.** The first dispatch of
`single_linux_b`, run 52456907201, was never planned by GitHub: no job after sixteen
minutes, and it can be neither cancelled nor deleted. It is replaced by one new dispatch
of the same series, and only the replacement counts. If the first run ever starts, it is
cancelled and none of its data enters a number.

## Reading

All rules hold on both systems: the merge into `production-fast` is recommended to the
owner. A broken rule: the bundle stays separate, and the scenario is named. Too few valid
jobs: the bundle stays separate and the series is not repeated. The longest call is not
measured again here; `bounded-ingress-sweep` has T715.
