#!/usr/bin/env python3
"""P326: derive every table of docs/perf/P326_G1_MEMORY_BOUND_SLOW_PATHS.md from the committed data.

usage: p326_tables.py [--check]   (writes p326_tables.md next to this file; --check compares it byte for byte)

Inputs (all next to this file): sf-<run>/ (sampler-free runs: machine.txt, p320_report.md, folded/<cell>.folded.txt.gz) and
cgl/ (Callgrind with cache simulation and instruction positions, fp build: cgl_<cell>-<arm>.out.gz, inline/<cell>-<arm>.inline.md).
Every ratio is recomputed from the counts it names and asserted.
"""
import glob
import gzip
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CELLS = ("grow64", "growmix", "regrow", "wild", "phase", "grow1k")


def load_cg():
    spec = importlib.util.spec_from_file_location("cgi", os.path.join(HERE, "p326_cg_inline.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ratio(a, b):
    assert b > 0, (a, b)
    return a / b


def host_tables(out):
    out.append("## 1. Sampler-free profiles: where the sefer/mi time goes\n")
    out.append("`samples` are cpu-clock samples summed over 16 launches of a cell (the profiled campaign, `G1_NO_SAMPLER=1`); "
               "`user` and `kernel` are the leaf-frame samples in user and kernel code, ratio = sefer / mi. "
               "`timed` is the paired ABBA ratio of `ns_per_op` of the bare plain build (geometric mean, 95% t interval, n=16).\n")
    for d in sorted(glob.glob(os.path.join(HERE, "sf-*"))):
        run = os.path.basename(d)[3:]
        cpu = re.search(r"^cpu: (.*?)( \(|$)", open(os.path.join(d, "machine.txt"), encoding="utf-8").read(), re.M).group(1)
        rep = open(os.path.join(d, "p320_report.md"), encoding="utf-8").read()
        timed = {}
        i = rep.index("| scenario | gm ratio [95% CI] |")
        for m in re.finditer(r"^\| (\w+)(?: \(control\))? \| ([\d.]+) \[([\d.]+); ([\d.]+)\]", rep[i:i + 900], re.M):
            timed[m.group(1)] = f"{m.group(2)} [{m.group(3)}; {m.group(4)}]"
        fold = {}
        for cell in CELLS:
            for arm in ("sefer", "mi"):
                u = k = 0
                with gzip.open(os.path.join(d, "folded", f"{cell}-{arm}.folded.txt.gz"), "rt", encoding="utf-8") as f:
                    for line in f:
                        stack, _, n = line.rstrip("\n").rpartition(" ")
                        if stack.split(";")[-1].endswith("_[k]"):
                            k += int(n)
                        else:
                            u += int(n)
                fold[cell, arm] = (u, k)
        out.append(f"### {cpu} (run {run})\n")
        out.append("| scenario | timed sefer/mi | user samples sefer / mi = ratio | kernel samples sefer / mi = ratio | user share of the sample gap |")
        out.append("|---|---|---|---|---|")
        for cell in CELLS:
            (us, ks), (um, km) = fold[cell, "sefer"], fold[cell, "mi"]
            du, dk = us - um, ks - km
            if du > 0 and dk > 0:
                share = f"{100.0 * du / (du + dk):.0f}% ({du} / {du + dk})"
            else:
                share = f"n/a (user gap {du}, kernel gap {dk})"
            out.append(f"| {cell} | {timed.get(cell, 'n/a')} | {us} / {um} = {ratio(us, um):.3f} | {ks} / {km} = {ratio(ks, km):.3f} | {share} |")
        out.append("")


def sampler_tables(out):
    out.append("## 0. The first four runs: the judge's own /proc/self/smaps work is in the profile\n")
    out.append("Profiled campaign without `G1_NO_SAMPLER` (head `98ca8080`). `smaps` = kernel leaf samples in `smaps_*` functions "
               "(`smaps_pte_range`, `smaps_account`, `smaps_pte_entry`, ...), share of all samples of the cell.\n")
    out.append("| host (run) | cell | smaps samples / all samples = share (sefer) | same (mi) | all samples sefer / mi = ratio |")
    out.append("|---|---|---|---|---|")
    for d in sorted(glob.glob(os.path.join(HERE, "s-*"))):
        run = os.path.basename(d)[2:]
        cpu = re.search(r"^cpu: (.*?)( \(|$)", open(os.path.join(d, "machine.txt"), encoding="utf-8").read(), re.M).group(1)
        for cell in ("wild", "phase"):
            res = {}
            for arm in ("sefer", "mi"):
                sm = tot = 0
                with gzip.open(os.path.join(d, "folded", f"{cell}-{arm}.folded.txt.gz"), "rt", encoding="utf-8") as f:
                    for line in f:
                        stack, _, n = line.rstrip("\n").rpartition(" ")
                        leaf = stack.split(";")[-1]
                        tot += int(n)
                        if re.match(r"smaps_\w+\+0x[0-9a-f]+_\[k\]$", leaf):
                            sm += int(n)
                res[arm] = (sm, tot)
            (a, b), (c, e) = res["sefer"], res["mi"]
            out.append(f"| {cpu} ({run}) | {cell} | {a} / {b} = {100.0 * ratio(a, b):.1f}% | {c} / {e} = {100.0 * ratio(c, e):.1f}% | {b} / {e} = {ratio(b, e):.3f} |")
    out.append("")


def cg_tables(out, cgi):
    out.append("## 2. Callgrind with cache simulation (fp build, scale 0.25, one run per cell)\n")
    out.append("D1 48 KiB 12-way, LL 32 MiB 16-way. `DLmr` = last-level read misses. Ratio = sefer / mi.\n")
    out.append("| cell | Ir sefer / mi = ratio | D1mr sefer / mi = ratio | DLmr sefer / mi = ratio | DLmw sefer / mi = ratio |")
    out.append("|---|---|---|---|---|")
    tot, per = {}, {}
    for cell in CELLS:
        for arm in ("sefer", "mi"):
            with gzip.open(os.path.join(HERE, "cgl", f"cgl_{cell}-{arm}.out.gz"), "rt", encoding="utf-8", errors="replace") as f:
                ev, cost = cgi.parse(f.read())
            t = {e: 0 for e in ev}
            pf = {}
            for (fn, _a), v in cost.items():
                a = pf.setdefault(fn, {e: 0 for e in ev})
                for e, x in zip(ev, v):
                    t[e] += x
                    a[e] += x
            tot[cell, arm], per[cell, arm] = t, pf
    for cell in CELLS:
        s, m = tot[cell, "sefer"], tot[cell, "mi"]
        cols = []
        for e in ("Ir", "D1mr", "DLmr", "DLmw"):
            cols.append(f"{s[e]} / {m[e]} = {ratio(s[e], m[e]):.3f}")
        out.append(f"| {cell} | " + " | ".join(cols) + " |")
    out.append("")
    out.append("### Functions with most LL read misses (self cost, call records excluded)\n")
    for cell in ("regrow", "growmix", "phase", "wild", "grow64"):
        for arm in ("sefer", "mi"):
            rows = sorted(per[cell, arm].items(), key=lambda kv: -kv[1]["DLmr"])[:5]
            total = tot[cell, arm]["DLmr"]
            out.append(f"**{cell} / {arm}** (cell DLmr {total}):\n")
            out.append("| function | DLmr | share of cell DLmr | D1mr | Ir |")
            out.append("|---|---:|---:|---:|---:|")
            for fn, v in rows:
                sh = 100.0 * ratio(v["DLmr"], total)
                assert 0.0 <= sh <= 100.0
                out.append(f"| `{fn[:96]}` | {v['DLmr']} | {sh:.1f}% ({v['DLmr']} / {total}) | {v['D1mr']} | {v['Ir']} |")
            out.append("")


def branch_tables(out, cgi):
    out.append("## 4. Callgrind branch simulation (fp build, scale 0.25, one run per cell; run `47816906816`)\n")
    out.append("`Bc` conditional branches, `Bcm` simulated conditional mispredictions, `Bim` indirect mispredictions. Callgrind's predictor is a simple model, "
               "not the predictor of the host; the ratios are a direction, not a cost.\n")
    out.append("| cell | Bc sefer / mi | Bcm sefer / mi = ratio | Bcm per 1000 Ir sefer / mi | Bim sefer / mi |")
    out.append("|---|---|---|---|---|")
    tot, per = {}, {}
    for cell in CELLS:
        for arm in ("sefer", "mi"):
            with gzip.open(os.path.join(HERE, "cgb", f"cgl_{cell}-{arm}.out.gz"), "rt", encoding="utf-8", errors="replace") as f:
                ev, cost = cgi.parse(f.read())
            t = {e: 0 for e in ev}
            pf = {}
            for (fn, _a), v in cost.items():
                a = pf.setdefault(fn, {e: 0 for e in ev})
                for e, x in zip(ev, v):
                    t[e] += x
                    a[e] += x
            tot[cell, arm], per[cell, arm] = t, pf
    for cell in CELLS:
        s, m = tot[cell, "sefer"], tot[cell, "mi"]
        out.append(f"| {cell} | {s['Bc']} / {m['Bc']} | {s['Bcm']} / {m['Bcm']} = {ratio(s['Bcm'], m['Bcm']):.3f} | "
                   f"{1000.0 * ratio(s['Bcm'], s['Ir']):.2f} / {1000.0 * ratio(m['Bcm'], m['Ir']):.2f} | {s['Bim']} / {m['Bim']} |")
    out.append("")
    out.append("### Functions with most simulated conditional mispredictions\n")
    for cell in ("grow64", "growmix", "regrow", "wild", "phase"):
        for arm in ("sefer", "mi"):
            rows = sorted(per[cell, arm].items(), key=lambda kv: -kv[1]["Bcm"])[:4]
            out.append(f"**{cell} / {arm}** (cell Bcm {tot[cell, arm]['Bcm']}):\n")
            out.append("| function | Bcm | of Bc | share of cell Bcm |")
            out.append("|---|---:|---:|---:|")
            for fn, v in rows:
                sh = 100.0 * ratio(v["Bcm"], tot[cell, arm]["Bcm"])
                assert 0.0 <= sh <= 100.0
                out.append(f"| `{fn[:96]}` | {v['Bcm']} | {v['Bc']} | {sh:.1f}% ({v['Bcm']} / {tot[cell, arm]['Bcm']}) |")
            out.append("")


def hot_loads(out):
    out.append("## 3. The hot loads of the sefer slow paths, resolved to source (addr2line -i on the fp binary)\n")
    out.append("The load with the most LL read misses in each function, the inlined frames from the load outwards "
               "(`crates/...` frames only) and the instruction. Source: `cgl/inline/<cell>-sefer.inline.md`.\n")
    out.append("| cell | function | DLmr | chain (innermost first) | instruction |")
    out.append("|---|---|---:|---|---|")
    for cell in ("regrow", "growmix", "phase", "wild", "grow64"):
        text = open(os.path.join(HERE, "cgl", "inline", f"{cell}-sefer.inline.md"), encoding="utf-8").read()
        for sec in text.split("\n### ")[1:]:
            name = sec.split(":", 1)[0]
            first = re.search(r"- Ir=(\d+) D1mr=(\d+) DLmr=(\d+) at (0x[0-9a-f]+)\n((?:    - .*\n)+)", sec)
            if not first or int(first.group(3)) < 1000:
                continue
            frames, insn = [], ""
            for l in first.group(5).splitlines():
                l = l.strip()[2:]
                if l.startswith("insn:"):
                    insn = l[6:].split("\t", 1)[-1].strip()
                    continue
                m = re.search(r"(?:\(inlined by\) )?(\S+) at (crates/\S+?):(\d+|\?)", l)
                if m:
                    frames.append(f"{m.group(1)} `{m.group(2).split('/')[-1]}:{m.group(3)}`")
            out.append(f"| {cell} | {name} | {first.group(3)} | " + " ← ".join(frames[:4]) + f" | `{insn}` |")
    out.append("")


def build():
    cgi = load_cg()
    out = ["# P326 derived tables (generated by `p326_tables.py`; do not edit)\n"]
    sampler_tables(out)
    host_tables(out)
    cg_tables(out, cgi)
    hot_loads(out)
    branch_tables(out, cgi)
    return "\n".join(out) + "\n"


def main():
    text = build()
    path = os.path.join(HERE, "p326_tables.md")
    if "--check" in sys.argv:
        cur = open(path, encoding="utf-8", newline="").read()
        if cur != text:
            sys.stderr.write("p326_tables.md differs from the regenerated text\n")
            return 1
        print("p326_tables.md ok")
        return 0
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("wrote", path, len(text), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
