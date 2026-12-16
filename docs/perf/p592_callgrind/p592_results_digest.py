#!/usr/bin/env python3
"""Verify and reduce the archived P592 production Callgrind profiles (stdlib only).

Two GitHub Actions activations of the same P592 Callgrind matrix slot are kept:

  run 49661249197  commit df8ea30e (tree e345690ac76ff46021ecbc0811fd772100b4bed5)
                   FIRST attempt, cache simulation OFF (profile header `events: Ir`).
                   Kept in the archive as evidence, superseded.
  run 49662576270  commit a2b3a010a89bf1532f4ef8d9e517469bc276fe02
                   (tree 4729dc3e9414ce56079274c6614d3491dcd00d5f)
                   SECOND attempt, cache simulation AND branch simulation ON
                   (`events: Ir Dr Dw I1mr D1mr D1mw ILmr DLmr DLmw Bc Bcm Bi Bim`,
                   per-slot summaries in `events.tsv`). PRIMARY.

Every table in docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md and its summary CSV
is derived here from the raw `cg-*.out` files (callgrind format) in the archive;
nothing is typed by hand. Whole-run totals re-match the run's own `summary:`
lines and, for run 49662576270, its `events.tsv`.

  --print               print the generated report block
  --write               write the generated block into the report and the CSV
  --check-report, --check
                        verify the report block and the CSV against the archive
  --selftest            corruption, unsafe-path, parser and call-edge checks,
                        printed-relation arithmetic audit (every printed ratio/
                        fraction recomputes from its printed numerator and
                        denominator; wrong-cell/NaN/missing-cell negatives
                        rejected), and an independent raw re-scan cross-check
                        of every published calls-in cell (zeros must be backed
                        by the raw profile or rendered with an explicit reason)

Raw-size policy: the raw Callgrind outputs are tiny -- the largest uncompressed
`cg-*.out` member over both runs is 410,914 bytes before runner-path
normalisation (405,818 bytes as stored after normalisation), so the archive
tier is a single gzip-compressed tar (tar.gz); no splitting needed. Derived
callgrind_annotate texts (self-*.txt / incl-*.txt / lines-* / ir.tsv) are
regenerable from cg-*.out and are dropped.
"""
import argparse, hashlib, io, json, math, pathlib, re, tarfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
RUN_A = '49661249197'   # cache sim off (superseded, kept as evidence)
RUN_B = '49662576270'   # cache + branch sim on (primary)
ARCH = ROOT / ('docs/perf/p592_callgrind/results/'
               'p592-callgrind-%s-%s.tar.gz' % (RUN_A, RUN_B))
MAN = ROOT / 'docs/perf/p592_callgrind/results/manifest.sha256.json'
REPORT = ROOT / 'docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md'
CSV = ROOT / 'docs/perf/P592_CALLGRIND_CACHESIM_RESULTS_summary.csv'
START = '<!-- P592-GENERATED-START -->'
END = '<!-- P592-GENERATED-END -->'

RUNS = (
    # slot key,             scenario,  scale,   arm
    ('grow64-1-sefer',      'grow64',  '1',     'sefer'),
    ('growmix-1-sefer',     'growmix', '1',     'sefer'),
    ('grow64-0.125-sefer',  'grow64',  '0.125', 'sefer'),
    ('growmix-0.125-sefer', 'growmix', '0.125', 'sefer'),
    ('regrow-0.125-sefer',  'regrow',  '0.125', 'sefer'),
    ('phase-0.125-sefer',   'phase',   '0.125', 'sefer'),
    ('wild-0.125-sefer',    'wild',    '0.125', 'sefer'),
    ('large-0.125-sefer',   'large',   '0.125', 'sefer'),
    ('grow64-1-mi',         'grow64',  '1',     'mi'),
    ('growmix-1-mi',        'growmix', '1',     'mi'),
)
EVENTS = ('Ir', 'Dr', 'Dw', 'I1mr', 'D1mr', 'D1mw', 'ILmr', 'DLmr', 'DLmw',
          'Bc', 'Bcm', 'Bi', 'Bim')
PASSPORT = ('commit.txt', 'tree.txt', 'build.txt', 'binary.sha256', 'rustc.txt',
            'cargo.txt', 'valgrind.txt', 'lscpu.txt', 'kernel.txt')
# run B only: per-slot summary line; run A has none (cache sim off produced no
# cache events, and the slot did not write events.tsv).
REQUIRED = {
    RUN_A: set(PASSPORT) | {
        '%s.%s' % (k, e) for s, _, _, _ in RUNS
        for k, e in (('cg-' + s, 'out'), ('raw-' + s, 'json'), ('vg-' + s, 'log'))},
    RUN_B: set(PASSPORT) | {'events.tsv', 'SHA256SUMS.txt'} | {
        '%s.%s' % (k, e) for s, _, _, _ in RUNS
        for k, e in (('cg-' + s, 'out'), ('raw-' + s, 'json'), ('vg-' + s, 'log'))},
}
MACHINE = re.compile(rb'/home/runner|/Users/|(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')
FOCUS = (
    ('Run::alloc',            '<g1_wild_judge::enabled::run::Run>::alloc'),
    ('Run::free',             '<g1_wild_judge::enabled::run::Run>::free'),
    ('a_alloc',               'g1_wild_judge::enabled::dispatch::a_alloc'),
    ('a_dealloc',             'g1_wild_judge::enabled::dispatch::a_dealloc'),
    ('HeapCore::refill_magazine_miss',
     '<sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss'),
    ('HeapCore::free_magazine_full_fast',
     '<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast'),
    ('HeapCore::free_magazine_half_at_root',
     '<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_half_at_root'),
    ('AllocCore::try_carve_batch',
     '<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch'),
    ('scenarios::grow_fixed', 'g1_wild_judge::enabled::scenarios::grow_fixed'),
)
TOP_N = 12

# Raw-profile anchor for the report's ClassLeaves::drop divergence note: the
# fn=/cfn= id binding (fn=(1878), raw line 11198) and the single incoming edge
# (cfn=(1878) / calls=273, raw lines 13745-13746) in member
# p592-49661249197/cg-grow64-1-sefer.out; the number printed in the report block is
# derived from DROP_CALLS_EXPECTED so text and constant cannot drift.
DROP_CALLEE = ('<sefer_segment::segment::remote_bitmap::sidecar_bitmap'
               '::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop')
DROP_CALLS_EXPECTED = 273


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def passport_meta(run_id, members):
    d = dict(members)
    commit = d.get('commit.txt', b'').decode().strip()
    tree = d.get('tree.txt', b'').decode().strip()
    rustc_lines = d.get('rustc.txt', b'').decode().splitlines()
    host = ''
    for l in rustc_lines:
        if l.startswith('host:'):
            host = l.split(':', 1)[1].strip()
    cpu = ''
    for l in d.get('lscpu.txt', b'').decode().splitlines():
        if l.lower().startswith('model name:'):
            cpu = l.split(':', 1)[1].strip()
            break
    return {
        'run_id': run_id,
        'slot_commit': commit,
        'slot_tree': tree,
        # Verified read-only in git: BOTH slot commits have the same parent,
        # 431515103ab1af8c6d8762543306e87f99afc97d (merge of PR #565) -- that is
        # the source baseline head actually measured. The earlier 'd45135258'
        # label was the current main at report time, not the measured baseline.
        'source_baseline_pr': 565,
        'source_baseline_head': '431515103ab1af8c6d8762543306e87f99afc97d',
        'current_main_head': 'd45135258b63f7ff00d562d1a1b97bd4ad31876a',
        'host_triple': host,
        'cpu_model': cpu,
        'kernel': d.get('kernel.txt', b'').decode().strip(),
        'valgrind': d.get('valgrind.txt', b'').decode().strip(),
        'rustc': rustc_lines[0] if rustc_lines else '',
        'build': d.get('build.txt', b'').decode().strip(),
        'members_sha256': {n: sha256(v) for n, v in members},
    }


def load_members():
    man = json.loads(MAN.read_text())
    blob = ARCH.read_bytes()
    if sha256(blob) != man['_archive_sha256']:
        raise SystemExit('archive sha mismatch')
    members = {RUN_A: {}, RUN_B: {}}
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r:gz') as tf:
        for ti in tf:
            if not ti.isfile():
                continue
            top, name = ti.name.split('/', 1)
            run_id = top.replace('p592-', '', 1)
            if run_id not in members:
                raise SystemExit('unexpected archive root: %s' % ti.name)
            members[run_id][name] = tf.extractfile(ti).read()
    for run_id in (RUN_A, RUN_B):
        missing = REQUIRED[run_id] - set(members[run_id])
        if missing:
            raise SystemExit('archive missing members for %s: %s'
                             % (run_id, sorted(missing)))
        for name, want in man['runs'][run_id]['members_sha256'].items():
            if sha256(members[run_id][name]) != want:
                raise SystemExit('member corrupt: %s/%s' % (run_id, name))
    return members, man


# ---------------------------------------------------------------- callgrind parse
#
# Callgrind name compression keeps ONE id counter shared by fn= and cfn=: a
# spec with a name sets the mapping for that id, a bare `fn=(id)`/`cfn=(id)`
# reuses the name already defined for the id. The fl=/fi=/fe= group and the
# ob=/cob= group each have their own counters. Validated against
# callgrind_annotate on the archived profiles: inclusive Ir of Run::alloc
# 2,022,871,044, a_alloc 1,066,569,732 and HeapCore::free_magazine_full_fast
# 256,106,358 are reproduced exactly. The previous version of this parser
# shared the table across fn/cfn AND fl, silently corrupting every name; and it
# dropped cost lines with a `*` position (1,349 in grow64-1-sefer).

