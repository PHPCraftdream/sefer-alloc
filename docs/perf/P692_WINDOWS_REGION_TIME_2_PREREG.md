# P692 preregistration: time of the Large regions on 64-bit Windows, second trial

Task #637. Written before any run of this series. P689 rejected the first trial: the regions gained in fill and churn
and lost it in the final frees, where `DiscardVirtualMemory` took about ten times as long as the base's release. This
trial changes two things on Windows:

1. Idle region pages are decommitted (`MEM_DECOMMIT`) and committed again before a run covers them. One free returns
   at most 16 MiB.
2. The destination of a moving `realloc` takes its `windows-large-spans` mapping, not a region run.

`production` and Linux are not changed. Head `2d5df1dc5e4ae3b4f7f1c45119079edbd345d98e`, base
`87601c3bc6a0b8fda75a7dca13eedbbc42e623e5`, both `production-fast`, Windows only.

## A. Multi-thread probe

`p692/p692_probe.yml`: judge, cells, arms, 20 hosts, 21 repeats, rotation, activation evidence and void rules as in
`P689_WINDOWS_REGION_TIME_PREREG.md`. The judge of the head now also prints `drain_max_us`, the longest single
`dealloc` of the final frees over all threads; it is timed around each such call, in every arm.

The build job prints the `VirtualFree` decommit and reservation calls of one diagnostic run of `base` and `head`, and
each host log holds them per cell. No counter times these calls or counts commits.

## B. Usual scenarios

`p651_pair.yml`, note `p692 large regions on windows, decommit` (`p692/windows/prereg.json`), 10 hosts, `large`,
`wild`, `phase`, `large_dense`, `vecgrow`. The other four of P689 have no Large block. `large_dense` of the head must
show runs carved from a region on every host; `vecgrow` is now expected to show none or few.

## Rules

As P689, repeated here. A host's value is the ratio of the medians of its repeats; pooled: geometric mean over hosts,
two-sided 95 % t interval over hosts.

1. `large_dense` in four threads, per host the geometric mean over the five streams of `head/mi` wall time: the upper
   bound is at most 1.10 over all hosts and for every CPU class with at least 3 hosts. EPYC 7763 and one EPYC 9V class
   must be among the judged classes, otherwise a second batch of 20; at most two batches.
2. `one256` and `one1024`, each: `head/base` upper bound at most 1.02 over all hosts.
3. Every scenario of part B: `head/base` point at most 1.010 over all hosts, upper bound at most 1.03.
4. Peak resident memory `head/base` at most 1.02 in every cell of A and B (the point). Peak commit is reported.
5. All pass: the change goes to `production-fast`. Rule 1 passes and 3, 4 or 6 fails in one cell: the coordinator
   decides. 3, 4 or 6 fails in more than one cell, or rule 2 fails: the change does not land as it is. Rule 1 fails:
   compare `head/base`; no landing without a clear gain.
6. New: in every cell of A, the median over hosts of the per-host median `drain_max_us` of `head` is at most 1000.
   `base` and `mi` are printed beside it. The timer counts preemption, and four threads share the runner's processors.

## Bound of one call, by reading

A free decommits at most one 16 MiB slice (rounded up to a 2 MiB page per contiguous stretch; a free that runs a
decay slice does not also run the idle-limit one), the unit P669 bounds
the Large cache's release with (longest call at most 1.2 ms there). A run commits only pages it covers, at most 34 MiB
for the largest block, without touching them. `trim` unmaps and decommits everything and is not bounded, as before.

## Also reported

Time and page faults of fill, warm, churn and drain. The documentation of `VirtualAlloc2(MEM_64K_PAGES)` does not say
whether a later `MEM_COMMIT` of a decommitted page of such a region keeps 64 KiB pages; the churn faults show it: with
4 KiB pages the returned memory faults sixteen times as often when it is used again. `one1024` returns memory in its
churn and final frees, `one256` almost none.

## Reading

```sh
python -B -I -X utf8 docs/perf/p692/p692_derive.py --logs docs/perf/p692/cells --pair docs/perf/p692/windows \
  --csv docs/perf/P692_WINDOWS_REGION_TIME_2_summary.csv --md docs/perf/P692_WINDOWS_REGION_TIME_2_DIGEST.md
```

`--check` compares both files with the raw records. `cells/` holds one log per host, `bB-hNN.log`.
