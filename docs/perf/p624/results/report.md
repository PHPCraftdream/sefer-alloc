# P624 P617-v2 balanced-order CPU-class-stratified realloc x2 warm kernel/fault split slot results

Results of task #551 (parent card 165 in `docs/perf/OPEN_ITEMS.md`); design
`docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md` (Revision 2).

Hand-written constants of this report (each checked by the digest and the
supplement `--check` with exact occurrence counts outside the GENERATED
blocks): source/carrier commit 907138d74c19a7bc60ec6ca09b84eda6bdcfba46;
n_min = 3; M = 60; R = 1024; control anchor window [0.98, 1.02]; P609
archived reference points 0.5121, 1.4602, 2.8516; record schema
p617-global-allocator-record; NO default change. Every table, count,
interval, letter, status, storage figure, class-frequency comparison and the
summary CSV are emitted from the committed raw archives, manifest and
package files by `docs/perf/p624/p624_results_digest.py` and the small
report supplement `docs/perf/p624/p624_results_report.py` (both `--check`
fail closed). The hand-written prose below carries no measurement figures.

## Procedure and scope

The P624 Revision 2 slot ran as preregistered: manual-only workflow, a Job W
and a Job R one-host job per dispatch, frozen arm list, mirrored ABBA arm
order, frozen thresholds and outcome table, no arm or constant changed.
Classes are never pooled or mixed; each class letter is computed only from
valid tasks of that class. The primary valid task of a class on each side is
the first valid task in chronological order; repeats never replace it. A
class needs the preregistered minimum number of valid tasks and at least one
valid Job W and one valid Job R task; a primary Job W anchor outside the
window with fewer than the allowed valid Job W repeats leaves the class
"insufficient data" with the repeat allowance unexhausted. D is evaluated
first and suppresses X/Y/Z'; D(ii) is a trigger only in the class whose
scope is active in GENERATED:dtriggers and descriptive-only in every other
class. The frozen coverage planner printed its early-stop line in
`docs/perf/p624/results/plan.txt`.

Identity, commits/trees, carrier branch and archive tag, runner label, all
dispatch run ids and the separate void pilot line are in GENERATED:identity,
GENERATED:dispatches and GENERATED:hosts. Host names are masked by the
packer; the real strings stay only inside archive `host.txt` members. The
void pilot is not data and has no archive or letter in this package.

## Storage, oracles and class results

Per-file uncompressed storage policy, manifest per-dispatch budget and added
archive size are in GENERATED:storage. Per-task oracle facts O1-O4 are
recomputed from raw records in GENERATED:oracles; O5r per-task class
recording is in GENERATED:o5r. Per-class status, letters, valid Job W/R
counts and D triggers are in GENERATED:classes, GENERATED:anchors and
GENERATED:dtriggers; Job R split/adequacy values for letter-bearing classes
are in GENERATED:job_r; class frequencies versus the previous archived task
table are in GENERATED:freq; the summary CSV is embedded in GENERATED:csv
and committed alongside this report.

## What is established and what is NOT established

- Established by these committed records only: the per-class status and
  letters in GENERATED:classes, the per-class D triggers in
  GENERATED:dtriggers, the per-class and per-job control anchors in
  GENERATED:anchors, the recomputed oracle facts in GENERATED:oracles and
  GENERATED:o5r, the host passports in GENERATED:hosts, the storage figures
  in GENERATED:storage, the class-frequency comparison in GENERATED:freq,
  and the Job R gate/split values in GENERATED:job_r; every figure is
  computed inside its own class and job and never pooled.
- NOT established — the allocator layer: the records come from the
  installed `#[global_allocator]` reached through `std::alloc` (design
  statement; the entrypoint string is self-recorded); the data do not
  independently prove the layer, and direct-handle, G1-judge and
  application claims are out of scope.
- NOT established — hosts: the jobs ran on hosted runners; the CPU class is
  chosen by the runner pool, not by this slot; a single host per job; hosts,
  jobs and runs are never pooled; hostnames are masked and the host field
  does not identify a host.
- NOT established — sample size and class scope: the preregistered
  per-class minimum is a small preregistered count, not a power analysis;
  every letter is scoped to its own class, classes differing in outcome are
  the result "depends on class", and no class letter generalizes to another
  class. Class frequencies from the previous archived task table are
  nonstationary estimates, not guarantees (GENERATED:freq).
- NOT established — Job R adequacy: adequacy at the preregistered repeated
  chain count is not established in general; where a class has a letter,
  the full adequacy gate outcome is shown in GENERATED:job_r. No X/Y/Z'
  letter is issued in any class because D is evaluated first and suppresses
  X/Y/Z', and D is a contradiction flag for the owner to re-scope (same
  meaning as P617), not a defect conclusion.
- NOT established — defaults and THP: no outcome changes any default,
  threshold, shipped behaviour, Cargo feature, or knob default; both THP
  minimum handles stay opt-in. These data neither prove nor disprove that
  the THP knobs help; the archived P609 reference is same-class only for the
  single class where D(ii) is active and cross-class context elsewhere.
- NOT established — transfer to the single-chain window: X/Y/Z' semantics
  are scoped to the repeated regime and are not a transfer to the P609
  single-chain window.
- The void pilot is excluded from all data and measurements.

## Open owner questions

- Stopping rule versus uncovered classes: the preregistered coverage
  planner reports the early-stop condition in
  `docs/perf/p624/results/plan.txt`, while some classes remain "insufficient
  data" (see GENERATED:classes and GENERATED:anchors: a missing valid Job W
  side or a primary Job W anchor outside the window with fewer than the
  allowed valid Job W repeats). Recommendation: do not silently exceed the
  preregistered stop; if the owner wants letters for those classes, approve
  an explicit preregistered amendment or a new slot definition rather than
  ad-hoc extra dispatches, because hosted runners assign classes randomly
  and extra dispatches are not class-targeted. This is an owner policy
  question; the package records the honest result of the preregistered rule.
- D scope: classes carrying letter D and the active trigger(s) are in
  GENERATED:dtriggers; recommendation: owner re-scopes before any next slot;
  the letter is not overridden here.
- Job R adequacy/split: recommendation: treat repeated-window split as not
  established where the adequacy gate did not pass (GENERATED:job_r); no
  constant is changed here.
- Storage: this package fits the per-file uncompressed policy and the
  manifest budget (GENERATED:storage); recommendation: no policy change
  needed for this package, and merged P613/P617/P619 archives stay
  untouched.