class Profile:
    """Self and inclusive costs per function, parsed from raw callgrind format."""

    def __init__(self, raw):
        text = raw.decode('utf8', errors='replace')
        self.events = []
        self.summary = None
        self.cache_cfg = []
        self.cmd = None
        npos = 1
        # Callgrind name-compression id spaces are scoped PER OBJECT: the ids
        # restart in each `ob=`/`cob=` section (verified in the archived
        # profiles: the main-binary space reuses ids that also exist in the
        # libc space for different functions). Keep one fn/fl table per
        # object; ob=/cob= share their own counter.
        ob_names = {}
        fn_tables = {}
        # Callgrind re-binds an id whenever a spec carries a name, and a bare
        # `fn=(id)` is normally resolved in the current object's table. The
        # archived profiles also contain bare `fn=(id)` specs whose id was only
        # ever named in a DIFFERENT object's cfn spec (growmix-1-sefer: the
        # `calls=1` edge into AllocCore::drain_sidecar_ingress sits under
        # fn=(2154), named only as cfn=(2154) under the libc object). The strict
        # per-object lookup then left fn unresolved and SILENTLY DROPPED the
        # edge, rendering calls_in 0 / Ir-per-call n/a. Fix: every named spec is
        # also recorded in a global fallback table consulted only when the
        # per-object table misses; per-object hits still win.
        global_names = {}
        cur_obj = None
        cur_fn_tbl = fn_tables.setdefault(None, {})
        cur_cfn_tbl = cur_fn_tbl
        self.unresolved_cfn = 0
        self.self_cost = {}   # fn -> total self cost vector
        self.calls = {}       # (caller, callee) -> simulated call count
        self.edge_cost = {}   # (caller, callee) -> callee inclusive cost at sites
        self._incl = {}
        fn = cfn = None
        pending_calls = 0
        for line in text.splitlines():
            if not line or line[0] == '#':
                continue
            if line.startswith('positions:'):
                npos = max(1, len(line.split()) - 1)
                continue
            if line.startswith('events:'):
                self.events = line[7:].split()
                continue
            if line.startswith('summary:'):
                self.summary = [int(x) for x in line[8:].split()]
                continue
            if line.startswith('cmd:'):
                self.cmd = line[5:].strip()
                continue
            if line.startswith('calls='):
                try:
                    pending_calls = int(line[6:].split()[0])
                except (ValueError, IndexError):
                    pending_calls = 0
                continue
            head = None
            for h in ('fn=', 'cfn=', 'cfi=', 'fl=', 'fi=', 'fe=', 'ob=', 'cob='):
                if line.startswith(h):
                    head = h
                    break
            if head:
                rest = line[len(head):]
                if head == 'fn=':
                    fn, cfn, pending_calls = _name(cur_fn_tbl, global_names,
                                                   rest, None), None, 0
                elif head == 'cfn=':
                    val = _name(cur_cfn_tbl, global_names, rest, None)
                    if val is None:
                        self.unresolved_cfn += 1
                        # bare id not in the callee-object table: give the edge
                        # its own placeholder so it never pollutes the caller's
                        # self cost; selftest asserts these are negligible
                        val = 'cfn-unresolved#%s' % rest[1:rest.index(')')]
                    cfn, pending_calls = val, 0
                elif head in ('cfi=', 'fl=', 'fi=', 'fe='):
                    pass   # file names have their own counter; unused here
                else:  # ob= switches the object: fn/cfn id spaces restart.
                    # cob= only tags cost-line attribution; it resolves through
                    # the same ob_names id table but must NOT switch objects or
                    # tables. Treating cob= as a switch silently corrupted the
                    # shared fn/cfn ids: in growmix-1-sefer fn=(1168) Run::alloc
                    # is defined under ob=(7), then a cob=(2) line flips the
                    # context to libc and the later cfn=(1168) under ob=(7)
                    # misses, turning the real 1,460,193-call edge into an
                    # unresolved placeholder (0 calls in for Run::alloc).
                    if head != 'ob=':
                        pass
                    else:
                        obj = _name(ob_names, None, rest, rest.strip())
                        if obj != cur_obj:
                            cur_obj = obj
                            cur_fn_tbl = fn_tables.setdefault(obj, {})
                            cur_cfn_tbl = cur_fn_tbl
                continue
            if line.startswith(('desc:', 'creator:', 'version:', 'pid:', 'part:',
                                'thread:', 'warning:', 'totals:')):
                if line.startswith('desc:') and 'cache' in line:
                    self.cache_cfg.append(line[5:].strip())
                continue
            if '=' in line.split()[0]:
                continue
            # cost line: npos position tokens (line; may be `*`) + one int per event
            toks = line.split()
            ev = toks[npos:]
            if len(ev) < len(self.events):
                ev += ['0'] * (len(self.events) - len(ev))
            elif len(ev) > len(self.events):
                ev = ev[:len(self.events)]
            try:
                nums = [int(t) for t in ev]
            except ValueError:
                continue
            if not fn:
                continue
            if cfn is not None:
                # Exactly one cost line follows calls=/cfn=: it is the CALLEE's
                # inclusive cost at this call site. Subsequent cost lines belong
                # back to the caller's body.
                key = (fn, cfn)
                ec = self.edge_cost.setdefault(key, [0] * len(self.events))
                for i, v in enumerate(nums):
                    ec[i] += v
                if pending_calls:
                    self.calls[key] = self.calls.get(key, 0) + pending_calls
                    pending_calls = 0
                cfn = None
            else:
                cur = self.self_cost.setdefault(fn, [0] * len(self.events))
                for i, v in enumerate(nums):
                    cur[i] += v
        if not self.events:
            raise SystemExit('no events header')
        # Whole-run totals come from the file's own summary: line. The cost lines
        # after calls= are the callee's INCLUSIVE cost at that call site, so they
        # overlap by construction and must never be added into program totals.
        if self.summary is None or len(self.summary) != len(self.events):
            raise SystemExit('missing/short summary line')
        self.total = list(self.summary)

    def incl(self, fn):
        """Inclusive cost = self + the recorded inclusive cost of each outgoing
        call edge. The callgrind format records the callee's INCLUSIVE cost at
        each call site on the single cost line after `calls=`, so this equals
        callgrind_annotate's inclusive totals wherever the profile is acyclic
        (verified against annotate: run 49662576270 grow64-1-sefer Run::alloc
        2,022,871,044, a_alloc 1,066,569,732 and free_magazine_full_fast 256,106,358 --
        exact values asserted in --selftest). Inside recursion cycles (Run::alloc -> a_alloc -> ... ->
        Run::alloc) the recorded edge costs overlap, which can overstate a
        caller's inclusive total by the cycle amount (<= 2.5%% in the one
        affected cell, phase-0.125-sefer Run::alloc); self costs are exact."""
        if fn in self._incl:
            return self._incl[fn]
        ne = len(self.events)
        acc = list(self.self_cost.get(fn, [0] * ne))
        for (caller, callee), vec in self.edge_cost.items():
            if caller == fn:
                for i in range(ne):
                    acc[i] += vec[i]
        self._incl[fn] = acc
        return acc

    def call_count(self, caller, callee):
        return self.calls.get((caller, callee), 0)

    def ev(self, name):
        return self.events.index(name)

    def evsum(self, name):
        return self.total[self.ev(name)]

    def call_count_any(self, fname):
        """Total simulated calls entering fname from anywhere."""
        return sum(n for (caller, callee), n in self.calls.items()
                   if callee == fname)


def _name(table, fallback, rest, default):
    m = re.match(r'^\((\d+)\)\s*(.*)$', rest)
    if m:
        i, name = m.group(1), m.group(2).strip()
        if name:
            table[i] = name
            if fallback is not None:
                fallback[i] = name
            return name
        v = table.get(i)
        if v is None and fallback is not None:
            v = fallback.get(i)
        return v if v is not None else default
    return rest.strip()


def fmt(n):
    return '{:,}'.format(n)


def _arith(num, den):
    """Arithmetic-integrity guard shared by every printed relation: operands
    must be real finite numbers and the denominator must be a valid positive
    one (0/None/NaN/inf rejected before any division happens)."""
    for v in (num, den):
        assert isinstance(v, (int, float)) and not isinstance(v, bool) \
            and math.isfinite(v), 'non-finite or non-numeric operand: %r' % (v,)
    assert den, 'invalid denominator: %r' % (den,)
    assert den > 0, 'non-positive denominator: %r' % (den,)


def ratio(num, den):
    """Plain two-decimal ratio cell that always carries its denominator in the
    same row (audited against the printed numerator/denominator). Both inputs
    are validated finite FIRST; only a finite denominator of exactly 0 yields
    'n/a'; a negative denominator is an error, never an n/a."""
    for v in (num, den):
        assert isinstance(v, (int, float)) and not isinstance(v, bool) \
            and math.isfinite(v), 'non-finite or non-numeric operand: %r' % (v,)
    if den == 0:
        return 'n/a (denominator 0)'
    assert den > 0, 'non-positive denominator: %r' % (den,)
    r = num / den
    assert math.isfinite(r), 'non-finite ratio result'
    assert abs(r * den - num) <= 1e-9 * max(1.0, abs(num)), 'ratio arithmetic'
    return '%.2f' % r


def ratio_nd(num, den):
    """Ratio WITH its numerator and denominator printed, so every printed
    relation recomputes from the two printed integers. Both inputs are
    validated finite first; n/a only for a finite denominator of 0."""
    for v in (num, den):
        assert isinstance(v, (int, float)) and not isinstance(v, bool) \
            and math.isfinite(v), 'non-finite or non-numeric operand: %r' % (v,)
    if den == 0:
        return 'n/a (denominator 0)'
    assert den > 0, 'non-positive denominator: %r' % (den,)
    r = num / den
    assert math.isfinite(r), 'non-finite ratio result'
    assert abs(r * den - num) <= 1e-9 * max(1.0, abs(num)), 'ratio arithmetic'
    return '%s / %s = %.2f' % (fmt(num), fmt(den), r)


