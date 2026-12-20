# P613 results archive (task #529; slot run 50606584080)

Packed archive of the P613 peak-RSS retention-share boundary-arm slot run
(design `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md`; slot
`docs/perf/p613/p613_slot.yml`). Assembled from the unpacked CI artifact
of run `50606584080` by
`python -B -I -X utf8 docs/perf/p613/p613_results_digest.py --pack --src <DIR>`;
NOT hand-edited.

## Layout

- `p613-50606584080.tar.gz` — deterministic tar.gz (sorted member names,
  uid/gid 0, mtime 0, gzip mtime 0; 470429 bytes, under the 2 MiB
  raw-log tier bound). Members: ALL artifact files EXCEPT the judge binary
  `g1_wild_judge` and the 2016 zero-byte `*.stderr` files — i.e. 2016
  `raw-<scenario>-r<round>-<comp>-<n>.json` records plus the text
  sidecars (`journal.jsonl`, `order.txt`, `features.txt`,
  `cargo-production-line.txt`, `commit.txt`, `tree.txt`,
  `cargo-lock.sha256`, `passport.txt`, `host.txt`, `kernel.txt`,
  `lscpu.txt`, `libc.txt`, `rustc.txt`, `cargo.txt`, `thp.txt`,
  `mimalloc-version.txt`, `binary.sha256`, `p613_reduced_summary.txt`)
  — 2034 members total. All members are LF-only. The artifact contains
  only CI-runner paths (`/home/runner/...`) and the runner hostname;
  the binary is NOT committed (its sha256 is in the `binary.sha256`
  member and `manifest.sha256.json`).
- `manifest.sha256.json` — run id, slot commit + slot tree, source commit
  + source tree (two DIFFERENT trees), carrier/archive tag, runner label,
  Cargo.lock sha256, host/kernel/cpu/THP/libc/rustc/cargo/mimalloc
  identity, binary sha256 (the full `binary.sha256` line), archive sha256
  + byte size, sha256 and size of EVERY archive member, journal entry
  count (2016), raw json count (2016), skipped `.stderr` count (2016) and
  total skipped stderr bytes (0).

## Reproduction

```sh
# re-pack from the unpacked artifact directory SRC:
python -B -I -X utf8 docs/perf/p613/p613_results_digest.py --pack --src SRC
# regenerate GENERATED sections + summary CSV from this archive:
python -B -I -X utf8 docs/perf/p613/p613_results_digest.py
# verify archive + report GENERATED blocks + CSV end-to-end:
python -B -I -X utf8 docs/perf/p613/p613_results_digest.py --check
# sha256sum -c over every archive member (members live inside the tar.gz):
python -B -I -X utf8 -c "import json,io,tarfile,tempfile,os,subprocess; \
  m=json.load(io.open('docs/perf/p613/results/manifest.sha256.json',encoding='utf-8')); \
  d=tempfile.mkdtemp(); t=tarfile.open('docs/perf/p613/results/p613-50606584080.tar.gz'); t.extractall(d); \
  io.open(os.path.join(d,'check.lst'),'w',newline='\\n').write(''.join('%s  %s\\n'%(v['sha256'],k) for k,v in sorted(m['members'].items()))); \
  print(subprocess.run(['sha256sum','-c','check.lst'],cwd=d,capture_output=True,text=True).stdout.strip().splitlines()[-1])"
python -B -I -X utf8 docs/perf/p610/p610_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p613/p613_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p615/p615_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p607/p607_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p613/p613_results_digest.py --selftest
```

The results report is `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md`;
the companion CSV is
`docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS_summary.csv` (written
by the default digest run). Measurement-only: no runtime or default changed;
`perf(runtime)` not used.
