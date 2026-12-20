# P615 results archive (task #527; design PR 624; slot PR 625; three CI runs)

Packed archives of the P615 fault-path slot runs (design
`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md`; slot
`docs/perf/p615/p615_slot.yml`): THREE CI runs of ONE slot definition
(slot commit `1ba413c020305abe36ba3b650fc3b1b3cb766fd8`, tree
`6a7cc3f23f2d46fe2b54fc077d5b90b0f01b320f`; source origin/main
`81db2474713a918d70efd89d6b4d359a3c1feb1f`, PR #625 merge, tree
`ac3e85695597af74aa5da8c7c1a394a35ae76e19`) — run 1 `50601403744`
(primary, carrier/tag `p739-p615-slot-run1-20261220` /
`archive/p739-p615-slot-run1-20261220`), run 2 `50602271899` (repeat 1,
`p740-p615-slot-run2-20261220`), run 3 `50602935947` (repeat 2,
`p741-p615-slot-run3-20261220`), each with four jobs (one per scenario:
`p615-slot-large_dense`, `p615-slot-large`, `p615-slot-wild`,
`p615-slot-phase`). Assembled from the unpacked CI artifact tree
`run{1,2,3}/p615-slot-<scenario>/` by
`python -B -I -X utf8 docs/perf/p615/p615_results_digest.py --pack --src DIR`;
NOT hand-edited. Runs and hosts are NEVER pooled; every archive is one
(run, job).

## Layout

- `p615-run<k>-<scenario>.tar.gz` — twelve deterministic tar.gz (sorted
  member names, uid/gid 0, mtime 0, gzip mtime 0), 750 members each:
  `run1`: `large_dense` 96282 bytes, `large` 93054, `wild` 87878,
  `phase` 88346; `run2`: `large_dense` 96085, `large` 92718, `wild`
  87946, `phase` 88996; `run3`: `large_dense` 96468, `large` 93197,
  `wild` 87730, `phase` 88492. EVERY archive is far under the 2 MiB
  tier-3 bound of the CLAUDE.md raw-log size policy (R34-24) — the
  largest is 96468 bytes and the twelve total 1097192 bytes — so the
  per-run files are committed VERBATIM inside the archives (tiers 1/2
  apply, not tier 3): the ~750 per-run files per job
  (`clean_<scenario>_<arm>_rep<N>.{status,stderr,stdout}` and
  `diag_...`), `clean.jsonl`, `diag.jsonl`, `clean_order.txt`,
  `diag_order.txt`, `order.txt`, `commands.txt`, `commands_manifest.txt`,
  `host.txt`, `manifest.json` (the collect-step manifest), `reducer.txt`
  (the frozen slot reducer's output on the runner), `selftest.txt`,
  `source_identity.txt`, `thp.txt`, and the binary-sha sidecars
  `vj-clean.sha256` / `vj-diag.sha256`. The judge binaries `vj-clean` /
  `vj-diag` are NOT in the artifacts and are NOT committed anywhere —
  only their sha256 (in the sidecars and in `manifest.json`). All
  members are LF-only (the digest fails closed on any CR byte); the
  artifacts contain only CI-runner paths (`/home/runner/...`).
- `manifest.json` — 1589365 bytes (< 2 MiB): slot; slot commit + slot
  tree; source commit + source tree (TWO DIFFERENT trees); carrier-diff
  note (`.github/workflows/g1-leafpool-paired.yml` only); Cargo.lock
  sha256; runner label; arms; repeats; the three runs (run id, carrier,
  archive tag, role); and per (run, scenario): job name, archive
  name/bytes/sha256, member count, host line, host CPU, host kernel, THP
  mode, `vj-clean`/`vj-diag` binary sha256, source identity, and sha256 +
  byte size of EVERY archive member.

## Reproduction

```sh
# re-pack from the unpacked artifact tree containing run1/ run2/ run3/:
python -B -I -X utf8 docs/perf/p615/p615_results_digest.py --pack --src <DIR>
# regenerate GENERATED sections + summary CSV from these archives:
python -B -I -X utf8 docs/perf/p615/p615_results_digest.py
# verify archives + report GENERATED blocks + CSV end-to-end (no writes):
python -B -I -X utf8 docs/perf/p615/p615_results_digest.py --check
# sha256sum -c over every archive member (members live inside the tar.gz):
python -B -I -X utf8 -c "import json,io,tarfile,tempfile,os,subprocess; \
  m=json.load(io.open('docs/perf/p615/results/manifest.json',encoding='utf-8')); \
  d=tempfile.mkdtemp(); fails=0; \
  exec('for r,sc in sorted(m[\'scenarios\'].items()):\n'
       '    for s,meta in sorted(sc.items()):\n'
       '        ad=os.path.join(d,r+\'-\'+s); os.mkdir(ad); tarfile.open(\'docs/perf/p615/results/\'+meta[\'archive\']).extractall(ad)\n'
       '        lst=os.path.join(ad,\'check.lst\')\n'
       '        io.open(lst,\'w\',newline=\'\\n\').write(\'\'.join(\'%s  %s\\n\'%(v[\'sha256\'],k) for k,v in sorted(meta[\'members\'].items())))\n'
       '        rr=subprocess.run([\'sha256sum\',\'-c\',\'check.lst\'],cwd=ad,capture_output=True,text=True)\n'
       '        fails += (rr.returncode != 0)\n'
       '        print(r, s, rr.stdout.strip().splitlines()[-1])\n'); \
  raise SystemExit(1 if fails else 0)"
python -B -I -X utf8 docs/perf/p615/p615_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p615/p615_results_digest.py --selftest
```

The results report is
`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md`; the companion CSV
is `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS_summary.csv`
(written by the default digest run). Measurement-only: no runtime or
default changed; `perf(runtime)` not used.
