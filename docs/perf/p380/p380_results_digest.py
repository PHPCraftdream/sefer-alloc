#!/usr/bin/env python3
"""P380 results digest: derives every table and the companion CSV of docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS.md
from the raw slot artifacts, so no number is typed by hand.

usage: p380_results_digest.py --paired DIR --profile DIR --out-csv FILE --out-md FILE --base-sha SHA --paired-run ID --profile-run ID
DIR are the extracted GitHub artifact folders of the paired and profile slots (docs/perf/p380/p380_*_slot.yml)."""
import argparse
import collections
import glob
import os
import re
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--paired", required=True)
ap.add_argument("--profile", required=True)
ap.add_argument("--out-csv", required=True)
ap.add_argument("--out-md", required=True)
ap.add_argument("--base-sha", required=True)
ap.add_argument("--paired-run", required=True)
ap.add_argument("--profile-run", required=True)
a = ap.parse_args()
assert re.fullmatch(r"[0-9a-f]{40}", a.base_sha), "base sha must be 40 hex"
SC = ["grow64", "growmix", "regrow", "wild", "phase", "large_dense"]
out = []


def emit(s=""):
    out.append(s)


# ---- A. paired timing -------------------------------------------------------------------------------------------
txt = open(os.path.join(a.paired, "p380_paired_summary.md"), encoding="utf8").read()
paired = {}
for m in re.finditer(r"^\| (\w+) \| (\d+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \| \[([\d.]+); ([\d.]+)\] \(t, df=7\) \|$", txt, re.M):
    s, n, ns_s, ns_m, ratio, lo, hi = m.groups()
    paired[s] = dict(n=int(n), sefer=float(ns_s), mi=float(ns_m), ratio=float(ratio), lo=float(lo), hi=float(hi))
assert set(paired) == set(SC), paired.keys()
for s, d in paired.items():
    assert d["lo"] <= d["ratio"] <= d["hi"], s
    assert abs(d["sefer"] / d["mi"] - d["ratio"]) / d["ratio"] < 0.06, (s, "rounded ns/op disagree with the ratio by more than 6%")

# ---- B. flush-lookup window --------------------------------------------------------------------------------------
flush = collections.defaultdict(list)
for m in re.finditer(r"^- (\w+) rep (\d+): flush_canonical_calls=(\d+) bank_probe h_flush=(n/a|[\d.]+) \((\d+)/(\d+)\)", txt, re.M):
    s, rep, calls, h, hits, probes = m.groups()
    flush[s].append((int(calls), int(hits), int(probes)))
assert set(flush) == set(SC), flush.keys()

# ---- C. Callgrind totals and per-function self Ir ------------------------------------------------------------------
def cg(s, arm):
    p = os.path.join(a.profile, "cg", f"{s}-{arm}.function-table.txt")
    t = open(p, encoding="utf8", errors="replace").read()
    tot = int(re.search(r"([\d,]+) \(100\.0%\)\s+PROGRAM TOTALS", t).group(1).replace(",", ""))
    funcs = []
    for m in re.finditer(r"^\s*([\d,]+) \(\s*([\d.]+)%\)\s+\?\?\?:(.*?) \[", t, re.M):
        funcs.append((int(m.group(1).replace(",", "")), m.group(3)))
    return tot, funcs


ir = {}
for s in SC:
    for arm in ("sefer", "mi"):
        ir[(s, arm)] = cg(s, arm)


def cg_calls(s, arm):
    """Callee call counts from the raw Callgrind output (`calls=N` records) and the cell's op count."""
    import gzip
    import json
    names = {}
    callee = collections.Counter()
    pending = None
    with gzip.open(os.path.join(a.profile, "cg", f"{s}-{arm}.out.gz"), "rt", encoding="utf8", errors="replace") as f:
        for ln in f:
            if ln.startswith("fn=") or ln.startswith("cfn="):
                m = re.match(r"c?fn=\((\d+)\)(?: (.*))?", ln.rstrip("\n"))
                if m:
                    if m.group(2):
                        names[m.group(1)] = m.group(2)
                    if ln.startswith("cfn="):
                        pending = m.group(1)
            elif ln.startswith("calls=") and pending is not None:
                callee[pending] += int(ln.split()[0].split("=")[1])
                pending = None
    ops = json.load(open(os.path.join(a.profile, "cg", f"{s}-{arm}.json"), encoding="utf8"))["ops"]
    named = collections.Counter()
    for k, v in callee.items():
        named[names.get(k, k)] += v
    return ops, named


