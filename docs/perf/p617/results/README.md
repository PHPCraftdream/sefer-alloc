# P617 results archive (slot p762-p617-slot-run2-20261220; run 2 = 50691168885, repeat 1 = 50691815439, repeat 2 = 50692457976; run 1 = 50677777549 VOID)

Raw-data package of the P617 realloc-x2-warm kernel/fault split slot
(design `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md`;
slot `docs/perf/p617/p617_slot.yml`; context
`docs/perf/p617/README.md`). Six deterministic tar.gz archives — one per
job (scenario) of the three valid runs — plus `manifest.sha256.json`,
assembled from the unpacked CI artifact directories
(`.rush/art/p617-run2-warm`, `p617-run2-repeat`, `p617-rep1-warm`,
`p617-rep1-repeat`, `p617-rep2-warm`, `p617-rep2-repeat`) by
`docs/perf/p617/p617_pack_results.py` (`python -B -I -X utf8`, artifact
root passed as an argument; NOT hand-edited). The approach mirrors the
P619 package (`docs/perf/p619/p619_pack_results.py` +
`docs/perf/p619/results/`) and the P613 package
(`docs/perf/p613/results/`). The packer is a SEPARATE file (P619
precedent): `p617_results_digest.py` is close to the 1000-line repo
cap, so packing does not fold into the digest the way it does inside
P613/P615.

**Honest regeneration statement:** the archives are regenerable from a
clone ONLY with the original external artifact directories (they are CI
artifacts, NOT committed to the repository). What works from a clean
clone is VERIFICATION: the one-liner and `p617_results_digest.py check`
below check every archive and every member sha256 against
`manifest.sha256.json`, and the digest `--check` additionally compares
the figures quoted in this README to the manifest.

## Identity (one entry per run; source vs carrier)

- SOURCE commit `9ca4ff3c2f779e76625152b48f39341c4a78c538`, SOURCE tree
  `2fcfe5a96256eb902d0b3f1a3ed441667e3c3bd8` (recorded, not inferred from
  the artifacts).
- CARRIER commit `2c9783ee8c4881157a4aca1584f226b655c0415c` (the
  `git HEAD:` line of `machine.txt` in EVERY job), carrier tree
  `fb935370e1699dee857bc81d198c184b11ba14f8`
  (`git rev-parse <carrier>^{tree}`), carrier branch
  `p762-p617-slot-run2-20261220`, archive tag
  `archive/p762-p617-slot-run2-20261220`. The carrier differs from the
  source ONLY by the workflow file — two different trees committed
  separately.
- Run 1 = `50677777549` — **VOID**: the oracle O3 judge rejected it
  (the judge's post-timer `proc_stats::sample()` read sat inside the
  realloc-counter window; its `parse_stat` `Vec<&str>` growth performs
  exactly 4 realloc-move legs, 64+128+256+512 = 960 bytes, per window —
  deterministic). Its archive tag is `archive/p757-p617-slot-run1-20261220`;
  its artifact tags `.rush/art/p617-run1-warm` /
  `.rush/art/p617-run1-repeat` are cited ONLY as evidence of the defect.
  Run 1 has NO archive in this package. Run 1 is invalid because of the
  judge defect (fixed by PR #641); run 2 is the first valid dispatch of
  the SAME slot definition.
- Runs: run 2 = `50691168885`, repeat 1 = `50691815439`, repeat 2 =
  `50692457976` (SS8(a) control-anchor repeats of the same slot
  definition, same commit, same arm list).
- Runner label `ubuntu-latest`. Runner hostnames are deliberately NOT
  copied into this manifest (the P619 redaction precedent, stricter than
  the P613 package's open hostname; no precedent claim is made in either
  direction): the manifest's `runs[].host` carries the masked marker (see the `host`
  field recorded in `manifest.sha256.json` by the packer), and the
  hostname stays verbatim ONLY inside the archive `host.txt` members
  (verbatim artifacts, not touched).
