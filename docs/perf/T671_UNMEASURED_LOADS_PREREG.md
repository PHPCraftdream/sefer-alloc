# T671 — unmeasured loads vs mimalloc: preregistration

Task #671. Sources: `docs/research/20261225-115214-sefer-perf-gaps-vs-mimalloc-untried-levers.md`
(§1.3 provenance, lines 53–68; §2 gaps, lines 85–95; §4 / next steps, lines 162–168),
`docs/perf/OPEN_ITEMS.md:3294` (card A165, CLOSED 2026-12-23), `docs/perf/OPEN_ITEMS_ARCHIVE.md`
§ A165. Scope: the existing seeded P651 pair slot (`docs/perf/P651_PAIR_SLOT_USAGE.md`,
`.github/workflows/p651_pair.yml`, `docs/perf/p651/`) plus G1 judge example files — no
shipping allocator change, no `Cargo.toml` feature composition change, no new workflow.
Written before any dispatch; no data taken; no bench or dispatch was run.
A ratio above a preregistered bound here is TRIAGE (an opt-in target over 1.10), not
proof of a genuine slowdown; a genuine-slowdown claim needs its own paired evidence.
Every loss found later gets its own separate task.

Slot note: the P651 judge drives the allocator through direct named statics (the
`ArmAlloc` face; judge arms `sefer_default`/`mi`; harness allocations do NOT route through
`#[global_allocator]`). scenario inputs are validated by `p651_tools.py` `check_scenarios`
against `ALLOWED_SCENARIOS` (`docs/perf/p651/p651_tools.py:57-62`); workload routing is
`examples/g1_wild_judge/workloads.rs:39-108` (`small_handoff` at `:142-143`).

Dispatch refs (all commands): GitHub `workflow_dispatch` `--ref` takes a branch or TAG,
not a raw SHA. The coordinator pushes an IMMUTABLE measurement tag resolving EXACTLY to
the full `<SHA>` and passes the full SHAs quoted: `-f base_ref='<SHA>' -f head_ref='<SHA>'`.
The slot loader compares jobs only against the first valid job's `spec.json`; it does NOT
enforce that the SHA is the intended one — before the first dispatch, verify by hand that
the tag resolves to the intended pushed full SHA. Jobs on any other commit are void by
that first-job rule.

## Item 1 — realloc x2 growth on Linux in `production-fast` (gap §2.4; step 4)

The 2.85 warm gap was measured only in `production` through the installed allocator
(card A165, P609): four installed `#[global_allocator]` arms and the frozen P454
judge/workload template at `docs/perf/p609/p609_slot.yml:17-34`, features `production
internals bench-internals` pinned at `:132` and `:147`; docs-tree only, never merged
(`p609/README.md`). The direct-face counterpart the P651 judge runs:
`examples/g1_wild_judge/scenarios.rs:809-811` (definitions), `:884` (untimed warm-up,
warm only), `:902` (timed body), routed at `workloads.rs:133`. An exact installed
counterpart for the production-fast contrast is explicitly not prepared (the P609 arms
and template are hardwired and retired; the later installed-global warm-realloc slot
`.github/workflows/p624_slot.yml:120,217` runs its warm realloc arms through installed
`#[global_allocator]` statics but pins `production internals bench-internals`, not
`production-fast`); this series is the direct-`GlobalAlloc`
analogue and does not resolve A165.

- Decision dir: `docs/perf/t671/realloc_linux/prereg.json` (validated).
- `kind: "opt-in"`, `target: ["realloc_x2_cold", "realloc_x2_warm"]`,
  `target_ratio: "head/mi"`, `target_bound: 1.1`, `memory: "reported"`, `max_runs: 1`,
  hosts `10`, seeds `1,3,5,7,9,11,13,15`, classes EPYC 7763 + EPYC 9V74 (as T659/T670).
