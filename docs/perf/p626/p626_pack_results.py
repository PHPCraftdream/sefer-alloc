#!/usr/bin/env python3
"""P626 results packer: one deterministic tar.gz per dispatch job + manifest.

Task #558 sibling of p626_slot_tools.py. Standard library only; no cargo, no
measurement, no network. One dispatch == one job == one archived job
directory (simpler than the P624 two-job manifest). Run with
`python -B -I -X utf8 docs/perf/p626/p626_pack_results.py ...`.

Reuses, without reimplementing:
  - docs/perf/p608/p608_slot_tools.py: strict_json (rejects duplicate keys
    and nonfinite values) and Invalid.
  - docs/perf/p626/p626_slot_tools.py: DIR_FILES, parse_machine_class
    (O5r artifact-level CPU-class check) and synthetic_job (selftest only).

Determinism: gzip with mtime=0 and no filename in the header; tar members
sorted by member name; every TarInfo with mtime=0, uid=gid=0, uname=gname='',
mode 0o644, type REGTYPE. Each archive holds the job-dir data members
(anything except `bin/`, which is excluded entirely) plus the symbolic
`members.sha256` written by the packer itself. Every deviation fails closed.
"""

import argparse
import gzip
import hashlib
import io
import json
import pathlib
import re
import sys
import tarfile

HERE = pathlib.Path(__file__).resolve().parent
for _p in (HERE.parent / 'p608', HERE.parent / 'p624', HERE):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import p608_slot_tools as P608                              # noqa: E402
import p626_slot_tools as T                                 # noqa: E402

Invalid = P608.Invalid
Void = T.Void

MANIFEST_NAME = 'manifest.sha256.json'
MANIFEST_SCHEMA = 'p626-results-manifest.v1'
MEMBERS_FILE = 'members.sha256'
MAX_UNCOMPRESSED = 2 * 1024 * 1024      # per-data-file uncompressed limit
MANIFEST_BYTES_PER_DISPATCH = 4096
ALLOWED_EXTRA_FILES = ('README.md', 'SYNTHETIC_NOT_DATA.txt')
JOB_DEFAULT = 'p626-slot'
STORAGE_POLICY = ('per-file uncompressed; one deterministic tar.gz per job '
                  '(mtime=0, uid/gid=0, sorted members); bin/ excluded; '
                  'manifest bounded per dispatch')
# task_id names an extraction directory: no separators, no leading dot
TASK_ID_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]*')
TASK_KEYS = frozenset(('task_id', 'dir', 'run_id', 'run_attempt', 'job',
                       'artifact_name'))
TASK_ENTRY_KEYS = frozenset(('task_id', 'run_id', 'run_attempt', 'job',
                             'artifact_name', 'class_key', 'archive'))
ARCHIVE_ENTRY_KEYS = frozenset(('run_id', 'run_attempt', 'job', 'class_key',
                                'data_member_count', 'member_count',
                                'archive_sha256', 'compressed_bytes',
                                'uncompressed_bytes', 'members_sha256',
                                'max_member_bytes', 'bin_excluded'))
STORAGE_KEYS = frozenset(('policy', 'max_file_bytes',
                          'manifest_bytes_per_dispatch'))
MANIFEST_KEYS = frozenset(('schema', 'storage', 'dispatches', 'tasks',
                           'archives'))
NAME_RE = re.compile(r'^[A-Za-z0-9._-]+$')
HEX64_RE = re.compile(r'^[0-9a-f]{64}$')


def check_safe_rel(rel):
    """Relative archive path safety: `/` separators, every component non-empty
    and made only of [A-Za-z0-9._-], no `..`."""
    if rel.startswith('/') or rel.endswith('/') or '\\' in rel:
        raise Invalid('unsafe member path: %r' % rel)
    parts = rel.split('/')
    for part in parts:
        if not part or part == '..' or not NAME_RE.match(part):
            raise Invalid('unsafe member path component: %r' % rel)
    return parts


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def archive_name(run_id, run_attempt):
    return 'p626-r%d-a%d.tar.gz' % (run_id, run_attempt)


