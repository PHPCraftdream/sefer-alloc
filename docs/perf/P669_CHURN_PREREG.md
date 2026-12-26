# P669 — preregistration: churn, pending remote-free, and diagnostics (#669/#674)

Written before any result of this series was read. No prior-reports
precedent is cited for this pipeline; it stands on its own spec below.
This measurement is **exploratory triage**: the only sanctioned outcome
is "merits follow-up" per the rule below. **No causal claims are made
or supported** — a flagged ratio is a pointer to where to look next,
never an attribution to a mechanism.

## 1. Harness

`examples/p669_churn.rs`. Direct `#[global_allocator]` (`GlobalAlloc`)
calls, no test-only seam. **A fresh OS process per sample** — cross-arm
state cannot leak by construction (fresh registry per process; the
R26-4 rule satisfied structurally).

- Arms, one binary each, sha256 recorded per host in
  `docs/perf/p669_churn/logs/<System>-<N>.meta` (`key=value` lines:
  `sha`, `run`, `attempt`, `cpu`, plus one sha256 per arm binary:
  `production`, `production-fast`, `mi`, `diag-production`,
  `diag-production-fast`):
  - `production` — plain `--features production`.
  - `production-fast` — `--features production-fast`.
  - `mi` — mimalloc, built with `--cfg rp2_mimalloc`.
  - `diag-production`, `diag-production-fast` — the same Sefer arms
    with the internals features included (`internals`,
    `bench-internals` — no `alloc-stats`) exposing the counters below. Diagnostic builds are
    **untimed**; they exist only for counter evidence.