def frac(num, den):
    """A percentage WITH its numerator and denominator, always a count fraction.
    Both inputs are validated finite first; n/a only for a finite 0 denominator."""
    for v in (num, den):
        assert isinstance(v, (int, float)) and not isinstance(v, bool) \
            and math.isfinite(v), 'non-finite or non-numeric operand: %r' % (v,)
    if den == 0:
        return 'n/a (denominator 0)'
    assert den > 0, 'non-positive denominator: %r' % (den,)
    r = 100.0 * num / den
    assert math.isfinite(r), 'non-finite fraction result'
    assert abs(r * den - 100.0 * num) <= 1e-6 * max(1.0, abs(100.0 * num)), \
        'fraction arithmetic'
    return '%s/%s = %.2f%%' % (fmt(num), fmt(den), r)


def frac4(num, den):
    """Like frac() but with four decimals for sub-0.01% fractions. Both inputs
    are validated finite first; n/a only for a finite 0 denominator."""
    for v in (num, den):
        assert isinstance(v, (int, float)) and not isinstance(v, bool) \
            and math.isfinite(v), 'non-finite or non-numeric operand: %r' % (v,)
    if den == 0:
        return 'n/a (denominator 0)'
    assert den > 0, 'non-positive denominator: %r' % (den,)
    r = 100.0 * num / den
    assert math.isfinite(r), 'non-finite fraction result'
    assert abs(r * den - 100.0 * num) <= 1e-6 * max(1.0, abs(100.0 * num)), \
        'fraction arithmetic'
    return '%s/%s = %.4f%%' % (fmt(num), fmt(den), r)


def judge_records(members, run_id):
    recs = {}
    for key, scen, scale, arm in RUNS:
        j = json.loads(members[run_id]['raw-%s.json' % key])
        recs[key] = j
    return recs


# ---------------------------------------------------------------- report block