# ----------------------------------------------------------------- task input
def load_tasks(tasks_json):
    """Parse and validate the tasks.json dispatch metadata (fail closed)."""
    text = pathlib.Path(tasks_json).read_text(encoding='utf-8')
    if '\r' in text:
        raise Invalid('CR byte in tasks.json')
    tasks = P608.strict_json(text)
    if not isinstance(tasks, list) or not tasks:
        raise Invalid('tasks.json must be a non-empty JSON array')
    seen_ids, seen_jobs, out = set(), set(), []
    for i, t in enumerate(tasks):
        if not isinstance(t, dict):
            raise Invalid('tasks.json entry %d is not an object' % (i + 1))
        keys = set(t)
        if keys != TASK_KEYS:
            raise Invalid('tasks.json entry %d keys %r != %r'
                          % (i + 1, sorted(keys), sorted(TASK_KEYS)))
        if not isinstance(t['task_id'], str) \
                or not TASK_ID_RE.fullmatch(t['task_id']):
            raise Invalid('tasks.json entry %d: task_id must be a plain name'
                          % (i + 1))
        if t['task_id'] in seen_ids:
            raise Invalid('duplicate task_id: %r' % t['task_id'])
        seen_ids.add(t['task_id'])
        if not isinstance(t['dir'], str) or not t['dir'] \
                or not NAME_RE.match(t['dir']) or t['dir'] in ('.', '..'):
            raise Invalid('tasks.json entry %d: dir must be one safe path '
                          'component, got %r' % (i + 1, t['dir']))
        for k in ('run_id', 'run_attempt'):
            if type(t[k]) is not int or t[k] <= 0:
                raise Invalid('tasks.json entry %d: %s must be a positive '
                              'int' % (i + 1, k))
        if not isinstance(t['job'], str) or not t['job']:
            raise Invalid('tasks.json entry %d: job must be a non-empty '
                          'string' % (i + 1))
        if not isinstance(t['artifact_name'], str) or not t['artifact_name']:
            raise Invalid('tasks.json entry %d: artifact_name must be a '
                          'non-empty string' % (i + 1))
        key = (t['run_id'], t['run_attempt'], t['job'])
        if key in seen_jobs:
            raise Invalid('duplicate (run_id, run_attempt, job): %r' % (key,))
        seen_jobs.add(key)
        out.append(dict(t))
    out.sort(key=lambda t: (t['run_id'], t['run_attempt'], t['job'],
                            t['task_id']))
    return out


