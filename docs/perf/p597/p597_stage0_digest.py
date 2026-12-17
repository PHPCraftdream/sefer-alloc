#!/usr/bin/env python3
"""P597 Stage 0 package digest: regenerate every report table from the archives.

Runs as `python -B -I docs/perf/p597/p597_stage0_digest.py` from the repo root.
Reads ONLY the committed archives and their manifest under
`docs/perf/p597/results/` (tarfile, in-memory); it never touches scratch
workspaces outside the repo, never runs cargo, and never executes a judge. ALL statistics and validation
are REUSED from `p597_results_digest.py` (the slot reducer: paired ABBA
geometric means with Student-t 95 % intervals, activation-oracle contracts,
Callgrind matrix checks); this script only verifies the package, re-runs the
reducer on the archived raw records, cross-checks the archived raw Callgrind
profiles against the parsed records, and renders the report tables and CSV.

Every printed ratio carries its numerator AND denominator inline; every
displayed value is assert-verified finite (NaN/inf is a hard error).

Modes:
  default     print the GENERATED blocks and write
              `docs/perf/P597_STAGE0_RESULTS_summary.csv`
  --emit-report  additionally rewrite the GENERATED blocks in the report
  --selftest  slot-reducer selftest (delegated, unchanged) plus package-level
              negative tests: data corruption (NaN, missing record, corrupted
              member), and run_mutation-style sensitivity — a single-value
              data mutation must change EXACTLY ONE line of EXACTLY the
              claimed GENERATED section (like the p593–p595 pattern) and thus
              make --check fail
  --check     archives + members vs manifest sha256s, recomputed reducer
              output vs the archived slot result.json (byte equality), and
              on-disk CSV and report GENERATED blocks compared (without
              rewriting them) byte-for-byte
"""
from __future__ import annotations
import argparse, csv, difflib, gzip, hashlib, importlib.util, io, json, math, pathlib, re, sys, tarfile
if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
HERE = pathlib.Path(__file__).resolve().parent
PERF = HERE.parent
RESULTS = HERE / 'results'
MANIFEST = RESULTS / 'manifest.sha256.json'
TIME_ARCHIVE = RESULTS / 'p597-stage0-time-49925483675.tar.gz'
CG_ARCHIVE = RESULTS / 'p597-stage0-callgrind-49935137347.tar.gz'
REPLICA_ARCHIVE = RESULTS / 'p597-stage0-replica-time-49821425769.tar.gz'
PROFILES_ARCHIVE = RESULTS / 'p597-stage0-callgrind-profiles-49935137347.tar'
CSV_PATH = PERF / 'P597_STAGE0_RESULTS_summary.csv'
REPORT_PATH = PERF / 'P597_STAGE0_RESULTS.md'
MARK = '<!-- GENERATED:P597-STAGE0-DIGEST:%s %s -->'
def mbegin(s): return MARK % (s, 'BEGIN')
def mend(s): return MARK % (s, 'END')
SECTIONS = ('time-ratios', 'go-no-go', 'replica', 'oracle-fd-b', 'oracle-fd-a',
            'callgrind-ir-per-op', 'callgrind-per-call', 'callgrind-absent', 'rss')
def fail(s): raise ValueError(s)
def sha(b): return hashlib.sha256(b).hexdigest()
def fin(x, tag):
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x):
        fail(f'{tag}: value must be finite, got {x!r}')
    return float(x)