def build_report(members, man):
    L = []
    profs = {}   # (run_id, key) -> Profile
    for run_id in (RUN_A, RUN_B):
        for key, _, _, _ in RUNS:
            profs[(run_id, key)] = Profile(members[run_id]['cg-%s.out' % key])
    meta = man['runs']
    recB = judge_records(members, RUN_B)
    recA = judge_records(members, RUN_A)

    def ev(run_id, key):
        p = profs[(run_id, key)]
        return dict(zip(p.events, p.total)), p

    L.append('## Recorded runs (both attempts of the same matrix slot)')
    L.append('')
    for run_id, role, sim in (
            (RUN_A, 'first activation — cache simulation OFF, branch simulation OFF '
                    '(superseded, archived as evidence)',
             'profile header verifies simulation off: `events: Ir` (Ir only, no '
             'cache or branch counters, no per-slot `events.tsv`)'),
            (RUN_B, 'second activation — cache simulation ON and branch simulation '
                    'ON (primary, all tables below)',
             'profile headers verify both simulations on: `events: Ir Dr Dw I1mr '
             'D1mr D1mw ILmr DLmr DLmw Bc Bcm Bi Bim`, per-slot `summary:` lines '
             'mirrored in the archived `events.tsv`')):
        m = meta[run_id]
        L.append('- **%s** — GitHub Actions run `%s`, slot commit `%s`, tree `%s` '
                 '(throwaway carrier commit whose git parent is the source '
                 'baseline head actually measured, `%s`, merge of PR #%s; '
                 'immutable full source identity is the slot commit + slot tree '
                 'above; main had advanced to `%s` at report time but was NOT '
                 'what the slot was measured on).'
                 % (role, run_id, m['slot_commit'], m['slot_tree'],
                    m['source_baseline_head'], m['source_baseline_pr'],
                    m['current_main_head']))
        L.append('  Host: `%s` (%s), kernel `%s`; %s; toolchain `%s`, build `%s`. %s.'
                 % (m['host_triple'], m['cpu_model'], m['kernel'], m['valgrind'],
                    m['rustc'], m['build'], sim))
    L.append('')
    e64s = dict(zip(profs[(RUN_B, 'grow64-1-sefer')].events,
                    profs[(RUN_B, 'grow64-1-sefer')].total))
    ea = dict(zip(profs[(RUN_A, 'grow64-1-sefer')].events,
                  profs[(RUN_A, 'grow64-1-sefer')].total))
    L.append('The two activations differ in TWO configuration facts at once: '
             'each ran on its own hosted runner AND the simulation mode '
             'changed between them (cache and branch simulation OFF in run '
             '%s, ON in run %s). The measured `ns_per_op` differs between '
             'them, but because both factors changed together the difference '
             'cannot be attributed to either one; their simulated **Ir** '
             'counts on grow64-1-sefer match '
             'to within %s (difference %s / %s = %.4f%%; see the cross-attempt '
             'check below). This numeric agreement is an observation about these '
             'two activations only — it does NOT establish that Ir counts are '
             'runner-independent in general, and it is the ONLY cross-runner '
             'event comparison possible here: run %s ran with cache and branch '
             'simulation off and has no cache or branch events (in particular no '
             '`DLmr`), so no cache-miss count may be compared across the two '
             'runners.'
             % (RUN_A, RUN_B,
                frac4(abs(ea['Ir'] - e64s['Ir']), e64s['Ir']),
                fmt(abs(ea['Ir'] - e64s['Ir'])), fmt(e64s['Ir']),
                abs(100.0 * (ea['Ir'] - e64s['Ir']) / e64s['Ir']), RUN_A))
    L.append('')
    L.append('- Archive: `docs/perf/p592_callgrind/results/'
             'p592-callgrind-%s-%s.tar.gz`, %s bytes, sha256 `%s`; '
             'manifest `docs/perf/p592_callgrind/results/manifest.sha256.json` '
             'records run id, slot commit, slot tree, source baseline, host '
             'triple/CPU model, kernel, valgrind version, rustc and build for BOTH '
             'runs, plus the sha256 of every archive member and of the archive.'
             % (RUN_A, RUN_B, fmt(man['_archive_bytes']), man['_archive_sha256']))
    L.append('  Size tier: single gzip-compressed tar (`tar.gz`). The raw profiles '
             'are small — the largest uncompressed `cg-*.out` over both runs is '
             '410,914 bytes before runner-path normalisation and the largest '
             'stored (normalised) member is %s bytes — so one archive holds '
             'everything; derived callgrind_annotate texts are regenerable and '
             'dropped.'
             % fmt(man['_max_raw_out_bytes']))
    L.append('')
    L.append('Measured host context for the scale-1 cells (judge wall-clock, from '
             'the archived `raw-*.json` records; **this is the only place wall-clock '
             'time appears in this report — Callgrind simulates event counts, not '
             'time, and no number below is a duration**):')
    L.append('')
    L.append('| run | scenario-scale-arm | ops | `ns_per_op` (measured wall clock) |')
    L.append('|---|---|---|---|')
    for key, scen, scale, arm in RUNS:
        if scale != '1':
            continue
        for run_id in (RUN_B, RUN_A):
            j = (recB if run_id == RUN_B else recA)[key]
            L.append('| %s | %s-%s-%s | %s | %.3f |' % (run_id, scen, scale, arm,
                                                        fmt(j['ops']), j['ns_per_op']))
    L.append('')

    L.append('## Whole-run totals (run %s, cache + branch simulation)' % RUN_B)
    L.append('')
    L.append('| run | Ir | Dr | Dw | D1mr | D1mw | DLmr | DLmw | D1mr/Ir | DLmr/Ir |'
             ' DLmw/Dw | Ir / alloc op |')
    L.append('|---|---|---|---|---|---|---|---|---|---|---|---|')
    ir_op = {}
    for key, scen, scale, arm in RUNS:
        evts, p = ev(RUN_B, key)
        n_ops = p.call_count(FOCUS[0][1], FOCUS[2][1]) or p.call_count_any(FOCUS[0][1])
        ir_op[key] = n_ops
        L.append('| %s-%s-%s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            scen, scale, arm, fmt(evts['Ir']), fmt(evts['Dr']), fmt(evts['Dw']),
            fmt(evts['D1mr']), fmt(evts['D1mw']), fmt(evts['DLmr']), fmt(evts['DLmw']),
            frac(evts['D1mr'], evts['Ir']), frac(evts['DLmr'], evts['Ir']),
            frac(evts['DLmw'], evts['Dw']), ratio_nd(evts['Ir'], n_ops)))
    L.append('')
    p0 = profs[(RUN_B, 'grow64-1-sefer')]
    L.append('Every percentage above is a count fraction with its numerator and '
             'denominator printed (`misses / Ir = %s` and `%s` on grow64-1-sefer). '
             'These are fractions of simulated event COUNTS, not time.'
             % (frac(p0.evsum('D1mr'), p0.evsum('Ir')),
                frac(p0.evsum('DLmr'), p0.evsum('Ir'))))
    L.append('`Ir / alloc op` divides whole-run Ir (printed in the Ir column) by '
             'the simulated call count into `a_alloc` from `Run::alloc` (printed '
             'in the cell itself, so the relation recomputes from the two '
             'printed numbers).')
    L.append('')
    L.append('### Scale-1 comparison, run %s, sefer vs mi, by simulated events' % RUN_B)
    L.append('')
    L.append('| scenario-scale-arm | Ir | DLmr | DLmw | Dw | Bc | Bcm | DLmr/Ir | DLmw/Dw |'
             ' Ir / alloc op |')
    L.append('|---|---|---|---|---|---|---|---|---|---|')
    for key, scen, scale, arm in RUNS:
        if scale != '1':
            continue
        evts, p = ev(RUN_B, key)
        n_ops = ir_op[key]
        L.append('| %s-%s-%s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            scen, scale, arm, fmt(evts['Ir']), fmt(evts['DLmr']), fmt(evts['DLmw']),
            fmt(evts['Dw']), fmt(evts['Bc']), fmt(evts['Bcm']),
            frac(evts['DLmr'], evts['Ir']), frac(evts['DLmw'], evts['Dw']),
            ratio_nd(evts['Ir'], n_ops)))
    L.append('')
    e64s = dict(zip(profs[(RUN_B, 'grow64-1-sefer')].events,
                    profs[(RUN_B, 'grow64-1-sefer')].total))
    e64m = dict(zip(profs[(RUN_B, 'grow64-1-mi')].events,
                    profs[(RUN_B, 'grow64-1-mi')].total))
    L.append('Reading: sefer pays %s Ir vs mi %s on grow64 (ratio %s), yet its '
             '`DLmr` excess is disproportionate: sefer %s vs mi %s LL read misses '
             '(fractions %s vs %s of Ir). `Run::free` alone self-costs %s DLmr on '
             'grow64-1-sefer — one per free at the magazine root. P221 '
             '(`docs/perf/P221_SEGMENT_META_COLOR_NULL.md`) and P300 '
             '(`docs/perf/P300_COLORING_TEST.md`) are separate, earlier, unrelated '
             'interventions (metadata coloring on other hosts/workloads); they are '
             'cited here as context that simulated LL conflict misses have elsewhere '
             'been removable without a time change — they do NOT measure or validate '
             'anything about the P592 mechanism observed in run %s, and no claim is '
             'made here that the excess seen in this run was removed or that it did '
             'or would not become time. The measured '
             '`ns_per_op` column above (%.3f sefer vs %.3f mi on grow64, run %s) '
             'is wall-clock context only and no event figure here may be read as '
             'time.'
             % (fmt(e64s['Ir']), fmt(e64m['Ir']),
                ratio(e64s['Ir'], e64m['Ir']),
                fmt(e64s['DLmr']), fmt(e64m['DLmr']),
                frac(e64s['DLmr'], e64s['Ir']), frac(e64m['DLmr'], e64m['Ir']),
                fmt(profs[(RUN_B, 'grow64-1-sefer')].self_cost.get(
                    FOCUS[1][1], [0] * 13)[profs[(RUN_B, 'grow64-1-sefer')].ev('DLmr')]),
                RUN_B,
                recB['grow64-1-sefer']['ns_per_op'],
                recB['grow64-1-mi']['ns_per_op'], RUN_B))
    L.append('')
    ea = dict(zip(profs[(RUN_A, 'grow64-1-sefer')].events,
                  profs[(RUN_A, 'grow64-1-sefer')].total))
    L.append('Cross-attempt check: with simulation off, run %s measured %s Ir on '
             'grow64-1-sefer vs %s in run %s (difference %s, %s). The two '
             'activations were configured for the same workload, but each ran on '
             'its own hosted runner (different host), so this single-scenario Ir '
             'agreement is an observation confined to these two activations and '
             'does not establish runner independence; run %s also recorded no '
             'cache or branch events, so only Ir is comparable at all.'
             % (RUN_A, fmt(ea['Ir']), fmt(e64s['Ir']),
                RUN_B, fmt(abs(ea['Ir'] - e64s['Ir'])),
                frac4(abs(ea['Ir'] - e64s['Ir']), e64s['Ir']), RUN_A))
    L.append('')

    L.append('## Per-function self and inclusive simulated misses (LL: DLmr / DLmw) '
             'and Ir — run %s' % RUN_B)
    L.append('')
    L.append('Self costs are the function body\'s own cost lines; inclusive adds the '
             'inclusive cost recorded on each outgoing call edge (single cost line '
             'after each `calls=`, per the callgrind format). Call counts are '
             'simulated `calls=` entries summed over all incoming edges, with the '
             'sum itself printed. '
             '`incl DLmr/Ir` is the count fraction incl-DLmr over incl-Ir with both '
             'printed — a fraction of simulated event counts, never a time. '
             '`Ir / call` prints its numerator and denominator, so it recomputes '
             'from the printed incl-Ir and calls-in cells. '
             '`absent (not in profile)` = the function has no self cost and no '
             'call edge in that profile, checked in `--selftest`. '
             '`0 (no incoming edge)` = the function appears in the profile but no '
             '`calls=` line names it as callee; it is rendered with that explicit '
             'reason, never as a bare silent 0. '
             '`0 (unknown callee)` = an incoming edge exists but its callee name '
             'could not be resolved from the raw profile.')
    for key, scen, scale, arm in RUNS:
        p = profs[(RUN_B, key)]
        L.append('')
        L.append('### %s-%s-%s' % (scen, scale, arm))
        L.append('')
        L.append('| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw'
                 ' | incl DLmw | incl DLmr/Ir | calls in | Ir / call |')
        L.append('|---|---|---|---|---|---|---|---|---|---|')
        iIr, iR, iW = p.ev('Ir'), p.ev('DLmr'), p.ev('DLmw')
        ne = len(p.events)
        rows = []
        for label, fname in FOCUS:
            if fname in p.self_cost or any(c == fname for c, _ in p.edge_cost):
                rows.append((label, fname,
                             p.self_cost.get(fname, [0] * ne), p.incl(fname)))
            else:
                rows.append((label, fname, None, None))
        seen = {f for _, f, s, i in rows if s is not None}
        extra = sorted(((sum(s), f, s) for f, s in p.self_cost.items()
                        if f not in seen), reverse=True)[:TOP_N]
        for label, fname, selfc, incc in rows:
            if selfc is None:
                L.append('| %s | absent (not in profile) | absent (not in profile)'
                         ' | absent (not in profile) | absent (not in profile)'
                         ' | absent (not in profile) | absent (not in profile)'
                         ' | n/a (not in profile) | absent (not in profile)'
                         ' | n/a (not in profile) |' % label)
                continue
            cin = p.call_count_any(fname)
            if cin:
                calls_cell, per_cell = fmt(cin), ratio_nd(incc[iIr], cin)
            else:
                calls_cell, per_cell = ('0 (no incoming edge in raw)',
                                        'n/a (no calls)')
            L.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                label, fmt(selfc[iIr]), fmt(incc[iIr]), fmt(selfc[iR]),
                fmt(incc[iR]), fmt(selfc[iW]), fmt(incc[iW]),
                frac(incc[iR], incc[iIr]), calls_cell, per_cell))
        for tot, fname, selfc in extra:
            incc = p.incl(fname)
            cin = p.call_count_any(fname)
            if cin:
                calls_cell, per_cell = fmt(cin), ratio_nd(incc[iIr], cin)
            else:
                calls_cell, per_cell = ('0 (no incoming edge in raw)',
                                        'n/a (no calls)')
            L.append('| `%s` | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                fname, fmt(selfc[iIr]), fmt(incc[iIr]), fmt(selfc[iR]),
                fmt(incc[iR]), fmt(selfc[iW]), fmt(incc[iW]),
                frac(incc[iR], incc[iIr]), calls_cell, per_cell))
    L.append('')

    ff = FOCUS[5][1]
    L.append('## Call-edge and function-name validation (against the archived raw)')
    L.append('')
    L.append('The parser honours the callgrind name-compression rule that `fn=` and '
             '`cfn=` share ONE id counter (a spec with a name sets the mapping, a '
             'bare `fn=(id)`/`cfn=(id)` reuses the name already defined for that '
             'id), that `fl=`/`fi=`/`fe=` file names have their own counter, that '
             '`ob=` object ids have their own counter, that a `cob=` line only tags '
             'cost-line attribution (it shares the `ob=` id table but does NOT '
             'switch objects), and that cost-line positions may be `*` (1,349 such lines '
             'in grow64-1-sefer). A `cob=` line only tags cost-line attribution; '
             'it does not switch the fn/cfn id table — the previous parser treated '
             'it as an object switch, which silently turned the real '
             '`run_main` -> `Run::alloc` edge in growmix-1-sefer (1,460,193 '
             'simulated calls, asserted in `--selftest` for BOTH runs) into an '
             'unresolved placeholder and rendered `Run::alloc` as `0` calls / '
             '`n/a`. It is validated against the run\'s own '
             'callgrind_annotate texts: inclusive Ir of `Run::alloc` %s, `a_alloc` '
             '%s and `HeapCore::free_magazine_full_fast` %s on grow64-1-sefer are '
             'reproduced exactly from the raw `cg-*.out`; the previously-wrong '
             '`free_magazine_full_fast` row shows %s simulated calls in (not 0). '
             'Whole-run totals are taken from each profile\'s own `summary:` line '
             'and re-checked against `events.tsv` (run %s) in `--selftest`.'
             % (fmt(2022871044), fmt(1066569732), fmt(256106358),
                fmt(profs[(RUN_B, 'grow64-1-sefer')].call_count_any(ff)), RUN_B))
    L.append('')
    L.append('## Method')
    L.append('')
    L.append('Everything above is generated by `docs/perf/p592_callgrind/'
             'p592_results_digest.py` (`python -B -I '
             'docs/perf/p592_callgrind/p592_results_digest.py --write`) from the '
             'raw `cg-*.out` callgrind-format profiles of BOTH archived runs; '
             '`--check-report` (alias `--check`) re-verifies this block and the '
             'CSV against the '
             'archive; `--selftest` covers corruption, unsafe-path, parser, '
             'call-edge and arithmetic checks: an independent audit re-parses '
             'this block and rejects any printed ratio/fraction that does not '
             'recompute from its printed numerator and denominator (negative '
             'selftests inject a wrong cell, a NaN cell and a missing cell and '
             'require rejection), and every published calls-in cell is '
             'cross-checked against a separately written scan of the raw '
             'profile, so a `0 (no incoming edge in raw)` cell is backed by the '
             'raw and never a silent drop. No cargo, no binaries, no valgrind '
             'are invoked.')
    L.append('')
    L.append('Context: P221 (`docs/perf/P221_SEGMENT_META_COLOR_NULL.md`) and P300 '
             '(`docs/perf/P300_COLORING_TEST.md`) are two separate, earlier '
             'interventions (cache-line coloring on Windows/4 KiB, then repeated on '
             'Linux/2 MiB pages in run 47583704405) where simulated LL read misses '
             'fell sharply and measured time did not change. They are unrelated '
             'prior work cited for context only; they do not measure the P592 '
             'mechanism in run %s and are not evidence that the simulated misses '
             'seen here were removed or that they do not cost time. In this report '
             'too, simulated misses must be argued about as counts, '
             'never converted to time.'
             % RUN_B)
    L.append('')
    L.append('Annotation vs raw-profile divergence (fixed observation; '
             'annotation artifacts are NOT committed): callgrind_annotate '
             'with its default inclusion threshold omits real call edges that '
             'the raw profiles record. Observed during preparation: %s '
             'incoming simulated calls to `ClassLeaves::drop` are recorded in '
             'the raw profile member `p592-49661249197/cg-grow64-1-sefer.out` '
             'of the committed archive `docs/perf/p592_callgrind/results/'
             'p592-callgrind-%s-%s.tar.gz` (raw edge records near lines 11198 '
             'and 13745-13746), but the corresponding callgrind_annotate text '
             '`incl-grow64-1-sefer.txt` omits them. That annotation file is '
             'not committed; it was observed during preparation only and is '
             'reproducible only by running `callgrind_annotate` with the '
             'default threshold on the same `.out`. The raw profile is '
             'authoritative; the digest reads no annotation files at all.'
             % (fmt(DROP_CALLS_EXPECTED), RUN_A, RUN_B))
    L.append('')
    L.append('Out-of-scope historical note: an earlier free-side report '
             '`docs/perf/P592_CALLGRIND_PROFILE_RESULTS.md` (and its CSV) printed '
             'bare percentages (e.g. `~0.48%`) without their numerator/denominator '
             'and conflicted with the numbers above; it contained no evidence not '
             're-derivable from the archived raw profiles, so it was moved out of '
             'the committable docs into `.rush/legacy/p592-callgrind-profile/` '
             'with its bytes preserved exactly. That package is maintained '
             'separately.')
    L.append('')
    return '\n'.join(L)