# ------------------------------------------------------------------ job pack
def job_data_members(job_dir):
    """Sorted data members of one job dir: every regular file, relative posix
    paths, excluding everything under `bin/`. Fail closed on oversize."""
    job_dir = pathlib.Path(job_dir)
    excluded = 0
    members = []
    bin_dir = job_dir / 'bin'
    for path in sorted(job_dir.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(job_dir).as_posix()
        if bin_dir.is_dir() and rel == 'bin' or rel.startswith('bin/'):
            excluded += 1
            continue
        check_safe_rel(rel)
        size = path.stat().st_size
        if size >= MAX_UNCOMPRESSED:
            raise Invalid('data file %s is %d bytes (>= MAX_UNCOMPRESSED %d); '
                          'pack fails closed' % (rel, size, MAX_UNCOMPRESSED))
        members.append((rel, size))
    members.sort()
    return members, excluded


def validate_job_dir(job_dir):
    """Job-dir validation at pack time (O5r artifact-level check)."""
    job_dir = pathlib.Path(job_dir)
    if not job_dir.is_dir():
        raise Invalid('job dir does not exist: %s' % job_dir.name)
    for name in T.DIR_FILES:
        if not (job_dir / name).is_file():
            raise Invalid('job dir %s is missing required file %s'
                          % (job_dir.name, name))
    raw = (job_dir / 'raw.jsonl').read_bytes()
    if not raw:
        raise Invalid('raw.jsonl is empty in %s' % job_dir.name)
    class_key = T.parse_machine_class(
        (job_dir / 'machine.txt').read_text(encoding='utf-8'))
    return class_key


def _write_tar(dest, blobs, names):
    with open(dest, 'wb') as rawf:
        with gzip.GzipFile(filename='', mode='wb', fileobj=rawf,
                           compresslevel=9, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode='w',
                              format=tarfile.GNU_FORMAT) as tar:
                for name in names:
                    body = blobs[name]
                    info = tarfile.TarInfo(name)
                    info.size = len(body)
                    info.mtime = 0
                    info.uid = 0
                    info.gid = 0
                    info.uname = ''
                    info.gname = ''
                    info.mode = 0o644
                    info.type = tarfile.REGTYPE
                    tar.addfile(info, io.BytesIO(body))


def build_package(art_root, tasks_json, out_dir):
    """Pack every dispatch job into out_dir; returns the manifest dict."""
    art_root = pathlib.Path(art_root)
    out_dir = pathlib.Path(out_dir)
    tasks = load_tasks(tasks_json)
    entries, archives, used_names = [], {}, set()
    for t in tasks:
        job_dir = art_root / t['dir']
        class_key = validate_job_dir(job_dir)
        aname = archive_name(t['run_id'], t['run_attempt'])
        if aname in used_names:
            raise Invalid('archive name collision: %s' % aname)
        used_names.add(aname)
        dest = out_dir / aname
        out_dir.mkdir(parents=True, exist_ok=True)
        data, bin_excluded = job_data_members(job_dir)
        blobs = {}
        for rel, _size in data:
            blobs[rel] = pathlib.Path(job_dir, *rel.split('/')).read_bytes()
        mem_bytes = ''.join('%s  %s\n' % (sha256_hex(blobs[rel]), rel)
                            for rel, _s in data).encode('utf-8')
        blobs[MEMBERS_FILE] = mem_bytes
        _write_tar(dest, blobs, sorted(blobs))
        raw = dest.read_bytes()
        entry = {
            'task_id': t['task_id'],
            'run_id': t['run_id'],
            'run_attempt': t['run_attempt'],
            'job': t['job'],
            'artifact_name': t['artifact_name'],
            'class_key': class_key,
            'archive': aname,
        }
        entries.append(entry)
        archives[aname] = {
            'run_id': t['run_id'],
            'run_attempt': t['run_attempt'],
            'job': t['job'],
            'class_key': class_key,
            'data_member_count': len(data),
            'member_count': len(data) + 1,
            'archive_sha256': sha256_hex(raw),
            'compressed_bytes': len(raw),
            'uncompressed_bytes': sum(s for _r, s in data),
            'members_sha256': sha256_hex(mem_bytes),
            'max_member_bytes': max(s for _r, s in data) if data else 0,
            'bin_excluded': bin_excluded,
        }
    dispatches = len({t['run_id'] for t in tasks})
    man = {
        'schema': MANIFEST_SCHEMA,
        'storage': {'policy': STORAGE_POLICY,
                    'max_file_bytes': MAX_UNCOMPRESSED,
                    'manifest_bytes_per_dispatch': MANIFEST_BYTES_PER_DISPATCH},
        'dispatches': dispatches,
        'tasks': entries,
        'archives': archives,
    }
    blob = (json_dumps(man) + '\n').encode('utf-8')
    if len(blob) > MANIFEST_BYTES_PER_DISPATCH * max(1, dispatches):
        raise Invalid('manifest is %d bytes, above the per-dispatch bound '
                      '%d x %d' % (len(blob), MANIFEST_BYTES_PER_DISPATCH,
                                   max(1, dispatches)))
    (out_dir / MANIFEST_NAME).write_bytes(blob)
    return verify_package(out_dir)


def json_dumps(obj):
    return json.dumps(obj, separators=(',', ':'), sort_keys=True)


_jd = json_dumps


# --------------------------------------------------------------- verification
def _expect_keys(obj, keys, what):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise Invalid('%s must have exactly keys %r'
                      % (what, sorted(keys)))


def verify_package(results_dir):
    """Fail-closed verification of a packed results dir; returns the manifest."""
    results_dir = pathlib.Path(results_dir)
    if not results_dir.is_dir():
        raise Invalid('results dir does not exist')
    mp = results_dir / MANIFEST_NAME
    if not mp.is_file():
        raise Invalid('missing %s' % MANIFEST_NAME)
    text = mp.read_bytes().decode('utf-8')
    if '\r' in text:
        raise Invalid('CR byte in %s' % MANIFEST_NAME)
    if not text.endswith('\n'):
        raise Invalid('%s must end with a newline' % MANIFEST_NAME)
    man = P608.strict_json(text)
    _expect_keys(man, MANIFEST_KEYS, 'manifest')
    if man['schema'] != MANIFEST_SCHEMA:
        raise Invalid('manifest schema %r != %r'
                      % (man['schema'], MANIFEST_SCHEMA))
    # byte bound first: a manifest over the per-dispatch budget is rejected
    # before any field-level scrutiny
    _d = man['dispatches']
    if len(mp.read_bytes()) > MANIFEST_BYTES_PER_DISPATCH * \
            max(1, _d if type(_d) is int and _d > 0 else 1):
        raise Invalid('manifest is %d bytes, above the per-dispatch bound '
                      '%d x %s' % (len(mp.read_bytes()),
                                   MANIFEST_BYTES_PER_DISPATCH, _d))
    _expect_keys(man['storage'], STORAGE_KEYS, 'manifest.storage')
    st = man['storage']
    if st['policy'] != STORAGE_POLICY or \
            st['max_file_bytes'] != MAX_UNCOMPRESSED or \
            st['manifest_bytes_per_dispatch'] != MANIFEST_BYTES_PER_DISPATCH:
        raise Invalid('manifest.storage values deviate from the frozen policy')
    tasks, archives = man['tasks'], man['archives']
    if not isinstance(tasks, list) or not isinstance(archives, dict) \
            or not tasks:
        raise Invalid('manifest tasks/archives shape')
    dispatches = man['dispatches']
    if type(dispatches) is not int or dispatches <= 0 \
            or dispatches != len({t['run_id'] for t in tasks}):
        raise Invalid('manifest dispatches count mismatch')
    # tasks: exact keys, uniqueness, canonical sorted order
    seen_ids, seen_names, seen_jobs = set(), set(), set()
    sort_keys_seen = []
    for t in tasks:
        _expect_keys(t, TASK_ENTRY_KEYS, 'manifest task entry')
        if not isinstance(t['task_id'], str) \
                or not TASK_ID_RE.fullmatch(t['task_id']) \
                or t['task_id'] in seen_ids:
            raise Invalid('bad or duplicate task_id: %r' % (t['task_id'],))
        seen_ids.add(t['task_id'])
        for k in ('run_id', 'run_attempt'):
            if type(t[k]) is not int or t[k] <= 0:
                raise Invalid('task %s: %s must be a positive int'
                              % (t['task_id'], k))
        if not isinstance(t['job'], str) or not t['job']:
            raise Invalid('task %s: job must be a non-empty string'
                          % t['task_id'])
        jkey = (t['run_id'], t['run_attempt'], t['job'])
        if jkey in seen_jobs:
            raise Invalid('duplicate (run_id, run_attempt, job): %r' % (jkey,))
        seen_jobs.add(jkey)
        if not isinstance(t['artifact_name'], str) or not t['artifact_name']:
            raise Invalid('task %s: artifact_name' % t['task_id'])
        if t['archive'] in seen_names:
            raise Invalid('duplicate archive %r in manifest tasks'
                          % t['archive'])
        seen_names.add(t['archive'])
        sort_keys_seen.append((t['run_id'], t['run_attempt'], t['job'],
                               t['task_id']))
    if sort_keys_seen != sorted(sort_keys_seen):
        raise Invalid('manifest tasks are not in (run_id, run_attempt, job, '
                      'task_id) sorted order')
    if set(archives) != seen_names:
        raise Invalid('manifest tasks and archives are not 1:1')
    # archive files on disk: exactly manifest + listed archives + extras
    allowed = {MANIFEST_NAME} | seen_names | set(ALLOWED_EXTRA_FILES)
    present = {p.name for p in results_dir.iterdir()}
    if not present <= allowed or not {MANIFEST_NAME} | seen_names <= present:
        raise Invalid('results dir contents %r deviate from the manifest, the '
                      'listed archives and ALLOWED_EXTRA_FILES %r'
                      % (sorted(present), sorted(allowed)))
    # per-archive deep check
    for t in tasks:
        aname = t['archive']
        a = archives[aname]
        _expect_keys(a, ARCHIVE_ENTRY_KEYS, 'manifest archive entry %s' % aname)
        for k in ('run_id', 'run_attempt', 'job', 'class_key'):
            if a[k] != t[k]:
                raise Invalid('archive %s: %s mismatch vs task %s'
                              % (aname, k, t['task_id']))
        apath = results_dir / aname
        raw = apath.read_bytes()
        if sha256_hex(raw) != a['archive_sha256']:
            raise Invalid('archive %s sha256 mismatch (tampered?)' % aname)
        if len(raw) != a['compressed_bytes']:
            raise Invalid('archive %s compressed_bytes mismatch' % aname)
        if a['run_id'] != t['run_id'] or a['run_attempt'] != t['run_attempt']:
            raise Invalid('archive %s name/dispatch mismatch' % aname)
        expected_name = archive_name(a['run_id'], a['run_attempt'])
        if aname != expected_name:
            raise Invalid('archive name %r != deterministic %r'
                          % (aname, expected_name))
        data, mem_bytes, total, maxb = _read_archive(apath)
        if len(data) != a['data_member_count'] \
                or len(data) + 1 != a['member_count'] \
                or total != a['uncompressed_bytes'] or maxb != a['max_member_bytes']:
            raise Invalid('archive %s member statistics mismatch' % aname)
        if maxb >= MAX_UNCOMPRESSED:
            raise Invalid('archive %s has a member >= MAX_UNCOMPRESSED' % aname)
        if total > MAX_UNCOMPRESSED * max(1, len(data)):
            raise Invalid('archive %s uncompressed_bytes above limit' % aname)
        if sha256_hex(mem_bytes) != a['members_sha256']:
            raise Invalid('archive %s members.sha256 digest mismatch' % aname)
        _check_members_index(data, mem_bytes.decode('utf-8'), aname)
        for rel, blob in data.items():
            check_safe_rel(rel)
            if rel in T.DIR_FILES and rel == 'machine.txt':
                if T.parse_machine_class(blob.decode('utf-8')) != a['class_key']:
                    raise Invalid('archive %s machine.txt class != manifest '
                                  'class_key' % aname)
    return man


def _archive_member_names(apath):
    with gzip.open(apath, 'rb') as gf:
        with tarfile.open(fileobj=gf, mode='r:') as tar:
            return {m.name for m in tar.getmembers()}


def _read_archive(apath):
    """Extract one archive in memory; returns ({name: bytes}, members bytes,
    sum of data-member sizes, max data-member size). Fail closed on any
    deviation (names, tar metadata, duplicate members)."""
    data, mem_bytes = {}, None
    with gzip.open(apath, 'rb') as gf:
        with tarfile.open(fileobj=gf, mode='r:') as tar:
            members = tar.getmembers()
            names = [m.name for m in members]
            if names != sorted(names) or len(set(names)) != len(names):
                raise Invalid('archive members are not unique/sorted')
            if MEMBERS_FILE not in names:
                raise Invalid('archive lacks %s' % MEMBERS_FILE)
            for m in members:
                if m.type != tarfile.REGTYPE or not m.isfile():
                    raise Invalid('archive member %s is not a regular file'
                                  % m.name)
                if m.mtime != 0 or m.uid != 0 or m.gid != 0 \
                        or m.uname != '' or m.gname != '' \
                        or m.mode != 0o644:
                    raise Invalid('archive member %s has non-deterministic '
                                  'metadata' % m.name)
                blob = tar.extractfile(m).read()
                if len(blob) != m.size:
                    raise Invalid('archive member %s size mismatch' % m.name)
                if m.name == MEMBERS_FILE:
                    mem_bytes = blob
                else:
                    data[m.name] = blob
    if mem_bytes is None:
        raise Invalid('archive lacks a readable %s' % MEMBERS_FILE)
    total = sum(len(b) for b in data.values())
    maxb = max((len(b) for b in data.values()), default=0)
    return data, mem_bytes, total, maxb


def _check_members_index(data, mem_text, aname):
    lines = mem_text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    else:
        raise Invalid('%s in %s does not end with a newline'
                      % (MEMBERS_FILE, aname))
    names = sorted(data)
    if len(lines) != len(names):
        raise Invalid('%s in %s has %d lines, expected %d'
                      % (MEMBERS_FILE, aname, len(lines), len(names)))
    for line, name in zip(lines, names):
        m = re.match(r'^([0-9a-f]{64})  (.+)$', line)
        if not m:
            raise Invalid('%s line in %s is not `<sha256>  <name>`: %r'
                          % (MEMBERS_FILE, aname, line))
        if m.group(2) != name:
            raise Invalid('%s in %s is not in sorted member order'
                          % (MEMBERS_FILE, aname))
        if sha256_hex(data[name]) != m.group(1):
            raise Invalid('%s line for %s in %s does not match the member '
                          'bytes' % (MEMBERS_FILE, name, aname))


def load_package(results_dir, tmpdir):
    """Verify first, then extract each archive under <tmpdir>/<task_id>/."""
    man = verify_package(results_dir)
    tmpdir = pathlib.Path(tmpdir)
    tmpdir.mkdir(parents=True, exist_ok=True)
    results_dir = pathlib.Path(results_dir)
    out = []
    for t in man['tasks']:
        ex = tmpdir / t['task_id']
        ex.mkdir(parents=True, exist_ok=True)
        with gzip.open(results_dir / t['archive'], 'rb') as gf:
            with tarfile.open(fileobj=gf, mode='r:') as tar:
                for m in tar.getmembers():
                    check_safe_rel(m.name)
                    if m.name == MEMBERS_FILE:
                        continue
                    dest = ex / pathlib.Path(*m.name.split('/'))
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(tar.extractfile(m).read())
        out.append(dict(t, extract_dir=str(ex)))
    return {'manifest': man, 'tasks': out}


# ------------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(
        description='P626 results packer: one deterministic tar.gz per job')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--results', help='results dir for --check')
    ap.add_argument('--art-root')
    ap.add_argument('--tasks-json')
    ap.add_argument('--out-dir')
    sub = ap.add_subparsers(dest='mode')
    b = sub.add_parser('build')
    b.add_argument('--art-root', required=True)
    b.add_argument('--tasks-json', required=True)
    b.add_argument('--out-dir', required=True)
    args = ap.parse_args(argv)
    try:
        if args.selftest:
            return selftest()
        if args.check:
            if not args.results:
                raise Invalid('--check requires --results DIR')
            man = verify_package(args.results)
            text = (pathlib.Path(args.results) / MANIFEST_NAME).read_bytes()
            print('p626_pack_results --check: PASS (%d tasks, %d archives, '
                  '%d dispatches, manifest %d bytes)'
                  % (len(man['tasks']), len(man['archives']),
                     man['dispatches'], len(text)))
            return 0
        if args.mode == 'build':
            man = build_package(args.art_root, args.tasks_json, args.out_dir)
            print('p626_pack_results build: wrote %d archives (%d tasks, '
                  '%d dispatches), %s under %s'
                  % (len(man['archives']), len(man['tasks']),
                     man['dispatches'], MANIFEST_NAME, args.out_dir))
            return 0
    except Void as e:
        print('p626_pack_results: VOID: %s' % e, file=sys.stderr)
        return 1
    except Exception as e:
        print('p626_pack_results: %s' % e, file=sys.stderr)
        return 1
    ap.print_help()
    return 1


