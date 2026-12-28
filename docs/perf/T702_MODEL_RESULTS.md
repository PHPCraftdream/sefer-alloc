# T702 — model results

Model: [docs/perf/t702/model.js](t702/model.js) (standalone Node, no dependencies).
Data: [docs/perf/t702/summary.csv](t702/summary.csv) (per scenario x variant x class, all 18
depot classes 16 B..1024 B; the `pooled` row sums only the preregistered
first seven classes, 16..144 B).
Preregistration: [docs/perf/T702_MODEL_PREREG.md](T702_MODEL_PREREG.md) (written before the run).

## Decision

**Do not proceed.** The preregistered gate requires, independently for wild
and phase, candidate parks+reloads <= 75% of current AND candidate segment
refill calls <= current. Both scenarios fail the 75% arm:

| scenario | current parks+reloads | candidate | ratio | refills cur/cand | verdict |
|---|---|---|---|---|---|
| wild  | 4,268,889 | 3,396,581 | 0.796 | 2,447 / 2,447 | FAIL (>75%), refills OK |
| phase | 16,918,177 | 13,475,207 | 0.796 | 16,353 / 16,353 | FAIL (>75%), refills OK |

In both decision scenarios the refill arm holds (candidate == current:
refill want stays capped at XFER_CAP = 16), and the candidate does cut
park/reload traffic by ~20% — real, but short of the preregistered 25%.

## Pooled numbers (classes 0..6, seeds 1,3,5,7,9,11,13,15, scale 1.0)

Columns: parks / reloads = successful floor+overflow parks and reloads
(records of 16 blocks); refills = segment refill calls; keep refs =
`keep_newest` copies on successful parks (candidate only, 16 per park);
fallback refs = `magazine_compact_push` newer-half copies on
`free_magazine_full` half-flushes (8 per flush current, 16 candidate);
decay = overflow `pop_oldest` records returned to the substrate.

| scenario | variant | parks | reloads | refills | keep refs | fallback refs | decay |
|---|---|---|---|---|---|---|---|
| wild | current | 2,135,640 | 2,133,249 | 2,447 | 0 | 0 | 0 |
| wild | candidate | 1,699,458 | 1,697,123 | 2,447 | 27,191,328 | 0 | 0 |
| phase | current | 8,467,176 | 8,451,001 | 16,353 | 0 | 1,952 | 9 |
| phase | candidate | 6,745,663 | 6,729,544 | 16,353 | 107,930,608 | 1,952 | 9 |
| grow64 | current | 8,256 | 0 | 8,388,608 | 0 | 134,085,504 | 0 |
| grow64 | candidate | 8,248 | 0 | 8,388,608 | 131,968 | 134,085,504 | 0 |
| grow1k | current | 0 | 0 | 0 | 0 | 0 | 0 |
| grow1k | candidate | 0 | 0 | 0 | 0 | 0 | 0 |
| growmix | current | 1,311 | 0 | 290,171 | 0 | 4,620,864 | 0 |
| growmix | candidate | 1,255 | 0 | 290,171 | 20,080 | 4,620,864 | 0 |
| regrow | current | 2,680 | 1,324 | 216,270 | 0 | 3,437,728 | 4 |
| regrow | candidate | 2,565 | 1,268 | 216,279 | 41,040 | 3,437,920 | 4 |

Notes on the diagnostics (guards, not gates):
- grow64 (class 64 B): the overflow ring caps at 1,024 records
  (1 MiB budget / (16 x 64 B)), so parks per seed are floor+ring = 8+1,024
  (current) and 7+1,024 (candidate); everything past the latch routes to the
  fallback half-flush. Candidate fallback flush count is exactly half of
  current's (a 16-block half vs an 8-block half of the same freed stream),
  so total fallback refs are equal.
- grow1k (class 1024 B, unchanged by the candidate, reported for
  completeness): the pooled row is all zeros — its only traffic is in class
  1024 B, outside the preregistered first seven classes. That class's CSV
  rows are identical in both variants: parks 528, reloads 0, refills 524,288,
  fallback refs 8,380,032, decay 0; hand-checked below.
- regrow has nine MORE pooled refill calls (216,270 to 216,279). This guard does not determine the verdict.

## Hand calculation from source caps (no empirical counters used)

