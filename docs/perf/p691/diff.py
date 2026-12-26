"""Per (source file, function) Ir difference of two callgrind_annotate outputs.

usage: python3 -I diff.py <base.txt> <head.txt>
"""
import collections, re, sys

# The first event is Ir; the others (each `n (p%)`, `0` or `.`) are skipped.
CELL = r'(?:[\d,]+(?:\s*\(\s*[\d.]+%\))?|\.)'
ROW = re.compile(r'^\s*([\d,]+)(?:\s*\(\s*[\d.]+%\))?(?:\s+' + CELL + r')*\s+(\S+?):(.+?)(?:\s+\[[^\]]*\])?$')


def read(path):
    out = collections.Counter()
    for line in open(path, encoding='utf-8', errors='replace'):
        if line.startswith('-- Auto-annotated source'):
            break
        m = ROW.match(line.rstrip('\n'))
        if m:
            file = m[2].rsplit('/', 1)[-1]
            func = re.sub(r'::h[0-9a-f]{16}', '', m[3])
            out[file + ':' + func] += int(m[1].replace(',', ''))
    assert out, path
    return out


base, head = read(sys.argv[1]), read(sys.argv[2])
print(f'total base {sum(base.values())} head {sum(head.values())} '
      f'delta {sum(head.values()) - sum(base.values()):+}')
rows = sorted((head[k] - base[k], k) for k in set(base) | set(head))
for delta, key in sorted(rows, key=lambda r: -abs(r[0]))[:40]:
    print(f'{delta:+8} {base[key]:8} {head[key]:8}  {key}')
