#!/usr/bin/env python3
"""P644 S0: applies the plan's refutation rules for H1 and H4.

Usage: summary.py <artifact-dir> <out.json>
H1 is dropped if faults fall less than 8x or touch time per MiB falls less
than 30 % (4 MiB region, medians), or the flag is refused. H4 is dropped if
the hit path of the Windows `production` allocation saves no registers.
The rule's verdict is printed as written; a "post hoc" line under it says when
the data show that a criterion does not measure what the rule meant.
"""
import csv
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


def sparse_cost(records):
    """Per mode: working set and commit per touched byte (medians)."""
    groups = {}
    for r in records:
        if r.get("kind") == "sparse":
            groups.setdefault(r["mode"], []).append(r)
    out = {}
    for mode, rows in sorted(groups.items()):
        touched = rows[0]["touched_pages"] * 4096
        med = lambda key: statistics.median(r[key] for r in rows)
        out[mode] = {"touched_pages": rows[0]["touched_pages"],
                     "working_set_per_touched_byte": med("working_set_delta") / touched,
                     "faults_per_touched_page": med("faults") / rows[0]["touched_pages"],
                     "commit_bytes": med("commit_delta")}
    return out


def etw_faults(runs):
    """Per mode: ETW *Fault* events inside the touched region (medians)."""
    groups = {}
    for r in runs:
        if r.get("ok") and "events_in_range" in r:
            n = sum(v for k, v in r["events_in_range"].items() if "Fault" in k)
            groups.setdefault(r["mode"], []).append((n, r["size"]))
    return {m: {"fault_events": statistics.median(n for n, _ in v),
                "pages_4k": v[0][1] // 4096, "chunks_64k": v[0][1] // 65536}
            for m, v in sorted(groups.items())}


def h1_post_hoc(records, events):
    """The line under the H1 verdict, or None if nothing contradicts the rule's counter."""
    big = sparse_cost(records).get("va2_64k")
    if not big or big["faults_per_touched_page"] < 8:
        return None
    text = (f"post hoc: the fault criterion measures the wrong thing. PageFaultCount counts "
            f"4 KiB pages mapped, not fault events: {big['touched_pages']} touches gave "
            f"{big['faults_per_touched_page']:.1f} counts each while the working set grew "
            f"{big['working_set_per_touched_byte']:.0f}x the touched bytes.")
    plain, large = events.get("plain"), events.get("va2_64k")
    if plain and large and large["fault_events"]:
        text += (f" ETW fault events in a touched region: {plain['fault_events']:.0f} plain, "
                 f"{large['fault_events']:.0f} with 64 KiB pages "
                 f"({plain['fault_events'] / large['fault_events']:.1f}x fewer).")
    else:
        text += " No ETW fault-event count in this run."
    return text + " The verdict above stays as the rule prints it."


def profile_totals(rows):
    """Samples per scenario and arm, with the ratios to the mimalloc arm."""
    cells = {(r["scenario"], r["arm"]): (int(r["samples_user"]), int(r["samples_kernel"]))
             for r in rows}
    out = []
    for (scenario, arm), (user, kernel) in cells.items():
        mi = cells.get((scenario, "mi"))
        ratio = lambda a, b: round(a / b, 3) if b else None
        out.append({"scenario": scenario, "arm": arm, "user": user, "kernel": kernel,
                    "user_vs_mi": ratio(user, mi[0]) if mi else None,
                    "kernel_vs_mi": ratio(kernel, mi[1]) if mi else None,
                    "total_vs_mi": ratio(user + kernel, sum(mi)) if mi else None})
    return out


def top_lines(rows, top=15):
    """The busiest source lines per (scenario, arm), with the share of the
    listed judge-image samples."""
    groups = {}
    for r in rows:
        key = (r["scenario"], r["arm"])
        line = (r["file"], int(r["line"]), r["inlined_function"])
        groups.setdefault(key, {}).setdefault(line, 0)
        groups[key][line] += int(r["samples"])
    out = []
    for (scenario, arm), cell in sorted(groups.items()):
        total = sum(cell.values())
        for (file, line, function), n in sorted(cell.items(), key=lambda x: -x[1])[:top]:
            out.append({"scenario": scenario, "arm": arm, "file": file, "line": line,
                        "function": function, "samples": n, "of": total})
    return out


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


def load_extra(root):
    """(ETW fault runs, profile total rows, profile line rows)."""
    faults, totals, line_rows = [], [], []
    for path in glob.glob(os.path.join(root, "**", "fault_counts.json"), recursive=True):
        with open(path, encoding="utf-8") as f:
            faults += json.load(f)
    for name, into in (("profile_totals.csv", totals), ("profile_lines.csv", line_rows)):
        for path in glob.glob(os.path.join(root, "**", name), recursive=True):
            with open(path, encoding="utf-8", newline="") as f:
                into += list(csv.DictReader(f))
    return faults, totals, line_rows


def extra_tables(sparse, totals, line_rows):
    lines = []
    if sparse:
        lines += ["", "### Sparse use: one 4 KiB touch in every 64 KiB", "",
                  "| mode | working set per touched byte | commit MiB |", "|---|---|---|"]
        lines += [f"| {m} | {r['working_set_per_touched_byte']:.1f} | "
                  f"{r['commit_bytes'] / MIB:.1f} |" for m, r in sparse.items()]
    if totals:
        lines += ["", "### Profile samples: one host, sampled, not evidence", "",
                  "| scenario | arm | user | kernel | user/mi | kernel/mi | total/mi |",
                  "|---|---|---|---|---|---|---|"]
        lines += [f"| {t['scenario']} | {t['arm']} | {t['user']} | {t['kernel']} | "
                  f"{t['user_vs_mi']} | {t['kernel_vs_mi']} | {t['total_vs_mi']} |" for t in totals]
    if line_rows:
        lines += ["", "### Busiest user-mode lines of the judge image (same caveat)", "",
                  "| scenario | arm | share | samples / judge samples | file:line | function |",
                  "|---|---|---|---|---|---|"]
        lines += [f"| {r['scenario']} | {r['arm']} | {100 * r['samples'] / r['of']:.1f} % | "
                  f"{r['samples']} / {r['of']} | {r['file']}:{r['line']} | `{r['function']}` |"
                  for r in line_rows]
    return lines


def main():
    records, dumps, census = load(sys.argv[1])
    faults, total_rows, line_csv = load_extra(sys.argv[1])
    events = etw_faults(faults)
    post_hoc = h1_post_hoc(records, events)
    sparse, totals, line_rows = sparse_cost(records), profile_totals(total_rows), top_lines(line_csv)
    verdicts = {"H1": h1(records), "H4": h4(dumps)}
    functions = [{"label": label, "name": f["name"], "object": f.get("object"),
                  "path_end": f["path_end"],
                  "path": f["path"], "whole": f["whole"]}
                 for label, d in sorted(dumps.items()) for f in d["functions"]]
    out = {
        "verdicts": {k: {"verdict": v, "why": w} for k, (v, w) in verdicts.items()},
        "probe": [{"mode": m, "size_bytes": s, **row}
                  for (m, s), row in probe_table(records).items()],
        "h1_post_hoc": post_hoc,
        "etw_fault_events": events,
        "sparse_cost": sparse,
        "profile_totals": totals,
        "profile_top_lines": line_rows,
        "sparse": [r for r in records if r.get("kind") == "sparse"],
        "semantics": [r for r in records if r.get("kind") == "semantics"],
        "functions": functions,
        "census_cpus": sorted({c.get("cpu_model", "?") for c in census}),
    }
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    lines = ["## P644 S0", ""]
    for k, (v, w) in verdicts.items():
        lines.append(f"- {k}: **{v}** ({w})")
        if k == "H1" and post_hoc:
            lines.append(f"- H1 {post_hoc}")
    lines += ["", "| dump | object | function | path end | insns | saves | branches | loads | stores | prefetchw (whole) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for f in functions:
        p = f["path"]
        lines.append(f"| {f['label']} | {(f['object'] or '?').split('.')[0]} | {f['name']} | {f['path_end']} | {p['instructions']} | "
                     f"{p['pushes'] + p['xmm_saves']} | {p['conditional_branches']} | "
                     f"{p['loads']} | {p['stores']} | {f['whole']['prefetchw']} |")
    lines += extra_tables(sparse, totals, line_rows)
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main()