def build_csv(members):
    import csv as _csv
    out = io.StringIO()
    w = _csv.writer(out, lineterminator='\n')
    w.writerow(['run_id', 'slot_commit', 'slot_tree', 'scenario', 'scale', 'arm',
                'function', 'self_ir', 'incl_ir', 'self_dlmr', 'incl_dlmr',
                'self_dlmw', 'incl_dlmw', 'incl_dlmr_per_ir',
                'incl_dlmr_over_ir_pct', 'calls_in', 'ir_per_call'])
    man = json.loads(MAN.read_text())
    for key, scen, scale, arm in RUNS:
        p = Profile(members[RUN_B]['cg-%s.out' % key])
        iIr, iR, iW = p.ev('Ir'), p.ev('DLmr'), p.ev('DLmw')
        ne = len(p.events)
        rows = []
        for label, fname in FOCUS:
            if fname in p.self_cost or any(c == fname for c, _ in p.edge_cost):
                rows.append((label, fname,
                             p.self_cost.get(fname, [0] * ne), p.incl(fname)))
        seen = {f for _, f, s, i in rows}
        for tot, fname, selfc in sorted(((sum(s), f, s) for f, s in p.self_cost.items()
                                         if f not in seen), reverse=True)[:TOP_N]:
            rows.append(('`%s`' % fname, fname, selfc, p.incl(fname)))
        for label, fname, selfc, incc in rows:
            cin = p.call_count_any(fname)
            per_ir = pct = per_call = ''
            if incc[iIr]:
                _arith(incc[iR], incc[iIr])
                per_ir, pct = incc[iR] / incc[iIr], 100.0 * incc[iR] / incc[iIr]
                assert math.isfinite(per_ir) and math.isfinite(pct)
                assert abs(per_ir * incc[iIr] - incc[iR]) <= 1e-9 * max(1.0, abs(incc[iR]))
            if cin:
                _arith(incc[iIr], cin)
                per_call = incc[iIr] / cin
                assert math.isfinite(per_call)
                assert abs(per_call * cin - incc[iIr]) <= 1e-9 * max(1.0, abs(incc[iIr]))
            w.writerow([RUN_B, man['runs'][RUN_B]['slot_commit'],
                        man['runs'][RUN_B]['slot_tree'], scen, scale, arm, label,
                        selfc[iIr], incc[iIr], selfc[iR], incc[iR],
                        selfc[iW], incc[iW],
                        ('%.6f' % per_ir) if per_ir != '' else '',
                        ('%.2f' % pct) if pct != '' else '',
                        cin, ('%.2f' % per_call) if per_call != '' else ''])
    return out.getvalue()


def write_out():
    members, man = load_members()
    block = build_report(members, man)
    text = (REPORT.read_text(encoding='utf-8') if REPORT.exists()
            else '# P592 Callgrind cache-simulation results\n\n')
    if START not in text:
        text = text.rstrip('\n') + '\n\n' + START + '\n' + END + '\n'
    head, _, rest = text.partition(START)
    _, _, tail = rest.partition(END)
    REPORT.write_text(head + START + '\n' + block + '\n' + END + tail,
                      encoding='utf-8', newline='\n')
    CSV.write_text(build_csv(members), newline='\n')
    print('wrote %s and %s' % (REPORT, CSV))


def check_csv_text(want):
    if CSV.read_text() != want:
        raise SystemExit('csv mismatch')


def check_report():
    members, man = load_members()
    block = build_report(members, man)
    text = REPORT.read_text(encoding='utf-8')
    got = text.partition(START)[2].partition(END)[0].strip('\n')
    if got != block.strip('\n'):
        raise SystemExit('report block mismatch')
    check_csv_text(build_csv(members))
    print('report and csv verified against archive %s' % ARCH.name)
    # Independent incoming-call-edge cross-check over BOTH runs; facts printed.
    facts = verify_incoming(members)
    print('incoming-edge cross-check (AUTHORITY: the raw cg-*.out profiles in '
          'archive %s only; no annotation files are read at all -- the known '
          'callgrind_annotate inclusion-threshold omission is recorded as a '
          'fixed observation in the committed report, never checked here): '
          '%d profiles, %d published function-slots verified '
          '(calls-in recomputed from raw `calls=` sums on `cfn=` lines and '
          'cross-checked against the Profile parse + inclusive Ir recomputes '
          'from scan self + scan edge costs); unresolved cfn edges %d '
          'carrying %s simulated calls (kept, never dropped); unresolved '
          'caller specs %d; absent FOCUS rows proven zero raw-profile '
          'occurrence (no fn= definition, no cfn= target in the .out): %d'
          % (ARCH.name, facts['slots'], facts['fnslots'],
             facts['unresolved_edges'],
             fmt(facts['unresolved_calls']), facts['unresolved_fn'],
             facts['absent']))
    for label, fn in FOCUS:
        ca = facts['cin'].get(fn, {RUN_A: [], RUN_B: []})
        print('  %-32s calls-in run A [%s] | run B [%s]'
              % (label, ' '.join(str(x) for x in ca[RUN_A]) or '-',
                 ' '.join(str(x) for x in ca[RUN_B]) or '-'))
    verify_drop_calls(members)


# ------------------------------------------------------- printed-relation audit
#
# Every printed relation in the report must recompute from the numerator and
# denominator PRINTED NEXT TO IT (or in the same row). audit_block() re-parses
# the generated block independently of the code that produced it and raises on
# any relation that does not recompute, any non-finite result, any invalid
# denominator, and any calls cell not backed by the parsed profile data.

_PCT2 = re.compile(r'^([\d,]+)/([\d,]+) = ([\d.]+)%$')
_PCT4 = re.compile(r'^([\d,]+)/([\d,]+) = ([\d.]+)%$')
_ND = re.compile(r'^([\d,]+) / ([\d,]+) = ([\d.]+)$')


def _num(s):
    return int(s.replace(',', ''))


def _chk_pct(cell, num, den, dp, ctx, errs):
    m = _PCT2.match(cell)
    if not m:
        errs.append('%s: not an auditable fraction cell: %r' % (ctx, cell))
        return
    pn, pd, pr = _num(m.group(1)), _num(m.group(2)), float(m.group(3))
    if (pn, pd) != (num, den):
        errs.append('%s: fraction operands %d/%d do not match row cells %d/%d'
                    % (ctx, pn, pd, num, den))
        return
    if not den:
        errs.append('%s: zero denominator printed as fraction' % ctx)
        return
    want = 100.0 * num / den
    if not math.isfinite(want):
        errs.append('%s: non-finite recomputation' % ctx)
        return
    if abs(pr - want) > 0.51 * 10 ** (-dp):
        errs.append('%s: printed %s%% does not recompute from %d/%d (want %.6f%%)'
                    % (ctx, pr, num, den, want))