- grow64: n = 1 GiB / 64 B = 16,777,216 sequential allocations; each magazine
  miss refills 16 blocks (refill_want = min(FREE_PARK_CAP, XFER_CAP) = 16),
  so refills = 16,777,216 / 16 = 1,048,576 per seed x 8 = **8,388,608** —
  matches the CSV for both variants. Free-side parks are bounded by the floor
  K plus the ring cap: current 8 + floor(1 MiB / (16 x 64 B)) = 8 + 1,024 =
  1,032 per seed x 8 = **8,256**; candidate 7 + 1,024 = 1,031 x 8 =
  **8,248** — both match. Candidate keep refs = 8,248 x 16 = **131,968** —
  matches.
- grow1k: n = 1 GiB / 1024 B = 1,048,576 allocations of class 17 (1024 B);
  refills = 1,048,576 / 16 = 65,536 per seed x 8 = **524,288** — matches.
  Parks are bounded by floor K = 2 (class 17 is outside the candidate's
  classes 0..6, so identical in both variants) plus ring cap
  floor(1 MiB / (16 x 1024 B)) = 64: (2 + 64) x 8 = **528** — matches.

## Validation

- Static config checks (both variants): size-class table prefix
  16/32/48/64/80/112/144/192 and TABLE[17] = 1024; production depot floor
  bytes == 241,408 (the crate's `depot_bytes` const-assert); candidate floor
  delta == exactly one dropped 16-block record of each class 0..6;
  FREE_PARK_CAP == full_depth and refill_want == 16 per depot class;
  K <= DEPOT_K_MAX.
- Dynamic checks, enforced on every successful park (both the floor and
  overflow arms) and on every fallback half-flush: count <= depth,
  floor <= K, ring <= cap, overflow bytes >= 0; shared overflow bytes == sum
  of ringLen x record bytes at the end of every run.
- End-of-run conservation per class, all 96 runs (6 scenarios x 8 seeds x 2
  variants), **zero discrepancies**: blocks
  `16*segRefills - flush_n*fallbackFlushes - 16*decayRecords ==
  count + 16*(floor + ring)` and records
  `parks - reloads - decayRecords == floor + ring`.
- Judge parameters verified against source: scale default 1.0
  (`enabled.rs`: `a.get(4).map_or(1.0, ...)`), seed init `Rng(seed | 1)`
  (preregistered seeds are odd, so `seed|1 == seed`), RNG = xorshift64
  followed by a multiply by 0x2545F491_4F6C_DD1D mod 2^64, replayed exactly.
- `node model.js --check` regenerates the CSV in memory and compares without
  writing; verified byte-identical (exit 0), i.e. the model is deterministic.

## Trust and limitations (approximations in the model)

- **Refill-driven decay ticks from non-depot small classes are omitted.** In
  the real allocator every depot class (0..17) ticks on a segment refill
  while armed; the model simulates only depot classes 0..17 and no traffic
  above 1024 B. Omitted ticks could change the decay schedule (epoch length,
  debt) and therefore shift park/reload/decay counts in either direction.
- **realloc is modeled as free(old) + alloc(new).** The real allocator may
  resize in place, which would skip one magazine round-trip per in-place
  realloc. Affects only the wild/phase op mix at ops 85..=94.
- **Every segment refill is assumed to supply the full 16 blocks.** In the
  real allocator a segment nearing exhaustion can refill fewer blocks, which
  would change magazine fill timing and could shift park, reload, half-flush
  and refill counts in any direction.
- Flushed/decayed blocks are not tracked individually; a later segment
  refill is counted as one call regardless of whether the substrate serves
  recycled blocks. Memory identity
  is not modeled.
- Single-threaded judge assumption: no cross-thread sidecar ingress/egress
  (the bounded remote-ingress check is counted but does no work).
- Overflow reservation is assumed always to succeed; budget and ring-cap
  refusals with starvation latch + reopen are modeled, OS refusals are not.
- Same-segment fast lane vs generic half-flush are counter-identical; the
  R1-01 swap-top path never applies (FREE_PARK_CAP == full_depth for all
  depot classes).
- The candidate itself is a hypothetical configuration (magazine depth 32,
  K reduced by one record per class 0..6, everything else unchanged,
  including the 1 MiB shared overflow budget); the segment refill want under
  the candidate is assumed to stay capped at 16.
- **No timing inference.** The model counts events only; nothing here
  supports claims about nanoseconds, throughput or allocation latency.
- No empirical counter comparison was performed: numbers come solely from
  the model replay, checked against source-derived caps and internal
  conservation identities, not against measured allocator counters.

## Reproduce

```
node docs/perf/t702/model.js          # runs the full matrix, writes summary.csv
node docs/perf/t702/model.js --check  # regenerates and compares, writes nothing
```

Full matrix runtime is a few minutes on one core; output goes to stderr
(invariant + gate lines) and `docs/perf/t702/summary.csv` (default mode).