- Void pilot: its cause and workflow fix are recorded in
  `docs/perf/p624/README.md`; recommendation: keep its artifacts out of any
  results analysis.

## Package files

- `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_RESULTS.md` — this
  report.
- `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_RESULTS_summary.csv`
  — summary CSV (written by the existing digest).
- `docs/perf/p624/results/` — `manifest.sha256.json`, deterministic task
  archives, digest output `report.md` and `summary.csv`, planner output
  `plan.txt`, and `README.md`.
- `docs/perf/p624/p624_results_digest.py` — existing digest (unmodified).
- `docs/perf/p624/p624_results_report.py` — small report supplement for
  extra GENERATED:P624R blocks and hand-written constant checks.
- `docs/perf/p624/p624_coverage_plan.py`, `docs/perf/p624/p624_pack_results.py`
  — existing planner and packer (unmodified).

## Identity
<!-- GENERATED:P624:identity BEGIN -->
### P624 package identity (GENERATED; all numbers below are computed from the archived raw records only)

- manifest schema: p624-results-manifest.v2 (per-archive summaries only; no top-level per-member map)
- source_commit: 907138d74c19a7bc60ec6ca09b84eda6bdcfba46; source_tree: 4319fdef2bc558bbec5e4dd0a819027fe308daa6; carrier_commit: 907138d74c19a7bc60ec6ca09b84eda6bdcfba46; carrier_tree: 4319fdef2bc558bbec5e4dd0a819027fe308daa6; carrier_archive_tag: archive/p771-p624-slot-carrier-20261221; carrier_branch: p771-p624-slot-carrier-20261221; runner: ubuntu-latest
- package counts: tasks=38, archives=38, data members=46474, archive members=46512 (incl. 38 generated members.sha256), class rows=6, oversize_excluded=0
- manifest size bound: manifest bytes must be strictly < 204800 bytes (200 KiB) per unique run_id dispatch and < 2097152 bytes (2 MiB) total; checked in build and --check
- chronology: manifest tasks and archives are ordered by (run_id, run_attempt, job warm=0 repeat=1, task_id) numerically; duplicate (run_id, job) fails closed; any other manifest task order fails --check
- in-archive members.sha256: one generated metadata member per archive (38 total, each < 204800 bytes) listing every data member sha256; included in member_count and max_member* but excluded from data tier counts/bytes and uncompressed_bytes
- archive member totals: data_member_count=46474, member_count=46512 (incl. members.sha256), uncompressed_bytes(data)=72989922; largest member: raw.jsonl (948860 bytes) in p624-r50825623530-repeat.tar.gz
- storage policy (manifest storage_policy + packer): per-file uncompressed size; tier 1 < 204800 bytes (200 KiB) verbatim in deterministic tar.gz; tier 2 204800..2097152 bytes (200 KiB..2 MiB) gzip-compressed in deterministic tar.gz; a file > 2097152 bytes (2 MiB) stays OUT of the archive and its sha256, byte size, reproduction command and excerpt <= 204800 bytes (200 KiB) are committed with a persistent-medium note
- storage totals: tier1_members=46436 tier1_bytes=37211356 tier2_members=38 tier2_bytes=35778566 (data members only; members.sha256 metadata excluded from tier counts/bytes)
- retention: GitHub Actions artifacts live <= 90 days and are not a persistent medium; full > 2 MiB logs must be stored on a persistent medium and referenced by sha256; the committed archives, excerpts and manifest are the durable record
- non-retroactive: merged P613/P617/P619 archives are NOT redone under this policy
- host masking: manifest host fields use the mask '[masked runner hostname -- see host.txt inside the archive]'; the real host string stays only inside each archive host.txt member (never printed here)
- all numbers below are computed from the archived raw records only
<!-- GENERATED:P624:identity END -->

## Dispatches and void pilot
<!-- GENERATED:P624R:dispatches BEGIN -->
### P624 dispatches and void pilot (GENERATED; unique run_id values from manifest tasks in numeric order; pilot 1 is NOT data)

- dispatches: 19 unique run_id; run_ids: 50813972562, 50815497317, 50815530155, 50815561840, 50815595188, 50815627578, 50815660558, 50820530737, 50820566766, 50820599462, 50820632473, 50820665645, 50820698566, 50825462270, 50825499745, 50825535467, 50825580490, 50825623530, 50825662312; tasks=38 (valid=38, void=0)
- void pilot 1: run 50802616891 — VOID, not data, no archive in this package; both jobs failed at Normalize collect (O5r machine.txt missing a CPU model field); fixed by workflow PR 648; no letter
<!-- GENERATED:P624R:dispatches END -->

## Host passports
<!-- GENERATED:P624R:hosts BEGIN -->
### P624 host passports (GENERATED; parsed from each task's machine.txt fields in the manifest; runner hostnames are masked by the packer; the real host string stays only inside archive host.txt members)

