#!/usr/bin/env python3
"""P619 slot collection-step emulator (task #538).

Runs the REAL `run: |` shell blocks of `p619_slot.yml` (the serial
collection block AND the diagnostic-repeat block, extracted from the yml
text, never retyped) under a real bash against a synthetic, cargo-free
STUB judge, so the whole serial grid - 6 scenarios x 7 rounds x 2
comparators x 4 ABBA arm blocks x 4 records = 1344 clean raw files/journal
records/order lines PLUS 6 scenarios x 4 arms x 5 repeats = 120 diagnostic
records - is exercised end to end WITHOUT any Rust toolchain, following
the P606/P610/P613 slot-shell-emulator pattern. The stub judge emits, for
EVERY arm, the RESULT preamble shape of the real judge build (result_lines.rs
prints the same lines for every arm; the gate is feature-only), then
exactly one final JSON record with a valid `p619_stack` oracle on every
sefer-family record. Everything runs in a sandbox directory OUTSIDE the
repo (system temp); `env -i` hygiene is proven by the stub dumping its
environment variable names. After the collection blocks: the REAL
`p619_slot_tools.py validate` and `reduce` must exit 0, identity must
pass, order.txt must match `order_line(i)` exactly and diag_order.txt must
match `diag_order_line(i)` exactly. Fail-closed negatives: a malformed
preamble line, a second JSON line, a tampered journal.

Usage:  python -B -I docs/perf/p619/p619_slot_shell_emul.py   (or via
        `p619_slot_tools.py --emul`). Optional env P619_EMUL_KEEP=1 keeps
        the sandbox. No cargo, no network, no repo writes.
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
YML = os.path.join(HERE, 'p619_slot.yml')
TOOLS = os.path.join(HERE, 'p619_slot_tools.py')
sys.path.insert(0, HERE)
import p619_slot_tools as tools  # noqa: E402

SCENARIOS = tools.SCENARIOS
ARMS = tools.SEFER_ARMS
N_RECORDS = tools.N_RECORDS
N_DIAG = tools.N_DIAG

# The RESULT preamble lines: the exact line set result_lines.rs prints
# (shape of the real VOID-run raw file of P610; the gate is feature-only,
# so EVERY arm prints these before its JSON record).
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


def yml_block(yml_path, step_name):
    """Extract the `run: |` shell body of one yml step verbatim."""
    lines = open(yml_path, encoding='utf-8').read().splitlines()
    hit = None
    for i, ln in enumerate(lines):
        if ln.startswith('      - name: ' + step_name):
            hit = i
            break
    assert hit is not None, 'yml: step not found: ' + step_name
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


def static_checks(clean, diag):
    text = '\n'.join(clean)
    assert 'env -i PATH="$PATH" HOME="$HOME"' in text, 'env -i launch missing'
    assert not re.search(r'^(export )?(WJ_|G1_)', text, re.M), \
        'forbidden judge env var in clean block'
    assert 'scenarios=(growmix regrow large wild phase grow1k)' in text
    assert 'if (( round % 2 == 0 )); then comps=(mi sys); ' \
        'else comps=(sys mi); fi' in text
    assert 'arms=(sefer sefer_control sefer_decommit_on sefer_cache_off)' in text
    assert 'p619_slot_tools.py absorb --raw "$raw"' in text, \
        'collection block must parse raw files via p619_slot_tools.py absorb'
    assert 'test "$(wc -l < "$out/journal.jsonl")" -eq 1344' in text
    assert 'pos=$(( (index - 1) % 4 + 1 ))' in text
    dtext = '\n'.join(diag)
    assert 'env -i PATH="$PATH" HOME="$HOME"' in dtext
    assert not re.search(r'^(export )?(WJ_|G1_)', dtext, re.M), \
        'forbidden judge env var in diag block'
    assert 'for rep in 1 2 3 4 5' in dtext
    assert 'test "$(wc -l < "$out/diag.jsonl")" -eq 120' in dtext
    assert 'p619_slot_tools.py absorb --raw "$raw" --round "$rep" ' \
        '--block diag --position 0' in dtext
    print('PASS yml static checks: env -i, no WJ_/G1_, frozen grid '
          '(1344 clean + 120 diag), absorb calls, block-local positions')


STUB = r"""
import json, os, sys, zlib
scenario, arm, seed, scale = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
here = os.path.dirname(os.path.abspath(__file__))
outdir = os.path.dirname(here)
with open(os.path.join(here, 'stub_template.json'), encoding='utf-8') as f:
    rec = json.load(f)
with open(os.path.join(outdir, 'p619', 'stub_env_names.txt'), 'a',
          encoding='utf-8', newline='\n') as f:
    f.write(','.join(sorted(os.environ.keys())) + '\n')
