#!/usr/bin/env python3
"""Shared packing and hashing of the P631 and P632 evidence packages. Stdlib only."""
import gzip
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import subprocess
import tarfile

MACHINE_PATH = re.compile(rb'[A-Za-z]:[\\/](?:Users|dev|a)[\\/]|/home/|/Users/|/mnt/[a-z]/')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lf(data):
    return data.replace(b'\r\n', b'\n')


def scrub(data):
    """Runner paths of a CI host become placeholders."""
    data = data.replace(b'/home/runner/work/sefer-alloc/sefer-alloc', b'<repo>')
    return data.replace(b'/home/runner', b'<runner>')


def write(path, data):
    assert not MACHINE_PATH.search(data), 'machine path in %s' % path.name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def write_tar(path, files):
    """Deterministic .tar.gz of {name: bytes}."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w', format=tarfile.USTAR_FORMAT) as tar:
        for name in sorted(files):
            assert not MACHINE_PATH.search(files[name]), 'machine path in %s:%s' % (path.name, name)
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(files[name]), 0o644
            tar.addfile(info, io.BytesIO(files[name]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw.getvalue(), 9, mtime=0))


def unpack(folder, dest):
    """Every <name>.tar.gz of folder into dest/<name>/; returns the directories, sorted."""
    out = []
    for path in sorted(folder.glob('*.tar.gz')):
        target = dest / path.name[:-len('.tar.gz')]
        target.mkdir(parents=True)
        with tarfile.open(path) as tar:
            for member in tar.getmembers():
                assert member.isfile() and pathlib.PurePosixPath(member.name).name == member.name
                (target / member.name).write_bytes(tar.extractfile(member).read())
        out.append(target)
    return sorted(out, key=lambda p: p.name)


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True,
                          capture_output=True).stdout


def git_files(package, stages, base):
    """Workflow text, source patch and frozen scripts of each archive tag."""
    repo = package.parents[2]
    for stage, (tag, workflow, scripts) in stages.items():
        write(package / ('workflow_%s.yml.txt' % stage),
              git(repo, 'show', '%s:%s' % (tag, workflow)))
        write(package / ('source_%s.patch' % stage),
              git(repo, 'diff', base, tag, '--', 'crates', 'Cargo.toml', 'examples'))
        for name in scripts:
            write(package / 'frozen' / stage / pathlib.PurePosixPath(name).name,
                  git(repo, 'show', '%s:%s' % (tag, name)))


def files_of(package):
    return sorted(p for p in package.rglob('*') if p.is_file()
                  and p.name != 'manifest.sha256.json' and '__pycache__' not in p.parts)


def digest(path):
    data = path.read_bytes()
    return sha(data if path.suffix == '.gz' else lf(data))


def write_manifest(package):
    table = {p.relative_to(package).as_posix(): digest(p) for p in files_of(package)}
    write(package / 'manifest.sha256.json',
          (json.dumps(table, indent=1, sort_keys=True) + '\n').encode())


def manifest_errors(package):
    want = json.loads((package / 'manifest.sha256.json').read_text(encoding='utf-8'))
    got = {p.relative_to(package).as_posix(): digest(p) for p in files_of(package)}
    return ['manifest: %s differs, is missing or is not listed' % name
            for name in sorted(set(want) | set(got)) if want.get(name) != got.get(name)]


def write_originals(package, originals):
    write(package / 'originals.sha256.json',
          (json.dumps(originals, indent=1, sort_keys=True) + '\n').encode())


def module(path):
    spec = importlib.util.spec_from_file_location('frozen_' + sha(str(path).encode())[:8], path)
    out = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(out)
    return out


def module_from_git(package, tag, name):
    """A frozen script straight from its tag (packing only)."""
    scope = {'__name__': 'frozen_git'}
    exec(compile(git(package.parents[2], 'show', '%s:%s' % (tag, name)), name, 'exec'), scope)
    return type('Frozen', (), {k: staticmethod(v) if callable(v) else v
                               for k, v in scope.items()})


def text(path):
    return path.read_text(encoding='utf-8-sig').replace('\r\n', '\n')


def same_output(name, got, want):
    if got.rstrip('\n') == want.rstrip('\n'):
        return []
    a, b = got.splitlines(), want.splitlines()
    n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return ['%s: frozen script output differs from line %d' % (name, n + 1)]
