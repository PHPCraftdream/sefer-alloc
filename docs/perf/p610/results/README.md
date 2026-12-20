# P610 results archive (task #521; slot run 50579209460)

Packed archive of the P610 memory-return-knobs-vs-System lean-arm slot run
(design `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md`; slot
`docs/perf/p610/p610_slot.yml`). Assembled from the unpacked CI artifact
of run `50579209460` by `docs/perf/p610/p610_results_digest.py --pack`;
NOT hand-edited.

## Layout

- `p610-50579209460.tar.gz` — deterministic tar.gz (sorted member names,
  uid/gid 0, mtime 0, gzip mtime 0; 208580 bytes, under the 2 MiB
  raw-log tier bound). Members: ALL artifact files EXCEPT the judge binary
  `g1_wild_judge` and the 1008 zero-byte `*.stderr` files — i.e. 1008
  `raw-<scenario>-r<round>-<comp>-<n>.json` records plus the text
  sidecars (`journal.jsonl`, `order.txt`, `features.txt`,
  `cargo-production-line.txt`, `commit.txt`, `tree.txt`,
  `cargo-lock.sha256`, `passport.txt`, `host.txt`, `kernel.txt`,
  `lscpu.txt`, `libc.txt`, `rustc.txt`, `cargo.txt`, `thp.txt`,
  `mimalloc-version.txt`, `binary.sha256`, `p610_reduced_summary.txt`)
  — 1026 members total. All members are LF-only. The artifact contains
  only CI-runner paths (`/home/runner/...`) and the runner hostname;
  the binary is NOT committed (its sha256 is in the `binary.sha256`
  member and `manifest.sha256.json`).
- `manifest.sha256.json` — run id, slot commit + slot tree, source commit
  + source tree (two DIFFERENT trees), carrier/archive tag, the VOID first
  dispatch (run 50568494291, tag `archive/p729-p610-slot-run1-20261220`),
  runner label, Cargo.lock sha256, host/kernel/cpu/THP/libc/rustc/cargo/
  mimalloc identity, binary sha256, archive sha256 + byte size, sha256 and
  size of EVERY archive member, journal entry count (1008), raw json count
  (1008), skipped `.stderr` count (1008) and total skipped stderr bytes (0).

## Reproduction

```sh
# re-pack from the unpacked artifact directory SRC:
python -B -I -X utf8 docs/perf/p610/p610_results_digest.py --pack SRC
# regenerate GENERATED sections + summary CSV from this archive:
python -B -I -X utf8 docs/perf/p610/p610_results_digest.py
# verify archive + report GENERATED blocks + CSV end-to-end:
python -B -I -X utf8 docs/perf/p610/p610_results_digest.py --check
# sha256sum -c over every archive member (members live inside the tar.gz):
python -B -I -X utf8 -c "import json,io,tarfile,tempfile,os,subprocess; \
  m=json.load(io.open('docs/perf/p610/results/manifest.sha256.json',encoding='utf-8')); \
  d=tempfile.mkdtemp(); t=tarfile.open('docs/perf/p610/results/p610-50579209460.tar.gz'); t.extractall(d); \
  io.open(os.path.join(d,'check.lst'),'w',newline='\\n').write(''.join('%s  %s\\n'%(v['sha256'],k) for k,v in sorted(m['members'].items()))); \
  print(subprocess.run(['sha256sum','-c','check.lst'],cwd=d,capture_output=True,text=True).stdout.strip().splitlines()[-1])"
python -B -I -X utf8 docs/perf/p610/p610_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p610/p610_results_digest.py --selftest
```

The results report is `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md`;
the companion CSV is
`docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS_summary.csv` (written
by the default digest run). Measurement-only: no runtime or default changed;
`perf(runtime)` not used.
