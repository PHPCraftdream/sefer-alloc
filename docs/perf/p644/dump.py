#!/usr/bin/env python3
"""P644 S0: disassembly of the hot alloc/free paths and per-function counts.

Usage: dump.py --label L --out DIR --target DIR [--unwind]

Objects are the post-LTO objects (`-C save-temps`) and mimalloc's static
library, searched in the whole target directory: cargo's build-dir layout
(1.100) no longer puts them in `release/examples`. Needs llvm-objdump / llvm-readobj from the `llvm-tools` component.
The "path" is a heuristic: from the entry, fall through conditional branches,
follow in-function unconditional jumps, stop at the first `ret`, tail jump or
indirect jump. Its listing is in the output, so it can be checked by eye.
"""
import argparse
import glob
import json
import os
import re
import subprocess

TARGETS = {
    "p644_sefer_alloc", "p644_sefer_free", "p644_mi_alloc", "p644_mi_free",
    "a_alloc", "a_dealloc", "refill_magazine_miss", "free_magazine_full_fast",
    "free_magazine_park", "flush_class_internal", "find_segment_with_free_impl",
    "try_carve_batch", "mi_malloc_aligned", "mi_theap_malloc_aligned",
    "_mi_page_malloc_zero", "mi_free", "_mi_malloc_generic",
    "mi_page_free_list_extend",
}
PREFIXES = ("lane_",)

HEAD = re.compile(r"^([0-9a-f]+) <(.*)>:$")
INSN = re.compile(r"^\s*([0-9a-f]+):\s+(\S.*)$")
RELOC = re.compile(r"^\s*(?:[0-9a-f]+):\s+(?:IMAGE_REL_|R_X86_64_)\S+\s+(.*)$")


def base_name(symbol):
    """Last path segment of a demangled symbol, without generics and hash."""
    s = symbol
    while True:
        t = re.sub(r"<[^<>]*>", "", s)
        if t == s:
            break
        s = t
    s = s.split("(")[0].strip()
    s = s.split()[-1] if s else ""
    parts = [p for p in s.split("::") if p and not re.fullmatch(r"h[0-9a-f]{16}", p)]
    return parts[-1] if parts else ""


def wanted(symbol):
    n = base_name(symbol)
    return n in TARGETS or n.startswith(PREFIXES)


def parse(text):
    """[(symbol, [(address, instruction, reloc or None)])]; compiler-local
    labels (`$LN..`, `.L..`) stay inside the function before them."""
    functions, current = [], None
    for line in text.splitlines():
        if line.startswith("Disassembly of section"):
            current = None
            continue
        head = HEAD.match(line)
        if head:
            name = head.group(2)
            if not (name.startswith(("$", ".L")) and current is not None):
                current = (name, [])
                functions.append(current)
            continue
        if current is None:
            continue
        reloc = RELOC.match(line)
        if reloc:
            if current[1]:
                address, insn, _ = current[1][-1]
                current[1][-1] = (address, insn, reloc.group(1).strip())
            continue
        insn = INSN.match(line)
        if insn:
            current[1].append((int(insn.group(1), 16), " ".join(insn.group(2).split()), None))
    return functions


def split_operands(text):
    out, depth, word = [], 0, ""
    for c in text:
        depth += (c in "(<") - (c in ")>")
        if c == "," and depth == 0:
            out.append(word.strip())
            word = ""
        else:
            word += c
    if word.strip():
        out.append(word.strip())
    return out


def is_memory(operand):
    return "(" in operand or operand.startswith(("%gs:", "%fs:"))


def classify(insn):
    """(mnemonic, operands, loads, stores) of one AT&T instruction."""
    words = insn.split(None, 1)
    if words[0] in ("lock", "rep", "repz", "repnz") and len(words) > 1:
        words = words[1].split(None, 1)
    m = words[0]
    rest = words[1].split(" <")[0].split("#")[0] if len(words) > 1 else ""
    ops = split_operands(rest)
    if m.startswith(("lea", "nop", "prefetch", "push", "pop", "call", "ret", "j")):
        loads = int(m.startswith(("call", "j")) and any("*" in o and is_memory(o) for o in ops))
        return m, ops, loads, 0
    loads = sum(is_memory(o) for o in ops[:-1])
    stores = 0
    if ops and is_memory(ops[-1]):
        if m.startswith(("cmp", "test", "bt")) and not m.startswith(("bts", "btr", "btc")):
            loads += 1
        elif m.startswith(("mov", "vmov", "set")):
            stores += 1
        elif len(ops) == 1 and m.startswith(("mul", "div", "imul", "idiv")):
            loads += 1
        else:
            loads += 1
            stores += 1
    return m, ops, loads, stores