bad = os.path.join(outdir, 'p619', 'emul_bad.txt')
mode = ''
if os.path.isfile(bad):
    mode = open(bad, encoding='utf-8').read().strip()
if mode == 'preamble':
    sys.stdout.write('RESULT broken value here\n')
for l in open(os.path.join(here, 'stub_preamble.txt'), encoding='utf-8'):
    sys.stdout.write(l)
rec['scenario'] = scenario
rec['arm'] = arm
rec['seed'] = seed
rec['scale'] = scale
rec['ops'] = 64000 + len(scenario)
rec['checksum'] = 448000 + zlib.crc32(scenario.encode())
rec['ns_per_op'] = round(90.0 + zlib.crc32(scenario.encode()) % 300 / 10.0, 3)
rec['peak_rss'] = 1000000000 + zlib.crc32(scenario.encode()) % 500000000
if arm in ('sefer', 'sefer_control', 'sefer_decommit_on', 'sefer_cache_off'):
    canonical = 'sefer' if arm == 'sefer_control' else arm
    on = arm == 'sefer_decommit_on'
    large_scen = scenario in ('large', 'wild', 'phase')
    rec['p619_stack'] = {
        'arm': canonical,
        'requested': {'decommit_cached_payload': on},
        'resolved': {'decommit_cached_payload': on,
                     'saved_budget_bytes': 268435456,
                     'headroom_bytes': 268435456,
                     'cached_used_bytes': 0 if arm == 'sefer_cache_off' else 134217728},
        'decommit_platform_reclaims_and_zeroes': True,
        'config_conflicts_delta': 0,
        'large_payload_decommits_delta': (7 if (on and large_scen) else 0),
        'p381_large_cache_hits_delta': (5 if (large_scen and arm != 'sefer_cache_off') else 0),
        'seg_reserved_delta': 291,
        'seg_released_delta': 5,
    }
line = json.dumps(rec, separators=(',', ':'), allow_nan=False)
if mode == 'twojson':
    sys.stdout.write(line + '\n')
