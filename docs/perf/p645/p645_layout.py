#!/usr/bin/env python3
"""P645 link-order randomizer for MSVC (task #590); design section 4.

  shim   --dir DIR                 write DIR/linkwrap.bat (the rustc linker)
  wrap   ARGS...                   called by the shim: capture inputs, then link
  relink --capture DIR --build A|B --bin-dir DIR --layouts FILE --stats FILE

Code sections of the captured COFF objects get the name `.text$xy`, seeded by
the leader symbol; the linker orders grouped sections by the suffix after `$`.
Names have the same 8 bytes, so every offset and size stays. Standard library
only; run with `python -B -I -X utf8`.
"""
import argparse
import bisect
import hashlib
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys

ALPHABET = '0123456789abcdefghijklmnopqrstuvwxyz'   # ASCII order
CODE = 0x20                                         # IMAGE_SCN_CNT_CODE
INPUT_SUFFIXES = ('.o', '.obj', '.rlib', '.lib', '.def', '.res', '.natvis')
PREFIXES = ('/DEF:', '/NATVIS:', '/WHOLEARCHIVE:')
AR_MAGIC = b'!<arch>\n'
BIGOBJ_ID = bytes.fromhex('c7a1bad1eebaa94baf20faf66aa4dcb8')
ORDER_MIN_PAIRS, ORDER_MIN_SHARE = 500, 0.99


class LayoutError(Exception):
    pass