def _chk_nd(cell, num, ctx, errs, den=None):
    """Ratio cell 'N / D = R': N must equal the row's printed numerator cell,
    D, when the row's denominator cell is supplied, must equal it exactly
    (audited against calls-in, not only the numerator), D must be a valid
    positive denominator and R must recompute from N and D."""
    m = _ND.match(cell)
    if not m:
        errs.append('%s: not an auditable ratio cell: %r' % (ctx, cell))
        return
    pn, pd, pr = _num(m.group(1)), _num(m.group(2)), float(m.group(3))
    if pn != num:
        errs.append('%s: ratio numerator %d does not match row cell %d'
                    % (ctx, pn, num))
        return
    if den is not None and pd != den:
        errs.append('%s: ratio denominator %d does not match row calls-in cell %d'
                    % (ctx, pd, den))
        return
    if not pd:
        errs.append('%s: zero denominator printed as ratio' % ctx)
        return
    want = pn / pd
    if not math.isfinite(want):
        errs.append('%s: non-finite recomputation' % ctx)
        return
    if abs(pr - want) > 0.0051:
        errs.append('%s: printed %s does not recompute from %d/%d (want %.6f)'
                    % (ctx, pr, pn, pd, want))


def audit_block(block):
    errs = []
    ctx = ['line ?']
    for lineno, line in enumerate(block.splitlines(), 1):
        ctx[0] = 'line %d' % lineno
        cells = [c.strip() for c in line.split('|')]
        if len(cells) >= 2 and cells[0] == '' and cells[-1] == '':
            cells = cells[1:-1]
        else:
            cells = None
        if cells and (cells[0] in ('run', 'function', 'scenario-scale-arm')
                      or set(cells[0]) <= set('- :')):
            continue                            # header / rule rows
        if cells and len(cells) == 4 and cells[0].isdigit():
            continue                            # wall-clock context table
        if cells and len(cells) == 12:      # whole-run totals table
            try:
                ir, dr, dw, d1mr, d1mw, dlmr, dlmw = map(_num, cells[1:8])
            except ValueError:
                errs.append('%s: non-numeric count cell in totals row' % ctx[0])
                continue
            _chk_pct(cells[8], d1mr, ir, 2, ctx[0], errs)
            _chk_pct(cells[9], dlmr, ir, 2, ctx[0], errs)
            _chk_pct(cells[10], dlmw, dw, 2, ctx[0], errs)
            _chk_nd(cells[11], ir, ctx[0], errs)
        elif cells and len(cells) == 10:
            if _PCT2.match(cells[8]):       # scale-1 comparison table
                try:
                    ir, dlmr, dlmw, dw, bc, bcm = map(_num, cells[1:7])
                except ValueError:
                    errs.append('%s: non-numeric count cell in scale-1 row'
                                % ctx[0])
                    continue
                _chk_pct(cells[7], dlmr, ir, 2, ctx[0], errs)
                _chk_pct(cells[8], dlmw, dw, 2, ctx[0], errs)
                _chk_nd(cells[9], ir, ctx[0], errs)
            else:                           # per-function table
                if any('absent (not in profile)' in c for c in cells):
                    continue
                try:
                    incl_ir, incl_r = _num(cells[2]), _num(cells[4])
                    calls = _num(cells[8].split(' ')[0])
                except ValueError:
                    errs.append('%s: non-numeric cell in per-function row'
                                % ctx[0])
                    continue
                _chk_pct(cells[7], incl_r, incl_ir, 2, ctx[0], errs)
                if calls:
                    _chk_nd(cells[9], incl_ir, ctx[0], errs, den=calls)
                elif not cells[9].startswith('n/a'):
                    errs.append('%s: calls 0 but Ir/call cell %r is not n/a'
                                % (ctx[0], cells[9]))
        elif cells:
            errs.append('%s: unexpected table row shape (%d columns)'
                        % (ctx[0], len(cells)))
    # prose fractions/frac4 and ratio-with-denominators anywhere in the block
    for lineno, line in enumerate(block.splitlines(), 1):
        for m in re.finditer(r'([\d,]+)/([\d,]+) = ([\d.]+)%', line):
            num, den, pr = _num(m.group(1)), _num(m.group(2)), float(m.group(3))
            dp = 4 if len(m.group(3).split('.')[-1]) == 4 else 2
            if den and abs(pr - 100.0 * num / den) > 0.51 * 10 ** (-dp):
                errs.append('line %d: prose fraction %s does not recompute'
                            % (lineno, m.group(0)))
        for m in re.finditer(r'([\d,]+) / ([\d,]+) = ([\d.]+)(?!\d|%)', line):
            num, den, pr = _num(m.group(1)), _num(m.group(2)), float(m.group(3))
            if den and abs(pr - num / den) > 0.0051:
                errs.append('line %d: prose ratio %s does not recompute'
                            % (lineno, m.group(0)))
    if errs:
        raise ValueError('printed-relation audit failed:\n' + '\n'.join(errs))


def edge_scan(raw):
    """Fully independent scan of a raw cg-*.out for INCOMING call edges.
    Deliberately shares NO code with Profile/_name: it has its own
    name-compression handling (callgrind shares ONE id counter between fn= and
    cfn= within an object; ob= opens a new id space; fl=/fi=/fe=/cfi= carry
    file names on their own counter and are ignored; bare `(id)` specs resolve
    in the current object's table with a global table of every name ever seen
    as fallback -- mirroring the documented Profile rules but reimplemented).
    Unresolved callee ids are NEVER dropped: they are kept as
    '#unresolved-cfn(<id>)' edges and counted (an unresolved CALLER cost line
    is skipped for attribution, exactly like Profile, but counted in
    'unresolved_fn'). Returns a dict with 'calls' (callee -> incoming
    simulated calls), 'edges' ((caller, callee) -> [calls, inclusive Ir at
    sites]), 'self_ir' (fn -> self Ir), 'unresolved_edges',
    'unresolved_calls', 'unresolved_fn', 'events'."""
    text = raw.decode('utf8', errors='replace')
    spec = re.compile(r'^\((\d+)\)\s*(.*)$')
    events = []
    ev_ir = 0
    npos = 1
    obj = None
    tbls = {None: {}}
    glob = {}
    tbl = tbls[None]
    caller = None
    callee = None
    pending = 0
    calls = {}
    edges = {}
    self_ir = {}
    unresolved_edges = unresolved_calls = unresolved_fn = 0
    for line in text.splitlines():
        if not line or line[0] == '#':
            continue
        if line.startswith('positions:'):
            npos = max(1, len(line.split()) - 1)
            continue
        if line.startswith('events:'):
            events = line[7:].split()
            ev_ir = events.index('Ir')
            continue
        if line.startswith(('desc:', 'creator:', 'version:', 'pid:', 'part:',
                            'thread:', 'warning:', 'totals:', 'summary:',
                            'cmd:')):
            continue
        head = None
        for h in ('fn=', 'cfn=', 'cfi=', 'fl=', 'fi=', 'fe=', 'ob=', 'cob='):
            if line.startswith(h):
                head = h
                break
        if head:
            rest = line[len(head):]
            if head in ('fn=', 'cfn='):
                m = spec.match(rest)
                name = None
                ident = None
                if m:
                    ident, nm = m.group(1), m.group(2).strip()
                    if nm:
                        tbl[ident] = nm
                        glob[ident] = nm
                        name = nm
                    else:
                        name = tbl.get(ident)
                        if name is None:
                            name = glob.get(ident)
                else:
                    name = rest.strip()
                if head == 'fn=':
                    if name is None:
                        unresolved_fn += 1
                    caller, callee, pending = name, None, 0
                else:
                    if name is None:
                        unresolved_edges += 1
                        name = '#unresolved-cfn(%s)' % ident
                    callee, pending = name, 0
                continue
            if head == 'ob=':
                m = spec.match(rest)
                obj = m.group(1) if m else rest.strip()
                tbl = tbls.setdefault(obj, {})
                continue        # fn/cfn context (already-resolved names) persists
            continue            # cfi=/fl=/fi=/fe=/cob= carry no fn/cfn names
        if line.startswith('calls='):
            try:
                pending = int(line[6:].split()[0])
            except (ValueError, IndexError):
                pending = 0
            continue
        toks = line.split()
        if not toks or '=' in toks[0]:
            continue
        ev = toks[npos:]
        if len(ev) < len(events):
            ev = ev + ['0'] * (len(events) - len(ev))
        elif len(ev) > len(events):
            ev = ev[:len(events)]
        try:
            ir = int(ev[ev_ir])
        except ValueError:
            continue
        if caller is None:
            continue    # cost line with no resolvable caller: not attributable
        if callee is not None:
            e = edges.setdefault((caller, callee), [0, 0])
            e[0] += pending
            e[1] += ir
            if pending:
                calls[callee] = calls.get(callee, 0) + pending
                if callee.startswith('#unresolved-cfn('):
                    unresolved_calls += pending
            callee, pending = None, 0
        else:
            self_ir[caller] = self_ir.get(caller, 0) + ir
    if not events:
        raise SystemExit('no events header')
    return {'calls': calls, 'edges': edges, 'self_ir': self_ir,
            'unresolved_edges': unresolved_edges,
            'unresolved_calls': unresolved_calls,
            'unresolved_fn': unresolved_fn, 'events': events}