- Fact recomputed by the digest (`--check` fails closed otherwise): the six
  `host.txt` members share ONE sha256 in `manifest.sha256.json` and the six
  unpacked hostname strings are identical, so the SAME hostname string is
  recorded in all SIX jobs across THREE CPU classes — the host field does
  NOT identify a host; the passport is `machine.txt`
  (cpu/kernel/MemTotal).

## Host passports (from `machine.txt` of each job; passport, not inference)

The three runs landed on THREE different CPU classes (the CPU and
MemTotal cells below are machine-derived from `manifest.sha256.json`
`runs[]` and are `--check`-verified against it by the digest; the THP
column is checked as a literal string, not cross-compared per run):

| run | job | CPU | MemTotal | cores | THP |
|---|---|---|---|---|---|
| run2 (50691168885) | warm | AMD EPYC 7763 64-Core Processor | 16366600 kB | 4 logical | always [madvise] never |
| run2 | repeat | AMD EPYC 7763 64-Core Processor | 16366600 kB | 4 logical | always [madvise] never |
| rep1 (50691815439) | warm | AMD EPYC 7763 64-Core Processor | 16366596 kB | 4 logical | always [madvise] never |
| rep1 | repeat | INTEL(R) XEON(R) PLATINUM 8573C | 16365584 kB | 4 logical | always [madvise] never |
| rep2 (50692457976) | warm | AMD EPYC 7763 64-Core Processor | 16366596 kB | 4 logical | always [madvise] never |
| rep2 | repeat | AMD EPYC 9V45 96-Core Processor | 16366600 kB | 4 logical | always [madvise] never |

All jobs: kernel `Linux 7.0.0-1024-azure x86_64 GNU/Linux`,
`rustc 1.100.1 (20ddd0171 2026-11-25)`, THP defrag
`always defer defer+madvise [madvise] never`, Cargo.lock SHA-256
`d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`,
libmimalloc-sys v0.1.49 / mimalloc v0.1.52, features
`production internals bench-internals`, dispatch seed 617. Per-job
passports are verbatim in `manifest.sha256.json` (`runs`) and inside
each archive's `machine.txt`. NOTE (honest deviation from the slot
summary): the CPU-class split is per JOB, not cleanly per RUN — only
the repeat jobs left the EPYC 7763 host; every warm job ran on EPYC
7763. Cross-run comparisons on the repeat scenario therefore mix CPU
classes; recorded as passport, interpretation left to the owner.

## Layout

- `p617-<job>.tar.gz` ×6 (`p617-run2-warm`, `p617-run2-repeat`,
  `p617-rep1-warm`, `p617-rep1-repeat`, `p617-rep2-warm`,
  `p617-rep2-repeat`) — deterministic tar.gz each (flat member names —
  the P613 convention; sorted names, uid/gid 0, mtime 0, gzip mtime 0,
  mode 0644). Members per archive: the 22 text sidecars of the job —
  `raw.jsonl` (400 JSONL records), `reducer.txt`, `p617_validation.txt`,
  `p617_identity.txt`, `machine.txt`, `host.txt`, `bin.sha256`,
  `order.txt` (400 lines), `status.txt`, `selftest.txt`,
  `libmimalloc-sys.txt`, `smoke.jsonl` (5 records), and the ten
  `smoke-*.out`/`smoke-*.err` sidecars (all `.err` are zero bytes, kept
  verbatim). EXCLUDED: `bin/` (the built judge/arm binaries — their
  sha256 lines are in `bin.sha256` and in `manifest.sha256.json`
  `runs[].bin_sha256`) and ALL `timing_*` launch guts (1200
  `.stdout`/`.stderr`/`.status` files per job; count, total bytes AND an
  aggregate sha256 over the sorted per-file `name sha256` list are
  recorded per archive in the manifest — `timing_skipped_sha256`; the
  digest `--check` cannot recompute these without the external
  artifacts, which is an honestly recorded limit). All members are
  LF-only. The artifacts contain only CI-runner paths
  (`/home/runner/...`) and the runner hostname — collected data, not
  build-machine identity.