- r50813972562-warm (W/warm, run 50813972562): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50813972562-repeat (R/repeat, run 50813972562): class=Intel(R) Xeon(R) 6975P-C; cpu_model=Intel(R) Xeon(R) 6975P-C; vCPUs=4; MemTotal=MemTotal:       16077504 kB; kernel=Linux 7.0.0-1021-aws x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0x1000434; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815497317-warm (W/warm, run 50815497317): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366596 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815497317-repeat (R/repeat, run 50815497317): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815530155-warm (W/warm, run 50815530155): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365588 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815530155-repeat (R/repeat, run 50815530155): class=Intel(R) Xeon(R) 6975P-C; cpu_model=Intel(R) Xeon(R) 6975P-C; vCPUs=4; MemTotal=MemTotal:       16077508 kB; kernel=Linux 7.0.0-1021-aws x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0x1000434; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815561840-warm (W/warm, run 50815561840): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366596 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815561840-repeat (R/repeat, run 50815561840): class=Intel(R) Xeon(R) 6975P-C; cpu_model=Intel(R) Xeon(R) 6975P-C; vCPUs=4; MemTotal=MemTotal:       16077508 kB; kernel=Linux 7.0.0-1021-aws x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0x1000434; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815595188-warm (W/warm, run 50815595188): class=AMD EPYC 9V74 80-Core Processor; cpu_model=AMD EPYC 9V74 80-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366596 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815595188-repeat (R/repeat, run 50815595188): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365584 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815627578-warm (W/warm, run 50815627578): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815627578-repeat (R/repeat, run 50815627578): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366596 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815660558-warm (W/warm, run 50815660558): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365588 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50815660558-repeat (R/repeat, run 50815660558): class=AMD EPYC 9V74 80-Core Processor; cpu_model=AMD EPYC 9V74 80-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366604 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820530737-warm (W/warm, run 50820530737): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366592 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820530737-repeat (R/repeat, run 50820530737): class=Intel(R) Xeon(R) 6975P-C; cpu_model=Intel(R) Xeon(R) 6975P-C; vCPUs=4; MemTotal=MemTotal:       16077500 kB; kernel=Linux 7.0.0-1021-aws x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0x1000434; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820566766-warm (W/warm, run 50820566766): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820566766-repeat (R/repeat, run 50820566766): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820599462-warm (W/warm, run 50820599462): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365588 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820599462-repeat (R/repeat, run 50820599462): class=Intel(R) Xeon(R) 6975P-C; cpu_model=Intel(R) Xeon(R) 6975P-C; vCPUs=4; MemTotal=MemTotal:       16077508 kB; kernel=Linux 7.0.0-1021-aws x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0x1000434; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820632473-warm (W/warm, run 50820632473): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820632473-repeat (R/repeat, run 50820632473): class=Intel(R) Xeon(R) 6973P-C; cpu_model=Intel(R) Xeon(R) 6973P-C; vCPUs=4; MemTotal=MemTotal:       16365588 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820665645-warm (W/warm, run 50820665645): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365580 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820665645-repeat (R/repeat, run 50820665645): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820698566-warm (W/warm, run 50820698566): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50820698566-repeat (R/repeat, run 50820698566): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365584 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825462270-warm (W/warm, run 50825462270): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825462270-repeat (R/repeat, run 50825462270): class=AMD EPYC 9V74 80-Core Processor; cpu_model=AMD EPYC 9V74 80-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366604 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825499745-warm (W/warm, run 50825499745): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366596 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825499745-repeat (R/repeat, run 50825499745): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365584 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825535467-warm (W/warm, run 50825535467): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366596 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825535467-repeat (R/repeat, run 50825535467): class=AMD EPYC 9V74 80-Core Processor; cpu_model=AMD EPYC 9V74 80-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366604 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825580490-warm (W/warm, run 50825580490): class=AMD EPYC 9V45 96-Core Processor; cpu_model=AMD EPYC 9V45 96-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825580490-repeat (R/repeat, run 50825580490): class=Intel(R) Xeon(R) 6973P-C; cpu_model=Intel(R) Xeon(R) 6973P-C; vCPUs=4; MemTotal=MemTotal:       16365588 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825623530-warm (W/warm, run 50825623530): class=Intel(R) Xeon(R) 6973P-C; cpu_model=Intel(R) Xeon(R) 6973P-C; vCPUs=4; MemTotal=MemTotal:       16365588 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825623530-repeat (R/repeat, run 50825623530): class=INTEL(R) XEON(R) PLATINUM 8573C; cpu_model=INTEL(R) XEON(R) PLATINUM 8573C; vCPUs=4; MemTotal=MemTotal:       16365588 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825662312-warm (W/warm, run 50825662312): class=AMD EPYC 7763 64-Core Processor; cpu_model=AMD EPYC 7763 64-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366600 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
- r50825662312-repeat (R/repeat, run 50825662312): class=AMD EPYC 9V74 80-Core Processor; cpu_model=AMD EPYC 9V74 80-Core Processor; vCPUs=4; MemTotal=MemTotal:       16366604 kB; kernel=Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled=always [madvise] never; THP defrag=always defer defer+madvise [madvise] never; microcode=0xffffffff; NUMA=NUMA node(s):                            1;NUMA node0 CPU(s):                       0-3; runner_image=ubuntu26/20261214.36.1; host masked=yes
<!-- GENERATED:P624R:hosts END -->

## O5r class recording
<!-- GENERATED:P624R:o5r BEGIN -->
### P624 O5r per-task CPU class recording (GENERATED; machine.txt present and class parsed via the frozen normalization for every task; class is the normalized CPU model)

- O5r class parsed: 38/38 tasks
- r50813972562-warm (W/warm, run 50813972562): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50813972562-repeat (R/repeat, run 50813972562): class_key=Intel(R) Xeon(R) 6975P-C; machine.txt class parsed=yes; task status=VALID
- r50815497317-warm (W/warm, run 50815497317): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50815497317-repeat (R/repeat, run 50815497317): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50815530155-warm (W/warm, run 50815530155): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50815530155-repeat (R/repeat, run 50815530155): class_key=Intel(R) Xeon(R) 6975P-C; machine.txt class parsed=yes; task status=VALID
- r50815561840-warm (W/warm, run 50815561840): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50815561840-repeat (R/repeat, run 50815561840): class_key=Intel(R) Xeon(R) 6975P-C; machine.txt class parsed=yes; task status=VALID
- r50815595188-warm (W/warm, run 50815595188): class_key=AMD EPYC 9V74 80-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50815595188-repeat (R/repeat, run 50815595188): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50815627578-warm (W/warm, run 50815627578): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50815627578-repeat (R/repeat, run 50815627578): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50815660558-warm (W/warm, run 50815660558): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50815660558-repeat (R/repeat, run 50815660558): class_key=AMD EPYC 9V74 80-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50820530737-warm (W/warm, run 50820530737): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50820530737-repeat (R/repeat, run 50820530737): class_key=Intel(R) Xeon(R) 6975P-C; machine.txt class parsed=yes; task status=VALID
- r50820566766-warm (W/warm, run 50820566766): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50820566766-repeat (R/repeat, run 50820566766): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50820599462-warm (W/warm, run 50820599462): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50820599462-repeat (R/repeat, run 50820599462): class_key=Intel(R) Xeon(R) 6975P-C; machine.txt class parsed=yes; task status=VALID
- r50820632473-warm (W/warm, run 50820632473): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50820632473-repeat (R/repeat, run 50820632473): class_key=Intel(R) Xeon(R) 6973P-C; machine.txt class parsed=yes; task status=VALID
- r50820665645-warm (W/warm, run 50820665645): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50820665645-repeat (R/repeat, run 50820665645): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50820698566-warm (W/warm, run 50820698566): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50820698566-repeat (R/repeat, run 50820698566): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50825462270-warm (W/warm, run 50825462270): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50825462270-repeat (R/repeat, run 50825462270): class_key=AMD EPYC 9V74 80-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50825499745-warm (W/warm, run 50825499745): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50825499745-repeat (R/repeat, run 50825499745): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50825535467-warm (W/warm, run 50825535467): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50825535467-repeat (R/repeat, run 50825535467): class_key=AMD EPYC 9V74 80-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50825580490-warm (W/warm, run 50825580490): class_key=AMD EPYC 9V45 96-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50825580490-repeat (R/repeat, run 50825580490): class_key=Intel(R) Xeon(R) 6973P-C; machine.txt class parsed=yes; task status=VALID
- r50825623530-warm (W/warm, run 50825623530): class_key=Intel(R) Xeon(R) 6973P-C; machine.txt class parsed=yes; task status=VALID
- r50825623530-repeat (R/repeat, run 50825623530): class_key=INTEL(R) XEON(R) PLATINUM 8573C; machine.txt class parsed=yes; task status=VALID
- r50825662312-warm (W/warm, run 50825662312): class_key=AMD EPYC 7763 64-Core Processor; machine.txt class parsed=yes; task status=VALID
- r50825662312-repeat (R/repeat, run 50825662312): class_key=AMD EPYC 9V74 80-Core Processor; machine.txt class parsed=yes; task status=VALID
<!-- GENERATED:P624R:o5r END -->