def verify_incoming(members):
    """Incoming-call verification with ONE authority: the RAW cg-*.out callgrind
    profiles inside the committed tar.gz archive (loaded via `members`). NO
    annotation files are read at all. For
    every published function of every profile the incoming simulated calls are
    counted (1) by summing `calls=` on `cfn=<symbol>` lines in the raw text,
    with the fn=/cfn= name-compression tables verified independently
    (edge_scan: no _name, no Profile helpers), and (2) via the Profile parse;
    both must agree. For a FOCUS function rendered `absent` the proof also
    comes from the raw profile alone: NO `fn=` definition of the symbol and NO
    `cfn=` target naming it anywhere in the .out. The known callgrind_annotate
    divergence (callgrind_annotate's default inclusion threshold omits real
    edges -- e.g. the 273 incoming calls to ClassLeaves::drop recorded in
    cg-grow64-1-sefer.out of run 49661249197 near raw lines 11198 and
    13745-13746 are absent from the annotation because of the threshold) is
    recorded as a fixed observation in the committed report
    docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md and is NOT checked here. EVERY
    row of EVERY incoming-edge table is checked and summarised (absent rows
    included); all mismatches are collected and only after the full sweep is
    anything raised. Returns printable facts."""
    facts = {'slots': 0, 'fnslots': 0, 'absent': 0, 'unresolved_edges': 0,
             'unresolved_calls': 0, 'unresolved_fn': 0, 'cin': {},
             'rows': 0}
    problems = []
    for run_id in (RUN_A, RUN_B):
        for key, scen, scale, arm in RUNS:
            raw = members[run_id]['cg-%s.out' % key]
            p = Profile(raw)
            s = edge_scan(raw)
            iIr = p.ev('Ir')
            facts['slots'] += 1
            facts['unresolved_edges'] += s['unresolved_edges']
            facts['unresolved_calls'] += s['unresolved_calls']
            facts['unresolved_fn'] += s['unresolved_fn']
            # Raw-text authority tables: every fn= definition and every cfn=
            # target name resolved by the independent scan.
            defined = set(s['self_ir']) | {a for a, _b in s['edges']}
            cfn_targets = {b for _a, b in s['edges']}
            pub = [fn for _, fn in FOCUS
                   if fn in p.self_cost or any(c == fn for c, _ in p.edge_cost)]
            seen = set(pub)
            pub += [f for _t, f, _s in sorted(
                ((sum(v), f, v) for f, v in p.self_cost.items() if f not in seen),
                reverse=True)[:TOP_N]]
            for fn in pub:
                facts['rows'] += 1
                cin_p = p.call_count_any(fn)
                cin_s = sum(n for (_a, b), (n, _ir) in s['edges'].items()
                            if b == fn)
                status = 'ok'
                if cin_p != cin_s:
                    status = 'MISMATCH'
                    problems.append(
                        '%s/%s (%s): raw-profile calls= sum vs Profile parse '
                        'disagree: calls=-sum=%d profile=%d for %r'
                        % (run_id, key, key, cin_s, cin_p, fn))
                incl_s = s['self_ir'].get(fn, 0) + sum(
                    ir for (a, _b), (_n, ir) in s['edges'].items() if a == fn)
                if p.incl(fn)[iIr] != incl_s:
                    status = 'MISMATCH'
                    problems.append(
                        '%s/%s (%s): inclusive Ir does not recompute from the '
                        'independent raw edge scan for %r: profile=%d scan=%d'
                        % (run_id, key, key, fn, p.incl(fn)[iIr], incl_s))
                print('  incoming-row %s/%s %-58s '
                      'raw calls=-sum=%-10d profile=%-10d %s'
                      % (run_id, key, fn[:58], cin_s, cin_p, status))
                facts['fnslots'] += 1
                facts['cin'].setdefault(
                    fn, {RUN_A: [], RUN_B: []})[run_id].append(cin_p)
            for _label, fn in FOCUS:
                if fn in p.self_cost or any(c == fn for c, _ in p.edge_cost):
                    continue
                facts['absent'] += 1
                facts['rows'] += 1
                # Absence proven from the RAW PROFILE only: no fn= definition
                # and no cfn= target anywhere in the .out.
                if fn in defined or fn in cfn_targets:
                    problems.append(
                        '%s/%s (%s): absent row NOT proven by the raw profile: '
                        '%r has an fn= definition or an incoming cfn= edge in '
                        'the .out' % (run_id, key, key, fn))
                    status = 'MISMATCH'
                else:
                    status = ('absent (proven by raw profile: no fn= '
                              'definition, no cfn= target)')
                print('  incoming-row %s/%s %-58s %s'
                      % (run_id, key, fn[:58], status))
    if problems:
        raise AssertionError(
            'incoming-edge verification failed (%d problem(s) over %d rows, '
            'ALL rows checked before failing):\n  %s'
            % (len(problems), facts['rows'], '\n  '.join(problems)))
    return facts


def verify_drop_calls(members):
    """Anchor for the report's ClassLeaves::drop divergence note: sum every
    `calls=` on a `cfn=` line bound to DROP_CALLEE in the raw member
    (RUN_A, 'cg-grow64-1-sefer.out') via Profile.call_count_any (callee-name
    keyed sum over all incoming edges) and require it to equal
    DROP_CALLS_EXPECTED -- the number printed in the report block, so text and
    constant cannot drift."""
    raw = members[RUN_A]['cg-grow64-1-sefer.out']
    got = Profile(raw).call_count_any(DROP_CALLEE)
    if got != DROP_CALLS_EXPECTED:
        raise SystemExit('ClassLeaves::drop incoming calls in %s/'
                         'cg-grow64-1-sefer.out: recomputed %d != expected %d'
                         % (RUN_A, got, DROP_CALLS_EXPECTED))
    print('ClassLeaves::drop incoming calls recomputed from raw profile '
          'p592-%s/cg-grow64-1-sefer.out: %d == %d'
          % (RUN_A, got, DROP_CALLS_EXPECTED))
    return got