- `manifest.sha256.json` — source commit/tree, carrier commit/tree/
  branch, carrier note, archive tag, runner label + redaction note
  (P619 precedent), the `run1_void` entry (run id 50677777549, status
  `void`, reason, tags, no archive), per-archive records (run id,
  artifact dir + tag, compressed bytes + sha256, UNCOMPRESSED content
  bytes, member count, raw/order/smoke line counts, artifact file totals
  and `timing_*` skip count/bytes/aggregate-sha256), per-job identity
  (`runs`: scenario, features, carrier git HEAD, dispatch seed, rustc,
  kernel, CPU, MemTotal, THP enabled/defrag, Cargo.lock sha256, masked
  host, libmimalloc-sys, full `bin.sha256`), pack rules, and sha256+size
  of EVERY archive member (132 entries).

## Artifact storage policy (honest disclosure)

CLAUDE.md "Artifact storage policy for cited raw logs" counts tiers by
UNCOMPRESSED size; the operative sentences are:

> Three tiers, keyed on the raw log's uncompressed byte size:
> 1. **Under 200 KiB (default — no change):** a cited raw log is
>    force-added to Git verbatim, exactly as the existing R14-10
>    convention requires.
> 2. **200 KiB – 2 MiB:** the raw log MUST be either (a) truncated per
>    the R14-10 truncation rule (keep the cited section verbatim + a
>    `# TRUNCATED` marker + reproduction command, bringing the file under
>    the ceiling), or (b) gzip-compressed to `_raw_*.log.gz` before
>    committing (text benchmark logs compress ~8-12×; the `.gz` stays IN
>    the commit, preserving reproducibility, just compressed).
> 3. **Over 2 MiB:** do NOT commit the raw log to Git at all, even
>    compressed.

Against that policy (ALL figures below are computed from
`manifest.sha256.json` and `--check`-verified against it; 1 KiB =
1024 B): each archive's LARGEST member is `raw.jsonl`
(934516–946151 B = 912.6–924.0 KiB uncompressed — tier 2 by itself),
and each archive's TOTAL uncompressed content is 973348–985180 B =
950.5–962.1 KiB (under the 2 MiB bound per archive; the six archives
together hold 5873325 uncompressed bytes, compressed to 176720).
Measured by the policy's own per-file-uncompressed metric, every
individual member stays in tier 2 ("truncate or gzip") — and every
member IS gzip-compressed inside its tar.gz, so each archive satisfies
tier 2(b) on both readings. Measured by COMPRESSED archive size (the
guard the P613/P619 packers actually enforce), every archive is far
under the 2 MiB bound (28374–30733 B). The "2 MiB compressed
archive vs per-file uncompressed tier" tension acknowledged in P619's
README does not arise here: this package fits under BOTH readings. No
raw data was truncated; nothing is left outside the archives except
`bin/` and the `timing_*` launch guts, whose counts, sizes and
aggregate sha256s are recorded in the manifest (the binaries by the
sha256 lines of `bin.sha256`).

## Reproduction

The pack step is deterministic (sorted member names, uid/gid 0, mtime 0,
gzip mtime 0, mode 0644); re-running it from the SAME artifact
directories yields byte-identical archives (verified: regenerated
sha256 == manifest sha256 for all six). Packing excludes `bin/` and
every `timing_*` file, includes exactly the 22 sidecars listed above,
fails closed if a compressed archive reaches 2 MiB, and regenerates
`manifest.sha256.json` (including `carrier_tree`, the masked `host`
marker, the timing aggregate sha256s).