# ------------------------------------------------------------------- selftest
def _expect_raises(fn, needles=()):
    try:
        fn()
    except (Exception, SystemExit) as e:
        msg = str(e)
        for n in needles:
            assert n in msg, 'expected %r in message %r' % (n, msg)
        return e
    raise AssertionError('expected the call to fail closed')


def _write_tasks(path, entries):
    import json
    path.write_text(json.dumps(entries) + '\n', encoding='utf-8', newline='\n')


def _task(task_id, dirn, run_id, run_attempt):
    return {'task_id': task_id, 'dir': dirn, 'run_id': run_id,
            'run_attempt': run_attempt, 'job': JOB_DEFAULT,
            'artifact_name': 'p626-slot-results'}


def selftest():
    for bad in ('', '..', '../x', 'a/b', 'a\\b', 'C:x', '.x', 'a\n'):
        assert not TASK_ID_RE.fullmatch(bad), bad
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        art = root / 'art'
        # (1) build from three synthetic jobs, incl. bin/ exclusion
        for case, dirn in (('pass', 'p_pass'), ('breach', 'p_breach')):
            T.synthetic_job(art / dirn, case)
        bindir = art / 'p_bin'
        T.synthetic_job(bindir, 'pass')
        (bindir / 'bin').mkdir()
        (bindir / 'bin' / 'g1_wild_judge').write_bytes(b'binary\n')
        (bindir / 'bin.sha256').write_text('0' * 64 + '  g1_wild_judge\n',
                                           encoding='utf-8', newline='\n')
        tasks = [_task('t_pass', 'p_pass', 101, 1),
                 _task('t_breach', 'p_breach', 101, 2),
                 _task('t_bin', 'p_bin', 102, 1)]
        tjson = root / 'tasks.json'
        _write_tasks(tjson, tasks)
        out1 = root / 'results1'
        man = build_package(art, tjson, out1)
        assert len(man['archives']) == 3 and len(man['tasks']) == 3
        assert man['dispatches'] == 2
        verify_package(out1)
        cls = T.parse_machine_class((art / 'p_pass' / 'machine.txt')
                                    .read_text(encoding='utf-8'))
        assert all(t['class_key'] == cls for t in man['tasks'])
        abin = man['archives'][archive_name(102, 1)]
        assert abin['bin_excluded'] == 1 and 'bin/g1_wild_judge' not in \
            _archive_member_names(out1 / archive_name(102, 1))
        assert 'bin.sha256' in _archive_member_names(
            out1 / archive_name(102, 1))
        # (2) determinism
        out2 = root / 'results2'
        man2 = build_package(art, tjson, out2)
        assert _jd(man) == _jd(man2), 'manifest not deterministic'
        for a in man['archives']:
            assert (out1 / a).read_bytes() == (out2 / a).read_bytes(), a
        # (3) load_package roundtrip
        task_dirs = {t['task_id']: t['dir'] for t in tasks}
        got = load_package(out1, root / 'extract')
        assert len(got['tasks']) == 3
        for t in got['tasks']:
            src = art / task_dirs[t['task_id']] / 'raw.jsonl'
            dst = pathlib.Path(t['extract_dir']) / 'raw.jsonl'
            assert src.read_bytes() == dst.read_bytes(), t['task_id']
        # (4) negatives
        def rebuilt(mut_tasks=None):
            _write_tasks(tjson, mut_tasks or tasks)
            o = root / 'neg_out'
            return build_package(art, tjson, o)

        # duplicate (run_id, run_attempt, job)
        dup = [dict(tasks[0]), _task('t_dup', 'p_breach', 101, 1)]
        _expect_raises(lambda: rebuilt(dup), ('duplicate',))
        # unknown key in tasks.json
        bad = [dict(tasks[0], extra=1)]
        _expect_raises(lambda: rebuilt(bad), ('keys',))
        # missing required file in a job dir
        (art / 'p_pass' / 'machine.txt').unlink()
        _expect_raises(lambda: rebuilt(), ('machine.txt',))
        T.synthetic_job(art / 'p_pass', 'pass')
        # unparsable cpu_model
        mp = art / 'p_breach' / 'machine.txt'
        keep = mp.read_text(encoding='utf-8')
        mp.write_text('cpu_model: \n', encoding='utf-8', newline='\n')
        _expect_raises(lambda: rebuilt(), ('O5r',))
        mp.write_text(keep, encoding='utf-8', newline='\n')
        # oversize file (MAX_UNCOMPRESSED monkeypatched to 64)
        old_max = MAX_UNCOMPRESSED
        SELF = sys.modules[__name__]
        SELF.MAX_UNCOMPRESSED = 64
        try:
            _expect_raises(lambda: rebuilt(), ('MAX_UNCOMPRESSED',))
        finally:
            SELF.MAX_UNCOMPRESSED = old_max
        # CLI build must fail closed on a bad tasks.json
        badjson = root / 'bad.json'
        badjson.write_text('[{"nope": 1}]', encoding='utf-8', newline='\n')
        rc = main(['build', '--art-root', str(art), '--tasks-json',
                   str(badjson), '--out-dir', str(root / 'neg_cli')])
        assert rc == 1, rc

        # results-dir negatives against out1
        def reverify():
            return verify_package(out1)
        # tampered archive byte
        apath = out1 / archive_name(101, 1)
        keepa = apath.read_bytes()
        apath.write_bytes(keepa[:-1] + bytes([keepa[-1] ^ 0x01]))
        _expect_raises(reverify, ('sha256',))
        apath.write_bytes(keepa)
        # extra unexpected file
        (out1 / 'stray.txt').write_text('x\n', encoding='utf-8', newline='\n')
        _expect_raises(reverify, ('contents',))
        (out1 / 'stray.txt').unlink()
        # missing archive file
        keepb = apath.read_bytes()
        apath.unlink()
        _expect_raises(reverify, ())
        apath.write_bytes(keepb)
        # swapped task order in the manifest
        mtext = (out1 / MANIFEST_NAME).read_text(encoding='utf-8')
        man3 = json.loads(mtext)
        man3['tasks'] = [man3['tasks'][1], man3['tasks'][0],
                         man3['tasks'][2]]
        (out1 / MANIFEST_NAME).write_text(
            _jd(man3) + '\n', encoding='utf-8', newline='\n')
        _expect_raises(reverify, ('sorted order',))
        # added key in the manifest
        man4 = json.loads(mtext)
        man4['extra_key'] = 1
        (out1 / MANIFEST_NAME).write_text(
            _jd(man4) + '\n', encoding='utf-8', newline='\n')
        _expect_raises(reverify, ('keys',))
        # restore the good manifest, then the per-dispatch byte bound
        (out1 / MANIFEST_NAME).write_text(
            mtext, encoding='utf-8', newline='\n')
        # manifest exceeding the per-dispatch byte bound
        old_bpd = MANIFEST_BYTES_PER_DISPATCH
        sys.modules[__name__].MANIFEST_BYTES_PER_DISPATCH = 8
        try:
            _expect_raises(reverify, ('per-dispatch bound',))
        finally:
            sys.modules[__name__].MANIFEST_BYTES_PER_DISPATCH = old_bpd
        # --check CLI passes on a good package and prints PASS
        rc = main(['--check', '--results', str(out1)])
        assert rc == 0, rc
    print('P626 pack results selftest OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