- Base `production`, head `production-fast`, same pushed full `<SHA>` for both.

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671 realloc x2 production-fast vs mimalloc, linux" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production-fast \
  -f scenarios="realloc_x2_cold realloc_x2_warm" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=linux -f hosts=10
```

## Item 2 — `wild`/`phase` through the installed global on 4 threads (gap §2.9)

Existing measured example: `docs/perf/P675_THREADS.md:20-31` (installed `wild`/`phase`
at 1 and 4 threads, both OS), `:57-68` (judge, machines, caveats). Binary:
`examples/p675_mt_g1.rs:29-55` (installed statics incl. the mimalloc arm), `:370-419`
(scoped workers; the thread-count parse `1..=64` at `:373-375`). `docs/perf/p678/p678_probe.yml:19-47`
is historical YAML, cells `large_dense`-only. `.github/workflows/mt-bench.yml:46-56,97-113`
is the `malloc_macro` sweep — unrelated workload, not a paired judge. A fresh installed
repeat has no slot on the tree: the executable exists, but no live workflow accepts it as
a paired judge and P651 drives direct named statics only. No series preregistered here.

## Item 3 — fresh `production` vs mimalloc, same-SHA, both OS (step 5)

Provenance: research §1.3 (`...levers.md:53-68`) — today's `production` numbers come from
three different-day series (P638 Linux, P645 Windows, P676 own-bank, with the lower-load
P679 context and `large_dense` measured earlier in P675), and §1.3/next-steps 5 states no
complete fresh series exists. One fresh seeded series per OS, both sides at the same
pushed full `<SHA>`, same features (`production`); the decision is head/mi per scenario.

- Decision dirs: `docs/perf/t671/fresh_linux/prereg.json`,
  `docs/perf/t671/fresh_windows/prereg.json` (validated).
- `kind: "opt-in"`, targets = the standard seven (`grow64, grow1k, growmix, regrow,
  large, wild, phase`) + `large_dense`, all inside `ALLOWED_SCENARIOS`; `head/mi`, `1.1`,
  memory reported, `max_runs: 1`, hosts `10`, seeds `1,3,5,7,9,11,13,15`, classes:
  Linux 7763/9V74, Windows 7763/9V45 (as T670).

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671 fresh production vs mimalloc, linux" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="grow64 grow1k growmix regrow large wild phase large_dense" \
  -f seeds="1,3,5,7,9,11,13,15" -f os=linux -f hosts=10
```

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671 fresh production vs mimalloc, windows" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="grow64 grow1k growmix regrow large wild phase large_dense" \
  -f seeds="1,3,5,7,9,11,13,15" -f os=windows -f hosts=10
```

## Item 4 — producer–consumer handoff (gap §2.3; `small_handoff`)

Prior art: P323 (direct `GlobalAlloc` calls, one static per arm, no
`#[global_allocator]` — `P323_MT_JUDGE_VS_MIMALLOC.md:16`; production, Linux, ≤4 threads;
the slot as it ran is archived in `docs/perf/p323/measurement_branch.patch`, cited at
`P323_MT_JUDGE_VS_MIMALLOC.md:19,115`); raw P647 records hold `production-fast` on 2 and
4 threads, Linux, old judge (`...levers.md:89`, gap §2.3). Note the live P647 slot is not
reusable for a fresh production-fast judge: it builds `p321_mt_judge` in fixed link
orders (`.github/workflows/p647_slot.yml:107-115`) and collects/reduces in fresh
processes (`:139-144`), and its feature guard (`docs/perf/p647/p647_tools.py:224-226`)
rejects today's `production-fast` because it already includes `class-run-records`
(`Cargo.toml:559`). The 1 MiB handoff precedent is
`examples/p673_large_handoff.rs` with its P651 replay preregistered as task #670
(`docs/perf/P670_LARGE_HANDOFF_PREREG.md`, `docs/perf/t670/`, scenario `large_handoff`);
T670 has not run, and nothing here relies on its results. Small-block handoff is the gap.