```sh
# pack (requires the external artifact dirs; regenerates archives + manifest):
python -B -I -X utf8 docs/perf/p617/p617_pack_results.py --selftest
python -B -I -X utf8 docs/perf/p617/p617_pack_results.py \
  --art-root <DIR-with-p617-run2-warm/...> \
  --source-commit 9ca4ff3c2f779e76625152b48f39341c4a78c538 \
  --source-tree 2fcfe5a96256eb902d0b3f1a3ed441667e3c3bd8 \
  --carrier-tree fb935370e1699dee857bc81d198c184b11ba14f8 \
  --archive-tag archive/p762-p617-slot-run2-20261220
# verify every archive member + archive sha256 against manifest.sha256.json
# (works from a clean clone; no external artifact dirs needed):
python -B -I -X utf8 -c "import json,io,tarfile,hashlib; \
  m=json.load(io.open('docs/perf/p617/results/manifest.sha256.json',encoding='utf-8')); \
  import os; \
  for name,a in sorted(m['archives'].items()): \
    tf=tarfile.open('docs/perf/p617/results/'+name); \
    assert all(hashlib.sha256(tf.extractfile(n).read()).hexdigest()==m['members'][name[:-7]+'/'+n]['sha256'] for n in tf.getnames()); \
    assert sum(tf.getmember(n).size for n in tf.getnames())==a['uncompressed_bytes']; \
    assert hashlib.sha256(open('docs/perf/p617/results/'+name,'rb').read()).hexdigest()==a['sha256']; \
  print('archives',len(m['archives']),'members',len(m['members']),'all sha256 OK')"
# results digest (reads the committed archives; works from a clean clone):
python -B -I -X utf8 docs/perf/p617/p617_results_digest.py build
python -B -I -X utf8 docs/perf/p617/p617_results_digest.py check
python -B -I -X utf8 docs/perf/p617/p617_results_digest.py selftest
# slot self-tests:
python -B -I -X utf8 docs/perf/p617/p617_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p617/p617_slot_shell_emul.py --selftest
```

What the self-tests check (all in memory / temp dirs; nothing committed is
written): the digest `selftest` runs the same arithmetic on synthetic data
(the independent estimator mirror vs the frozen `ratio_ci`, threshold
reachability on both sides of 0.90/1.10 and the 0.98/1.02 anchor edges,
split-share boundaries both sides of 0.50 and the nonpositive-wall fail,
adequacy-gate edges, D-first suppression on the frozen tool's own
fixtures, the reducer parser incl. a mutation that must change the parse,
GENERATED-block round-trip and mutation sensitivity, exact needle counting
with a single-site-edit negative, the no-leftover-`%%`/`%s`/`%d`
formatting-literal guard with its negative, and gzip-magic member
detection). The packer `--selftest` checks the 2 MiB compressed-tier guard
on both sides, byte determinism of the tar.gz builder, that a mutated
member changes the archive bytes, and that the host masking marker is
non-empty and structurally clean. `p617_slot_tools.py --selftest` and
`p617_slot_shell_emul.py --selftest` are the frozen tool's own suite
(fixture letters X/Y/Z'/D, validation rejections, emulation round-trip).

The results digest (`docs/perf/p617/p617_results_digest.py`,
build / check / selftest) reads the six committed archives (unpacking
into a temp dir), validates and reduces with the FROZEN
`p617_slot_tools.py` imported by path (including a real
`SLOT.reduce_both` per run, whose `OUTCOME:` line is archived in the
report's GENERATED:ss8 block), recomputes every GENERATED figure from
`raw.jsonl`, cross-checks against the archived `reducer.txt`, and
regenerates the report's GENERATED blocks and the summary CSV;
`check` is read-only and works from a clean clone. Measurement-only:
no runtime or default changed; `perf(runtime)` not used. The
`timing_*` launch guts remain only in the external CI artifacts
(`.rush/art/p617-...`), identified by their recorded counts, total
sizes and aggregate sha256s in the manifest; the binaries remain only
there, identified by the sha256 lines of `bin.sha256`.