## Storage policy and sizes
<!-- GENERATED:P624R:storage BEGIN -->
### P624 storage policy and sizes (GENERATED; per-file uncompressed size from the manifest; archive and manifest bytes from the committed package files)

- per-file policy (uncompressed size decides the tier): tier 1 < 204800 B verbatim; tier 2 204800..2097152 B gzip-compressed; a file > 2097152 B is excluded from archives and committed with an excerpt <= 204800 B; oversize_excluded entries=0
- task raw.jsonl: count=38; min=934047 B; max=948860 B; all < 2097152 B (2 MiB): yes; sum=35778566 B; largest member=raw.jsonl (948860 B) in p624-r50825623530-repeat.tar.gz
- tiers (data members only): tier1_members=46436 tier1_bytes=37211356; tier2_members=38 tier2_bytes=35778566; generated members.sha256=38 excluded from tier counts/bytes; data_member_count=46474; member_count=46512 incl. members.sha256; uncompressed_bytes(data)=72989922
- manifest: bytes=138700; unique dispatches=19; bytes per dispatch=7300.0; per-dispatch budget < 204800 B per dispatch: yes (strict: bytes < limit * dispatches); total budget < 2097152 B: yes (strict)
- added archives: count=38; compressed bytes=3363896 = 3.363896 MB (decimal) = 3.208061 MiB (binary); per-archive compressed min=86923 B max=90226 B; manifest bytes=138700; archives+manifest total=3502596 B = 3.502596 MB (decimal)
- retention: GitHub Actions artifacts live <= 90 days and are not a persistent medium; committed archives, manifest, digest report/CSV and plan are the durable record; P613/P617/P619 archives are not redone
<!-- GENERATED:P624R:storage END -->

## Class frequencies
<!-- GENERATED:P624R:freq BEGIN -->
### P624 class frequencies vs the previous archived 21-task table (GENERATED; campaign counts from manifest tasks; previous counts recomputed from committed P609/P615/P617 archives by p624_order_audit.build_audit)

| class | campaign tasks | campaign share | previous tasks | previous share | campaign minus previous |
|---|---:|---|---:|---|---:|
| INTEL(R) XEON(R) PLATINUM 8573C | 8 | 8/38 = 21.1% | 7 | 7/21 = 33.3% | +1 |
| AMD EPYC 7763 64-Core Processor | 9 | 9/38 = 23.7% | 6 | 6/21 = 28.6% | +3 |
| AMD EPYC 9V74 80-Core Processor | 5 | 5/38 = 13.2% | 3 | 3/21 = 14.3% | +2 |
| Intel(R) Xeon(R) 6973P-C | 3 | 3/38 = 7.9% | 2 | 2/21 = 9.5% | +1 |
| Intel(R) Xeon(R) 6975P-C | 5 | 5/38 = 13.2% | 2 | 2/21 = 9.5% | +3 |
| AMD EPYC 9V45 96-Core Processor | 8 | 8/38 = 21.1% | 1 | 1/21 = 4.8% | +7 |
| total | 38 | 38/38 = 100.0% | 21 | 21/21 = 100.0% | +17 |
<!-- GENERATED:P624R:freq END -->

## Tasks
<!-- GENERATED:P624:tasks BEGIN -->
### P624 tasks (GENERATED; chronological manifest order (run_id, run_attempt, job warm=0 repeat=1, task_id); side W = job warm, R = job repeat; primary = first valid task of its class on its side; repeats never replace the primary)