`small_handoff` (`examples/g1_wild_judge/small_handoff.rs:1-17` header, `:22-76`): the
producer runs on the judge thread, allocates the seeded 64/128/256-byte mix, writes one
sentinel byte, and sends each block over a bounded `sync_channel(64)`; one consumer
validates, frees remotely, and joins. Exactly 2 worker threads; 20,000 lifecycle ops at
scale 1; `run.ops` counts validated completed lifecycles; the full window runs through
the remote frees and the join (no scenario-own timer, no sampling). Base = head, both
`production-fast`, same pushed full `<SHA>` — a standing baseline against mimalloc, not a
feature delta. Paired Linux + Windows; one run, hosts 10, seeds/classes as above.

>4-thread scaling of this workload is deferred: standard runners are 4-vCPU, so
oversubscribed or independent-worker grids would not measure scaling. The P675 binary's
1..64 thread range (`examples/p675_mt_g1.rs:373-375`) does not change this. The only live
16-worker coverage, `.github/workflows/p660_idle.yml:14,73-82`, runs 16 workers on both
OSes but measures idle retention (production-fast none/full/bounded vs production and
mimalloc controls), not handoff throughput.

- Decision dirs: `docs/perf/t671/handoff_linux/prereg.json`,
  `docs/perf/t671/handoff_windows/prereg.json` (validated; `small_handoff` is registered
  opt-in in `ALLOWED_SCENARIOS`, `p651_tools.py:62`).
- `kind: "opt-in"`, `target: ["small_handoff"]`, `head/mi`, `1.1`, memory reported.

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671 small handoff production-fast vs mimalloc, linux" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production-fast -f head_features=production-fast \
  -f scenarios="small_handoff" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=linux -f hosts=10
```

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671 small handoff production-fast vs mimalloc, windows" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production-fast -f head_features=production-fast \
  -f scenarios="small_handoff" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=windows -f hosts=10
```

## Item 5 — alignment (`aligned_128`, `aligned_64k`; gap §2.6)

P311's gap, exactly: its aligned cells are only `Layout{64 B, align 64}`,
`{4096 B, align 64}`, `{4096 B, align 4096}` (`docs/perf/P311_ZEROED_ALIGNED_STANDING.md:20`),
one Linux machine, `production`. The new scenarios are ONE seeded slot-replacement mode
each (`examples/g1_wild_judge/aligned_scenarios.rs:28-42`): 64 live slots, at scale 1
exactly 256 allocs and 256 frees (`:73-111`), one byte touched per block; the address
alignment check and sentinel read sit INSIDE the timed window. There are no separate
warm/fresh modes and no untimed validator; no allocation-granularity claim beyond the
stated layouts: `aligned_128` = `Layout{128 B, align 128}`; `aligned_64k` =
`Layout{256 KiB, align 64 KiB}`, failing closed on non-x64 or non-Linux/Windows hosts
(`aligned_scenarios.rs:34-41`). Base = head, both `production`, same pushed full `<SHA>`, head/mi 1.1, one
run, hosts 10, seeds/classes as above.

- Decision dirs: `docs/perf/t671/aligned_linux/prereg.json`,
  `docs/perf/t671/aligned_windows/prereg.json` (validated; both targets in
  `ALLOWED_SCENARIOS`).

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671 aligned 128 and 64k production vs mimalloc, linux" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="aligned_128 aligned_64k" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=linux -f hosts=10
```

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671 aligned 128 and 64k production vs mimalloc, windows" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="aligned_128 aligned_64k" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=windows -f hosts=10
```

## Item 6 — long fragmentation and real programs (DEFERRED)

