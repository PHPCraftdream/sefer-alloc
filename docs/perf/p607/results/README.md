# P607 results archive (task #363; CI run 50549403130)

Packed archives of the P607 coverage-cache-combinations slot run (design
`docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md`; slot
`docs/perf/p607/p607_slot.yml`). Assembled from the four unpacked CI job
artifact directories of run `50549403130` (one job per scenario:
`p607-slot-large_dense`, `p607-slot-large`, `p607-slot-wild`,
`p607-slot-phase`) by `docs/perf/p607/p607_results_digest.py --pack`;
NOT hand-edited.

## Layout

- `p607-<scenario>.tar.gz` (one per job/scenario) — deterministic tar.gz
  (sorted member names, uid/gid 0, mtime 0, gzip mtime 0): `large_dense`
  93803 bytes / 763 members, `large` 89604 / 763, `wild` 79946 / 763,
  `phase` 82943 / 763. EVERY archive is far under the 2 MiB tier-3 bound
  of the CLAUDE.md raw-log size policy (R34-24), so the per-run files are
  committed VERBATIM inside the archives (tier 1/2 applies, not tier 3):
  the ~750 per-run files per job (`clean_<scenario>_<arm>_rep<N>.status /
  .stderr / .stdout`, `diag_...`), `clean.jsonl`, `diag.jsonl`,
  `commands.txt`, `commands_manifest.txt`, `host.txt`, `manifest.json`
  (the collect-step manifest), `reducer.txt` (the frozen slot reducer's
  output on the runner), `selftest.txt`, `source_identity.txt`, and the
  binary-sha sidecars `vj-clean.sha256` / `vj-diag.sha256`. The judge
  binaries are NOT in the artifacts and are NOT committed anywhere —
  only their sha256 (in the sidecars and in `manifest.json`). All
  members are LF-only; the artifacts contain only CI-runner paths
  (`/home/runner/...`).
- `manifest.json` — run id, slot commit + slot tree, source commit +
  source tree (TWO DIFFERENT trees), carrier/archive tag, runner label,
  Cargo.lock sha256, arms, repeats, per-scenario: job name, archive
  name/bytes/sha256, member count, host CPU, `vj-clean`/`vj-diag`
  binary sha256, and sha256 + byte size of EVERY archive member.

## Reproduction

```sh
# re-pack from the unpacked artifact directory of one job:
python -B -I -X utf8 docs/perf/p607/p607_results_digest.py --pack <dir>
# regenerate GENERATED sections + summary CSV from these archives:
python -B -I -X utf8 docs/perf/p607/p607_results_digest.py
# verify archives + report GENERATED blocks + CSV end-to-end:
python -B -I -X utf8 docs/perf/p607/p607_results_digest.py --check
# sha256sum -c over every archive member (members live inside the tar.gz):
python -B -I -X utf8 -c "import json,io,tarfile,tempfile,os,subprocess; \
  m=json.load(io.open('docs/perf/p607/results/manifest.json',encoding='utf-8')); \
  d=tempfile.mkdtemp(); fails=0; \
  exec('for s,meta in sorted(m[\'scenarios\'].items()):\n'
       '    ad=os.path.join(d,s); os.mkdir(ad); tarfile.open(\'docs/perf/p607/results/\'+meta[\'archive\']).extractall(ad)\n'
       '    lst=os.path.join(ad,\'check.lst\')\n'
       '    io.open(lst,\'w\',newline=\'\\n\').write(\'\'.join(\'%s  %s\\n\'%(v[\'sha256\'],k) for k,v in sorted(meta[\'members\'].items())))\n'
       '    r=subprocess.run([\'sha256sum\',\'-c\',\'check.lst\'],cwd=ad,capture_output=True,text=True)\n'
       '    fails += (r.returncode != 0)\n'
       '    print(s, r.stdout.strip().splitlines()[-1])\n'); \
  raise SystemExit(1 if fails else 0)"
python -B -I -X utf8 docs/perf/p607/p607_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p607/p607_results_digest.py --selftest
```

The results report is
`docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md`; the companion CSV is
`docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS_summary.csv` (written
by the default digest run). Measurement-only: no runtime or default changed;
`perf(runtime)` not used.
