# P619 results archive (task slot p756-p619-slot-run1-20261220; run ids 50677677953, 50678983706, 50680152891)

Packed archive of the THREE P619 large-cache-payload-decommit-flag slot runs
(design `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md`; slot
`docs/perf/p619/p619_slot.yml`): run 1 (`50677677953`), repeat 1
(`50678983706`), repeat 2 (`50680152891`) of the design SS8(a)
control-anchor repeat procedure. Assembled from the unpacked CI artifact
directories by
`python -B -I -X utf8 docs/perf/p619/p619_pack_results.py --run1 <DIR> --rep1 <DIR> --rep2 <DIR> --source-commit ce6384e3ce5203d7bc05c5008016de1b7f9e4c9e --source-tree 88b355e8928ad7d4b63d33bc185209468dbd8af6 --runner ubuntu-latest`
(NOT hand-edited; the source commit/tree and runner label cannot come from
the artifacts themselves, so they are passed as REQUIRED arguments and
recorded in `manifest.sha256.json`; the carrier commit/tree and every other
identity value ARE read from the artifact files). The digest
(`docs/perf/p619/p619_results_digest.py`, 1000 lines — at the 1000-line
package limit; outputs `docs/perf/p619/results/p619_results_digest.md`, the
GENERATED blocks of the report and the summary CSV) reads THIS ARCHIVE BY
DEFAULT: it unpacks each run's members into a temp dir, so
`--check` works from a clean clone with NO external artifact directories.
The optional `--run1/--rep1/--rep2` flags read unpacked dirs instead.

## Layout (flat, like `docs/perf/p613/results/`)