Long fragmentation: only `examples/ph3c_frag_stand.rs` (the stand: allocation with the
fixed layout `:90-101`, `main` entry `:199`) as reported in `docs/perf/PH3C_FRAG_STAND.md`
— old sefer vs experimental branch, no mimalloc. Real programs: the coverage table is
`docs/research/321_standard_benchmark_coverage.md:46-55` (every row "No"; line 120 is the
plan, not the table); the completeness gate at `:122` requires a validated TEST-ONLY
routing of malloc/free/realloc/calloc/aligned/new/delete per process (a Rust
`#[global_allocator]` does not enter a C executable) plus fidelity and BLOCKED-cell
rules. Deferred: long-lived traces, native integration and per-program routing need far
more than a small judge scenario. No prereg in this chunk.

## Validation performed (load only)

Validate any prereg with the actual slot loader, e.g.
`python -B -I -X utf8 -c "..."` calling `p651_report.load_prereg` with `p651_tools` on
each `docs/perf/t671/*/prereg.json`. All seven load OK (seeded shape accepted), and every
target — including `small_handoff` — is confirmed inside `ALLOWED_SCENARIOS`
(`p651_tools.py:57-62`). The seven standard scenarios verified
as `grow64, grow1k, growmix, regrow, large, wild, phase`. No bench or dispatch was run.

## Void and verdict rules

Slot rules verbatim (`P651_PAIR_SLOT_USAGE.md`, `p651_report.py:129-192`). Void:
`spec.json` series keys (`note, os, base_sha, head_sha, base_features, head_features,
scenarios, lock_a, lock_b, rustc`) or seeds differing from the first valid job — every
job must match the pinned SHAs, scenarios, features, system and seeds — plus
attempt/trial/another-note/beyond-`max_runs` and `ops`/`checksum` work checks. CPU class
mismatch is not void: non-preregistered classes are descriptive TIMING only; a
preregistered class without anchor-valid jobs is UNDECIDED. Per-seed anchor
0.985..1.015; fewer than 3 anchor-valid jobs → UNDECIDED; NO-GO on a point above 1.1,
UNDECIDED on a CI above 1.1, else GO; memory reported only. A target point above 1.1 is
a triage outcome that nominates its own follow-up task; it is not, by itself, a
genuine-slowdown finding.

## Requested changes, tests, revert

| change | test | to revert |
|---|---|---|
| `docs/perf/p651/p651_tools.py`: `small_handoff`, `aligned_128`, `aligned_64k` in `ALLOWED_SCENARIOS` | targeted P651 `inputs` checks (`docs/perf/p651/p651_selftest.py`); scenario contracts asserted by `tests/t671_judge_contract.rs` (run separately) | remove the three names (whitelist back to its prior tuple) |
| `docs/perf/p651/p651_selftest.py`: opt-in/exclusion checks for `small_handoff`, `aligned_128`, `aligned_64k` in `inputs` | the selftest the docs-consistency action invokes once (`.github/actions/ci-docs-consistency/action.yml:78`); the scenario contracts live in `tests/t671_judge_contract.rs` | drop the three added `inputs` checks |
| `examples/g1_wild_judge/small_handoff.rs` (new): producer on judge thread, remote-free consumer, channel depth 64, 64/128/256 B seeded mix, 20k ops at scale 1, window through join | the scenario's own oracles: sentinel validation, `freed == steps`, checksum equality across arms | delete the file |
| `examples/g1_wild_judge/aligned_scenarios.rs` (new): one seeded slot-replacement mode, 64 slots, 256 allocs + 256 frees at scale 1, one byte touched, in-window checks | the in-window address-alignment assert and drain-to-zero-live assert | delete the file |
| `examples/g1_wild_judge/enabled.rs`, `workloads.rs`: route `small_handoff`, `aligned_128`, `aligned_64k` | the scenario contracts asserted by `tests/t671_judge_contract.rs` (run separately) | remove the routing entries |

All tool/judge changes are covered by the always-on docs-consistency wiring exactly once.
Runtime behaviour of the new scenarios has not been exercised by this chunk; no test
success is claimed for runs not observed here.
