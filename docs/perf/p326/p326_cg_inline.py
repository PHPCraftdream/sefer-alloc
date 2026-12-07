#!/usr/bin/env python3
"""P326: per-instruction memory events of the hot functions with the INLINE CHAIN of each hot instruction.

usage: p326_cg_inline.py CALLGRIND_OUT --bin BINARY [--top N] [--fn SUBSTR ...]
       p326_cg_inline.py --selftest

CALLGRIND_OUT: raw output made with `--dump-instr=yes --cache-sim=yes` on a binary with line tables. For every selected
function the instructions with most D1/LL read misses are resolved with addr2line -i (the whole inline chain: the callee that
holds the load and the sefer call site) and objdump (the instruction). The load address of a position-independent binary is
found by trying known bases and accepting the one whose outermost frame is the function itself. Call records (`calls=` and
the cost line after it) are inclusive call costs and are skipped.
"""
import gzip
import re
import subprocess
import sys

DEFAULT_FN = ("find_segment_with_free_impl", "flush_class_internal", "lane_bank_chance", "lane_second_chance",
              "try_carve_batch", "drain_sidecar_ingress")
BASES = (0x108000, 0x400000, 0x0, 0x555555554000)
ID = re.compile(r"\((\d+)\)\s*(.*)$")
TOK = re.compile(r"0x[0-9a-fA-F]+|\d+|[+-]\d+|\*")


def parse(text):
    """-> (events, {(fn, addr): [costs]}); addr is an int."""
    events, names, npos = [], {}, 2
    ipos = 0
    cur = None
    skip = False
    prev = [0, 0]
    out = {}
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("positions:"):
            p = s.split(":", 1)[1].split()
            npos, ipos = len(p), (p.index("instr") if "instr" in p else 0)
            prev = [0] * npos
            continue
        if s.startswith("events:"):
            events = s.split(":", 1)[1].split()
            continue
        if s.startswith("fn=") or s.startswith("cfn="):
            body = s.split("=", 1)[1].strip()
            m = ID.match(body)
            if m and m.group(2):
                names[m.group(1)] = m.group(2)
                nm = m.group(2)
            elif m:
                nm = names.get(m.group(1))
            else:
                nm = body
            if s.startswith("fn="):
                cur, skip = nm, False
            continue
        if s.startswith("calls="):
            skip = True
            continue
        toks = s.split()
        if not all(TOK.fullmatch(t) for t in toks) or cur is None or len(toks) < npos:
            continue
        pos = []
        for i, t in enumerate(toks[:npos]):
            if t == "*":
                pos.append(prev[i])
            elif t[0] in "+-" and len(t) > 1:
                pos.append(prev[i] + int(t))
            else:
                pos.append(int(t, 16) if t.startswith("0x") else int(t))
        prev = pos
        if skip:
            skip = False
            continue
        ev = [int(x) for x in toks[npos:]] + [0] * (len(events) - len(toks[npos:]))
        slot = out.setdefault((cur, pos[ipos]), [0] * len(events))
        for i, v in enumerate(ev[: len(events)]):
            slot[i] += v
    return events, out


def short(fn):
    return fn.split("::")[-1].split("<")[0].strip()


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout


def clean(line):
    """Shorten the file paths of an addr2line line, keep the function name."""
    line = re.sub(r"/\S*?/crates/", "crates/", line)
    return re.sub(r"/rustc/[0-9a-f]+/library/", "library/", line)


def chain(binary, addr):
    return [clean(l.strip()) for l in run(["addr2line", "-i", "-f", "-C", "-p", "-e", binary, hex(addr)]).splitlines() if l.strip()]


def nm_addrs(binary, sub):
    """Addresses of the defined symbols whose demangled name ends in `sub` (optionally followed by a hash)."""
    out = []
    for l in run(["nm", "-C", "-n", "--defined-only", binary]).splitlines():
        p = l.split(" ", 2)
        if len(p) == 3 and re.fullmatch(r"[0-9a-fA-F]+", p[0]) and re.search(r"(^|::)" + re.escape(sub) + r"(::h[0-9a-f]+)?$", p[2]):
            out.append(int(p[0], 16))
    return out


def find_base(binary, fn, lo, hot):
    """base such that (callgrind address - base) is the virtual address in BINARY; validated by the outermost frame."""
    cands = [lo - s for s in nm_addrs(binary, short(fn))] + list(BASES)
    for b in cands:
        c = chain(binary, hot - b)
        if c and short(fn) in c[-1].split(" at ")[0].replace("(inlined by) ", ""):
            return b
    return None


def report(events, cost, binary, top, fns):
    ix = {e: i for i, e in enumerate(events)}
    key = [ix[e] for e in ("DLmr", "D1mr") if e in ix]
    lines = []
    base = None
    for sub in fns:
        rows = sorted(((a, v) for (f, a), v in cost.items() if sub in f), key=lambda kv: tuple(-kv[1][i] for i in key))
        if not rows:
            continue
        fn = next(f for (f, a) in cost if sub in f)
        lines += ["", f"### {sub}: instructions by LL/D1 read misses", ""]
        if base is None and binary:
            lo = min(a for (f, a) in cost if f == fn)
            base = find_base(binary, fn, lo, rows[0][0])
            lines.append(f"load base: {hex(base) if base is not None else 'NOT FOUND (no addr2line match)'}")
        for a, v in rows[:top]:
            lines.append("- " + " ".join(f"{e}={v[ix[e]]}" for e in ("Ir", "D1mr", "DLmr") if e in ix) + f" at {hex(a)}")
            if binary and base is not None:
                for c in chain(binary, a - base)[:6]:
                    lines.append(f"    - {c}")
                dis = run(["objdump", "-d", "-C", "--no-show-raw-insn", f"--start-address={hex(a - base)}",
                           f"--stop-address={hex(a - base + 6)}", binary]).splitlines()
                ins = [l.strip() for l in dis if re.match(r"\s*[0-9a-f]+:\s", l)]
                if ins:
                    lines.append(f"    - insn: {ins[0]}")
    return "\n".join(lines) + "\n"


def selftest():
    sample = "\n".join([
        "positions: instr line", "events: Ir D1mr DLmr",
        "fn=(1) <a::B>::foo", "0x100 7 5 1 0", "+4 0 2 0 0", "*  8 9 3 2",
        "cfn=(2) bar", "calls=1 0x900 3", "* 3 1000 500 400",
        "fn=(2)", "0x200 1 4 0 0",
    ])
    ev, c = parse(sample)
    assert ev == ["Ir", "D1mr", "DLmr"]
    assert c[("<a::B>::foo", 0x100)] == [5, 1, 0], c
    assert c[("<a::B>::foo", 0x104)] == [11, 3, 2], c  # two records at one address add up; the call cost (1000) is skipped
    assert c[("bar", 0x200)] == [4, 0, 0], c  # id registered by cfn= resolves fn=(2)
    assert short("<a::B>::foo") == "foo" and short("x::y<T>::go<U>") == "go"
    print("selftest ok")


def main(argv):
    if argv[1:] == ["--selftest"]:
        selftest()
        return 0
    path, binary, top, fns, i = argv[1], None, 8, [], 2
    while i < len(argv):
        a = argv[i]
        if a == "--bin":
            binary = argv[i + 1]
        elif a == "--top":
            top = int(argv[i + 1])
        elif a == "--fn":
            fns.append(argv[i + 1])
        else:
            raise SystemExit("unknown argument " + a)
        i += 2
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as f:
        events, cost = parse(f.read())
    sys.stdout.write(report(events, cost, binary, top, fns or DEFAULT_FN))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