def bucket(seed, key):
    n = int.from_bytes(hashlib.sha256(('%d|%s' % (seed, key)).encode('utf-8',
                       'surrogateescape')).digest()[:8], 'big') % len(ALPHABET) ** 2
    return ALPHABET[n // len(ALPHABET)] + ALPHABET[n % len(ALPHABET)]


def shuffled(name):
    return name in ('.text', '.text$mn') or name.startswith(('.text.', '.text$unlikely'))


# ------------------------------------------------------------------- COFF
def patch_coff(data, base, size, seed, label, stats, buckets):
    """Rename the code sections of the object at data[base:base+size] in place;
    other data is left alone (bitcode is counted). `buckets`: function symbol -> suffix (None once two suffixes collide)."""
    if size < 20:
        return
    sig1, sig2 = struct.unpack_from('<HH', data, base)
    if sig1 == 0 and sig2 == 0xFFFF:
        if size < 56 or bytes(data[base + 12:base + 28]) != BIGOBJ_ID:
            return                                  # import object
        nsec, symoff, nsym = struct.unpack_from('<III', data, base + 44)
        sec0, symsize = base + 56, 20
    elif sig1 == 0x8664:
        nsec = sig2
        symoff, nsym = struct.unpack_from('<II', data, base + 8)
        sec0 = base + 20 + struct.unpack_from('<H', data, base + 16)[0]
        symsize = 18
    else:
        if bytes(data[base:base + 4]) in (b'BC\xc0\xde', b'\xde\xc0\x17\x0b'):
            # link.exe cannot read bitcode, so it is never linked code
            stats['bitcode'] = stats.get('bitcode', 0) + 1
        return                                      # rmeta, other data
    strings = base + symoff + nsym * symsize

    def text_at(off):
        end = data.index(b'\0', off)
        return bytes(data[off:end]).decode('utf-8', 'surrogateescape')

    def symbol_name(off):
        if bytes(data[off:off + 4]) == b'\0\0\0\0':
            return text_at(strings + struct.unpack_from('<I', data, off + 4)[0])
        return bytes(data[off:off + 8]).rstrip(b'\0').decode('utf-8', 'surrogateescape')

    sections = {}
    for i in range(nsec):
        head = sec0 + 40 * i
        name = bytes(data[head:head + 8]).rstrip(b'\0').decode('ascii', 'replace')
        if name.startswith('/') and name[1:].isdigit():
            name = text_at(strings + int(name[1:]))
        if struct.unpack_from('<I', data, head + 36)[0] & CODE:
            if shuffled(name):
                sections[i + 1] = {'head': head, 'name': name, 'def': None,
                                   'leader': None, 'functions': []}
            elif name.startswith('.text'):
                stats['kept'][name] = stats['kept'].get(name, 0) + 1
    i = 0
    while i < nsym:
        off = base + symoff + i * symsize
        value = struct.unpack_from('<I', data, off + 8)[0]
        if symsize == 18:
            section, kind, cls, aux = struct.unpack_from('<hHBB', data, off + 12)
        else:
            section, kind, cls, aux = struct.unpack_from('<iHBB', data, off + 12)
        s = sections.get(section)
        if s is not None:
            name = symbol_name(off)
            if cls == 3 and value == 0 and aux and name == s['name']:
                s['def'] = off
            elif cls in (2, 3):
                s['leader'] = s['leader'] or name
                if value == 0 and kind == 0x20:
                    s['functions'].append(name)
        i += 1 + aux
    for index, s in sections.items():
        xy = bucket(seed, s['leader'] or '%s#%d' % (label, index))
        new = ('.text$' + xy).encode('ascii')
        data[s['head']:s['head'] + 8] = new
        if s['def'] is not None:
            data[s['def']:s['def'] + 8] = new
        stats['renamed'] += 1
        for f in s['functions']:
            buckets[f] = xy if buckets.get(f, xy) == xy else None


def archive_members(data):
    """(label, offset, size) of the ordinary members of a COFF/GNU archive."""
    pos = len(AR_MAGIC)
    while pos + 60 <= len(data):
        head = bytes(data[pos:pos + 60])
        if head[58:60] != b'`\n':
            raise LayoutError('bad archive header at %d' % pos)
        name = head[:16].decode('ascii', 'replace').rstrip()
        size = int(head[48:58])
        if name not in ('/', '//', '/<ECSYMBOLS>/'):
            yield '%s@%d' % (name, pos), pos + 60, size
        pos += 60 + size + (size & 1)


def patch_file(data, seed, label, stats, buckets):
    if bytes(data[:len(AR_MAGIC)]) == AR_MAGIC:
        for member, off, size in archive_members(data):
            patch_coff(data, off, size, seed, label + ':' + member, stats, buckets)
    else:
        patch_coff(data, 0, len(data), seed, label, stats, buckets)


# -------------------------------------------------------------- map, disasm
_SYM = re.compile(r'^\s*([0-9a-f]{4}):[0-9a-f]{8}\s+(\S+)\s+([0-9a-f]{16})'
                  r'\s+(f\s+)?(?:i\s+)?(.*?)\s*$')


def parse_map(text):
    """Function symbols (address, name, lib:object), sorted by address."""
    out = []
    for line in text.splitlines():
        m = _SYM.match(line)
        if m and m.group(4) and m.group(1) != '0000':
            out.append((int(m.group(3), 16), m.group(2), m.group(5)))
    return sorted(out)


def order_evidence(symbols, buckets):
    """(order hash, pairs checked, non-descending pairs). Names and addresses
    that occur twice (static twins, identical-code folding) are not checked."""
    names, addrs = {}, {}
    for addr, name, _obj in symbols:
        names[name] = names.get(name, 0) + 1
        addrs[addr] = addrs.get(addr, 0) + 1
    seq = [buckets[n] for a, n, _o in symbols
           if names[n] == 1 and addrs[a] == 1 and buckets.get(n)]
    digest = hashlib.sha256('\n'.join(n for _a, n, _o in symbols).encode(
        'utf-8', 'surrogateescape')).hexdigest()
    return digest, max(len(seq) - 1, 0), sum(x <= y for x, y in zip(seq, seq[1:]))


_PREFETCHW = re.compile(r'^\s*([0-9A-Fa-f]{16}):\s+prefetchw\b')


def prefetch_symbols(disasm, symbols):
    """Symbols holding `prefetchw`, one entry per instruction; mimalloc's own
    objects are left out."""
    addrs = [s[0] for s in symbols]
    out = []
    for line in disasm.splitlines():
        m = _PREFETCHW.match(line)
        if not m:
            continue
        i = bisect.bisect_right(addrs, int(m.group(1), 16)) - 1
        name, obj = (symbols[i][1], symbols[i][2]) if i >= 0 else ('?', '?')
        if 'mimalloc' not in obj:
            out.append(name)
    return out


# ------------------------------------------------------------------- wrapper
def read_args(args):
    out = []
    for a in args:
        if not a.startswith('@'):
            out.append(a)
            continue
        raw = pathlib.Path(a[1:]).read_bytes()
        text = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff')
                          else 'utf-8-sig')
        for line in text.splitlines():
            if line.startswith('"') and line.endswith('"') and len(line) > 1:
                line = line[1:-1].replace('\\"', '"')
            if line:
                out.append(line)
    return out


def write_response(path, args):
    text = ''.join('"%s"\n' % a.replace('"', '\\"') for a in args)
    path.write_text(text, encoding='utf-16', newline='\n')


def split_input(arg):
    for p in PREFIXES:
        if arg.upper().startswith(p):
            return arg[:len(p)], arg[len(p):]
    return '', arg


def capture(args, dest):
    """Copy every file input into dest; returns the argument rows
    [prefix, value, captured relative path or None]."""
    libpaths = [a[len('/LIBPATH:'):] for a in args
                if a.upper().startswith('/LIBPATH:')]
    rows, n = [], 0
    for arg in args:
        prefix, value = split_input(arg)
        found = None
        if value.lower().endswith(INPUT_SUFFIXES) and not arg.upper().startswith(
                ('/OUT:', '/IMPLIB:', '/PDB')):
            tries = [value]
            if not os.path.dirname(value):   # a native lib found through /LIBPATH
                tries += [os.path.join(d, value) for d in libpaths
                          if 'target' in pathlib.Path(d).parts]
            found = next((t for t in tries if os.path.isfile(t)), None)
        rel = None
        if found:
            n += 1
            rel = 'in/%d/%s' % (n, os.path.basename(found))
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(found, dest / rel)
        rows.append([prefix, value, rel])
    return rows