SLOW = ["find_segment_with_free_impl", "try_carve_batch", "flush_class_internal", "refill_magazine_miss"]
slow_calls = {}
for s in SC:
    ops_s, c_s = cg_calls(s, "sefer")
    ops_m, c_m = cg_calls(s, "mi")
    assert ops_s == ops_m, (s, ops_s, ops_m)
    slow_calls[s] = (ops_s, {k: sum(v for n, v in c_s.items() if k in n) for k in SLOW},
                sum(v for n, v in c_m.items() if "mi_page_queue_find_free_ex" in n))

# ---- D. perf samples by category (whole process, fp build) --------------------------------------------------------
def cat(frames):
    leaf = frames[-1]
    if "[k]" in leaf:
        if any("exc_page_fault" in f for f in frames):
            return "kernel_page_fault"
        return "kernel_other"
    return "user"


def folded(s, arm):
    tot = 0
    cats = collections.Counter()
    zero = 0
    for ln in open(os.path.join(a.profile, "folded", f"{s}-{arm}.folded.txt"), encoding="utf8", errors="replace"):
        m = re.match(r"^(.*) (\d+)$", ln.rstrip("\n"))
        if not m:
            continue
        frames = m.group(1).split(";")
        n = int(m.group(2))
        tot += n
        cats[cat(frames)] += n
        if frames[-1].startswith("kernel_init_pages"):
            zero += n
    return tot, cats, zero


pf = {(s, arm): folded(s, arm) for s in SC for arm in ("sefer", "mi")}

# ---- E. hot user symbols from the address-based resolution --------------------------------------------------------
def hot(s, arm):
    agg = collections.Counter()
    tot = 0
    for r in (1, 2):
        for ln in open(os.path.join(a.profile, "objdump", f"{s}-{arm}.{r}.hotaddr-summary.txt"), encoding="utf8"):
            m = re.match(r"^0x[0-9a-f]+-0x[0-9a-f]+ period=(\d+) samples=(\d+) (.*)$", ln.rstrip("\n"))
            if m:
                agg[m.group(3)] += int(m.group(1))
                tot += int(m.group(1))
    return tot, agg


def short(n):
    n = re.sub(r"<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::", "AllocCore::", n)
    n = re.sub(r"<sefer_registry::registry::heap_core::core::HeapCore>::", "HeapCore::", n)
    n = re.sub(r"sefer_registry::registry::heap_core::free::dealloc_fast::", "dealloc_fast::", n)
    n = re.sub(r"<g1_wild_judge::enabled::Run>::", "judge Run::", n)
    n = re.sub(r"g1_wild_judge::enabled::", "judge ", n)
    return n


# ---- markdown ---------------------------------------------------------------------------------------------------------
emit("### T1. Paired time, sefer / mi (slot p380_paired_slot, 8 paired repetitions per scenario, one hosted Linux runner)")
emit()
emit("| scenario | sefer ns/op | mi ns/op | ratio sefer/mi | 95% interval (t, df=7) | upper bound <= 1.1 |")
emit("|---|---:|---:|---:|---|---|")
for s in SC:
    d = paired[s]
    emit(f"| {s} | {d['sefer']:g} | {d['mi']:g} | {d['ratio']:.4f} | [{d['lo']:.4f}; {d['hi']:.4f}] | {'yes' if d['hi'] <= 1.1 else 'no'} |")