| task_id | run_label | run_id | run_attempt | job | side | class_key | status | reason | records | role | class_scope |
|---|---|---:|---:|---|---|---|---|---|---:|---|---|
| r50813972562-warm | r50813972562 | 50813972562 | 1 | warm | W | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50813972562-repeat | r50813972562 | 50813972562 | 1 | repeat | R | Intel(R) Xeon(R) 6975P-C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50815497317-warm | r50815497317 | 50815497317 | 1 | warm | W | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50815497317-repeat | r50815497317 | 50815497317 | 1 | repeat | R | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50815530155-warm | r50815530155 | 50815530155 | 1 | warm | W | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50815530155-repeat | r50815530155 | 50815530155 | 1 | repeat | R | Intel(R) Xeon(R) 6975P-C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50815561840-warm | r50815561840 | 50815561840 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50815561840-repeat | r50815561840 | 50815561840 | 1 | repeat | R | Intel(R) Xeon(R) 6975P-C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50815595188-warm | r50815595188 | 50815595188 | 1 | warm | W | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | primary | EPYC 9V74 (D(ii) active) |
| r50815595188-repeat | r50815595188 | 50815595188 | 1 | repeat | R | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50815627578-warm | r50815627578 | 50815627578 | 1 | warm | W | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50815627578-repeat | r50815627578 | 50815627578 | 1 | repeat | R | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50815660558-warm | r50815660558 | 50815660558 | 1 | warm | W | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50815660558-repeat | r50815660558 | 50815660558 | 1 | repeat | R | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | primary | EPYC 9V74 (D(ii) active) |
| r50820530737-warm | r50820530737 | 50820530737 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820530737-repeat | r50820530737 | 50820530737 | 1 | repeat | R | Intel(R) Xeon(R) 6975P-C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820566766-warm | r50820566766 | 50820566766 | 1 | warm | W | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820566766-repeat | r50820566766 | 50820566766 | 1 | repeat | R | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820599462-warm | r50820599462 | 50820599462 | 1 | warm | W | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820599462-repeat | r50820599462 | 50820599462 | 1 | repeat | R | Intel(R) Xeon(R) 6975P-C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820632473-warm | r50820632473 | 50820632473 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820632473-repeat | r50820632473 | 50820632473 | 1 | repeat | R | Intel(R) Xeon(R) 6973P-C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50820665645-warm | r50820665645 | 50820665645 | 1 | warm | W | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820665645-repeat | r50820665645 | 50820665645 | 1 | repeat | R | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820698566-warm | r50820698566 | 50820698566 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50820698566-repeat | r50820698566 | 50820698566 | 1 | repeat | R | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825462270-warm | r50825462270 | 50825462270 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825462270-repeat | r50825462270 | 50825462270 | 1 | repeat | R | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | repeat | EPYC 9V74 (D(ii) active) |
| r50825499745-warm | r50825499745 | 50825499745 | 1 | warm | W | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825499745-repeat | r50825499745 | 50825499745 | 1 | repeat | R | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825535467-warm | r50825535467 | 50825535467 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825535467-repeat | r50825535467 | 50825535467 | 1 | repeat | R | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | repeat | EPYC 9V74 (D(ii) active) |
| r50825580490-warm | r50825580490 | 50825580490 | 1 | warm | W | AMD EPYC 9V45 96-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825580490-repeat | r50825580490 | 50825580490 | 1 | repeat | R | Intel(R) Xeon(R) 6973P-C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825623530-warm | r50825623530 | 50825623530 | 1 | warm | W | Intel(R) Xeon(R) 6973P-C | VALID |  | 400 | primary | other (D(ii) descriptive-only) |
| r50825623530-repeat | r50825623530 | 50825623530 | 1 | repeat | R | INTEL(R) XEON(R) PLATINUM 8573C | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825662312-warm | r50825662312 | 50825662312 | 1 | warm | W | AMD EPYC 7763 64-Core Processor | VALID |  | 400 | repeat | other (D(ii) descriptive-only) |
| r50825662312-repeat | r50825662312 | 50825662312 | 1 | repeat | R | AMD EPYC 9V74 80-Core Processor | VALID |  | 400 | repeat | EPYC 9V74 (D(ii) active) |
<!-- GENERATED:P624:tasks END -->

## Classes
<!-- GENERATED:P624:classes BEGIN -->
### P624 per-class letters (GENERATED; n_min=3 valid tasks per class; target classes in frozen order then other observed classes sorted; classes are never pooled)

| class | target | seen | valid | void | W valid | R valid | status/letter | detail |
|---|---|---:|---:|---:|---:|---:|---|---|
| INTEL(R) XEON(R) PLATINUM 8573C | yes | 8 | 8 | 0 | 4 | 4 | letter=D | class INTEL(R) XEON(R) PLATINUM 8573C: N_C=8 valid tasks (W=4, R=4); d_flags=(False, False, False, True); prereqs=(True, True, False, True, False); s_state=MID |
| AMD EPYC 7763 64-Core Processor | yes | 9 | 9 | 0 | 7 | 2 | letter=D | class AMD EPYC 7763 64-Core Processor: N_C=9 valid tasks (W=7, R=2); d_flags=(False, False, False, True); prereqs=(True, True, False, True, True); s_state=LOW |
| AMD EPYC 9V74 80-Core Processor | yes | 5 | 5 | 0 | 1 | 4 | insufficient data | primary Job W anchor outside window with fewer than two valid Job W repeats in class (repeat allowance unexhausted) |
| Intel(R) Xeon(R) 6973P-C | yes | 3 | 3 | 0 | 1 | 2 | insufficient data | primary Job W anchor outside window with fewer than two valid Job W repeats in class (repeat allowance unexhausted) |
| Intel(R) Xeon(R) 6975P-C | yes | 5 | 5 | 0 | 0 | 5 | insufficient data | class Intel(R) Xeon(R) 6975P-C: no valid Job W task (seen=5, valid=5, W=0, R=5) |
| AMD EPYC 9V45 96-Core Processor | yes | 8 | 8 | 0 | 6 | 2 | letter=D | class AMD EPYC 9V45 96-Core Processor: N_C=8 valid tasks (W=6, R=2); d_flags=(False, False, False, True); prereqs=(True, False, True, True, True); s_state=LOW |

- outcome priority within each class: VOID > D > Z' > X/Y/Z'; D is evaluated first and suppresses X/Y/Z'
- classes are never pooled or mixed; divergent letters across classes are the result 'depends on class'
<!-- GENERATED:P624:classes END -->

## Oracles
<!-- GENERATED:P624:oracles BEGIN -->
### P624 oracle facts recomputed from raw records (GENERATED; per task in chronological manifest order; reducer.txt is not trusted)