- `p619-slot-runs-50677677953-50678983706-50680152891.tar.gz` — one
  deterministic tar.gz for ALL THREE runs (sorted member names, uid/gid 0,
  mtime 0, gzip mtime 0; 990101 bytes — this is the COMPRESSED archive
  size; by the UNCOMPRESSED size the CLAUDE.md raw-log policy tier IS
  exceeded (acknowledged in the "Artifact storage policy" section below;
  the choice mirrors the P613 precedent and remains an OPEN owner
  question). Members: `p619-<run id>/<artifact file>` for
  every artifact file EXCEPT the judge binary `g1_wild_judge` and the
  zero-byte `*.stderr` sidecars — i.e. 4452 members total (1484 per run:
  1344 `raw-<scenario>-r<round>-<comp>-<n>.json` clean records, 120
  `diag-<scenario>-<arm>-rep<k>.json` diagnostic records, and the text
  sidecars `journal.jsonl`, `diag.jsonl`, `order.txt`, `diag_order.txt`,
  `features.txt`, `cargo-production-line.txt`, `commit.txt`, `tree.txt`,
  `passport.txt`, `host.txt`, `kernel.txt`, `lscpu.txt`, `libc.txt`,
  `rustc.txt`, `cargo.txt`, `thp.txt`, `mimalloc-version.txt`,
  `binary.sha256`, `cargo-lock.sha256`, `p619_reduced_summary.txt`).
  Largest members: `journal.jsonl` 4770756/4770347/4770337 bytes per run
  (inside the compressed archive; sha256 of every member is in
  `manifest.sha256.json`). The archive contains only CI-runner paths and
  runner hostnames; the judge binary is NOT committed (its sha256 is in
  each run's `binary.sha256` member and in `manifest.sha256.json`).
- `manifest.sha256.json` — carrier branch `p756-p619-slot-run1-20261220`,
  carrier commit `19860973ff445b3e3f13fd216f6e625c60446c4e`, carrier tree
  `cdb2cca1cb6fcaa226c076a7fd35ba3c532fd5a7` (from each artifact's
  `commit.txt`/`tree.txt`), SOURCE commit `ce6384e3ce5203d7bc05c5008016de1b7f9e4c9e`
  and SOURCE tree `88b355e8928ad7d4b63d33bc185209468dbd8af6` (two DIFFERENT
  trees; the carrier differs from the source only in
  `.github/workflows/g1-leafpool-paired.yml`), runner label `ubuntu-latest`,
  the three run ids (`run_ids`), the FUTURE archive tag the parent task
  will create (`archive/p756-p619-slot-run1-20261220`), per-run identity
  (run id, artifact dir name, commit/tree/passport/binary sha256/Cargo.lock
  sha256, CPU model, kernel release, THP, libc, rustc, cargo, mimalloc
  version, feature set — all read from the artifact files, never
  hand-typed), pack rules, skipped `.stderr` count/bytes, per-run
  raw-JSON and journal entry counts, members-per-run counts, sha256+size of
  EVERY archive member, and sha256/kind of every flat excerpt file.
  Runner hostnames are deliberately NOT copied into this manifest (they
  live only inside the archive members `host.txt`/`kernel.txt`/`lscpu.txt`);
  CPU model and kernel release are recorded per run instead. This redaction
  is P619's OWN choice, stricter than the P613 package, whose manifest
  stores the runner hostname OPENLY — no precedent claim is made in either
  direction.
- `p619-<run id>.p619_reduced_summary.txt` (×3) — verbatim copies of the
  slot's own reduction output per run (outcome letter D in every run),
  under the 200 KiB tier.
- `p619-<run id>.diag_excerpt.txt` (×3) — head+tail excerpts of
  `diag.jsonl` (raw 463 KiB each — 200 KiB–2 MiB tier: truncated with an
  explicit marker; the full file is inside the tar.gz, sha256 in the
  manifest).
- `p619-<run id>.journal_excerpt.txt` (×3) — head+tail excerpts of
  `journal.jsonl` (raw ~4.55 MiB each — over the 2 MiB tier: NOT committed
  verbatim; sha256 in the manifest, full file inside the tar.gz, excerpt
  committed with a marker and the reproduction command below).

## Reading the journal / diag records

- Each `raw-*.json` artifact file is one RESULT-preamble (key=value lines)
  followed by ONE JSON record; the frozen
  `docs/perf/p619/p619_slot_tools.py` parses exactly that shape.
- KNOWN STUB: the TOP-LEVEL `p381_large_cache_hits_delta` field on the
  ON-arm records is a stub 0 (`examples/g1_wild_judge/diag.rs:497` — not
  fixed here; `examples/**` is out of scope for this package). The REAL
  hit value (e.g. 3819 in `large`) lives in the `p619_stack` sub-object of
  the same records (`p619_stack.p381_large_cache_hits_delta`), which is
  what the frozen oracle and every GENERATED block read. When reading the
  journal by hand, use the `p619_stack` field, never the top-level one.
- Every sefer-family record carries `p619_stack` (R26-4 requested/resolved
  flag + conflicts + R30-8 counter deltas); comparator (`mi`/`sys`)
  records carry raw process counters (`seg_reserved`, `faults`,
  `anon_huge_peak`, `thp_advised_bytes_delta`, `peak_rss`) at top level.

## Artifact storage policy (honest disclosure; OPEN owner question)

Three `journal.jsonl` files of ~4.55 MiB EACH (uncompressed:
4770756/4770347/4770337 bytes) are COMMITTED inside the tar.gz, whose
compressed size is 990101 bytes. The CLAUDE.md "Artifact storage policy"
counts by UNCOMPRESSED size — by that rule these journals are over the
2 MiB raw-log tier and would not be committed verbatim. The P613 package
made the same choice (its 6.86 MB journal is committed inside its tar.gz).
The DECISION to store the full journals (compressed, inside the tar.gz)
was taken by the package owner when packing and stands; the exceedance of
the uncompressed 2 MiB tier is ACKNOWLEDGED, and the choice remains an
OPEN QUESTION for the owner to revisit: (a) keep as is, (b) move the
journals under gzip separately, or (c) replace them with manifest-only
entries (sha256 + excerpts, no full text in the repo). Nothing in the
digest depends on which option is chosen — the archive members are
verified by sha256 either way.

## Reproduction

```sh
# re-pack from the three unpacked artifact directories (deterministic; byte-identical archive):
python -B -I -X utf8 docs/perf/p619/p619_pack_results.py \
  --run1 <DIR-of-run-50677677953> --rep1 <DIR-of-run-50678983706> \
  --rep2 <DIR-of-run-50680152891> \
  --source-commit ce6384e3ce5203d7bc05c5008016de1b7f9e4c9e \
  --source-tree 88b355e8928ad7d4b63d33bc185209468dbd8af6 \
  --runner ubuntu-latest
# regenerate + verify digest blocks, REPORT blocks and CSV from THIS committed archive
# (works from a clean clone; no external artifact dirs needed):
python -B -I -X utf8 docs/perf/p619/p619_results_digest.py --check
# same, but from unpacked artifact directories instead of the archive:
python -B -I -X utf8 docs/perf/p619/p619_results_digest.py \
  --run1 <DIR> --rep1 <DIR> --rep2 <DIR> --check
# NOTE: that --check reproduces the committed-archive result byte for byte
# ONLY IF the unpacked directory base names equal the manifest
# runs[].artifact_dir names (the digest prints a warning when they differ).
# verify every archive member against manifest.sha256.json:
python -B -I -X utf8 -c "import json,io,tarfile,hashlib; \
  m=json.load(io.open('docs/perf/p619/results/manifest.sha256.json',encoding='utf-8')); \
  tf=tarfile.open('docs/perf/p619/results/'+m['archive']['name']); \
  bad=[n for n in tf.getnames() if hashlib.sha256(tf.extractfile(n).read()).hexdigest()!=m['members'][n]['sha256']]; \
  print('members', len(tf.getnames()), 'mismatches', bad); \
  assert hashlib.sha256(open('docs/perf/p619/results/'+m['archive']['name'],'rb').read()).hexdigest()==m['archive']['sha256']; print('archive sha256 OK')"
python -B -I -X utf8 docs/perf/p619/p619_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p619/p619_results_digest.py --selftest
```

Tool split (a P619-LOCAL choice, not a precedent): unlike P613 and P615,
whose packing lives INSIDE their digest scripts (`--pack` in
`p613_results_digest.py:728` and `p615_results_digest.py:702`), here
packing is a separate `p619_pack_results.py` that exists solely to build
the archive + manifest from unpacked CI artifacts and enforce the
compressed-archive size guard; the digest reads data and writes blocks/CSV. The split
exists only because the digest file is near the 1000-line package limit
(this package's directory has 8 entries vs the 7 of P613/P615 — "7" is
correct only without the separate packer). The
results report is
`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS.md`; the
companion CSV is
`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS_summary.csv`
(written by the digest, byte-checked by `--check`). Measurement-only: no
runtime or default changed (the frozen outcome letter is D in all three
runs, which forbids any flag/default conclusion by design SS3.4);
`perf(runtime)` not used. `scripts/verify-structure-limits.mjs` and
`scripts/verify-doc-inventories.mjs` do NOT audit `docs/` content and are
not part of this package's verification; the package's own verification is
the digest `--check` above.