emit()
emit("### T2. Instruction count (Callgrind, plain build, scale 0.125, one run per cell) against the time ratio")
emit()
emit("| scenario | Ir sefer | Ir mi | Ir ratio (numerator: sefer Ir, denominator: mi Ir) | time ratio (T1) | gap explained by instructions |")
emit("|---|---:|---:|---:|---:|---|")
for s in SC:
    ts, tm = ir[(s, "sefer")][0], ir[(s, "mi")][0]
    r = ts / tm
    expl = "yes" if r >= paired[s]["ratio"] - 0.05 else "no (time ratio exceeds Ir ratio by more than 0.05)"
    emit(f"| {s} | {ts:,} | {tm:,} | {r:.3f} | {paired[s]['ratio']:.3f} | {expl} |")
emit()
emit("### T3. Bank lookup on the magazine-flush path (bench-internals diagnostic pass, per-thread window, reps 1..4)")
emit()
emit("| scenario | flush canonical calls | bank probes (min..max over reps) | probes / calls | bank hit rate (hits / probes) |")
emit("|---|---:|---|---:|---|")
for s in SC:
    reps = flush[s]
    calls = {c for c, _, _ in reps}
    assert len(calls) == 1, (s, calls)
    c = calls.pop()
    pr = [p for _, _, p in reps]
    rates = [h / p for _, h, p in reps if p]
    rate = "n/a (0 probes)" if not rates else f"{min(rates):.4f}..{max(rates):.4f}"
    emit(f"| {s} | {c:,} | {min(pr):,}..{max(pr):,} | {max(pr) / c:.3f} | {rate} |")
emit()
emit("### T4. Sampled share by place (perf cpu-clock, fp build, whole process incl. setup and read-out; reps 1+2 summed)")
emit()
emit("| scenario | samples sefer | samples mi | page-fault share sefer | page-fault share mi | page-zeroing samples sefer | page-zeroing samples mi |")
emit("|---|---:|---:|---:|---:|---:|---:|")
for s in SC:
    ts, cs, zs = pf[(s, "sefer")]
    tm, cm, zm = pf[(s, "mi")]
    emit(f"| {s} | {ts} | {tm} | {cs['kernel_page_fault']}/{ts} = {100.0 * cs['kernel_page_fault'] / ts:.1f}% | {cm['kernel_page_fault']}/{tm} = {100.0 * cm['kernel_page_fault'] / tm:.1f}% | {zs} | {zm} |")
emit()
emit("### T5. grow64 Callgrind self Ir by function (sefer against mi; judge Run::alloc / Run::free / run_main are identical in both arms)")
emit()
for arm in ("sefer", "mi"):
    tot, funcs = ir[("grow64", arm)]
    emit(f"{arm}: total {tot:,}")
    emit()
    emit("| self Ir | share of total | function |")
    emit("|---:|---:|---|")
    for n, f in funcs[:9]:
        emit(f"| {n:,} | {100.0 * n / tot:.2f}% | `{short(f)}` |")
    emit()
hs = [n for n, f in ir[("grow64", "sefer")][1] if "Run>::alloc" in f or "Run>::free" in f or f.endswith("::run_main")]
hm = [n for n, f in ir[("grow64", "mi")][1] if "Run>::alloc" in f or "Run>::free" in f or f.endswith("::run_main")]
assert len(hs) == 3 and len(hm) == 3, (hs, hm)
assert abs(sum(hs) - sum(hm)) <= 1000, "harness functions differ between arms by more than 1000 Ir"
al_s = ir[("grow64", "sefer")][0] - sum(hs)
al_m = ir[("grow64", "mi")][0] - sum(hm)
emit(f"Allocator-side Ir in grow64 (total minus the three harness functions: sefer {sum(hs):,}, mi {sum(hm):,}): sefer {al_s:,}, mi {al_m:,}, ratio sefer/mi {al_s / al_m:.3f}.")
emit()
emit("### T6. Hot user symbols by sampled period (address-resolved from perf report -D; top 5 per cell, share of the cell's top-8 user period)")
emit()
for s in SC:
    for arm in ("sefer", "mi"):
        tot, agg = hot(s, arm)
        items = "; ".join(f"{100.0 * p / tot:.1f}% `{short(n)}`" for n, p in agg.most_common(5))
        emit(f"- {s}-{arm}: {items}")