def _import(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

def load_reducer():
    """Reuse the committed slot reducer p597_results_digest.py (no duplicated
    statistics) and the slot tools' proven Callgrind parser (no duplicated
    parsing); both imported from their file paths (data-only imports)."""
    return _import('p597_results_digest', HERE / 'p597_results_digest.py')

RD = load_reducer()
Invalid = RD.Invalid
ST = _import('p597_slot_tools', HERE / 'p597_slot_tools.py')

def read_archive(path, meta, label):
    blob = path.read_bytes()
    if len(blob) != meta['bytes'] or sha(blob) != meta['sha256']:
        fail(f'{label}: archive bytes/sha256 mismatch vs manifest')
    got = {}
    with tarfile.open(path, 'r:*') as tf:
        info = tf.getmembers()
        if not all(x.isfile() and not x.issym() and not x.islnk() for x in info):
            fail(f'{label}: non-regular archive member')
        names = [x.name for x in info]
        for member in names:
            if member.startswith(('/', '\\')) or '\\' in member or any(p in ('', '..', '.') for p in member.split('/')):
                fail(f'{label}: unsafe member path {member!r}')
        if len(names) != len(set(names)) or set(names) != set(meta['members']):
            fail(f'{label}: archive member list differs from manifest')
        for i in info:
            b = tf.extractfile(i).read()
            desc = meta['members'][i.name]
            if len(b) != i.size or len(b) != desc['bytes'] or sha(b) != desc['sha256']:
                fail(f'{label}:{i.name}: member integrity mismatch vs manifest')
            got[i.name] = b
    return got

def _jsonl(blob, tag):
    rows = []
    for line in blob.decode('utf-8').splitlines():
        if not line:
            fail(f'{tag}: blank JSONL record')
        rows.append(RD.load(line))
    if not rows:
        fail(f'{tag}: empty JSONL')
    return rows

PROFILE_RE = re.compile(r'^(cg-(?:grow64|growmix|regrow|wild|phase|large)-(?:sefer-fd|sefer|mi)-s[0-9.]+-cache(?:yes|no)\.out\.gz)$')

def verify_package():
    m = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if m['measurement_patch']['sha256'] != sha((HERE / 'measurement.patch').read_bytes()):
        fail('measurement.patch sha256 mismatch vs manifest')
    if m['measurement_patch']['base_commit'] != '396892b428e8aba44d69af8f4e5a751b503b59e2':
        fail('measurement.patch base commit mismatch')
    for name, desc in m['prototype_files'].items():
        if desc['sha256'] != sha((HERE / name).read_bytes()):
            fail(f'prototype file {name} sha256 mismatch vs manifest')
    if sha(pathlib.Path(__file__).resolve().read_bytes()) != m['digest_sha256']:
        fail('digest_sha256 mismatch')
    if m['time_slot']['slot_commit'] != 'd143fc3f47a7965b128d236cf4a3a591e71249ef':
        fail('time slot_commit mismatch')
    if m['callgrind_slot']['slot_commit'] != '3bd00639bc645909d8c0794a18dc12210f2b311b':
        fail('callgrind slot_commit mismatch')
    for key in ('report', 'summary_csv'):
        desc = m['package_files'][key]
        path = PERF / {'report': 'P597_STAGE0_RESULTS.md', 'summary_csv': 'P597_STAGE0_RESULTS_summary.csv'}[key]
        if desc['sha256'] != sha(path.read_bytes()):
            fail(f'package file {key} sha256 mismatch vs manifest')
    prof_meta = m['callgrind_slot']['raw_profiles']
    prof = read_archive(PROFILES_ARCHIVE, prof_meta['archive'], 'callgrind-profiles')
    if len(prof) != 30:
        fail('profiles tar must hold exactly 30 profiles')
    for name, blob in prof.items():
        if not PROFILE_RE.match(name):
            fail(f'unexpected profile member name {name!r}')
        desc = prof_meta['profiles'][name]
        if len(blob) != desc['bytes'] or sha(blob) != desc['sha256']:
            fail(f'profiles tar member {name}: bytes/sha256 mismatch vs manifest')
        try:
            total = int(re.search(br'^summary:\s*(\d+)', gzip.decompress(blob), re.M).group(1))
        except (AttributeError, OSError, gzip.BadGzipFile, ValueError) as e:
            fail(f'profiles tar member {name}: cannot parse summary Ir ({e})')
        if total != desc['summary_ir']:
            fail(f'profiles tar member {name}: summary Ir {total} differs from manifest {desc["summary_ir"]}')
    t = read_archive(TIME_ARCHIVE, m['time_slot']['archive'], 'time')
    c = read_archive(CG_ARCHIVE, m['callgrind_slot']['archive'], 'callgrind')
    r = read_archive(REPLICA_ARCHIVE, m['replica_slot']['archive'], 'replica')
    # The archived slot reducer outputs must carry the same provenance the
    # manifest records.
    if json.loads(t['provenance.json'].decode('utf-8'))['commit'] != m['time_slot']['slot_commit']:
        fail('time provenance commit differs from manifest slot_commit')
    if json.loads(c['provenance.json'].decode('utf-8'))['commit'] != m['callgrind_slot']['slot_commit']:
        fail('callgrind provenance commit differs from manifest slot_commit')
    if json.loads(r['provenance.json'].decode('utf-8'))['commit'] != m['replica_slot']['slot_commit']:
        fail('replica provenance commit differs from manifest slot_commit')
    if r['host.txt'].decode('utf-8').strip() != m['replica_slot']['host']:
        fail('replica host.txt differs from manifest replica host')
    if m['replica_slot']['kernel'] != r['kernel.txt'].decode('utf-8').strip():
        fail('replica kernel.txt differs from manifest replica kernel')
    if t['host.txt'].decode('utf-8').strip() != m['time_slot']['host']:
        fail('time host.txt differs from manifest host')
    if m['time_slot']['kernel'] != t['kernel.txt'].decode('utf-8').strip():
        fail('time kernel.txt differs from manifest kernel')
    if m['callgrind_slot']['kernel'] != c['kernel.txt'].decode('utf-8').strip():
        fail('callgrind kernel.txt differs from manifest kernel')
    # Cross-check: the raw profiles' summary Ir must equal the parsed
    # callgrind.jsonl total_ir for the same cell/arm.
    cg_rows = _jsonl(c['callgrind.jsonl'], 'callgrind.jsonl')
    byarm = {(x['scenario'], x['arm'], x['scale'], x['cache_sim']): x['total_ir'] for x in cg_rows}
    for name, desc in prof_meta['profiles'].items():
        mm = re.match(r'^cg-(\w+)-(sefer-fd|sefer|mi)-s([0-9.]+)-cache(yes|no)\.out\.gz$', name)
        key = (mm.group(1), mm.group(2), float(mm.group(3)), mm.group(4) == 'yes')
        if key not in byarm:
            fail(f'profile {name}: no callgrind.jsonl record for {key}')
        if byarm[key] != desc['summary_ir']:
            fail(f'profile {name}: summary Ir {desc["summary_ir"]} differs from callgrind.jsonl total_ir {byarm[key]}')
    return m, t, c, r, prof_meta

def reduce_replica(rows):
    """Replica reduction: the SAME paired statistics (RD.stats) and the SAME
    ABBA identity validation as the slot reducer, but NO activation oracle
    (run 49821425769 failed its oracle step). Never mixed with the main run."""
    expected = len(RD.SCENARIOS) * 7 * 4 * 4
    if len(rows) != expected: raise Invalid(f'expected {expected} timed records, got {len(rows)}')
    idx = {}
    for r in rows:
        if type(r) is not dict: raise Invalid('timed record is not object')
        s, a, n, c, p = (r.get(k) for k in ("scenario", "arm", "round", "comparator", "block_position"))
        if s not in RD.SCENARIOS or a not in RD.ARMS or c not in RD.COMPARATORS or type(n) is not int or n not in range(7) or type(p) is not int or p not in range(1, 5): raise Invalid('invalid sample identity')
        if a != ("b" if p in (1, 4) else c) or r.get("seed") != 1 or r.get("scale") != 1: raise Invalid('invalid ABBA order/seed/scale')
        key = (s, n, c, p)
        if key in idx: raise Invalid('duplicate sample')
        if not all(k in r for k in ("checksum", "ns_per_op", "peak_rss")): raise Invalid('missing sample field')
        if type(r["checksum"]) is not int: raise Invalid('checksum is not integer')
        RD.num(r["ns_per_op"], "ns_per_op"); RD.num(r["peak_rss"], "peak_rss")
        idx[key] = r
    if len(idx) != expected: raise Invalid('missing sample')
    out = {}
    for s in RD.SCENARIOS:
        checks = set()
        pairs = {c: {"t": [], "b": []} for c in RD.COMPARATORS}
        for n in range(7):
            for c in RD.COMPARATORS:
                b = [idx[s, n, c, p] for p in range(1, 5)]
                checks.update(x["checksum"] for x in b)
                pairs[c]["b"].append((RD.num(b[0]["ns_per_op"], "ns") + RD.num(b[3]["ns_per_op"], "ns")) / 2)
                pairs[c]["t"].append((RD.num(b[1]["ns_per_op"], "ns") + RD.num(b[2]["ns_per_op"], "ns")) / 2)
        if len(checks) != 1: raise Invalid('timed checksums disagree: ' + s)
        out[s] = {c + '_vs_b': RD.stats(pairs[c]["t"], pairs[c]["b"]) for c in RD.COMPARATORS}
    return out

def compute():
    m, t, c, r, prof_meta = verify_package()
    prov_t = json.loads(t['provenance.json'].decode('utf-8'))
    prov_c = json.loads(c['provenance.json'].decode('utf-8'))
    time_res = RD.reduce_time(_jsonl(t['raw.jsonl'], 'time:raw.jsonl'),
                              _jsonl(t['oracle.jsonl'], 'time:oracle.jsonl'), prov_t)
    cg_res = RD.reduce_call(_jsonl(c['callgrind.jsonl'], 'callgrind.jsonl'), prov_c)
    replica_res = reduce_replica(_jsonl(r['raw.jsonl'], 'replica:raw.jsonl'))
    # Cross-check: the reducer's output here must equal the slot's archived
    # result.json exactly (same inputs, same deterministic reducer).
    arch_t = json.loads(t['result.json'].decode('utf-8'))
    arch_c = json.loads(c['result.json'].decode('utf-8'))
    if json.dumps(time_res, sort_keys=True) != json.dumps(arch_t, sort_keys=True):
        fail('recomputed time result differs from archived time result.json')
    if json.dumps(cg_res, sort_keys=True) != json.dumps(arch_c, sort_keys=True):
        fail('recomputed callgrind result differs from archived callgrind result.json')
    prof = read_archive(PROFILES_ARCHIVE, prof_meta['archive'], 'callgrind-profiles')
    return m, t, c, r, prof_meta, prof, time_res, cg_res, replica_res

# ---------------------------------------------------------------- rendering
def fmt4(x): return f'{fin(x, "table value"):.4f}'
def fmtc(d): return f'{fmt4(d["geomean"])} [{fmt4(d["ci95_low"])}; {fmt4(d["ci95_high"])}]'
SCEN_ORDER = RD.SCENARIOS

def call_label_rows(cg_res):
    groups = {}
    for r in cg_res['records']:
        groups.setdefault((r['scenario'], r['scale'], r['cache_sim']), {})[r['arm']] = r
    return groups

def symbol_ir_calls(prof_blob, prof_name, symbol, cache={}):
    """Inclusive Ir and incoming-call count for a symbol that has no curated
    inventory row, parsed with the slot tools' PROVEN parse_callgrind
    (compressed fn=/cfn= references resolved, calls=<count> read from
    split()[0], P590 reference semantics). CRITERION: the value is printed
    only where the symbol has INCOMING CALLS (calls_in > 0) under any name
    variant containing it; if no name variant containing the symbol exists at
    all in self_ir/call_ir/calls_in, or it exists with calls_in == 0 (no
    per-call value is defined), the caller prints 'absent'."""
    if prof_name not in cache:
        text = gzip.decompress(prof_blob).decode('utf-8', errors='replace')
        summary, self_ir, call_ir, calls_in = ST.parse_callgrind(text)
        cache[prof_name] = (self_ir, call_ir, calls_in)
    self_ir, call_ir, calls_in = cache[prof_name]
    names = {k for k in set(self_ir) | set(call_ir) | set(calls_in) if symbol in k}
    calls = sum(calls_in[k] for k in names)
    if calls == 0:
        return None
    ir = sum(self_ir.get(k, 0) + call_ir.get(k, 0) for k in names)
    return ir, calls

def render(m, t, c, r, prof_meta, prof, time_res, cg_res, replica_res):
    """Return ({section: markdown}, csv_rows)."""
    sections = {}
    rows = []

    # ---- section: time ratios -------------------------------------------
    lines = ['| Scenario | x (FD-B) / b geomean [95% CI] | xa (FD-A) / b | b2 (A/A) / b | x / mi | x RSS / b ratio | x RSS - b (MiB) |',
             '|---|---|---|---|---|---|---|']
    for r_ in time_res['results']:
        s = r_['scenario']
        ratio = fin(r_['x_rss_median'] / r_['b_rss_median'], 'x/b rss ratio')
        delta = fin(r_['x_rss_median'] - r_['b_rss_median'], 'x/b rss delta')
        lines.append(f'| {s} | {fmtc(r_["x_vs_b"])} (7/7 paired rounds) | {fmtc(r_["xa_vs_b"])} | {fmtc(r_["b2_vs_b"])} | {fmtc(r_["x_vs_mi"])} | {fmt4(ratio)} ({r_["x_rss_median"]:.0f}/{r_["b_rss_median"]:.0f} B) | {delta/1048576:+.2f} |')
        rows.append(dict(slot='time', scenario=s, metric='x_vs_b', geomean=fmt4(r_['x_vs_b']['geomean']),
                         ci_low=fmt4(r_['x_vs_b']['ci95_low']), ci_high=fmt4(r_['x_vs_b']['ci95_high']),
                         rss_ratio_x_vs_b=fmt4(ratio), rss_delta_x_vs_b_bytes=f'{delta:.0f}',
                         ir_ratio_fd_vs_base='', replica_logdiff_vs_main=''))
        rows.append(dict(slot='time', scenario=s, metric='xa_vs_b', geomean=fmt4(r_['xa_vs_b']['geomean']),
                         ci_low=fmt4(r_['xa_vs_b']['ci95_low']), ci_high=fmt4(r_['xa_vs_b']['ci95_high']),
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='', ir_ratio_fd_vs_base='', replica_logdiff_vs_main=''))
        rows.append(dict(slot='time', scenario=s, metric='b2_vs_b', geomean=fmt4(r_['b2_vs_b']['geomean']),
                         ci_low=fmt4(r_['b2_vs_b']['ci95_low']), ci_high=fmt4(r_['b2_vs_b']['ci95_high']),
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='', ir_ratio_fd_vs_base='', replica_logdiff_vs_main=''))
        rows.append(dict(slot='time', scenario=s, metric='x_vs_mi', geomean=fmt4(r_['x_vs_mi']['geomean']),
                         ci_low=fmt4(r_['x_vs_mi']['ci95_low']), ci_high=fmt4(r_['x_vs_mi']['ci95_high']),
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='', ir_ratio_fd_vs_base='', replica_logdiff_vs_main=''))
    assert len(time_res['results']) == 7
    assert time_res['b2_control_scenarios_containing_one'] == 7, 'b2/b control: all seven intervals must contain 1'
    sections['time-ratios'] = '\n'.join(lines)

    # ---- section: go/no-go ----------------------------------------------
    nogo = time_res['no_go']
    up_any = [r_['scenario'] for r_ in time_res['results'] if r_['x_vs_b']['ci95_high'] < 1.00]
    low_over = [r_['scenario'] for r_ in time_res['results'] if r_['x_vs_b']['ci95_low'] > 1.05]
    sections['go-no-go'] = '\n'.join([
        f'- Scenario cells with x/b upper bound < 1.00: {len(up_any)} of 7 ({", ".join(up_any) if up_any else "none"}).',
        f'- Scenario cells with x/b lower bound > 1.05: {len(low_over)} of 7 ({", ".join(low_over) if low_over else "none"}).',
        f'- Reducer verdict: no_go = {nogo}; candidate_for_production = {time_res["candidate_for_production"]}; opt_in_tradeoff = {time_res["opt_in_tradeoff"]}.',
        f'- b2/b A/A control: interval contains 1 in {time_res["b2_control_scenarios_containing_one"]} of 7 scenarios (rule: at least 6).',
    ])

    # ---- section: replica (run 49821425769) ------------------------------
    main = {r_['scenario']: r_ for r_ in time_res['results']}
    lines = ['Replicate WITHOUT activation oracle (run `49821425769`, slot commit '
             '`9a8febaba210c8a2cbc975e7f58f6e3b5d1556ec`, tag `archive/p608-p597-time-20261216`, '
             'oracle step failed on the old P371 gate): same ABBA statistics function as the main '
             'run, applied to the replica\'s 784 paired records. An earlier prototype revision on a '
             'VM whose archived host record is HOSTNAME (identical to the main run\'s hostname; an '
             'identical hostname does NOT establish that the physical VM was the same, and no '
             'difference is established either); NOT combined with the main run. The comparison column is the '
             'LOG DIFFERENCE of the paired geometric means, ln(replica x/b) - ln(main x/b) '
             '(i.e. the ratio of ratios, exp of it).',
             '',
             '| Scenario | replica x/b | replica xa/b | replica b2/b | replica mi/b | ln(replica x/b) - ln(main x/b) |',
             '|---|---|---|---|---|---|']
    hostname = r['host.txt'].decode('utf-8').strip()
    lines[0] = lines[0].replace('HOSTNAME', f'hostname `{hostname}`')
    for s in SCEN_ORDER:
        rep = replica_res[s]
        g = fin(rep['x_vs_b']['geomean'], f'replica {s} x/b geomean')
        gm = fin(main[s]['x_vs_b']['geomean'], f'main {s} x/b geomean')
        ld = fin(math.log(g / gm), f'replica {s} logdiff')
        lines.append(f'| {s} | {fmtc(rep["x_vs_b"])} | {fmtc(rep["xa_vs_b"])} | {fmtc(rep["b2_vs_b"])} | {fmtc(rep["mi_vs_b"])} | {ld:+.4f} (geomeans {g:.4f}/{gm:.4f}) |')
        rows.append(dict(slot='time-replica', scenario=s, metric='x_vs_b', geomean=fmt4(g),
                         ci_low=fmt4(rep['x_vs_b']['ci95_low']), ci_high=fmt4(rep['x_vs_b']['ci95_high']),
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='', ir_ratio_fd_vs_base='',
                         replica_logdiff_vs_main=f'{ld:+.4f}'))
        rows.append(dict(slot='time-replica', scenario=s, metric='xa_vs_b', geomean=fmt4(rep['xa_vs_b']['geomean']),
                         ci_low=fmt4(rep['xa_vs_b']['ci95_low']), ci_high=fmt4(rep['xa_vs_b']['ci95_high']),
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='', ir_ratio_fd_vs_base='', replica_logdiff_vs_main=''))
        rows.append(dict(slot='time-replica', scenario=s, metric='b2_vs_b', geomean=fmt4(rep['b2_vs_b']['geomean']),
                         ci_low=fmt4(rep['b2_vs_b']['ci95_low']), ci_high=fmt4(rep['b2_vs_b']['ci95_high']),
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='', ir_ratio_fd_vs_base='', replica_logdiff_vs_main=''))
        rows.append(dict(slot='time-replica', scenario=s, metric='mi_vs_b', geomean=fmt4(rep['mi_vs_b']['geomean']),
                         ci_low=fmt4(rep['mi_vs_b']['ci95_low']), ci_high=fmt4(rep['mi_vs_b']['ci95_high']),
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='', ir_ratio_fd_vs_base='', replica_logdiff_vs_main=''))
    sections['replica'] = '\n'.join(lines)

    # ---- section: activation oracles (FD-B, x arm) -----------------------
    lines = ['| Scenario | fd_frees/own_small_frees | registry_magazine_pushes | fd_pending_hits | fd_scalar_allocs | slow_find_segment_calls | magazine_cursor_events | oracle_pass |',
             '|---|---|---|---|---|---|---|---|']
    for r_ in time_res['results']:
        o = r_['activation_oracle']['x']
        share = fin(o['fd_frees'] / o['own_small_frees'], 'fd free share')
        lines.append(f'| {o["scenario"]} | {o["fd_frees"]}/{o["own_small_frees"]} = {share:.6f} | {o["registry_magazine_pushes"]} | {o["fd_pending_hits"]} | {o["fd_scalar_allocs"]} | {o["slow_find_segment_calls"]} | {o["magazine_cursor_events"]} | {o["oracle_pass"]} |')
        assert o['oracle_pass'] is True and o['registry_magazine_pushes'] == 0
    sections['oracle-fd-b'] = '\n'.join(lines)

    # ---- section: activation oracles (FD-A, xa arm) ----------------------
    lines = ['| Scenario | fd_frees/own_small_frees | registry_magazine_pushes | fd_links | fd_pending_hits | fd_scalar_allocs | slow_find_segment_calls | magazine_cursor_events | oracle_pass |',
             '|---|---|---|---|---|---|---|---|---|']
    for r_ in time_res['results']:
        o = r_['activation_oracle']['xa']
        share = fin(o['fd_frees'] / o['own_small_frees'], 'fd free share')
        lines.append(f'| {o["scenario"]} | {o["fd_frees"]}/{o["own_small_frees"]} = {share:.6f} | {o["registry_magazine_pushes"]} | {o["fd_links"]} | {o["fd_pending_hits"]} | {o["fd_scalar_allocs"]} | {o["slow_find_segment_calls"]} | {o["magazine_cursor_events"]} | {o["oracle_pass"]} |')
        assert o['oracle_pass'] is True and o['magazine_cursor_events'] > 0
    sections['oracle-fd-a'] = '\n'.join(lines)

    # ---- section: callgrind Ir/op ----------------------------------------
    groups = call_label_rows(cg_res)
    lines = ['| Scenario | scale | cache-sim | sefer Ir/op | sefer-fd (FD-B) Ir/op | mi Ir/op | FD/sefer | FD/mi |',
             '|---|---|---|---:|---:|---:|---:|---:|']
    for (s, scale, cache), cell in sorted(groups.items()):
        sefer, fd, mi = cell['sefer'], cell['sefer-fd'], cell['mi']
        r_sf = fin(fd['ir_per_op'] / sefer['ir_per_op'], 'FD/sefer Ir ratio')
        r_mi = fin(fd['ir_per_op'] / mi['ir_per_op'], 'FD/mi Ir ratio')
        cs = 'yes' if cache else 'no'
        lines.append(f'| {s} | {scale} | {cs} | {fin(sefer["ir_per_op"], "sefer ir/op"):.3f} ({sefer["total_ir"]}/{sefer["ops"]}) | {fin(fd["ir_per_op"], "fd ir/op"):.3f} ({fd["total_ir"]}/{fd["ops"]}) | {fin(mi["ir_per_op"], "mi ir/op"):.3f} ({mi["total_ir"]}/{mi["ops"]}) | {r_sf:.3f} | {r_mi:.3f} |')
        rows.append(dict(slot='callgrind', scenario=f'{s}-s{scale}-cache{cs}', metric='ir_per_op',
                         geomean='', ci_low='', ci_high='',
                         rss_ratio_x_vs_b='', rss_delta_x_vs_b_bytes='',
                         ir_ratio_fd_vs_base=f'{r_sf:.4f}', replica_logdiff_vs_main=''))
    assert len(groups) == 10, 'expected the full 10-cell Callgrind matrix'
    sections['callgrind-ir-per-op'] = '\n'.join(lines)

    # ---- section: callgrind per-call anchor table ------------------------
    labels = ('a_dealloc', 'a_alloc', 'alloc_small', 'carve_block_with_refill',
              'flush_run', 'pop_free', 'flush_class_internal', 'refill_magazine_miss',
              'try_carve_batch', 'find_segment_with_free_impl', 'mi_free', 'mi_malloc_aligned')
    def find_label(rec, lab):
        for x in rec['rows']:
            if x['label'] == lab:
                return None if x['presence'] != 'exact' else x
        return 'NOT_INVENTORY'
    lines = ['Ir per call (inclusive Ir / calls). FD-B arm is `sefer-fd`; production `sefer`; the '
             '`mi` column gives the same cell\'s mi arm. Scale 1 (`grow64`, `growmix`) '
             'and scale 0.125 (other scenarios), cache-sim off. A label prints `absent` (never '
             'zero) when no fn=/cfn= name variant containing it exists in that profile\'s parsed '
             'self/call/calls records, or it has no incoming calls (calls_in = 0: no per-call '
             'value is defined); non-inventoried labels are parsed from the raw profile cost lines.',
             '',
             '| Scenario | Function | sefer Ir/call (incl/calls) | sefer-fd Ir/call (incl/calls) | mi Ir/call (incl/calls) |',
             '|---|---|---|---|---|']
    call_plan = (('grow64', 1), ('growmix', 1), ('grow64', 0.125), ('growmix', 0.125),
                 ('regrow', 0.125), ('wild', 0.125), ('phase', 0.125), ('large', 0.125))
    for s, scale in call_plan:
        for lab in labels:
            cells = []
            for arm in ('sefer', 'sefer-fd', 'mi'):
                if lab in ('mi_free', 'mi_malloc_aligned') and arm != 'mi':
                    cells.append('mi arm only'); continue
                row = find_label(groups[(s, scale, False)][arm], lab)
                if row == 'NOT_INVENTORY':
                    prof_name = f'cg-{s}-{arm}-s{scale}-cacheno.out.gz'
                    occ = symbol_ir_calls(prof[prof_name], prof_name, lab)
                    if occ is None:
                        cells.append('absent')
                    else:
                        ir, calls = occ
                        val = fin(ir / calls, f'{s} s{scale} {arm} {lab} ir/call')
                        cells.append(f'{val:.1f} ({ir}/{calls} from profile cost lines)')
                elif row is None:
                    cells.append('absent')
                else:
                    calls = row['calls']
                    val = fin(row['inclusive_ir'] / calls, f'{s} s{scale} {arm} {lab} ir/call')
                    cells.append(f'{val:.1f} ({row["inclusive_ir"]}/{calls})')
            lines.append(f'| {s} s{scale} | {lab} | ' + ' | '.join(cells) + ' |')
    sections['callgrind-per-call'] = '\n'.join(lines)

    # ---- section: FD-B absent anchors ------------------------------------
    # The archived records' reason strings cite a scratch workspace path and
    # (for flush_run) an enclosing symbol FD-B does not have; the table below
    # renders NORMALIZED reasons that name the real in-package profile member
    # for the record's own (scenario, scale, cache) group. The archived
    # callgrind.jsonl reason strings are untouched data.
    abs_rows = []
    for rec in cg_res['records']:
        if rec['arm'] != 'sefer-fd':
            continue
        for row in rec['rows']:
            if row['presence'] != 'exact':
                prof_name = f'cg-{rec["scenario"]}-sefer-fd-s{rec["scale"]}-cache{"yes" if rec["cache_sim"] else "no"}.out.gz'
                if row['label'] in ('flush_class_internal', 'refill_magazine_miss', 'try_carve_batch'):
                    reason = f'FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile {prof_name} (p597-stage0-callgrind-profiles-49935137347.tar)'
                elif row['label'] == 'flush_run':
                    reason = (f'the flush_run symbol is ABSENT from the archived raw profile {prof_name} '
                              f'(p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named '
                              f'flush_run exists there, i.e. the compiler inlined it and no symbol '
                              f'survived (no specific inline attribute is asserted as fact); it is not '
                              f'counted anywhere, never proxied or zeroed')
                else:
                    reason = f'no fn=/cfn= containing {row["label"]} exists in the archived raw profile {prof_name} (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero'
                abs_rows.append((rec['scenario'], rec['scale'], 'yes' if rec['cache_sim'] else 'no', row['label'], reason))
    lines = ['Absent-from-profile anchors in the `sefer-fd` (FD-B) records (nulls, never zero). '
             'Reasons are rendered by this digest from the record identity; they name the real '
             'archived profile for each group.',
             '',
             '| Scenario | scale | cache-sim | Label | Reason |', '|---|---|---|---|---|']
    for s, scale, cache, lab, reason in sorted(set(abs_rows)):
        lines.append(f'| {s} | {scale} | {cache} | {lab} | {reason} |')
    sections['callgrind-absent'] = '\n'.join(lines)

    # ---- section: RSS ----------------------------------------------------
    lines = ['| Scenario | x RSS median (B) | b RSS median (B) | mi RSS median (B) | x/b ratio | x/b delta (B) | x/mi ratio | x/mi delta (B) | dual breach vs mi |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for r_ in time_res['results']:
        lines.append(f'| {r_["scenario"]} | {r_["x_rss_median"]:.0f} | {r_["b_rss_median"]:.0f} | {r_["mi_rss_median"]:.0f} | {fin(r_["x_rss_ratio_vs_b"], "ratio"):.4f} | {r_["x_rss_delta_bytes_vs_b"]:+.0f} | {fin(r_["x_rss_ratio_vs_mi"], "ratio"):.4f} | {r_["x_rss_delta_bytes_vs_mi"]:+.0f} | {r_["rss_dual_breach_vs_mi"]} |')
    sections['rss'] = '\n'.join(lines)
    return sections, rows

CSV_HEADER = ['slot', 'scenario', 'metric', 'geomean', 'ci_low', 'ci_high', 'rss_ratio_x_vs_b',
              'rss_delta_x_vs_b_bytes', 'ir_ratio_fd_vs_base', 'replica_logdiff_vs_main']

def csv_bytes(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_HEADER, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode('utf-8')

def blocks_text(sections):
    return ''.join(f'{mbegin(s)}\n{body}\n{mend(s)}\n' for s, body in sections.items())

def rewrite_report(sections):
    text = REPORT_PATH.read_text(encoding='utf-8')
    for s, body in sections.items():
        start = text.index(mbegin(s))
        end = text.index(mend(s))
        text = text[:start] + mbegin(s) + '\n' + body + '\n' + text[end:]
    REPORT_PATH.write_text(text, encoding='utf-8', newline='')

def render_from_archive():
    return compute()

# ---------------------------------------------------------------- selftest
def selftest():
    RD.selftest()  # the slot reducer's own negative tests, unchanged
    m0, t0, c0, r0, pm0, pr0, tr0, cg0, rp0 = compute()
    sections0 = render(m0, t0, c0, r0, pm0, pr0, tr0, cg0, rp0)[0]

    def corrupted(fn):
        try:
            fn()
        except (ValueError, Invalid, KeyError, tarfile.TarError, AssertionError) as e:
            if isinstance(e, AssertionError) and 'corruption test passed' not in str(e):
                raise
            return
        raise AssertionError('corruption test passed: ' + fn.__name__)

    # -- data corruption sensitivity (P601 pattern) --
    def wrong_member_sha():
        mm = json.loads(json.dumps(m0))
        mm['time_slot']['archive']['members']['raw.jsonl']['sha256'] = '0' * 64
        read_archive(TIME_ARCHIVE, mm['time_slot']['archive'], 'time')
    corrupted(wrong_member_sha)
    def truncated_member():
        mm = json.loads(json.dumps(m0))
        mm['time_slot']['archive']['members']['raw.jsonl']['bytes'] += 1
        read_archive(TIME_ARCHIVE, mm['time_slot']['archive'], 'time')
    corrupted(truncated_member)
    def missing_member():
        mm = json.loads(json.dumps(m0))
        del mm['time_slot']['archive']['members']['oracle.jsonl']
        read_archive(TIME_ARCHIVE, mm['time_slot']['archive'], 'time')
    corrupted(missing_member)
    def nan_record():
        rows = _jsonl(t0['raw.jsonl'], 'raw')
        rows[0]['ns_per_op'] = float('nan')
        RD.reduce_time(rows, _jsonl(t0['oracle.jsonl'], 'oracle'),
                       json.loads(t0['provenance.json'].decode('utf-8')))
    corrupted(nan_record)
    def nan_call_ir():
        rows = _jsonl(c0['callgrind.jsonl'], 'callgrind')
        rows[0]['total_ir'] = float('nan')
        RD.reduce_call(rows, json.loads(c0['provenance.json'].decode('utf-8')))
    corrupted(nan_call_ir)
    def missing_record():
        rows = _jsonl(t0['raw.jsonl'], 'raw')
        del rows[len(rows) // 2]
        RD.reduce_time(rows, _jsonl(t0['oracle.jsonl'], 'oracle'),
                       json.loads(t0['provenance.json'].decode('utf-8')))
    corrupted(missing_record)
    def wrong_arm():
        rows = _jsonl(t0['raw.jsonl'], 'raw')
        rows[0]['arm'] = 'mi'
        RD.reduce_time(rows, _jsonl(t0['oracle.jsonl'], 'oracle'),
                       json.loads(t0['provenance.json'].decode('utf-8')))
    corrupted(wrong_arm)
    def bad_cg_checksum():
        rows = _jsonl(c0['callgrind.jsonl'], 'callgrind')
        rows[0]['checksum'] = rows[0]['checksum'] + 1
        RD.reduce_call(rows, json.loads(c0['provenance.json'].decode('utf-8')))
    corrupted(bad_cg_checksum)
    def corrupted_profile_summary():
        mm = json.loads(json.dumps(m0))
        name = next(iter(mm['callgrind_slot']['raw_profiles']['profiles']))
        mm['callgrind_slot']['raw_profiles']['profiles'][name]['summary_ir'] += 1
        verify_with(mm)
    corrupted(corrupted_profile_summary)
    def missing_cell_replica():
        rows = _jsonl(r0['raw.jsonl'], 'replica')
        del rows[len(rows) // 2]
        reduce_replica(rows)
    corrupted(missing_cell_replica)

    # -- run_mutation pattern (p593-p595): a single-value mutation must change
    #    EXACTLY ONE line of EXACTLY the claimed GENERATED section --
    def mutate(fn):
        m, t, c, r, pm, pr, tr, cg, rp = fn()
        return render(m, t, c, r, pm, pr, tr, cg, rp)[0]
    def diff_blocks(a, b):
        return {s: [l for l in difflib.unified_diff(a[s].splitlines(), b[s].splitlines(), lineterm='', n=0)]
                for s in a if a[s] != b[s]}
    def claim(mt_fn, sections_expected, n_changed_lines):
        mut = mutate(mt_fn)
        d = diff_blocks(sections0, mut)
        if list(d.keys()) != list(sections_expected):
            raise AssertionError(f'mutation touched sections {list(d.keys())}, expected {list(sections_expected)}')
        for section in sections_expected:
            changed = [l for l in d[section] if l.startswith('-') and not l.startswith('---')]
            n = n_changed_lines[section] if isinstance(n_changed_lines, dict) else n_changed_lines
            if len(changed) != n:
                raise AssertionError(f'{section}: {len(changed)} lines changed, expected {n}: {changed}')
    def mut_x_vs_b():
        rows = _jsonl(t0['raw.jsonl'], 'raw')
        # rows[10] is the grow64 b2 sample (record 11 of the ABBA rotation):
        # its mutation must move exactly the b2/b cell of the time-ratios row.
        rows[10]['ns_per_op'] = rows[10]['ns_per_op'] * 1.1
        return m0, t0, c0, r0, pm0, pr0, RD.reduce_time(rows, _jsonl(t0['oracle.jsonl'], 'oracle'),
                                                   json.loads(t0['provenance.json'].decode('utf-8'))), cg0, rp0
    claim(mut_x_vs_b, ('time-ratios',), 1)
    def mut_oracle_hits():
        oracle = _jsonl(t0['oracle.jsonl'], 'oracle')
        for o in oracle:
            if o['scenario'] == 'wild' and o['arm'] == 'x':
                o['fd_pending_hits'] += 1
                o['own_small_free_share'] = o['fd_frees'] / o['own_small_frees']
        tr = RD.reduce_time(_jsonl(t0['raw.jsonl'], 'raw'), oracle,
                            json.loads(t0['provenance.json'].decode('utf-8')))
        return m0, t0, c0, r0, pm0, pr0, tr, cg0, rp0
    claim(mut_oracle_hits, ('oracle-fd-b',), 1)
    def mut_cg_total():
        rows = _jsonl(c0['callgrind.jsonl'], 'callgrind')
        rows[0]['total_ir'] = int(rows[0]['total_ir'] * 1.01)
        rows[0]['ir_per_op'] = rows[0]['total_ir'] / rows[0]['ops']
        return m0, t0, c0, r0, pm0, pr0, tr0, RD.reduce_call(rows, json.loads(c0['provenance.json'].decode('utf-8'))), rp0
    claim(mut_cg_total, ('callgrind-ir-per-op',), 1)
    def mut_rss():
        rows = _jsonl(t0['raw.jsonl'], 'raw')
        rows[0]['peak_rss'] = int(rows[0]['peak_rss'] * 1.05)
        return m0, t0, c0, r0, pm0, pr0, RD.reduce_time(rows, _jsonl(t0['oracle.jsonl'], 'oracle'),
                                                   json.loads(t0['provenance.json'].decode('utf-8'))), cg0, rp0
    claim(mut_rss, ('time-ratios', 'rss'), 1)
    def mut_replica():
        rows = _jsonl(r0['raw.jsonl'], 'replica')
        rows[10]['ns_per_op'] = rows[10]['ns_per_op'] * 1.1
        return m0, t0, c0, r0, pm0, pr0, tr0, cg0, reduce_replica(rows)
    claim(mut_replica, ('replica',), 1)

    # After such a mutation --check MUST fail: the regenerated block differs
    # from the committed one (one line, claimed section only, asserted above).
    def committed_block(name):
        text = REPORT_PATH.read_text(encoding='utf-8')
        start = text.index(mbegin(name)); end = text.index(mend(name))
        return text[start + len(mbegin(name)) + 1:end - 1]
    mut = mutate(mut_x_vs_b)
    if committed_block('time-ratios') == mut['time-ratios']:
        raise AssertionError('mutation did not change the committed time-ratios block')
    # -- parser counterexamples on the slot tools' parse_callgrind --
    def fx(text): return ST.parse_callgrind(text, check_summary=False)
    # `calls=<count> <target position>`: count is split()[0], so -41 (a
    # position) must never become the count; and a bare `cfn=(id)` must
    # resolve through the earlier `cfn=(id) <name>` definition.
    t1 = ("events: Ir\n"
          "fn=(1) <caller>\n"
          "cfn=(3) <x::y>\n"
          "calls=52 -41\n"
          "1 30\n"
          "2 10\n"
          "cfn=(3)\n"
          "calls=7 0\n"
          "1 70\n")
    summary, self_ir, call_ir, calls_in = fx(t1)
    assert calls_in.get('<x::y>') == 52 + 7, calls_in      # 59, NOT 52-41 or -41
    assert summary is None and self_ir.get('<caller>') == 10 and call_ir.get('<caller>') == 30 + 70
    # a symbol that never appears yields no entry (digest prints 'absent')
    assert not any('find_segment_with_free_impl' in k for k in calls_in)
    print('P597 stage0 package selftest: ok')

def verify_with(m):
    """verify_package against a substituted manifest (selftest helper)."""
    t = read_archive(TIME_ARCHIVE, m['time_slot']['archive'], 'time')
    c = read_archive(CG_ARCHIVE, m['callgrind_slot']['archive'], 'callgrind')
    read_archive(REPLICA_ARCHIVE, m['replica_slot']['archive'], 'replica')
    prof_meta = m['callgrind_slot']['raw_profiles']
    prof = read_archive(PROFILES_ARCHIVE, prof_meta['archive'], 'callgrind-profiles')
    cg_rows = _jsonl(c['callgrind.jsonl'], 'callgrind')
    byarm = {(x['scenario'], x['arm'], x['scale'], x['cache_sim']): x['total_ir'] for x in cg_rows}
    for name, desc in prof_meta['profiles'].items():
        mm = re.match(r'^cg-(\w+)-(sefer-fd|sefer|mi)-s([0-9.]+)-cache(yes|no)\.out\.gz$', name)
        if byarm[(mm.group(1), mm.group(2), float(mm.group(3)), mm.group(4) == 'yes')] != desc['summary_ir']:
            fail(f'profile {name}: summary Ir differs from callgrind.jsonl')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--emit-report', action='store_true', help='rewrite the GENERATED blocks of the report')
    a = ap.parse_args()
    try:
        if a.selftest and (a.check or a.emit_report):
            fail('--selftest takes no other flag')
        if a.check and a.emit_report:
            fail('--check must not rewrite anything; run --emit-report separately, then --check')
        if a.selftest:
            selftest(); return 0
        m, t, c, r, pm, prof, time_res, cg_res, replica_res = compute()
        sections, rows = render(m, t, c, r, pm, prof, time_res, cg_res, replica_res)
        new_csv = csv_bytes(rows)
        if a.emit_report:
            rewrite_report(sections)
        if a.check:
            # Compare WITHOUT writing: CSV and report blocks must already match.
            if CSV_PATH.read_bytes() != new_csv:
                fail('--check: committed CSV differs from regenerated CSV')
            text = REPORT_PATH.read_text(encoding='utf-8')
            for s, body in sections.items():
                start = text.index(mbegin(s)); end = text.index(mend(s))
                have = text[start + len(mbegin(s)) + 1:end - 1]
                if have != body:
                    fail(f'--check: GENERATED block {s} in the report differs from regenerated')
            print('P597 stage0 package check: ok')
        else:
            print(blocks_text(sections))
            CSV_PATH.write_bytes(new_csv)
            print(f'CSV written: {CSV_PATH.name} ({len(rows)} rows)')
        return 0
    except (ValueError, Invalid, OSError, KeyError, tarfile.TarError) as e:
        print('P597 stage0 digest: ' + str(e), file=sys.stderr)
        return 2

if __name__ == '__main__':
    sys.exit(main())