def walk(body):
    index = {a: i for i, (a, _, _) in enumerate(body)}
    path, seen, i = [], set(), 0
    while i < len(body):
        if i in seen:
            return path, "loop"
        seen.add(i)
        address, insn, reloc = body[i]
        path.append(body[i])
        m = insn.split()[0]
        if m.startswith("ret"):
            return path, "ret"
        if m in ("ud2", "int3"):
            return path, "trap"
        if m.startswith("jmp"):
            operand = insn.split(None, 1)[1]
            if operand.startswith("*"):
                return path, "indirect-jump"
            target = re.match(r"(?:0x)?([0-9a-f]+)", operand)
            if reloc or not target or int(target.group(1), 16) not in index:
                return path, "tail-jump"
            i = index[int(target.group(1), 16)]
            continue
        i += 1
    return path, "end"


XMM_SAVE = re.compile(r"^v?mov\w+ %xmm(?:[6-9]|1[0-5]), .*\(%r[sb]p\)")


def counts(instructions):
    c = dict.fromkeys(("instructions", "pushes", "pops", "xmm_saves",
                       "conditional_branches", "jumps", "calls", "loads",
                       "stores", "prefetchw"), 0)
    for _, insn, _ in instructions:
        m, _, loads, stores = classify(insn)
        c["instructions"] += not m.startswith("nop")
        c["pushes"] += m.startswith("push")
        c["pops"] += m.startswith("pop") and not m.startswith("popcnt")
        c["xmm_saves"] += bool(XMM_SAVE.match(insn))
        c["jumps"] += m.startswith("jmp")
        c["conditional_branches"] += m.startswith("j") and not m.startswith("jmp")
        c["calls"] += m.startswith("call")
        c["loads"] += loads
        c["stores"] += stores
        c["prefetchw"] += m.startswith("prefetchw")
    return c


def render(body):
    return [f"{a:x}: {insn}" + (f"  [{reloc}]" if reloc else "") for a, insn, reloc in body]


def tool(name):
    sysroot = subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip()
    found = glob.glob(os.path.join(sysroot, "lib", "rustlib", "*", "bin", name + "*"))
    if not found:
        raise SystemExit(f"{name} not found: install the llvm-tools component")
    return found[0]


def find_objects(target):
    """Rust objects outside build scripts, plus mimalloc's static library."""
    found = []
    for root, _, names in os.walk(target):
        in_mimalloc = "libmimalloc-sys" in root
        for name in names:
            archive = name in ("mimalloc.lib", "libmimalloc.a")
            if archive if in_mimalloc else name.endswith(".o"):
                found.append(os.path.join(root, name))
    return sorted(found)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--unwind", action="store_true")
    args = ap.parse_args()
    files = find_objects(args.target)
    rust = [f for f in files if f.endswith(".o") and "libmimalloc-sys" not in f]
    if not rust or len(rust) == len(files):
        for root, _, names in os.walk(args.target):
            if any(n.startswith(("g1_wild_judge", "p644_hot_shims", "libmimalloc")) for n in names):
                print(root, sorted(names)[:20])
        raise SystemExit(f"{args.label}: {len(rust)} rust objects and "
                         f"{len(files) - len(rust)} mimalloc libraries under {args.target}")
    objdump = tool("llvm-objdump")
    os.makedirs(args.out, exist_ok=True)
    records, text, unwind_files = [], [], []
    for path in files:
        out = subprocess.check_output(
            [objdump, "-d", "-r", "-C", "--no-show-raw-insn", path],
            text=True, errors="replace")
        hit = False
        for symbol, body in parse(out):
            if not body or not wanted(symbol):
                continue
            hit = True
            walked, end = walk(body)
            records.append({
                "name": base_name(symbol), "symbol": symbol,
                "object": os.path.basename(path), "path_end": end,
                "path": counts(walked), "whole": counts(body),
                "path_listing": render(walked),
            })
            text.append(f"==== {symbol} ({os.path.basename(path)})")
            text.extend(render(body))
        if hit:
            unwind_files.append(path)
    stem = os.path.join(args.out, args.label)
    with open(stem + ".functions.json", "w", encoding="utf-8") as f:
        json.dump({"label": args.label, "objects": [os.path.basename(p) for p in files],
                   "functions": records}, f, indent=1)
    with open(stem + ".disasm.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(text) + "\n")
    if args.unwind:
        readobj = tool("llvm-readobj")
        with open(stem + ".unwind.txt", "w", encoding="utf-8") as f:
            for path in unwind_files:
                f.write(f"==== {os.path.basename(path)}\n")
                f.write(subprocess.check_output([readobj, "--unwind", path],
                                                text=True, errors="replace"))
    present = {r["name"] for r in records}
    print(f"{args.label}: {len(records)} functions; absent (inlined or unused): "
          + ", ".join(sorted(TARGETS - present)))
    for needed in ("p644_sefer_alloc", "p644_mi_alloc", "a_alloc"):
        if needed not in present:
            raise SystemExit(f"{args.label}: {needed} missing from the objects")


if __name__ == "__main__":
    main()