emit()

emit("### T7. Slow-path entries per 1000 operations (Callgrind `calls=` records; one op = one alloc or one free) and self Ir per call")
emit()
emit("| scenario | ops | find_segment_with_free_impl calls (per 1000 ops; self Ir per call) | try_carve_batch calls (per 1000 ops; Ir per call) | flush_class_internal calls (per 1000 ops; Ir per call) | refill_magazine_miss calls | mi page-queue slow path calls (per 1000 ops) |")
emit("|---|---:|---|---|---|---:|---:|")


def self_ir(s, fname):
    tot = [n for n, f in ir[(s, "sefer")][1] if fname in f]
    return tot[0] if tot else None


def cell(s, fname):
    ops, c, _ = slow_calls[s]
    n = c[fname]
    si = self_ir(s, fname)
    per = f"{si / n:.0f} Ir/call" if (si is not None and n) else "Ir/call n/a (outside the top-function table)"
    return f"{n:,} ({1000.0 * n / ops:.1f}; {per})"


for s in SC:
    ops, c, mi_n = slow_calls[s]
    emit(f"| {s} | {ops:,} | {cell(s, 'find_segment_with_free_impl')} | {cell(s, 'try_carve_batch')} | {cell(s, 'flush_class_internal')} | {c['refill_magazine_miss']:,} | {mi_n:,} ({1000.0 * mi_n / ops:.1f}) |")
emit()

open(a.out_md, "w", encoding="utf8", newline="\n").write("\n".join(out) + "\n")

# ---- CSV --------------------------------------------------------------------------------------------------------------
rows = ["scenario,paired_reps,sefer_ns_per_op,mi_ns_per_op,time_ratio,ci95_lo,ci95_hi,ir_sefer,ir_mi,ir_ratio,flush_canonical_calls,flush_bank_probes_max,flush_bank_hit_rate_min,flush_bank_hit_rate_max,pagefault_samples_sefer,total_samples_sefer,pagefault_samples_mi,total_samples_mi,cg_ops,find_segment_calls,try_carve_calls,flush_class_calls,mi_find_free_calls"]
for s in SC:
    d = paired[s]
    reps = flush[s]
    rates = [h / p for _, h, p in reps if p]
    ts, cs, _ = pf[(s, "sefer")]
    tm, cm, _ = pf[(s, "mi")]
    rows.append(",".join(str(x) for x in [
        s, d["n"], d["sefer"], d["mi"], d["ratio"], d["lo"], d["hi"], ir[(s, "sefer")][0], ir[(s, "mi")][0],
        f"{ir[(s, 'sefer')][0] / ir[(s, 'mi')][0]:.4f}", reps[0][0], max(p for _, _, p in reps),
        f"{min(rates):.4f}" if rates else "", f"{max(rates):.4f}" if rates else "",
        cs["kernel_page_fault"], ts, cm["kernel_page_fault"], tm,
        slow_calls[s][0], slow_calls[s][1]["find_segment_with_free_impl"], slow_calls[s][1]["try_carve_batch"],
        slow_calls[s][1]["flush_class_internal"], slow_calls[s][2]]))
hdr = [
    f"# commit_sha={a.base_sha}",
    "# source: main at the commit above; the measured trees differ only in .github/workflows/g1-leafpool-paired.yml (the slot)",
    f"# paired_run_id={a.paired_run} (docs/perf/p380/p380_paired_slot.yml, features: production internals timed; production internals bench-internals diagnostic)",
    f"# profile_run_id={a.profile_run} (docs/perf/p380/p380_profile_slot.yml)",
    "# host: GitHub-hosted ubuntu-latest runner (see machine.txt in the committed results folders); n=8 paired reps (timed), 1 Callgrind run per cell, 2 perf runs per cell",
]
open(a.out_csv, "w", encoding="utf8", newline="\n").write("\n".join(hdr + rows) + "\n")
print("digest ok:", len(out), "md lines,", len(rows) - 1, "csv rows")
