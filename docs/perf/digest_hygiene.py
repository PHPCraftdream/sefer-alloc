#!/usr/bin/env python3
"""Shared fail-closed hygiene helpers for docs/perf results digests (task #535).

Imported by path from p610/p613/p615_results_digest.py under `python -I`
(the script directory is not on sys.path). Standard library only.
"""
import gzip
import hashlib
import importlib.util
import io
import re
import sys
import tarfile


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def gzip_bytes_deterministic(data):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(data)
    return buf.getvalue()


def tar_bytes_deterministic(member_data):
    """PAX tar over list of (name, bytes), already sorted; uid/gid 0, mtime 0."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for name, data in member_data:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def tar_gz_bytes_deterministic(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, data in sorted(members):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mtime, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname = (
                len(data), 0, 0o644, 0, 0, "", "")
            tf.addfile(ti, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0, compresslevel=9) as gz:
        gz.write(buf.getvalue())
    return out.getvalue()


def begin_marker(tag, name):
    return "<!-- GENERATED:%s:%s BEGIN -->" % (tag, name)


def end_marker(tag, name):
    return "<!-- GENERATED:%s:%s END -->" % (tag, name)


def render_block(tag, name, text):
    return "%s\n%s\n%s" % (begin_marker(tag, name), text, end_marker(tag, name))


def parse_generated_blocks(text, tag, fail):
    """Parse every GENERATED:TAG:<name> BEGIN/END block; fail closed on
    malformed, nested, unmatched, duplicate or stray tag markers."""
    prefix = "<!-- GENERATED:%s:" % tag
    markers = list(re.finditer(
        r"<!-- GENERATED:%s:([^\n]*?) (BEGIN|END) -->" % re.escape(tag), text))
    if text.count(prefix) != len(markers):
        fail("malformed or unmatched GENERATED:%s marker" % tag)
    out = {}
    open_name = None
    open_body = None
    for m in markers:
        name, kind = m.group(1), m.group(2)
        if not name or any(c.isspace() for c in name):
            fail("malformed GENERATED:%s marker name" % tag)
        if kind == "BEGIN":
            if open_name is not None:
                fail("nested GENERATED:%s block: %s inside %s"
                     % (tag, name, open_name))
            if text[m.end():m.end() + 1] != "\n":
                fail("GENERATED:%s:%s BEGIN not followed by newline" % (tag, name))
            if name in out:
                fail("duplicate GENERATED:%s block: %s" % (tag, name))
            open_name, open_body = name, m.end() + 1
        else:
            if open_name != name:
                fail("unmatched GENERATED:%s END: %s" % (tag, name))
            if m.start() == 0 or text[m.start() - 1:m.start()] != "\n" \
                    or m.start() - 1 < open_body:
                fail("GENERATED:%s:%s END not preceded by a body newline"
                     % (tag, name))
            out[name] = text[open_body:m.start() - 1]
            open_name = None
            open_body = None
    if open_name is not None:
        fail("unclosed GENERATED:%s block: %s" % (tag, open_name))
    return out


def require_report_blocks(text, tag, expected, fail, what="report"):
    found = parse_generated_blocks(text, tag, fail)
    missing = sorted(set(expected) - set(found))
    if missing:
        fail("%s is missing GENERATED blocks: %s" % (what, missing))
    extra = sorted(set(found) - set(expected))
    if extra:
        fail("%s has stale/unexpected GENERATED blocks: %s" % (what, extra))
    for name in sorted(expected):
        if found[name] != expected[name]:
            fail("GENERATED block mismatch vs %s: %s" % (what, name))


def require_no_cr(paths, fail, what="text file"):
    seen = set()
    for path in paths:
        if path in seen:
            continue
        seen.add(path)
        if b"\r" in path.read_bytes():
            fail("CR byte in %s: %s" % (what, path.name))