- **Cells (block counts, matching `derive.py`'s acceptance checks):**
  - `short` — 1 worker, 1024 small blocks.
  - `churn` — 16 waves × 4 workers, 1024 small blocks per worker
    (64 workers total, **65536 blocks**).
  - `control` and `pending` — 1 owner thread holding **32 simultaneous
    5 MiB blocks**. In `pending`, all 32 are freed together remotely
    and the frees are **joined BEFORE** the small window, so the
    window runs with the remote-free work pending; in `control` the
    same 32-block remote free is joined **AFTER** the window, so the
    window runs with nothing pending. The window bodies are otherwise
    identical. On the pending side, the hot drain takes up to four
    blocks per refill before discovery, leaving up to seven refill
    opportunities carrying pending notices.
- **Streams 0, 1, 2** — three allocation-size orders (small-block size
  classes), not worker topologies; `workers` is 64 for `churn`
  (16 waves × 4 workers) and 1 for every other cell, and `blocks` is
  1024 for `short`, 65536 for `churn` (workers × 1024), and 16384 for
  `control` and `pending`.
- **Timing axes, both reported (repo rule: sub-window + full round for
  the same harness):**
  - `wall_ns` — whole sample: worker spawn through join.
  - `work_ns` — sub-window: sum over workers of the inner
    small-alloc/free loop time only.
  - A material gap between the two axes is itself a result requiring
    explanation, not a detail to omit.
- **Schedule:** 9 timed repeats numbered 1..9, arms rotating across
  repeats so no arm is systematically first/last; rep 0 is the untimed
  diagnostic — **exactly one rep-0 row per diag arm × cell × stream**
  (`diag-production`/`diag-production-fast` only; `mi` has none).
- Raw rows are headerless CSV, one file per host
  (`<System>-<N>.csv`), columns in order:
  `rep,arm,cell,stream,workers,blocks,wall_ns,work_ns,claims,keeps`.
  - `claims` counts **registry claims** — the delta of
    `dbg_registry_claim_sources` + `dbg_registry_free_set_claims`
    around the waves; `keeps` counts
    **distinct ordinary `find_segment_with_free` passes with at least
    one Large Keep, never slots**. Diagnostic (rep-0) rows are untimed: they carry
    `wall_ns=0, work_ns=0` and nonzero counters; timed (clean) rows
    carry `claims=0, keeps=0` and positive timings.

## 2. Series and identity

Linux and Windows, **exactly 3 hosts per OS** (`Linux-1..3.csv/.meta`,
`Windows-1..3.csv/.meta` — the derivation script accepts exactly this
set and nothing else), all **6 hosts on the same run SHA and the same run id**, `attempt`
1, and **byte-identical binaries within each OS** (each arm's sha256
equal across that OS's 3 hosts — Linux and Windows binaries
legitimately differ, so hashes are compared WITHIN each OS only;
asserted by `docs/perf/p669_churn/derive.py`). Immutable
source identity per the R29-6 rule: the run SHA plus per-binary sha256
values recorded in the `.meta` files **before the samples are taken**
(not merely before dispatch).

## 3. Derivation (checked script, no hand transcription)

Everything below is computed by `docs/perf/p669_churn/derive.py`
(Python stdlib only). Invocation:

```
python docs/perf/p669_churn/derive.py --logs docs/perf/p669_churn/logs \
    --csv docs/perf/P669_CHURN_summary.csv --md docs/perf/P669_CHURN_digest.md
```

Per host: median of `wall_ns` / `work_ns` over the 9 timed repeats per
(arm, cell, stream) — **both medians are printed for ALL cells and
arms**; then per host the **geometric mean across streams 0..2** of
the ratios. Both axes are reported:

- **Wall axis** — denominator `mi`: `median(wall arm)/median(wall mi)`
  per cell × arm × stream.
- **Work axis** — `pending`/`control` ratio **within the SAME arm**:
  `median(work pending)/median(work control)` per arm × stream (the
  price of having the 32×5 MiB remote free pending during the small
  window).

`--check` derives once from the inputs and compares the freshly
generated content against the **saved CSV and Markdown files** at the
`--csv`/`--md` paths; a mismatch (or a missing saved file) is a
rejection, and nothing is written.

## 4. Acceptance of data (reject, do not reinterpret)

`derive.py` hard-rejects the dataset (exit 2) on:

- **Incomplete:** any (timed arm, cell, stream) missing any of the 9
  repeats; any (diag arm, cell, stream) without exactly one rep-0
  diagnostic.
- **Duplicate:** repeated meta keys; more than one rep-0 row per
  (arm, cell, stream); any file in `--logs` other than the exact
  `Linux-1..3` / `Windows-1..3` csv+meta pairs.
- **Mislabeled:** arm/cell/stream outside the declared sets; rep 0
  rows not `diag-production`/`diag-production-fast`; timed rows not
  `production`/`production-fast`/`mi`; `churn` with workers ≠ 64 or
  blocks ≠ 65536; `short` with workers ≠ 1 or blocks ≠ 1024;
  `control`/`pending` with workers ≠ 1 or blocks ≠ 16384;
  diagnostic rows with nonzero timing; timed rows with nonzero
  counters; attempt ≠ 1; any two hosts disagreeing on the run SHA or
  the run id (or an empty run id), or any two hosts of the same OS
  disagreeing on any arm binary's sha256.
- **Inactive** (path-activation oracle, per the R30-8 rule — a judge
  with no per-arm mechanism evidence is not usable):
  - short/churn diagnostic: `claims == workers` **exactly**
    (`workers` is 1 for `short`, 64 for `churn`, counted as the number
    of successful worker joins; each worker asserts its bound owner
    heap via `dbg_current_ingress_keep_passes`). The claims delta is
    taken around the waves via `dbg_registry_claim_sources` +
    `dbg_registry_free_set_claims`.
  - pending diagnostic: `keeps >= 2` (the remote 32×5 MiB free
    actually surfaced as distinct `find_segment_with_free` passes
    carrying Large Keeps).
  - control diagnostic: `keeps == 0` (control really has nothing
    pending); `claims` MAY be positive there and is not a
    rejection. Diagnostic `pending`/`control` claims are **recorded
    but not judged** (no threshold applies to them).

### 4.1 Not a defect: ordinary Primordial frees

The #674 premise that ordinary frees in the first 4 MiB always miss
the bank is false: **not a defect**. Bootstrap registers the
Primordial payload. See `tests/free_lane_own_bank.rs:94-126`
(`primordial_free_takes_the_bank_lane`) and by the
`free-lane-own-bank` production configuration in
`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs:260-271`.
- Counter evidence (all rep-0 `claims`/`keeps` values, per
  arm/cell/stream) is printed in the digest — the counter table is
  committed evidence, not a footnote.

## 5. Decision rule (follow-up only)

For each OS separately, a combination is flagged **"merits follow-up"**
iff its ratio is **> 1.10 on all 3 hosts** of that OS, on either:

- the **wall axis** for cells `short` or `churn`, Sefer arms
  (`production`, `production-fast`) as numerator vs `mi`, or
- the **work axis** (`pending`/`control` `work_ns`) for a Sefer arm.

Nothing else is flagged — including >1.10 on 1 or 2 hosts, other
cells, or the `mi` arm. The flag names a measurement to investigate;
it attributes nothing. Any GO/NO-GO-style verdict, causal story, or
CHANGELOG-facing claim from this series requires a separate,
preregistered gate under the standing evidence rules.

## 6. Report shape

The digest (`--md`) reports **both axes**, the wall/work **medians for
ALL cells and arms**, the **CPU breakdown** (per host, from the `cpu`
meta key), per-stream ratios plus per-host geometric means, the
follow-up flags, and the **counter evidence** table (all rep-0
`claims`/`keeps` values per arm/cell/stream — committed evidence,
not a footnote). The summary CSV (`--csv`) is written with
`csv.writer`, one row per (system, host, axis, cell, arm, stream) with
the ratio and the follow-up flag.