sys.stdout.write(line + '\n')
"""

TEMPLATE = ('{"scenario":"growmix","arm":"sefer","seed":1,"scale":1,"ops":2920386,'
            '"ns_per_op":69.735,"peak_rss":1286606848,"end_rss":1263267840,'
            '"checksum":1224398386,"smaps_errors":0,"sampling_ns":948043,'
            '"ns_per_op_raw":70.060,"compact_prefix":{"binary_mode":'
            '"compact-on","feature_enabled":true,"effective_compact":true,'
            '"payload_start_bytes":8192,"expected_payload_start_bytes":8192}}')


def write_sandbox(root):
    repo = os.path.join(root, 'repo')
    p619 = os.path.join(repo, 'docs', 'perf', 'p619')
    os.makedirs(p619)
    shutil.copyfile(TOOLS, os.path.join(p619, 'p619_slot_tools.py'))
    for pkg, name in (('p613', 'p613_slot_tools.py'),
                      ('p610', 'p610_slot_tools.py'),
                      ('p608', 'p608_slot_tools.py')):
        os.makedirs(os.path.join(repo, 'docs', 'perf', pkg))
        shutil.copyfile(os.path.join(REPO, 'docs', 'perf', pkg, name),
                        os.path.join(repo, 'docs', 'perf', pkg, name))
    out = os.path.join(repo, 'target', 'p619')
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


def _msys(path):
    path = os.path.abspath(path).replace('\\', '/')
    if len(path) > 2 and path[1] == ':':
        return '/' + path[0].lower() + path[2:]
    return path


def _bash():
    cand = os.environ.get('P619_EMUL_BASH')
    cands = [cand] if cand else []
    for sub in (r'Git\usr\bin\bash.exe', r'Git\bin\bash.exe'):
        cands.append(os.path.join(os.environ.get('ProgramFiles', ''), sub))
    cands.append('bash')
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return shutil.which(c) or c
    raise AssertionError('no bash found for the emulator')


def run_block(block, repo, bin_, home, tag):
    script = os.path.join(repo, 'emul_block_%s.sh' % tag)
    with open(script, 'w', encoding='utf-8', newline='\n') as f:
        f.write('set -euo pipefail\nexport PATH="%s:$PATH"\nexport HOME="%s"\n'
                'export SEED=1\ncd "%s"\n%s\n'
                % (_msys(bin_), _msys(home), repo.replace('\\', '/'),
                   '\n'.join(block)))
    return subprocess.run([_bash(), os.path.abspath(script)],
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=3600)


def check_grid(out):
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
    djournal = open(os.path.join(out, 'diag.jsonl'), encoding='utf-8',
                    newline='\n').read().splitlines()
    dorder = open(os.path.join(out, 'diag_order.txt'), encoding='utf-8',
                  newline='\n').read().splitlines()
    assert len(djournal) == N_DIAG, (len(djournal), N_DIAG)
    for i, ln in enumerate(dorder):
        assert ln == tools.diag_order_line(i), (i, ln, tools.diag_order_line(i))
    dows = tools.load_diag_records(djournal, dorder, rows)
    assert len(dows) == N_DIAG
    print('PASS grid: %d clean + %d diag records, order/diag_order match '
          'the frozen line functions, journal schema/oracles valid'
          % (N_RECORDS, N_DIAG))


def check_env(out):
    path = os.path.join(out, 'stub_env_names.txt')
    lines = open(path, encoding='utf-8', newline='\n').read().splitlines()
    assert len(lines) == N_RECORDS + N_DIAG, len(lines)
    for ln in lines:
        for name in ln.split(','):
            assert not name.startswith(('WJ_', 'G1_')), name
    print('PASS env -i hygiene: %d launches, no WJ_*/G1_* variable reached '
          'the judge' % (N_RECORDS + N_DIAG))


def run_tools(mode, repo, out):
    return subprocess.run(
        [sys.executable, '-B', '-I',
         os.path.join(repo, 'docs', 'perf', 'p619', 'p619_slot_tools.py'),
         mode, '--dir', out],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        cwd=repo, timeout=600)


def negative(clean_block, repo, bin_, home, out, mode, why):
    with open(os.path.join(out, 'emul_bad.txt'), 'w', encoding='utf-8',
              newline='\n') as f:
        f.write(mode + '\n')
    try:
        p = run_block(clean_block, repo, bin_, home, 'neg_' + mode)
        assert p.returncode != 0, why + ': collection block accepted bad raw'
    finally:
        os.remove(os.path.join(out, 'emul_bad.txt'))
    print('PASS negative (%s): collection block failed closed' % why)


def emul():
    clean_block = yml_block(YML, 'Serial collection and raw records')
    diag_block = yml_block(YML, 'Diagnostic repeats')
    static_checks(clean_block, diag_block)
    root = tempfile.mkdtemp(prefix='p619_emul_')
    try:
        repo, out = write_sandbox(root)
        bin_ = write_shims(root, repo, out)
        home = os.path.join(root, 'home')
        os.makedirs(home)
        p = run_block(clean_block, repo, bin_, home, 'clean')
        assert p.returncode == 0, ('clean block failed: rc=%d\n%s\n%s'
                                   % (p.returncode, p.stdout[-2000:],
                                      p.stderr[-4000:]))
        print('PASS collection block: rc=0 over the full %d-record serial grid'
              % N_RECORDS)
        p = run_block(diag_block, repo, bin_, home, 'diag')
        assert p.returncode == 0, ('diag block failed: rc=%d\n%s\n%s'
                                   % (p.returncode, p.stdout[-2000:],
                                      p.stderr[-4000:]))
        print('PASS diagnostic block: rc=0 over the %d diagnostic repeats' % N_DIAG)
        check_grid(out)
        check_env(out)
        v = run_tools('validate', repo, out)
        assert v.returncode == 0, v.stdout + v.stderr
        print('PASS validate: ' + v.stdout.splitlines()[0])
        r = run_tools('reduce', repo, out)
        assert r.returncode == 0, r.stdout + r.stderr
        assert '| scenario |' in r.stdout and 'outcome (design SS3.4)' in r.stdout
        print('PASS reduce: table + outcome letter rendered on the synthetic journal')
        ident = tools.load_identity(pathlib.Path(out))
        assert ident['features'] == tools.FEATURES
        print('PASS identity: load_identity passes on the synthetic '
              'basename-addressed file set')
        # tampered journal must fail validate (restore afterwards)
        jl = os.path.join(out, 'journal.jsonl')
        saved = open(jl, 'rb').read()
        lines = saved.decode('utf-8').splitlines()
        lines[0], lines[1] = lines[1], lines[0]
        with open(jl, 'w', encoding='utf-8', newline='\n') as f:
            f.write(''.join(l + '\n' for l in lines))
        t = run_tools('validate', repo, out)
        with open(jl, 'wb') as f:
            f.write(saved)
        assert t.returncode != 0, 'validate accepted a tampered journal'
        print('PASS negative (tampered journal): validate failed closed')
        negative(clean_block, repo, bin_, home, out, 'preamble',
                 'malformed RESULT preamble line')
        negative(clean_block, repo, bin_, home, out, 'twojson', 'two JSON lines')
        print('P619 collection emulator OK')
        return 0
    finally:
        if os.environ.get('P619_EMUL_KEEP') != '1':
            shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(emul())
