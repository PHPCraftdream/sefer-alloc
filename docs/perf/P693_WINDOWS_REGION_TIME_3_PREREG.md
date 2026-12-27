# P693 preregistration: time of the Large regions on 64-bit Windows, third trial

Task #637. Written before any run of this series. P692 met every rule but rule 6: the longest single `dealloc` of
the final frees was 1.0 to 1.7 ms against a limit of 1 ms, with 16 MiB returned by one free. This trial changes only:

1. One call returns at most 8 MiB of idle region pages (decay slice, idle-limit slice and each trim slice).
2. What a slice leaves above the idle limit is returned by later calls, the cold edges of the small path included,
   one slice per call; a refusal by the system stops this.
3. After a refused commit the next 64 requests that need one take their ordinary mapping without a system call.

`production` and Linux are not changed. Head `9c1d94e002af231a477462c3faa307dde1ca2311`, base
`87601c3bc6a0b8fda75a7dca13eedbbc42e623e5` (the base of P692), both `production-fast`, Windows only. The head must be
pushed under this commit id; a rebased head needs a new id here before any run.

## A. Multi-thread probe

`p693/p693_probe.yml`: the P692 probe with the head and the line tag changed. Judge, cells, arms, 20 hosts, 21
repeats, rotation, activation evidence and void rules are those of P692.

## B. Usual scenarios

`p651_pair.yml`, note `p693 large regions on windows, 8 mib slice` (`p693/windows/prereg.json`), 10 hosts,
`large_dense` and `wild` only. `large_dense` of the head must show runs carved from a region on every host.
`large`, `phase` and `vecgrow` are not repeated, so this trial shows nothing about them for the new head.

## Rules

Rules 1 to 6 of P692 are unchanged, with the same judge, hosts, repeats and limits:

1. `large_dense` in four threads, per host the geometric mean over the five streams of `head/mi` wall time: the upper
   bound is at most 1.10 over all hosts and for every CPU class with at least 3 hosts. EPYC 7763 and one EPYC 9V class
   must be among the judged classes, otherwise a second batch of 20; at most two batches.
2. `one256` and `one1024`, each: `head/base` upper bound at most 1.02 over all hosts.
3. Every scenario of part B: `head/base` point at most 1.010 over all hosts, upper bound at most 1.03.
4. Peak resident memory `head/base` at most 1.02 in every cell of A and B (the point). Peak commit is reported.
5. All pass: the change goes to `production-fast`. Rule 1 passes and 3 or 4 fails in one cell: the coordinator
   decides. 3 or 4 fails in more than one cell, or rule 2 fails: the change does not land as it is. Rule 1 fails:
   compare `head/base`; no landing without a clear gain.
6. In every cell of A, the median over hosts of the per-host median `drain_max_us` of `head` is at most 1000.

Stated before any run: **if rule 6 fails again, in any cell, the change does not land and card 174 records NO-GO.**
This replaces the part of rule 5 of P692 that left a single failing cell of rule 6 to the coordinator. There is no
fourth slice size.

## Bound of one call, by reading

A free decommits at most one 8 MiB slice (rounded up to a 2 MiB page per contiguous stretch). A run commits only
pages it covers, at most 34 MiB for the largest block, without touching them. `trim` unmaps and decommits
everything and is not bounded, as before.

## Reading

```sh
python -B -I -X utf8 docs/perf/p692/p692_derive.py --series P693 --drain-blocks \
  --logs docs/perf/p693/cells --pair docs/perf/p693/windows \
  --csv docs/perf/P693_WINDOWS_REGION_TIME_3_summary.csv --md docs/perf/P693_WINDOWS_REGION_TIME_3_DIGEST.md
```

`--check` compares both files with the raw records. `cells/` holds one log per host, `bB-hNN.log`.
