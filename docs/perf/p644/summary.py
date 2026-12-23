#!/usr/bin/env python3
"""P644 S0: applies the plan's refutation rules for H1 and H4.

Usage: summary.py <artifact-dir> <out.json>
H1 is dropped if faults fall less than 8x or touch time per MiB falls less
than 30 % (4 MiB region, medians), or the flag is refused. H4 is dropped if
the hit path of the Windows `production` allocation saves no registers.
"""
import glob
import json
import os
import statistics
import sys

MIB = 1 << 20
RULE_SIZE = 4 * MIB


def spread(values):
    v = sorted(values)
    def at(q):
        return v[min(len(v) - 1, int(q * len(v)))]
    return {"n": len(v), "median": statistics.median(v), "p10": at(0.10),
            "p90": at(0.90), "min": v[0], "max": v[-1]}


def probe_table(records):
    """{(mode, size): spreads per MiB} from the probe's sample records."""
    groups = {}
    for r in records:
        if r.get("kind") == "sample":
            groups.setdefault((r["mode"], r["size_bytes"]), []).append(r)
    table = {}
    for (mode, size), rows in sorted(groups.items()):
        mib = size / MIB
        table[(mode, size)] = {
            "faults_per_mib": spread([r["faults"] / mib for r in rows]),
            "touch_ns_per_mib": spread([r["touch_ns"] / mib for r in rows]),
            "alloc_ns": spread([r["alloc_ns"] for r in rows]),
            "release_ns": spread([r["release_ns"] for r in rows]),
        }
    return table


def h1(records):
    refused = [r for r in records
               if r.get("kind") == "alloc_check" and r["mode"] == "va2_64k" and not r["ok"]]
    if refused:
        return "dropped", f"MEM_64K_PAGES refused on this host, error {refused[0]['error']}"
    if any(r.get("kind") == "support" and not r["virtual_alloc2"] for r in records):
        return "dropped", "VirtualAlloc2 is absent on this host"
    table = probe_table(records)
    plain, big = table.get(("plain", RULE_SIZE)), table.get(("va2_64k", RULE_SIZE))
    if not plain or not big:
        return "no-data", "no 4 MiB samples for plain and va2_64k"
    fp, fb = plain["faults_per_mib"]["median"], big["faults_per_mib"]["median"]
    tp, tb = plain["touch_ns_per_mib"]["median"], big["touch_ns_per_mib"]["median"]
    ratio = fp / fb if fb else float("inf")
    fall = 1 - tb / tp
    verdict = "kept" if ratio >= 8 and fall >= 0.30 else "dropped"
    return verdict, (f"faults per MiB {fp:.1f} -> {fb:.1f} ({ratio:.1f}x), "
                     f"touch ns per MiB {tp:.0f} -> {tb:.0f} ({100 * fall:.0f} % less)")


def hit_path(dump, name):
    for f in dump["functions"]:
        if f["name"] == name:
            return f
    return None


def h4(dumps):
    dump = dumps.get("windows-production")
    f = hit_path(dump, "p644_sefer_alloc") if dump else None
    if not f:
        return "no-data", "no windows-production dump of p644_sefer_alloc"
    saves = f["path"]["pushes"] + f["path"]["xmm_saves"]
    if f["path_end"] != "ret":
        return "no-data", f"the walked path ends in {f['path_end']}: read path_listing"
    verdict = "kept" if saves else "dropped"
    return verdict, (f"alloc hit path: {f['path']['pushes']} pushes, "
                     f"{f['path']['xmm_saves']} xmm saves, "
                     f"{f['path']['instructions']} instructions")


def load(root):
    records, dumps, census = [], {}, []
    for path in glob.glob(os.path.join(root, "**", "probe.jsonl"), recursive=True):
        with open(path, encoding="utf-8-sig") as f:
            records += [json.loads(line) for line in f if line.startswith("{")]
    for path in glob.glob(os.path.join(root, "**", "*.functions.json"), recursive=True):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
            dumps[d["label"]] = d
    for path in glob.glob(os.path.join(root, "**", "census*.json"), recursive=True):
        with open(path, encoding="utf-8") as f:
            census.append(json.load(f))
    return records, dumps, census


def main():
    records, dumps, census = load(sys.argv[1])
    verdicts = {"H1": h1(records), "H4": h4(dumps)}
    functions = [{"label": label, "name": f["name"], "object": f.get("object"),
                  "path_end": f["path_end"],
                  "path": f["path"], "whole": f["whole"]}
                 for label, d in sorted(dumps.items()) for f in d["functions"]]
    out = {
        "verdicts": {k: {"verdict": v, "why": w} for k, (v, w) in verdicts.items()},
        "probe": [{"mode": m, "size_bytes": s, **row}
                  for (m, s), row in probe_table(records).items()],
        "sparse": [r for r in records if r.get("kind") == "sparse"],
        "semantics": [r for r in records if r.get("kind") == "semantics"],
        "functions": functions,
        "census_cpus": sorted({c.get("cpu_model", "?") for c in census}),
    }
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    lines = ["## P644 S0", ""] + [f"- {k}: **{v}** ({w})" for k, (v, w) in verdicts.items()]
    lines += ["", "| dump | object | function | path end | insns | saves | branches | loads | stores | prefetchw (whole) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for f in functions:
        p = f["path"]
        lines.append(f"| {f['label']} | {(f['object'] or '?').split('.')[0]} | {f['name']} | {f['path_end']} | {p['instructions']} | "
                     f"{p['pushes'] + p['xmm_saves']} | {p['conditional_branches']} | "
                     f"{p['loads']} | {p['stores']} | {f['whole']['prefetchw']} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main()
