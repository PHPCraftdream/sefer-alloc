#!/usr/bin/env python3
"""P610 slot collection-step emulator (P730 fix; task #521).

The first real dispatch (run 50568494291) died on the VERY FIRST record:
the judge built with `production internals bench-internals` (production
pulls in alloc-decommit) prints several dozen `RESULT key=value` diagnostic
lines on stdout (`examples/g1_wild_judge/result_lines.rs`, feature-gated
only, EVERY arm) BEFORE the JSON record, and the old collection block
required the raw file to be exactly one line. This emulator runs the REAL
`run: |` shell block of `p610_slot.yml` (extracted from the yml text, never
retyped) under a real bash against a synthetic, cargo-free STUB judge, so
the whole serial grid — 6 scenarios x 7 rounds x 2 comparators x 3 ABBA
blocks x 4 records = 1008 raw files/journal records/order lines — is
exercised end to end WITHOUT any Rust toolchain, following the P606
slot-shell-emulator pattern.

The stub judge emits, for EVERY arm (sefer, sefer_lean_pool,
sefer_lean_large, sys, mi): the exact 25-line RESULT preamble shape of the
real VOID-run file (.rush/p610fail/raw-growmix-r0-mi-1.json, run
50568494291; sys/mi print the same lines because the gate in
`enabled.rs:750-762` is feature-only, not arm-only), then exactly one final
JSON record. The record is a synthetic value-substitution of the REAL
record schema of that VOID run — keys are the real template, numeric
fields are deterministic synthetic placeholders, lean records get a valid
`p610_stack` oracle object. PROVENANCE: schema template from a run declared
VOID before any measurement; nothing here is data, evidence or a
measurement.

Everything runs in a sandbox directory OUTSIDE the repo (system temp);
`env -i` hygiene is proven by the stub dumping its environment variable
names. After the collection block: the REAL `p610_slot_tools.py validate`
and `reduce` must exit 0 on the collected sandbox directory, identity
(files addressed by basename, `load_identity`) must pass, the order.txt
lines must match `order_line(i)` exactly, and the real VOID-run record must
be accepted by `parse_raw`/`load_records` (schema acceptance of every real
field). Fail-closed negatives: a malformed preamble line, a second JSON
line, a tampered journal.

Usage:  python -B -I docs/perf/p610/p610_slot_shell_emul.py   (or via
        `p610_slot_tools.py --emul`). Optional env P610_EMUL_KEEP=1 keeps
        the sandbox. No cargo, no network, no repo writes.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
YML = os.path.join(HERE, 'p610_slot.yml')
TOOLS = os.path.join(HERE, 'p610_slot_tools.py')
sys.path.insert(0, HERE)
import p610_slot_tools as tools  # noqa: E402

SCENARIOS = ('growmix', 'regrow', 'large', 'wild', 'phase', 'grow1k')
COMPS = ('mi', 'sys')
ARMS = ('sefer', 'sefer_lean_pool', 'sefer_lean_large')
N_RECORDS = 7 * 2 * 3 * 4 * len(SCENARIOS)

# The RESULT preamble lines, verbatim shape of the real VOID-run raw file
# (.rush/p610fail/raw-growmix-r0-mi-1.json, run 50568494291; provenance
# banner: schema only, VOID run, not data).
PREAMBLE = [
    'RESULT run_seg_reserved_delta=291',
    'RESULT run_seg_released_delta=0',
    'RESULT sefer_large_cache_used_delta=0',
    'RESULT p381_large_cache_hits_delta=0',
    'RESULT small_payload_decommit_wrapper_attempts_delta=0',
    'RESULT thp_advised_bytes_delta=0',
    'RESULT elapsed_ns=204602361',
    'RESULT pool_req=1024',
    'RESULT pool_res=0',
    'RESULT p222_reuse_delta=0',
    'RESULT p222_pool_req=4',
    'RESULT p222_pool_res=4',
    'RESULT p222_adaptive_ceiling_req=32',
    'RESULT p222_adaptive_ceiling_resolved=32',
    'RESULT p222_pool_after_partial_shrink=0',
    'RESULT p222_post_shrink_rss_kib=0',
    'RESULT seg_reserved=291',
    'RESULT seg_released=0',
    'RESULT p222_seg_reserved_delta=291',
    'RESULT p222_seg_released_delta=0',
    'RESULT user_ms=140',
    'RESULT kernel_ms=60',
    'RESULT faults=9532',
]
assert all(tools.RAW_PREAMBLE.match(l) for l in PREAMBLE)

# Real record schema template: the LAST line of the same VOID-run raw file.
# Key structure is the real judge record; numeric values are overwritten by
# the stub with deterministic synthetic placeholders before emission.
TEMPLATE = ('{"scenario":"growmix","arm":"sefer","seed":1,"scale":1,"ops":2920386,'
            '"ns_per_op":69.735,"peak_rss":1286606848,"end_rss":1263267840,'
            '"checksum":1224398386,"smaps_errors":0,"sampling_ns":948043,'
            '"ns_per_op_raw":70.060,"seg_reserved":291,"seg_released":0,'
            '"config_conflicts":0,"pool_req":1024,"pool_res":0,"thp_req":null,'
            '"thp_res":null,"thp_hinted":0,"thp_req_applies":false,'
            '"p222_pool_req":4,"p222_pool_res":4,"p222_adaptive_ceiling_req":32,'
            '"p222_adaptive_ceiling_resolved":32,"anon_huge_peak":1249902592,'
            '"anon_huge_end":1249902592,"realloc_counters":{"realloc_calls":0,'
            '"realloc_inplace":0,"realloc_move_dest_small":0,'
            '"realloc_move_dest_large_realloc_move":0,'
            '"realloc_move_dest_large_alloc":0,"realloc_move_bytes":0,'
            '"realloc_move_origin_realloc_move":0,"realloc_move_origin_alloc":0,'
            '"realloc_advice_attempts":null,"realloc_advice_applicable":false,'
            '"realloc_wall_ns":204602361,"realloc_counter_scope":'
            '"process_wide_delta_window_timer_start_to_stop"},'
            '"slow_path_counters":{"slow_find_segment_calls":91272,'
            '"slow_cursor_hits":0,"slow_cursor_misses":0,'
            '"slow_cursor_hit_alloc_completed":0,'
            '"slow_cursor_hit_refill_completed":0,'
            '"slow_cursor_hit_followed_by_discovery":0,'
            '"slow_cursor_miss_then_discovery_scalar":0,'
            '"slow_cursor_miss_then_discovery_magazine":0,'
            '"slow_cursor_miss_short_refill":0,'
            '"slow_cursor_miss_scalar_error_propagated":0,'
            '"slow_no_cursor_then_discovery_scalar":0,'
            '"slow_no_cursor_then_discovery_magazine":91272,'
            '"slow_find_impl_forced_rescue_calls":0,"slow_counter_scope":'
            '"process_wide_delta_window_timer_start_to_stop"},'
            '"binary_mode":"feature_off","carve_first_requested":null,'
            '"carve_first_resolved":null,"carve_first_readback_scope":'
            '"not_applicable_binary_or_arm","compact_prefix":{"binary_mode":'
            '"compact-on","feature_enabled":true,"effective_compact":true,'
            '"payload_start_bytes":8192,"expected_payload_start_bytes":8192,'
            '"state_byte_region_bytes":0,"seg_reserved_at_fill":291,'
            '"thp":{"after_segments":1,"hinted_small_segments":290,'
            '"applies":true}},"user_ms":140,"kernel_ms":60,"faults":9532,'
            '"lane_second_chance":1364896,"tier1_hits":1369897,'
            '"tier1_misses":90296,"canonical_calls":1450560,'
            '"canonical_memo_misses":1445486,"canonical_own_cache_misses":1278313,'
            '"hash_find_fallback":88980,"hash_find_bank_probe":1189333,'
            '"bank_find_calls":2578323,"bank_find_hits":2399047,'
            '"bank_chance":1300010,"refill_events":91272,"discovery_scans":0,'
            '"flush_canonical_calls":1450560,"flush_memo_misses":1445486,'
            '"flush_own_cache_misses":1278313,"flush_bank_probe_calls":1278313,'
            '"flush_bank_probe_hits":1189333,"flush_hash_find_bank_probe":1189333,'
            '"flush_hash_find_fallback":88980,"canonical_bank_diag_scope":'
            '"per_thread_per_run_window","refill_discovery_scope":'
            '"process_wide_since_process_start","p222_seg_reserved_delta":291,'
            '"p222_seg_released_delta":0,"p222_reuse_delta":0,'
            '"p222_pool_after_partial_shrink":0,"p222_post_shrink_rss_kib":0,'
            '"run_seg_reserved_delta":291,"run_seg_released_delta":0,'
            '"sefer_large_cache_used_pre":0,"sefer_large_cache_used_post":0,'
            '"sefer_large_cache_used_delta":0,"p381_large_cache_hits_pre":0,'
            '"p381_large_cache_hits_delta":0,'
            '"small_payload_decommit_wrapper_attempts_delta":0,'
            '"thp_advised_bytes_delta":0,"large_cache_config":{'
            '"raw_requested_budget_bytes":null,"raw_requested_headroom_bytes":null,'
            '"expected_decay_rate_bp":1000,"expected_decay_interval_ms":1000,'
            '"fixed_reuse_factor":2,"saved_budget_bytes":268435456,'
            '"effective_budget_bytes":null,"resolved_headroom_bytes":268435456,'
            '"resolved_decay_rate_bp":1000,"resolved_decay_interval_ms":1000,'
            '"resolved_reuse_factor":2,"slots":{"active_extension":null,'
            '"total":8},"cached_used_bytes":0,"config_conflicts_delta":0}}')

# ---------------------------------------------------------------- yml block
def collection_block(yml_path):
    lines = open(yml_path, encoding='utf-8').read().splitlines()
    hit = None
    for i, ln in enumerate(lines):
        if ln.startswith('      - name: Serial collection and raw records'):
            hit = i
            break
    assert hit is not None, 'yml: collection step not found'
    j = hit
    while 'run: |' not in lines[j]:
        j += 1
    body = []
    for ln in lines[j + 1:]:
        if ln.strip() and not ln.startswith(' ' * 10):
            break
        body.append(ln[10:] if len(ln) > 10 else '')
    while body and not body[-1].strip():
        body.pop()
    return body


def static_checks(block):
    text = '\n'.join(block)
    assert 'env -i PATH="$PATH" HOME="$HOME"' in text, 'env -i launch missing'
    assert not re.search(r'^(export )?(WJ_|G1_)', text, re.M), \
        'forbidden judge env var in block'
    assert 'scenarios=(growmix regrow large wild phase grow1k)' in text
    assert 'if (( round % 2 == 0 )); then comps=(mi sys); ' \
        'else comps=(sys mi); fi' in text
    assert 'arms=(sefer sefer_lean_pool sefer_lean_large)' in text
    assert 'p610_slot_tools.py absorb --raw "$raw"' in text, \
        'collection block must parse raw files via p610_slot_tools.py absorb'
    assert 'test "$(wc -l < "$out/journal.jsonl")" -eq 1008' in text
    assert re.search(r'test "\$\(wc -l < "\$raw"\)" -eq 1', text) is None, \
        'old one-line raw check still present'
    assert re.search(r'text\.count\("\\n"\)==1', text) is None, \
        'old whole-file JSON check still present'
    print('PASS yml static checks: env -i, no WJ_/G1_, frozen grid, absorb '
          'call, 1008 check, no one-line raw check')


# ------------------------------------------------------------------- stub
STUB = r'''
import json, os, sys, zlib
scenario, arm = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
outdir = os.path.dirname(here)
with open(os.path.join(here, "stub_template.json"), encoding="utf-8") as f:
    rec = json.load(f)
with open(os.path.join(outdir, "p610", "stub_env_names.txt"), "a",
          encoding="utf-8", newline="\n") as f:
    f.write(",".join(sorted(os.environ.keys())) + "\n")
bad = os.path.join(outdir, "p610", "emul_bad.txt")
mode = ""
if os.path.isfile(bad):
    mode = open(bad, encoding="utf-8").read().strip()
if mode == "preamble":
    sys.stdout.write("RESULT broken value here\n")
for l in open(os.path.join(here, "stub_preamble.txt"), encoding="utf-8"):
    sys.stdout.write(l)
rec["scenario"] = scenario
rec["arm"] = arm
rec["ops"] = 64000 + len(scenario)
rec["checksum"] = 448000 + zlib.crc32(scenario.encode())
rec["ns_per_op"] = round(90.0 + zlib.crc32((scenario + arm).encode())
                         % 300 / 10.0, 3)
rec["peak_rss"] = 1000000000 + zlib.crc32((scenario + arm).encode()) % 500000000
if arm == "sefer_lean_pool":
    rec["p610_stack"] = {"arm": arm, "config_conflicts_delta": 0,
        "requested": {"pool_segments": 4, "pool_byte_cap_bytes": 16777216,
                      "adaptive_pool_segments": 4,
                      "adaptive_pool_byte_cap_bytes": 16777216},
        "resolved": {"pool_cap_segments": 4,
                     "adaptive_pool_ceiling_segments": 4},
        "small_pool_reuses_delta": 11, "seg_reserved_delta": 291,
        "seg_released_delta": 0}
elif arm == "sefer_lean_large":
    hits = 7 if scenario in ("large", "wild") else 0
    rec["p610_stack"] = {"arm": arm, "config_conflicts_delta": 0,
        "requested": {"budget_bytes": 67108864, "headroom_bytes": 67108864},
        "resolved": {"saved_budget_bytes": 67108864,
                     "headroom_bytes": 67108864},
        "p381_large_cache_hits_delta": hits, "seg_reserved_delta": 291,
        "seg_released_delta": 0}
line = json.dumps(rec, separators=(",", ":"), allow_nan=False)
if mode == "twojson":
    sys.stdout.write(line + "\n")
sys.stdout.write(line + "\n")
'''


def write_sandbox(root):
    repo = os.path.join(root, 'repo')
    os.makedirs(os.path.join(repo, 'docs', 'perf', 'p610'))
    shutil.copyfile(TOOLS, os.path.join(repo, 'docs', 'perf', 'p610',
                                        'p610_slot_tools.py'))
    os.makedirs(os.path.join(repo, 'docs', 'perf', 'p608'))
    shutil.copyfile(os.path.join(REPO, 'docs', 'perf', 'p608',
                                 'p608_slot_tools.py'),
                    os.path.join(repo, 'docs', 'perf', 'p608',
                                 'p608_slot_tools.py'))
    out = os.path.join(repo, 'target', 'p610')
    os.makedirs(out)
    hx40 = 'a' * 40
    hx64 = 'b' * 64
    def put(name, text):
        with open(os.path.join(out, name), 'w', encoding='utf-8',
                  newline='\n') as f:
            f.write(text)
    put('features.txt', tools.FEATURES + '\n')
    put('cargo-production-line.txt',
        'production = ["alloc-global", "alloc-xthread", "alloc-decommit", '
        '"fastbin", "alloc-segment-directory", "primordial-lazy-commit", '
        '"large-cache-adaptive", "small-pool-adaptive", '
        '"compact-segment-prefix"]\n')
    put('commit.txt', hx40 + '\n')
    put('tree.txt', hx40 + '\n')
    put('cargo-lock.sha256', hx64 + '  Cargo.lock\n')
    # full build path, Linux-style, to exercise the basename comparison
    put('binary.sha256', hx64 + '  target/release/examples/g1_wild_judge\n')
    with open(os.path.join(out, 'stub_preamble.txt'), 'w', encoding='utf-8',
              newline='\n') as f:
        f.write(''.join(l + '\n' for l in PREAMBLE))
    with open(os.path.join(out, 'stub_template.json'), 'w', encoding='utf-8',
              newline='\n') as f:
        f.write(TEMPLATE + '\n')
    with open(os.path.join(out, 'stub.py'), 'w', encoding='utf-8',
              newline='\n') as f:
        f.write(STUB)
    return repo, out


def write_shims(root, repo, out):
    py = sys.executable.replace('\\', '/')
    bin_ = os.path.join(root, 'bin')
    os.makedirs(bin_)
    shim = os.path.join(bin_, 'python3')
    with open(shim, 'w', encoding='utf-8', newline='\n') as f:
        f.write('#!/bin/sh\nexec "%s" "$@"\n' % py)
    judge = os.path.join(out, 'g1_wild_judge')
    stubpy = os.path.join(out, 'stub.py').replace('\\', '/')
    with open(judge, 'w', encoding='utf-8', newline='\n') as f:
        f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (py, stubpy))
    os.chmod(shim, 0o755)
    os.chmod(judge, 0o755)
    return bin_


def run_block(block, repo, bin_, home):
    script = os.path.join(repo, 'emul_block.sh')
    with open(script, 'w', encoding='utf-8', newline='\n') as f:
        f.write('set -euo pipefail\nexport PATH="%s:$PATH"\nexport HOME="%s"\ncd "%s"\n%s\n'
                % (_msys(bin_), _msys(home), repo.replace('\\', '/'),
                   '\n'.join(block)))
    p = subprocess.run([_bash(), os.path.abspath(script)],
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=3600)
    return p


def _msys(path):
    # msys PATH form (C:/x -> /c/x); command lookup in Git-bash needs it.
    path = os.path.abspath(path).replace('\\', '/')
    if len(path) > 2 and path[1] == ':':
        return '/' + path[0].lower() + path[2:]
    return path


def _bash():
    # A real bash. On Windows the naive PATH lookup can land on the WSL
    # bash (System32), which cannot run the msys-flavoured block, so prefer
    # Git-for-Windows bash explicitly; on Linux plain `bash` is used.
    cand = os.environ.get('P610_EMUL_BASH')
    cands = [cand] if cand else []
    for sub in (r'Git\usr\bin\bash.exe', r'Git\bin\bash.exe'):
        cands.append(os.path.join(os.environ.get('ProgramFiles', ''), sub))
    cands.append('bash')
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return shutil.which(c) or c
    raise AssertionError('no bash found for the emulator')


def check_grid(repo, out):
    journal = open(os.path.join(out, 'journal.jsonl'), encoding='utf-8',
                   newline='\n').read().splitlines()
    order = open(os.path.join(out, 'order.txt'), encoding='utf-8',
                 newline='\n').read().splitlines()
    assert len(journal) == N_RECORDS, (len(journal), N_RECORDS)
    assert len(order) == N_RECORDS
    for i, ln in enumerate(order):
        assert ln == tools.order_line(i), (i, ln, tools.order_line(i))
    rows = tools.load_records(journal, order)
    assert len(rows) == N_RECORDS
    print('PASS grid: %d records, order.txt matches order_line() per '
          'round+comparator group, journal schema/oracles valid' % N_RECORDS)


def check_env(out):
    path = os.path.join(out, 'stub_env_names.txt')
    lines = open(path, encoding='utf-8', newline='\n').read().splitlines()
    assert len(lines) == N_RECORDS, len(lines)
    for ln in lines:
        for name in ln.split(','):
            assert not name.startswith(('WJ_', 'G1_')), name
    print('PASS env -i hygiene: %d launches, no WJ_*/G1_* variable reached '
          'the judge' % N_RECORDS)


def run_tools(mode, repo, out):
    p = subprocess.run(
        [sys.executable, '-B', '-I',
         os.path.join(repo, 'docs', 'perf', 'p610', 'p610_slot_tools.py'),
         mode, '--dir', out],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        cwd=repo, timeout=600)
    return p


def negative(block, repo, out, bin_, home, mode, why):
    with open(os.path.join(out, 'emul_bad.txt'), 'w', encoding='utf-8',
              newline='\n') as f:
        f.write(mode + '\n')
    try:
        p = run_block(block, repo, bin_, home)
        assert p.returncode != 0, why + ': collection block accepted bad raw'
    finally:
        os.remove(os.path.join(out, 'emul_bad.txt'))
    print('PASS negative (%s): collection block failed closed' % why)


def stub_stack(arm, scenario):
    if arm == 'sefer_lean_pool':
        return {'arm': arm, 'config_conflicts_delta': 0,
                'requested': {'pool_segments': 4,
                              'pool_byte_cap_bytes': 16777216,
                              'adaptive_pool_segments': 4,
                              'adaptive_pool_byte_cap_bytes': 16777216},
                'resolved': {'pool_cap_segments': 4,
                             'adaptive_pool_ceiling_segments': 4},
                'small_pool_reuses_delta': 11, 'seg_reserved_delta': 291,
                'seg_released_delta': 0}
    hits = 7 if scenario in ('large', 'wild') else 0
    return {'arm': arm, 'config_conflicts_delta': 0,
            'requested': {'budget_bytes': 67108864,
                          'headroom_bytes': 67108864},
            'resolved': {'saved_budget_bytes': 67108864,
                         'headroom_bytes': 67108864},
            'p381_large_cache_hits_delta': hits, 'seg_reserved_delta': 291,
            'seg_released_delta': 0}


def real_record_acceptance(out):
    """The real VOID-run record must be accepted: parse_raw over the REAL
    raw file shape and load_records over a synthetic 1008-record journal
    whose sefer records ARE the real record (+ round/block/position)."""
    src = os.path.join(REPO, '.rush', 'p610fail', 'raw-growmix-r0-mi-1.json')
    if not os.path.isfile(src):
        print('SKIP real-record acceptance: .rush/p610fail raw file absent')
        return
    with open(src, encoding='utf-8', newline='') as f:
        real = tools.parse_raw(f.read())
    assert real['scenario'] == 'growmix' and real['arm'] == 'sefer'
    rows = []
    for i in range(N_RECORDS):
        rd, comp, block_arm, pos = tools.grid_position(i)
        r = dict(real)
        # keep every real field; only the grid identity keys and (on lean
        # cells) the p610_stack oracle are per-cell, as the judge emits them
        r['scenario'] = tools.SCENARIOS[i // tools.RECORDS_PER_SCENARIO]
        r['arm'] = block_arm if pos in (1, 4) else comp
        r['round'], r['block'], r['position'] = rd, comp, pos
        if r['arm'] in tools.LEAN_ARMS:
            r['p610_stack'] = stub_stack(r['arm'], r['scenario'])
        rows.append(json.dumps(r, separators=(',', ':')))
    got = tools.load_records(rows, [tools.order_line(i)
                                    for i in range(N_RECORDS)])
    assert len(got) == N_RECORDS
    print('PASS real-record acceptance: every field of the real VOID-run '
          'record (mechanism counters, compact_prefix, large_cache_config, '
          'thp_*) accepted by parse_raw + load_records for all 1008 cells')


def emul():
    block = collection_block(YML)
    static_checks(block)
    root = tempfile.mkdtemp(prefix='p610_emul_')
    try:
        repo, out = write_sandbox(root)
        bin_ = write_shims(root, repo, out)
        home = os.path.join(root, 'home')
        os.makedirs(home)
        p = run_block(block, repo, bin_, home)
        assert p.returncode == 0, ('collection block failed: rc=%d\n%s\n%s'
                                   % (p.returncode, p.stdout[-2000:],
                                      p.stderr[-4000:]))
        print('PASS collection block: rc=0 over the full 1008-record serial grid')
        check_grid(repo, out)
        check_env(out)
        v = run_tools('validate', repo, out)
        assert v.returncode == 0, v.stdout + v.stderr
        print('PASS validate: ' + v.stdout.splitlines()[0])
        r = run_tools('reduce', repo, out)
        assert r.returncode == 0, r.stdout + r.stderr
        assert '| scenario |' in r.stdout and 'outcome' in r.stdout
        print('PASS reduce: table + outcome letters rendered on the '
              'synthetic journal')
        ident = tools.load_identity(pathlib.Path(out))
        assert ident['features'] == tools.FEATURES
        print('PASS identity: load_identity passes on the synthetic '
              'basename-addressed file set')
        real_record_acceptance(out)
        negative(block, repo, out, bin_, home, 'preamble',
                 'malformed RESULT preamble line')
        negative(block, repo, out, bin_, home, 'twojson',
                 'two JSON lines')
        # tampered journal must fail validate (regenerate the good journal
        # first: the negative runs clobbered the sandbox state)
        p = run_block(block, repo, bin_, home)
        assert p.returncode == 0
        jl = os.path.join(out, 'journal.jsonl')
        lines = open(jl, encoding='utf-8', newline='\n').read().splitlines()
        lines[0], lines[1] = lines[1], lines[0]
        with open(jl, 'w', encoding='utf-8', newline='\n') as f:
            f.write(''.join(l + '\n' for l in lines))
        t = run_tools('validate', repo, out)
        assert t.returncode != 0, 'validate accepted a tampered journal'
        print('PASS negative (tampered journal): validate failed closed')
        print('P610 collection emulator OK')
        return 0
    finally:
        if os.environ.get('P610_EMUL_KEEP') != '1':
            shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(emul())