- r50813972562-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50813972562-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6975P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815497317-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815497317-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815530155-warm (W, scenario realloc_x2_warm, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815530155-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6975P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815561840-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815561840-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6975P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815595188-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815595188-repeat (R, scenario realloc_x2_warm_repeat, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815627578-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815627578-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815660558-warm (W, scenario realloc_x2_warm, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50815660558-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820530737-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820530737-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6975P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820566766-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820566766-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820599462-warm (W, scenario realloc_x2_warm, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820599462-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6975P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820632473-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820632473-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6973P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820665645-warm (W, scenario realloc_x2_warm, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820665645-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820698566-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50820698566-repeat (R, scenario realloc_x2_warm_repeat, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825462270-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825462270-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825499745-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825499745-repeat (R, scenario realloc_x2_warm_repeat, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825535467-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825535467-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825580490-warm (W, scenario realloc_x2_warm, class AMD EPYC 9V45 96-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825580490-repeat (R, scenario realloc_x2_warm_repeat, class Intel(R) Xeon(R) 6973P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825623530-warm (W, scenario realloc_x2_warm, class Intel(R) Xeon(R) 6973P-C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825623530-repeat (R, scenario realloc_x2_warm_repeat, class INTEL(R) XEON(R) PLATINUM 8573C):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825662312-warm (W, scenario realloc_x2_warm, class AMD EPYC 7763 64-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'single_chain': 400/400; window.repeat_chains == 1: 400/400; window.ops == 18: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 268435456: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
- r50825662312-repeat (R, scenario realloc_x2_warm_repeat, class AMD EPYC 9V74 80-Core Processor):
  - grid: 400 records, 400 unique (rep, arm) pairs; entrypoint installed_global_allocator: 400/400
  - v2 schema 'p617-global-allocator-record' v2: 400/400 records; per-rep seed == rep*7+3: 400/400
  - window.mode 'repeated_chain': 400/400; window.repeat_chains == 1024: 400/400; window.ops == 18432: 400/400
  - O1 config conflicts zero: 320/320 Sefer records; window.cache_budget_bytes == 4194304: 320/320 Sefer records; null mi budget: 80/80
  - O2 activation knob arms (sefer_rmmin1, sefer_hpbmin1) fresh-advice attempts == 1024: 160/160 knob records; plain-arm advice counts recorded: 160/160
  - O3 census realloc_calls == 16384: 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5120: 320/320
  - O4 split fields tick_ms == 10, faults_nonnegative, user_ms/kernel_ms multiples of 10: 400/400 records
<!-- GENERATED:P624:oracles END -->

## Outcomes
<!-- GENERATED:P624:outcomes BEGIN -->
### P624 outcomes per class (GENERATED; D triggers active/descriptive per class; D(ii) active only in class AMD EPYC 9V74 80-Core Processor; R prerequisites from the class primary Job R task)

- INTEL(R) XEON(R) PLATINUM 8573C: letter=D; D triggers d_i=no d_ii=no d_iii=no d_iv=yes; d_ii_scope=descriptive-only; d_ii_observed=yes; R prerequisites anchor=yes wall=yes width=no shape=yes residual=no; s_state=MID; primary_w=r50815530155-warm; primary_r=r50815595188-repeat; seen=8 valid=8 void=0 W=4 R=4; detail: class INTEL(R) XEON(R) PLATINUM 8573C: N_C=8 valid tasks (W=4, R=4); d_flags=(False, False, False, True); prereqs=(True, True, False, True, False); s_state=MID
- AMD EPYC 7763 64-Core Processor: letter=D; D triggers d_i=no d_ii=no d_iii=no d_iv=yes; d_ii_scope=descriptive-only; d_ii_observed=yes; R prerequisites anchor=yes wall=yes width=no shape=yes residual=yes; s_state=LOW; primary_w=r50815561840-warm; primary_r=r50815627578-repeat; seen=9 valid=9 void=0 W=7 R=2; detail: class AMD EPYC 7763 64-Core Processor: N_C=9 valid tasks (W=7, R=2); d_flags=(False, False, False, True); prereqs=(True, True, False, True, True); s_state=LOW
- AMD EPYC 9V74 80-Core Processor: status=insufficient data; letter=none; seen=5 valid=5 void=0 W=1 R=4; detail: primary Job W anchor outside window with fewer than two valid Job W repeats in class (repeat allowance unexhausted)
- Intel(R) Xeon(R) 6973P-C: status=insufficient data; letter=none; seen=3 valid=3 void=0 W=1 R=2; detail: primary Job W anchor outside window with fewer than two valid Job W repeats in class (repeat allowance unexhausted)
- Intel(R) Xeon(R) 6975P-C: status=insufficient data; letter=none; seen=5 valid=5 void=0 W=0 R=5; detail: class Intel(R) Xeon(R) 6975P-C: no valid Job W task (seen=5, valid=5, W=0, R=5)
- AMD EPYC 9V45 96-Core Processor: letter=D; D triggers d_i=no d_ii=no d_iii=no d_iv=yes; d_ii_scope=descriptive-only; d_ii_observed=no; R prerequisites anchor=yes wall=no width=yes shape=yes residual=yes; s_state=LOW; primary_w=r50813972562-warm; primary_r=r50815497317-repeat; seen=8 valid=8 void=0 W=6 R=2; detail: class AMD EPYC 9V45 96-Core Processor: N_C=8 valid tasks (W=6, R=2); d_flags=(False, False, False, True); prereqs=(True, False, True, True, True); s_state=LOW

- classes are never pooled, mixed or averaged: every letter is computed only from valid tasks of its own class; repeat tasks never replace the primary task
- divergent letters across classes are the result 'depends on class', not a contradiction
- D(ii) is a trigger ONLY in class AMD EPYC 9V74 80-Core Processor; on every other class D(ii) is descriptive-only and never fires; D(i), D(iii), D(iv) are active in every class
- P609 archived reference (same-class reference for D(ii) only): sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]; sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]; sefer/mi 2.8516 [2.7625; 2.9435]
<!-- GENERATED:P624:outcomes END -->

## Control anchors
<!-- GENERATED:P624R:anchors BEGIN -->
### P624 control anchors per class and job (GENERATED; primary valid task per class on each side in chronological order; window 0.98..1.02; repeats never replace primary)

- INTEL(R) XEON(R) PLATINUM 8573C: seen=8 valid=8 (W=4, R=4); primary_w=r50815530155-warm; W anchor 0.9729 [0.9498; 0.9966] -> outside window 0.98..1.02; W repeats=3; primary_r=r50815595188-repeat; R anchor 0.9984 [0.9962; 1.0006] -> inside window 0.98..1.02; R repeats=3; status=letter=D
- AMD EPYC 7763 64-Core Processor: seen=9 valid=9 (W=7, R=2); primary_w=r50815561840-warm; W anchor 0.9814 [0.9602; 1.0030] -> outside window 0.98..1.02; W repeats=6; primary_r=r50815627578-repeat; R anchor 1.0002 [0.9988; 1.0015] -> inside window 0.98..1.02; R repeats=1; status=letter=D
- AMD EPYC 9V74 80-Core Processor: seen=5 valid=5 (W=1, R=4); primary_w=r50815595188-warm; W anchor 0.9818 [0.9633; 1.0008] -> outside window 0.98..1.02; W repeats=0; primary_r=r50815660558-repeat; R anchor 1.0003 [0.9978; 1.0027] -> inside window 0.98..1.02; R repeats=3; status=insufficient data; note: fewer than two valid Job W repeats (repeat allowance unexhausted)
- Intel(R) Xeon(R) 6973P-C: seen=3 valid=3 (W=1, R=2); primary_w=r50825623530-warm; W anchor 0.9987 [0.9766; 1.0212] -> outside window 0.98..1.02; W repeats=0; primary_r=r50820632473-repeat; R anchor 1.0008 [0.9976; 1.0040] -> inside window 0.98..1.02; R repeats=1; status=insufficient data; note: fewer than two valid Job W repeats (repeat allowance unexhausted)
- Intel(R) Xeon(R) 6975P-C: seen=5 valid=5 (W=0, R=5); primary_w=none; W anchor n/a; W repeats=0; primary_r=r50813972562-repeat; R anchor 0.9997 [0.9989; 1.0005] -> inside window 0.98..1.02; R repeats=4; status=insufficient data
- AMD EPYC 9V45 96-Core Processor: seen=8 valid=8 (W=6, R=2); primary_w=r50813972562-warm; W anchor 0.9790 [0.9642; 0.9939] -> outside window 0.98..1.02; W repeats=5; primary_r=r50815497317-repeat; R anchor 0.9952 [0.9895; 1.0009] -> inside window 0.98..1.02; R repeats=1; status=letter=D
<!-- GENERATED:P624R:anchors END -->

## D triggers
<!-- GENERATED:P624R:dtriggers BEGIN -->
### P624 D triggers per class (GENERATED; D evaluated first on the class primary Job W task; D(ii) active only in class AMD EPYC 9V74 80-Core Processor and descriptive-only elsewhere; window 0.98..1.02; thresholds 0.90 and 1.10 from frozen constants)

- INTEL(R) XEON(R) PLATINUM 8573C: (i) sefer_hpbmin1/sefer upper=0.6887 vs 0.90 (>? no); (ii) sefer_hpbmin1/mi upper=0.8001 vs 1.10 (observed<=? yes; scope=descriptive-only; trigger=descriptive-only/not a trigger); (iii) sefer/mi upper=1.2085 vs 1.10 (<=? no); (iv) anchor 0.9729 [0.9498; 0.9966] vs window 0.98..1.02 (outside? yes); applied_flags=(i=no, ii=no, iii=no, iv=yes); letter=D; D cause=(iv)
- AMD EPYC 7763 64-Core Processor: (i) sefer_hpbmin1/sefer upper=0.4805 vs 0.90 (>? no); (ii) sefer_hpbmin1/mi upper=1.0655 vs 1.10 (observed<=? yes; scope=descriptive-only; trigger=descriptive-only/not a trigger); (iii) sefer/mi upper=2.2859 vs 1.10 (<=? no); (iv) anchor 0.9814 [0.9602; 1.0030] vs window 0.98..1.02 (outside? yes); applied_flags=(i=no, ii=no, iii=no, iv=yes); letter=D; D cause=(iv)
- AMD EPYC 9V74 80-Core Processor: (i) sefer_hpbmin1/sefer upper=0.5099 vs 0.90 (>? no); (ii) sefer_hpbmin1/mi upper=1.5328 vs 1.10 (observed<=? no; scope=active; trigger=not applied); (iii) sefer/mi upper=3.0924 vs 1.10 (<=? no); (iv) anchor 0.9818 [0.9633; 1.0008] vs window 0.98..1.02 (outside? yes); flags=not applied (no letter); no letter (status=insufficient data); D flags not applied
- Intel(R) Xeon(R) 6973P-C: (i) sefer_hpbmin1/sefer upper=0.7399 vs 0.90 (>? no); (ii) sefer_hpbmin1/mi upper=0.7572 vs 1.10 (observed<=? yes; scope=descriptive-only; trigger=not applied); (iii) sefer/mi upper=1.0503 vs 1.10 (<=? yes); (iv) anchor 0.9987 [0.9766; 1.0212] vs window 0.98..1.02 (outside? yes); flags=not applied (no letter); no letter (status=insufficient data); D flags not applied
- Intel(R) Xeon(R) 6975P-C: primary_w=none; D triggers n/a (no valid Job W task); status=insufficient data
- AMD EPYC 9V45 96-Core Processor: (i) sefer_hpbmin1/sefer upper=0.5045 vs 0.90 (>? no); (ii) sefer_hpbmin1/mi upper=1.2521 vs 1.10 (observed<=? no; scope=descriptive-only; trigger=descriptive-only/not a trigger); (iii) sefer/mi upper=2.5302 vs 1.10 (<=? no); (iv) anchor 0.9790 [0.9642; 0.9939] vs window 0.98..1.02 (outside? yes); applied_flags=(i=no, ii=no, iii=no, iv=yes); letter=D; D cause=(iv)
<!-- GENERATED:P624R:dtriggers END -->

## Job R split and adequacy
<!-- GENERATED:P624R:job_r BEGIN -->
### P624 Job R split and adequacy per class (GENERATED; primary Job R task of each class; adequacy gate every arm median repeated-window wall >= 100 ms AND bootstrap CI width <= 0.20; residual sefer_hpbmin1/mi upper > 1.10; split S point/interval; classes with no letter are listed descriptively as not evaluated)

- INTEL(R) XEON(R) PLATINUM 8573C: primary_r=r50815595188-repeat; R anchor 0.9984 [0.9962; 1.0006] -> inside window 0.98..1.02; split S not computable (nonpositive wall-residual sum); adequacy min arm median wall=266.8 ms (>=100 ms? yes); CI width=n/a (<=0.20? no); regime-shape=yes; residual sefer_hpbmin1/mi upper=0.9667 (>1.10? no); arm medians ms: sefer=768.9, sefer_control=768.5, sefer_rmmin1=266.8, sefer_hpbmin1=266.9, mi=277.0; prereqs=(anchor=yes, wall=yes, width=no, shape=yes, residual=no); s_state=MID; letter=D
- AMD EPYC 7763 64-Core Processor: primary_r=r50815627578-repeat; R anchor 1.0002 [0.9988; 1.0015] -> inside window 0.98..1.02; split S 3.8011 [3.5607; 4.0412]; adequacy min arm median wall=149.3 ms (>=100 ms? yes); CI width=0.4805 (<=0.20? no); regime-shape=yes; residual sefer_hpbmin1/mi upper=1.2123 (>1.10? yes); arm medians ms: sefer=953.5, sefer_control=953.1, sefer_rmmin1=176.5, sefer_hpbmin1=175.7, mi=149.3; prereqs=(anchor=yes, wall=yes, width=no, shape=yes, residual=yes); s_state=LOW; letter=D
- AMD EPYC 9V74 80-Core Processor: status=insufficient data; no letter -> Job R gate/split not applied
- Intel(R) Xeon(R) 6973P-C: status=insufficient data; no letter -> Job R gate/split not applied
- Intel(R) Xeon(R) 6975P-C: status=insufficient data; no letter -> Job R gate/split not applied
- AMD EPYC 9V45 96-Core Processor: primary_r=r50815497317-repeat; R anchor 0.9952 [0.9895; 1.0009] -> inside window 0.98..1.02; split S 1.8576 [1.7846; 1.9637]; adequacy min arm median wall=73.8 ms (>=100 ms? no); CI width=0.1791 (<=0.20? yes); regime-shape=yes; residual sefer_hpbmin1/mi upper=1.5535 (>1.10? yes); arm medians ms: sefer=715.7, sefer_control=710.4, sefer_rmmin1=112.2, sefer_hpbmin1=112.8, mi=73.8; prereqs=(anchor=yes, wall=no, width=yes, shape=yes, residual=yes); s_state=LOW; letter=D
<!-- GENERATED:P624R:job_r END -->

## Summary CSV
<!-- GENERATED:P624:csv BEGIN -->
### P624 summary CSV contents (GENERATED; one row per class, targets in frozen TARGET_CLASSES order then other observed classes sorted; every cell computed from the archived raw records)

```
class,is_target,seen_tasks,valid_tasks,void_tasks,w_valid,r_valid,status,letter,d_ii_scope,d_ii_observed,d_i,d_ii,d_iii,d_iv,r_anchor,r_wall,r_width,r_shape,r_residual,s_state,primary_w_id,primary_r_id,detail
INTEL(R) XEON(R) PLATINUM 8573C,yes,8,8,0,4,4,letter,D,descriptive-only,yes,no,no,no,yes,yes,yes,no,yes,no,MID,r50815530155-warm,r50815595188-repeat,"class INTEL(R) XEON(R) PLATINUM 8573C: N_C=8 valid tasks (W=4, R=4); d_flags=(False, False, False, True); prereqs=(True, True, False, True, False); s_state=MID"
AMD EPYC 7763 64-Core Processor,yes,9,9,0,7,2,letter,D,descriptive-only,yes,no,no,no,yes,yes,yes,no,yes,yes,LOW,r50815561840-warm,r50815627578-repeat,"class AMD EPYC 7763 64-Core Processor: N_C=9 valid tasks (W=7, R=2); d_flags=(False, False, False, True); prereqs=(True, True, False, True, True); s_state=LOW"
AMD EPYC 9V74 80-Core Processor,yes,5,5,0,1,4,insufficient data,,active,,,,,,,,,,,,r50815595188-warm,r50815660558-repeat,primary Job W anchor outside window with fewer than two valid Job W repeats in class (repeat allowance unexhausted)
Intel(R) Xeon(R) 6973P-C,yes,3,3,0,1,2,insufficient data,,descriptive-only,,,,,,,,,,,,r50825623530-warm,r50820632473-repeat,primary Job W anchor outside window with fewer than two valid Job W repeats in class (repeat allowance unexhausted)
Intel(R) Xeon(R) 6975P-C,yes,5,5,0,0,5,insufficient data,,descriptive-only,,,,,,,,,,,,,,"class Intel(R) Xeon(R) 6975P-C: no valid Job W task (seen=5, valid=5, W=0, R=5)"
AMD EPYC 9V45 96-Core Processor,yes,8,8,0,6,2,letter,D,descriptive-only,no,no,no,no,yes,yes,no,yes,yes,yes,LOW,r50813972562-warm,r50815497317-repeat,"class AMD EPYC 9V45 96-Core Processor: N_C=8 valid tasks (W=6, R=2); d_flags=(False, False, False, True); prereqs=(True, False, True, True, True); s_state=LOW"
```
<!-- GENERATED:P624:csv END -->

## Closure (owner questions answered)

Owner decision 2026-12-21 (task #553), accepted on the researcher's conclusion
(questions go to the researcher, not to the owner). Documentation only: no
code, no measurement, no dispatch, no default or threshold change. The P624
line is closed without new dispatches.

- Extra dispatches beyond the preregistered early stop: NOT continued. Repeats
  never replace the primary task (`docs/perf/p624/p624_strata.py:188,226-227`),
  so the two classes whose primary Job W anchor is outside the window
  (`AMD EPYC 9V74 80-Core Processor`, `Intel(R) Xeon(R) 6973P-C`) can only get
  D on any new dispatch: once two valid Job W repeats exist the anchor guard
  at `p624_strata.py:232` passes and D(iv) fires
  (`p624_slot_analysis.py:202,230`); `Intel(R) Xeon(R) 6975P-C` has no valid
  Job W task (`p624_strata.py:210-224`). Hosted runners assign CPU classes
  randomly, so extra dispatches do not target a class; no preregistration
  amendment is needed.
- Letter D: NOT redefined (the P617/P624 rule stays frozen). Substantively D
  here is Job W control-anchor noise (control `sefer_control`/`sefer`, window
  0.98..1.02 of width 0.0400 from `p624_slot_core.py:79` and
  `p624_slot_analysis.py:147-150`), not a signal about the allocator. In 3 of
  the 5 classes with a Job W anchor the anchor interval is wider than the
  whole window (computed by the package code from the archived raw records):
  8573C 0.9729 [0.9498; 0.9966] width 0.0469; 7763 0.9814 [0.9602; 1.0030]
  width 0.0428; 6973P-C 0.9987 [0.9766; 1.0212] width 0.0446; 9V74 0.9818
  [0.9633; 1.0008] width 0.0375; 9V45 0.9790 [0.9642; 0.9939] width 0.0297.
  D(i) and D(iii) do not fire in the three lettered classes, so D yields no
  conclusion for or against the THP handles.
- Job R adequacy: NOT established at the preregistered chain count. The wall
  gate requires every arm median repeated-window wall >= 100 ms
  (`p624_slot_core.py:83`, `p624_slot_analysis.py:160`; minimum median wall
  73.8 ms = `mi` at EPYC 9V45) and the absolute CI-width gate requires <= 0.20
  (`p624_slot_core.py:84`, `p624_slot_analysis.py:162`; at EPYC 7763 the split
  interval [3.5607; 4.0412] is unambiguous by sign but its width 0.4805 exceeds
  the gate). Cheap route if the line returns: a descriptive read of the
  already-collected 19 Job R tasks with no new runs; any new slot would carry
  a revised D(iv), R=2048, the rule "interval entirely on one side of 0.50",
  the outcome "no split" and a stopping rule matching the letter conditions.
- Scope: `realloc_x2_warm` is not part of the main G1 set; the P624 line is a
  side branch, and the main effort stays on the main-set G1 gaps (grow64,
  growmix, regrow, wild, phase and the memory gaps grow64/growmix/regrow).
