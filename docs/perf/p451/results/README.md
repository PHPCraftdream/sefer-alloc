# P451 results archive (task #501; slot run 50537950090)

Packed archive of the P451 sharded-region recovery-cost slot run (design
`docs/perf/P451_SHARDED_REGION_RECOVERY_COST_DESIGN.md`, incl. the
2026-12-19 threshold amendment; slot `docs/perf/p451/p451_slot.yml`).
Assembled from the unpacked CI artifacts of run `50537950090` by
`docs/perf/p451/p451_results_digest.py --pack`; NOT hand-edited.

## Layout

- `p451-50537950090.tar.gz` — deterministic tar.gz (sorted member names,
  uid/gid 0, mtime 0, gzip mtime 0). Members: ALL artifact files of the
  run (the artifacts are tiny): the preregistration receipt
  (`p451-budget-receipt.txt`), the three raw per-count JSONL files
  (`regions-8.jsonl`, `regions-9.jsonl`, `regions-16.jsonl`), and the
  reducer output `p451-reduction.json` — 5 members total, all LF-only.
- `manifest.sha256.json` — run id, slot commit + slot tree, source commit
  + source tree (two DIFFERENT trees), carrier + archive tag, runner
  label, toolchain, the receipt contents verbatim, archive sha256 +
  byte size, sha256 and size of EVERY archive member.

NOTE (identity gap): the P451 slot collects NO host identity — no
lscpu, kernel, THP or rustc/cargo files exist in the artifact. The only
host facts are the runner label `ubuntu-24.04` and the `stable`
toolchain from the slot yml. Nothing else is claimed anywhere.

## Reproduction

```sh
# re-pack from the unpacked artifact directory SRC:
python -B -I -X utf8 docs/perf/p451/p451_results_digest.py --pack SRC
# regenerate GENERATED sections + summary CSV from this archive:
python -B -I -X utf8 docs/perf/p451/p451_results_digest.py
# verify archive + report GENERATED blocks + CSV end-to-end:
python -B -I -X utf8 docs/perf/p451/p451_results_digest.py --check
# sha256sum -c over every archive member (members live inside the tar.gz):
python -B -I -X utf8 -c "import json,io,tarfile,tempfile,os,subprocess; \
  m=json.load(io.open('docs/perf/p451/results/manifest.sha256.json',encoding='utf-8')); \
  d=tempfile.mkdtemp(); t=tarfile.open('docs/perf/p451/results/p451-50537950090.tar.gz'); t.extractall(d); \
  io.open(os.path.join(d,'check.lst'),'w',newline='\\n').write(''.join('%s  %s\\n'%(v['sha256'],k) for k,v in sorted(m['members'].items()))); \
  print(subprocess.run(['sha256sum','-c','check.lst'],cwd=d,capture_output=True,text=True).stdout.strip().splitlines()[-1])"
python -B -I -X utf8 docs/perf/p451/p451_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p451/p451_results_digest.py --selftest
```

The results report is `docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS.md`;
the companion CSV is
`docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS_summary.csv` (written
by the default digest run). Measurement-only: no runtime or default changed;
`perf(runtime)` not used.
