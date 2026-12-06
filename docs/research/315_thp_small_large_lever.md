<!-- Task #315 — 2026-12-06 -->
# 315 — THP small/large lever design: `sefer-thp` (Always, min 1 MiB) against default `sefer` and mimalloc

DESIGN NOTE — measurement plan only. No code, default, feature or workflow is
changed by this document, and no result for P315 is asserted before data
exists. Facts are taken from committed evidence (P290/P303, P289, P311, P313)
and from the recorded P314 extension data supplied with this task; anything
else is explicitly marked as inference, hypothesis or open.

## 1. Objective

Under system THP `madvise` (enabled+defrag set to `madvise` on the runner,
read back and asserted), assess the **`sefer-thp` arm** of the standalone
P313 fault probe: Sefer configured via
`LargeCacheConfig::new().huge_page_mode(LargeThpMode::Always)
.huge_page_block_min_bytes(1 << 20)` — i.e. per-process Large THP advice
`Always` with a **minimum of 1 MiB** — against the **default `sefer`** arm
(default minimum 8 MiB, `ThpTuple::DEFAULT`) and **mimalloc**, through the
same single binary, on the **six P313 cells** (`z1m-warm`, `z1m-fresh`,
`realloc-x2-4mib-copied`, `realloc-x1p25-1mib-copied`,
`realloc-x2-4mib-copied-warm`, `realloc-x1p25-1mib-copied-warm`), **nine
repetitions**, one process per launch. No `#[global_allocator]` is installed:
the probe calls `GlobalAlloc` methods directly on static allocators, exactly
as in P311/P313, so this slot claims nothing about the installed-allocator
path.

The experiment tests a **1 MiB minimum only**. It does NOT by itself
establish a production recommendation of 8 MiB → 1 MiB; the default question
on record is whether the minimum threshold should move from 8 MiB to
somewhere below it, and this slot supplies one data point (1 MiB) toward that
question. **The default decision belongs to the owner.**

## 2. What P313 and P314 already established (facts carried forward)

- P313 (`docs/perf/P313_FAULT_PROBE.md`, run 47629027749, Intel Xeon
  Platinum 8370C, THP `madvise`): `z1m-warm` 1.030 [1.007; 1.054],
  `z1m-fresh` 1.055 [1.043; 1.067] (Sefer/mi). The P308 copied-realloc gaps
  did not reproduce on this Intel host (`realloc-x2-4mib-copied` cold 0.602,
  warm 1.042; x1.25 cold 0.684, warm 0.653) — but the report itself names the
  host as the candidate explanation and cannot say which factor accounts for
  it.
- **P314 — recorded evidence on AMD hosts (all under system THP `madvise`;
  hosts AMD EPYC 9V45 / 7763 / 9V45, in that order in the triples below):**
  - Timed-phase minor faults, Sefer / mimalloc: warm 16129–16130 / 25,
    fresh 33782–33783 / 74 — the faults fall inside Sefer's timed region,
    matching the working set in 4 KiB pages, while mimalloc populates the
    same working set with a handful of faults.
  - `AnonHugePages` at the phase boundary: Sefer **zero** in both cells,
    mimalloc 98304 KiB warm and 143360 KiB fresh. Mimalloc's fault economy
    is huge-page-backed; under the current 8 MiB minimum, Sefer's fresh
    1 MiB Large mappings receive NO positive `MADV_HUGEPAGE` advice (below
    `DEFAULT_MIN_BYTES` the policy returns before issuing any positive
    advice call; it may issue `MADV_NOHUGEPAGE` in the below-min branch).
  - The copied-realloc AMD gaps from the P308 gate: x2-copied to 4 MiB
    4.862 / 4.331 / 5.150 and x1.25 4.412 / 4.467 / 4.933 (Sefer/mi) on the
    three AMD hosts; the P313-style probe's **warm** x2 cell on those hosts
    2.481 / 2.255 / 2.606. The gaps are real on AMD and absent on the P313
    Intel host.
- The P314 data support a mechanism, not a fix: Sefer's below-min fresh
  Large mappings inherit whatever the kernel's system policy gives them,
  while mimalloc's equivalent mappings are huge-backed. **The proposed
  lever — publishing `Always` with min 1 MiB so those fresh 1 MiB mappings
  get MADV_HUGEPAGE advice — is a HYPOTHESIS. It is not measured.** P315 is
  the measurement that tests it; no outcome of the lever is claimed here.
- P290/P303 (`docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md`,
  `docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH.md`, summary CSV): under
  system THP `always` the shipped Large NOHUGEPAGE lever cuts the `wild`
  scenario's peak RSS from base 1180835840 B (= 1126.25 MiB) to lever
  129290240 B (= 123.33 MiB) (also `phase` and `large` improve similarly)
  while making `wild` faster. **This comparison is NOT measured by P315.**
  The P290 figure is a whole-workload `g1_wild_judge` quantity; the P315
  probe has no `wild` scenario. Whole-workload/`wild` RSS effects of the
  1 MiB minimum remain unknown after this slot.
- P289 (`docs/perf/P289_THP_ALWAYS_ATTRIBUTION.md`): under system `always`
  unhinted anonymous mappings of Sefer pick up huge backing and Sefer's peak
  RSS reaches 9.45× (`wild`) / 3.24× (`phase`) its `madvise` value;
  mimalloc does not change between modes. A caveat cuts both ways: more
  advice under `always` can raise RSS as well as lower it — which is why
  the same-phase RSS columns must be read, not assumed.

## 3. GO criteria — owner decision, explicitly

There is no automated gate in this slot. Whether the experiment is a GO is
an **owner decision**, which requires at minimum:

1. Whether the host-dependent gaps **close** with the 1 MiB `sefer-thp`
   configuration: the `z1m-warm` and `z1m-fresh` Sefer/mi time ratios (P313
   Intel: 1.030 / 1.055; P311 AMD: 0.859 / 1.139), the **copied-realloc**
   AMD gaps (P308 gate x2-copied 4.862/4.331/5.150, x1.25 4.412/4.467/4.933;
   probe warm x2 2.481/2.255/2.606 — P314's three AMD data points), and
   whether they reproduce or vanish on the P315 host.
2. The **resident RSS delta / cost** of the configuration, measured **in the
   same phase** as the timed region (the phase-boundary RSS /
   `AnonHugePages` deltas the probe records), and whether its tradeoff
   against the time ratios is acceptable — an owner judgement, not a gate
   threshold.
3. Confirmation of any ratio by a **95% CI on the paired per-repetition log
   ratios** (geometric mean over 9 repetitions, df 8), as the reducer
   computes.

No result is asserted before the data exists.

## 4. Existing judges to run before changing the default

Before any change to the 8 MiB default, the owner should require the existing
judge families to re-run on the candidate configuration:

- **`paired_ab_*` wild/phase judges** — the paired ABBA/BAAB `wild` and
  `phase` scenarios of the `g1_wild_judge` family (`examples/g1_wild_judge/`,
  the `paired_ab` rotation slots such as `.github/workflows/g1-wild-judge.yml`
  and the `paired_ab_runs/` provenance discipline). The exact scenario set
  for a given change is selected by the owner from these families; this note
  does not prescribe one.
- **P290/P303 no-THP lever or equivalent range-Always judges** — the Large
  NOHUGEPAGE-lever paired rotation
  (`docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH.md`, `always`/`madvise`,
  lever/base/mimalloc) or an equivalent judge covering the eligible-Always
  range, to prove the eligible `request_size >= min_bytes` path is not
  disturbed.
- **Applicable Large-block / sparse RSS judges** — e.g. the `large` scenario
  and RSS-focused gates cited by P290/P303; again the owner selects the
  exact scenarios.

These are judge **families** named from the committed docs; the owner picks
the exact scenarios per the change under review.

## 5. Risks and known limitations

- **Per-process first-config-wins / config oracle.** The THP runtime config
  is published once per process (`with_config`); conflicts are counted
  (`config_conflicts_total`, `ThpRuntime::conflicts`) and the `sefer-thp`
  arm fails on any nonzero conflict delta or read-back mismatch. A second
  configuration in the same process cannot be observed by this slot.
- **Advice is best-effort.** `MADV_HUGEPAGE`/`Always` advice does not
  guarantee `AnonHugePages` residency; the kernel may decline (defrag
  pressure, fragmentation). Read-back of the requested tuple proves the
  *request*, not the backing.
- **RSS in this slot is phase-boundary only.** The probe's RSS /
  `AnonHugePages` columns are deltas at the setup/timed/teardown boundaries
  plus boundary residency. They are NOT the gate-style whole-workload
  `wild`/`phase` peak RSS; whole-workload effects of the 1 MiB minimum
  remain unmeasured by this slot.
- **`sefer-thp` changes the advised region.** Widening Always eligibility
  from ≥ 8 MiB to ≥ 1 MiB makes fresh 1–4 MiB Large mappings advised that
  were previously left to the system default policy; this can carry RSS,
  zeroing (huge-backed zero pages vs explicit zero passes) and realloc-copy
  costs. Whether it helps or hurts is exactly what the slot measures — not
  assumed.
- **The x1.25 cell is not Large.** `realloc-x1p25-1mib-copied[-warm]` is the
  r34_23-capped chain that ends at 96256 B (~96 KiB, historical name
  notwithstanding); it exercises small-block reallocation and must not be
  read as a Large or 1 MiB result.
- **No gate is included.** This slot is measurement only; nothing in CI
  gates on it.
- **One host per run.** P313/P311/P314 showed host-dependence; ratios from
  different hosts are not comparable, and a single hosted runner cannot
  settle the AMD-vs-Intel question alone.
- **Direct `GlobalAlloc` calls, not the installed allocator.** The probe
  calls trait methods on static allocators; no `#[global_allocator]` is
  installed and no claim is made about the installed path.

## 6. Slot mechanics (see `.github/workflows/p315-slot.yml.txt`)

One release build of `p313_fault_probe` with `--features
production,alloc-stats,internals` under an isolated `CARGO_TARGET_DIR`; one
executable for all arms (`sefer`, `sefer-thp`, `mi` are runtime arguments,
single sha256 recorded in `machine.txt` **after** the build and before the
driver runs). The runner sets system THP `enabled` and `defrag` to
`madvise` via `sudo tee`, reads both back and asserts. Manual
`workflow_dispatch` on a Linux hosted runner. The driver and reducer are the
existing implemented P313 pair (`docs/perf/p313/p313_driver.py`,
`docs/perf/p313/p313_reducer.py`); the machine identity uses the key names
the reducer already parses (`git HEAD:`, `rustc:`, `cargo:`,
`cpu: <model> (<N> logical cores)`, `os:`, `THP enabled:`, `THP defrag:`,
`binary sha256:`). Nine repetitions; the reducer's self-test runs, then the
report is generated from the gzip and `--check`ed on both the gzip and the
plain file. Artifacts: raw jsonl (plain and gz), the report, `machine.txt`
and `binary.sha256`. Runtime estimate: order-of-magnitude the P313 slot plus
the third arm; the estimate is derived, not measured — no timing figure is
claimed as observed.