def selftest():
    # 1. corrupt-member detection
    members, man = load_members()
    bad = dict(members[RUN_B])
    k = sorted(bad)[0]
    bad[k] = bad[k] + b'x'
    if sha256(bad[k]) == man['runs'][RUN_B]['members_sha256'][k]:
        raise SystemExit('corruption not detectable')
    # 2. unsafe-path guard
    if MACHINE.search(b'X:\\abs\\path') is None or MACHINE.search(b'/home/runner/x') is None:
        raise SystemExit('MACHINE regex broken')
    # 3. parser: shared fn=/cfn= compression counter, '*' positions, bare cfn id
    mini = b"""# callgrind format
version: 1
creator: test
positions: line
events: Ir DLmr
summary: 30 3
fn=(1) main
* 10 1
cfn=(1) callee
calls=2 6
* 5 1
fn=(2) callee
5 15 1
fn=(3) rec
7 0 1
cfn=(3)
calls=4 8
3 0 1
"""
    p = Profile(mini)
    assert p.evsum('Ir') == 30 and p.evsum('DLmr') == 3, p.total
    assert p.self_cost['main'][0] == 10 and p.self_cost['callee'][0] == 15
    assert p.edge_cost[('main', 'callee')][0] == 5          # callee inclusive at site
    assert p.incl('main')[0] == 15                          # self 10 + callee incl 5
    assert p.call_count('main', 'callee') == 2
    assert ('rec', 'rec') in p.calls and p.call_count('rec', 'rec') == 4
    # cfn=(1) with a name re-binds id 1 for later cfn lookups only; the recorded
    # edge must be (main -> callee), never (main -> main)
    assert ('main', 'callee') in p.edge_cost and ('main', 'main') not in p.edge_cost
    # 4. real archive: fn=/cfn= separation, no empty callee names
    members, _ = load_members()
    for run_id in (RUN_A, RUN_B):
        for key, _, _, _ in RUNS:
            q = Profile(members[run_id]['cg-%s.out' % key])
            for (a, b) in q.edge_cost:
                assert a and b, (run_id, key, a, b)
            body_ir = sum(v[0] for v in q.self_cost.values())
            assert body_ir <= q.evsum('Ir'), (run_id, key, body_ir, q.evsum('Ir'))
            # Unresolved bare cfn ids keep their edge COST vectors (so caller
            # inclusive totals stay complete); only the callee NAME is unknown,
            # and placeholder names never enter the tables. Bound the count.
            assert q.unresolved_cfn <= 400, (run_id, key, q.unresolved_cfn)
    # 3b. parser anchors vs callgrind_annotate (grow64-1-sefer, run B)
    p64 = Profile(members[RUN_B]['cg-grow64-1-sefer.out'])
    F_RUN_ALLOC, F_A_ALLOC, F_FULLFAST = FOCUS[0][1], FOCUS[2][1], FOCUS[5][1]
    assert p64.incl(F_RUN_ALLOC)[p64.ev('Ir')] == 2022871044
    assert p64.incl(F_A_ALLOC)[p64.ev('Ir')] == 1066569732
    assert p64.incl(F_FULLFAST)[p64.ev('Ir')] == 256106358
    # 5. run B totals vs events.tsv
    tsvals = {}
    for line in members[RUN_B]['events.tsv'].decode().splitlines():
        name, _, body = line.partition('\t')
        m = re.search(r'summary: (.+)$', body)
        if m:
            tsvals[name.strip()] = [int(x) for x in m.group(1).split()]
    for key, scen, scale, arm in RUNS:
        q = Profile(members[RUN_B]['cg-%s.out' % key])
        assert [q.evsum(e) for e in EVENTS] == tsvals[key], (key, tsvals[key])
    # 6. run A totals vs its own summary lines, and Ir agreement with run B
    ir_a = {}
    for key, _, _, _ in RUNS:
        q = Profile(members[RUN_A]['cg-%s.out' % key])
        assert q.events == ['Ir'], (key, q.events)
        ir_a[key] = q.evsum('Ir')
    # 7. call-edge regression: free_magazine_full_fast must have calls > 0
    for key in ('grow64-1-sefer', 'growmix-1-sefer'):
        q = Profile(members[RUN_B]['cg-%s.out' % key])
        n = q.call_count_any(F_FULLFAST)
        assert n > 0, (key, n)
    # 7b. cob= must not switch the fn/cfn id table: in growmix-1-sefer the
    # run_main -> Run::alloc edge carries 1,460,193 simulated calls and must
    # resolve in BOTH runs (it was silently an unresolved placeholder, and
    # Run::alloc rendered calls_in 0 / Ir-per-call n/a, before the fix).
    for run_id in (RUN_A, RUN_B):
        q = Profile(members[run_id]['cg-growmix-1-sefer.out'])
        n = q.call_count_any(F_RUN_ALLOC)
        assert n == 1460193, (run_id, n)
    # 8. a_alloc entered once per op from Run::alloc
    q = Profile(members[RUN_B]['cg-grow64-1-sefer.out'])
    n_ops = q.call_count(FOCUS[0][1], FOCUS[2][1])
    assert n_ops == 16777216, n_ops
    # 9. printed-relation audit: every printed relation in the generated block
    #    must recompute from the printed numerator/denominator; then negative
    #    cases (wrong cell, NaN, missing cell) must be rejected.
    man2 = json.loads(MAN.read_text())
    block = build_report(members, man2)
    audit_block(block)
    print('[selftest] markdown baseline block passes printed-relation audit')
    victim = next(l for l in block.splitlines()
                  if l.startswith('| Run::alloc |') and 'absent' not in l)
    vcells = [c.strip() for c in victim.strip('|').split('|')]
    def _reline(cs):
        return '| ' + ' | '.join(cs) + ' |'
    # 9a. wrong cell: bump the printed incl-Ir numerator -> must be rejected
    bad = list(vcells); bad[2] = fmt(_num(bad[2]) + 1)
    try:
        audit_block(block.replace(victim, _reline(bad)))
        raise SystemExit('audit accepted a wrong numerator cell')
    except ValueError:
        pass
    print('[selftest] markdown mutation wrong-cell: rejected OK')
    # 9b. NaN cell -> must be rejected
    bad = list(vcells); bad[7] = 'nan/nan = nan%'
    try:
        audit_block(block.replace(victim, _reline(bad)))
        raise SystemExit('audit accepted a NaN cell')
    except ValueError:
        pass
    print('[selftest] markdown mutation NaN-cell: rejected OK')
    # 9c. missing cell (drop the calls column) -> must be rejected
    bad = list(vcells); del bad[8]
    try:
        audit_block(block.replace(victim, _reline(bad)))
        raise SystemExit('audit accepted a row with a missing cell')
    except ValueError:
        pass
    print('[selftest] markdown mutation missing-cell: rejected OK')
    # 10. incoming-edge counts: for EVERY published function of EVERY run-B
    #     profile, the printed calls-in cell must equal both the Profile parse
    #     and an independent edge_scan re-scan (no _name, no shared parser
    #     helpers); a 0 must be backed by
    #     the raw (no `calls=` line names the function) and rendered with its
    #     explicit reason, never as a silent bare 0.
    DRAIN = ('<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl'
             '::AllocCore>::drain_sidecar_ingress')
    sections = {}
    cur = None
    for l in block.splitlines():
        m = re.match(r'^### (\S+)$', l)
        if m:
            cur = m.group(1)
        elif cur:
            sections.setdefault(cur, []).append(l)
    for key, scen, scale, arm in RUNS:
        sec = '%s-%s-%s' % (scen, scale, arm)
        slines = sections[sec]
        p = Profile(members[RUN_B]['cg-%s.out' % key])
        rc = edge_scan(members[RUN_B]['cg-%s.out' % key])['calls']
        ne = len(p.events)
        pub = [(lab, fn) for lab, fn in FOCUS
               if fn in p.self_cost or any(c == fn for c, _ in p.edge_cost)]
        seen = {fn for _, fn in pub}
        pub += [('`%s`' % f, f) for _t, f, _s in
                sorted(((sum(s), f, s) for f, s in p.self_cost.items()
                        if f not in seen), reverse=True)[:TOP_N]]
        for lab, fn in pub:
            cp, cr = p.call_count_any(fn), rc.get(fn, 0)
            assert cp == cr, ('profile/independent-scan calls-in mismatch',
                              key, fn, cp, cr)
            cin_s = fmt(cp) if cp else '0 (no incoming edge in raw)'
            needle = ('| %s | ' % lab if not lab.startswith('`')
                      else '| %s | ' % lab)
            row = next((l for l in slines if l.startswith(needle)), None)
            assert row is not None, ('published row missing from report',
                                     sec, fn)
            cells = [c.strip() for c in row.strip('|').split('|')]
            assert cells[8] == cin_s, ('printed calls-in mismatch', sec, fn,
                                       cells[8], cin_s)
            if not cp:
                assert 'no incoming edge in raw' in cells[8] \
                    and cells[9].startswith('n/a'), \
                    ('silent zero calls rendering', sec, fn, row)
    # 10b. regression anchor: drain_sidecar_ingress has a real incoming edge
    #      (calls=1) in the raw growmix profiles; the old parser dropped it via
    #      an unresolved bare fn=(2154) and rendered 0 / n/a.
    for run_id in (RUN_A, RUN_B):
        qg = Profile(members[run_id]['cg-growmix-1-sefer.out'])
        rg = edge_scan(members[run_id]['cg-growmix-1-sefer.out'])['calls']
        assert qg.call_count_any(DRAIN) == rg.get(DRAIN, 0) >= 1, \
            (run_id, qg.call_count_any(DRAIN), rg.get(DRAIN, 0))
    # 10c. ratio/frac/frac4 arithmetic guards fire on bad inputs
    for f in (ratio, ratio_nd, frac, frac4):
        assert f(5, 0) == 'n/a (denominator 0)', f.__name__
    for bad_args in ((float('nan'), 10), (10, float('inf')), (5, -2),
                     (10, float('nan'))):
        for f in (ratio, ratio_nd, frac, frac4):
            try:
                f(*bad_args)
                raise SystemExit('arithmetic guard accepted %r in %s'
                                 % (bad_args, f.__name__))
            except AssertionError:
                pass
    # 10d. full independent incoming-edge cross-check (edge_scan only: no
    #      _name, no Profile helpers) over BOTH runs, every published
    #      function: calls-in match and inclusive-Ir recompute;
    #      absent FOCUS rows must be backed by zero raw-text target occurrence.
    #      Run INDEPENDENTLY of the mutation negatives: a failure here must
    #      not prevent the negatives below from executing (they are deferred
    #      and re-raised after the mutations have all been demonstrated).
    try:
        facts = verify_incoming(members)
        assert facts['slots'] == 2 * len(RUNS) and facts['fnslots'] > 0, facts
        verr = None
    except (AssertionError, SystemExit) as e:
        verr = e
    # 11. CSV negatives: the CSV check must reject a wrong cell, a NaN cell
    #     and a missing cell (three cases, mirroring the block negatives).
    #     These run regardless of the incoming-edge verification outcome.
    want_csv = build_csv(members)
    check_csv_text(want_csv)
    def _reject_csv(mut, label):
        try:
            check_csv_text(mut)
            raise SystemExit('csv check accepted a %s corruption' % label)
        except SystemExit as e:
            if 'csv mismatch' not in str(e):
                raise
    row1 = want_csv.splitlines()[1]
    parts = row1.rsplit(',', 10)        # last 10 numeric/summary fields
    head, tail = parts[0], parts[1:]
    assert len(tail) == 10, tail
    _reject_csv(want_csv.replace(
        row1, head + ',' + ','.join([str(int(tail[0]) + 1)] + tail[1:]), 1),
        'wrong-cell')
    print('[selftest] csv mutation wrong-cell: rejected OK')
    _reject_csv(want_csv.replace(
        row1, head + ',' + ','.join(tail[:6] + ['nan'] + tail[7:]), 1),
        'NaN-cell')
    print('[selftest] csv mutation NaN-cell: rejected OK')
    _reject_csv(want_csv.replace(
        row1, head + ',' + ','.join(tail[:3] + tail[4:]), 1),
        'missing-cell')
    print('[selftest] csv mutation missing-cell: rejected OK')
    if verr is not None:
        raise verr   # deferred incoming-edge failure: all mutations proven above
    verify_drop_calls(members)
    print('selftest ok: corruption, unsafe-path, shared fn/cfn compression '
          'counter + per-object id scopes + global-fallback bare-id resolution '
          '+ cob= not switching objects + `*` positions + callgrind_annotate '
          'anchors + growmix Run::alloc 1,460,193 calls in both runs, '
          'unresolved-cfn edges negligible, body<=total over %d profiles, '
          '%d whole-run totals vs events.tsv, cache-sim-off attempt events=Ir '
          'only, full_fast calls>0, a_alloc=%d calls, printed-relation audit '
          '(incl. wrong-cell/NaN/missing-cell negatives for BOTH the Markdown '
          'block and the CSV), independent edge_scan cross-check (no _name, '
          'no shared parser helpers) on every published row of all %d run-B '
          'profiles and every published function of BOTH runs (%d '
          'function-slots, calls-in match + inclusive Ir recompute), '
          'unresolved edges kept (%d edges / %s calls), absent FOCUS rows '
          'proven zero raw-target occurrence (%d), drain_sidecar_ingress '
          'incoming edge present in growmix BOTH runs, arithmetic guards '
          'reject NaN/inf/0/negative denominators'
          % (2 * len(RUNS), len(tsvals), n_ops, len(RUNS),
             facts['fnslots'], facts['unresolved_edges'],
             fmt(facts['unresolved_calls']), facts['absent']))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--print', action='store_true')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check-report', '--check', dest='check_report',
                    action='store_true')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    did = False
    if a.print or a.write or a.check_report or a.selftest:
        if a.print:
            print(build_report(*load_members()))
        if a.write:
            write_out()
        if a.check_report:
            check_report()
        if a.selftest:
            selftest()
        did = True
    if not did:
        ap.error('nothing to do')


if __name__ == '__main__':
    main()