def find_link():
    for d in os.environ.get('PATH', '').split(os.pathsep):
        if d and all(os.path.isfile(os.path.join(d, f)) for f in ('link.exe', 'cl.exe')):
            return os.path.join(d, 'link.exe')
    where = os.path.join(os.environ.get('ProgramFiles(x86)', ''),
                         'Microsoft Visual Studio', 'Installer', 'vswhere.exe')
    found = subprocess.run(
        [where, '-latest', '-find', r'VC\Tools\MSVC\**\bin\Hostx64\x64\link.exe'],
        capture_output=True, text=True).stdout.splitlines()
    if not found:
        raise LayoutError('no MSVC link.exe')
    return found[-1]


def wrap(argv):
    dest = pathlib.Path(os.environ['P645_CAPTURE'])
    dest.mkdir(parents=True, exist_ok=True)
    link = find_link()
    rows = capture(read_args(argv), dest)
    env = {k: v for k, v in os.environ.items()
           if k.upper() in ('LIB', 'LIBPATH', 'PATH')}
    (dest / 'link.json').write_text(json.dumps(
        {'link': link, 'cwd': os.getcwd(), 'rows': rows, 'env': env}),
        encoding='utf-8')
    return subprocess.run([link] + argv).returncode


# -------------------------------------------------------------------- relink
def relink(capture_dir, build, bin_dir, layouts, stats_path, seeds=12):
    cap = pathlib.Path(capture_dir)
    info = json.loads((cap / 'link.json').read_text(encoding='utf-8'))
    out_dir = pathlib.Path(bin_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update(info['env'])
    dumpbin = str(pathlib.Path(info['link']).with_name('dumpbin.exe'))
    for seed in range(1, seeds + 1):
        work = cap / 'work'
        stats, buckets = {'renamed': 0, 'kept': {}}, {}
        exe = out_dir / ('%s%d.exe' % (build, seed))
        mapfile = exe.with_suffix('.map')
        args = []
        for prefix, value, rel in info['rows']:
            if rel:
                data = bytearray((cap / rel).read_bytes())
                if rel.lower().endswith(('.o', '.obj', '.rlib', '.lib')):
                    patch_file(data, seed, os.path.basename(rel), stats, buckets)
                target = work / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                args.append(prefix + str(target.resolve()))
            elif value.upper().startswith('/OUT:'):
                args.append('/OUT:%s' % exe)
            else:
                args.append(prefix + value)
        args.append('/MAP:%s' % mapfile)
        response = (cap / 'relink.rsp').resolve()
        write_response(response, args)
        done = subprocess.run([info['link'], '@%s' % response], cwd=info['cwd'],
                              env=env, capture_output=True, text=True,
                              errors='replace')
        if done.returncode:
            raise LayoutError('link %s%d failed: %s' % (build, seed,
                              (done.stdout + done.stderr)[-4000:]))
        symbols = parse_map(mapfile.read_text(encoding='utf-8', errors='replace'))
        order, pairs, good = order_evidence(symbols, buckets)
        disasm = subprocess.run([dumpbin, '/nologo', '/disasm:nobytes', str(exe)],
                                env=env, capture_output=True, text=True,
                                errors='replace', check=True).stdout
        if not re.search(r'^\s*[0-9A-F]{16}:', disasm, re.M):
            raise LayoutError('dumpbin gave no disassembly')
        found = prefetch_symbols(disasm, symbols)
        with open(layouts, 'a', encoding='utf-8', newline='\n') as f:
            f.write('%s %d %s %d %s %d %d %d\n' % (
                build, seed, hashlib.sha256(exe.read_bytes()).hexdigest(),
                len(found), order, stats['renamed'], pairs, good))
        with open(stats_path, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps({'build': build, 'seed': seed,
                                'kept_code_sections': stats['kept'],
                                'bitcode_members': stats.get('bitcode', 0),
                                'prefetchw_in': sorted(set(found))[:40]}) + '\n')
        print('p645 relink %s%d: renamed %d, order %d/%d, prefetchw %d'
              % (build, seed, stats['renamed'], good, pairs, len(found)))
        shutil.rmtree(work)


def main():
    if sys.argv[1:2] == ['wrap']:
        return wrap(sys.argv[2:])
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    sub.add_parser('shim').add_argument('--dir', required=True)
    p = sub.add_parser('relink')
    for o in ('--capture', '--build', '--bin-dir', '--layouts', '--stats'):
        p.add_argument(o, required=True)
    a = ap.parse_args()
    if a.mode == 'shim':
        d = pathlib.Path(a.dir).resolve()
        d.mkdir(parents=True, exist_ok=True)
        (d / 'linkwrap.bat').write_text(
            '@"%s" -B -I -X utf8 "%s" wrap %%*\n'
            % (sys.executable, pathlib.Path(__file__).resolve()),
            encoding='utf-8', newline='\r\n')
    else:
        relink(a.capture, a.build, a.bin_dir, a.layouts, a.stats)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except LayoutError as e:
        print('p645_layout: %s' % e, file=sys.stderr)
        sys.exit(3)
