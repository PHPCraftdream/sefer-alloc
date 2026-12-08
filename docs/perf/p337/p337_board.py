#!/usr/bin/env python3
"""Build and verify the checked, cargo-free P337 cross-run board."""
from __future__ import annotations

import argparse
import csv
import io
import math
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
RUNS = ("run1", "run2", "run3")
RUN_IDS = ("48059967914", "48059978496", "48059945351")
HEAD = "6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101"
HOSTS = ("AMD EPYC 9V74 80-Core Processor", "AMD EPYC 9V74 80-Core Processor", "AMD EPYC 7763 64-Core Processor")
ARMS = ("mi", "sefer", "sefer-alloc-only", "sefer-realloc-move", "sefer-usable-prefix")
SEFER_ARMS = ARMS[1:]
CELLS = ("z1m-warm", "z1m-fresh", "realloc-x2-4mib-copied", "realloc-x1p25-1mib-copied", "realloc-x2-4mib-copied-warm", "realloc-x1p25-1mib-copied-warm")
NUM = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"


def require(ok: bool, message: str) -> None:
    assert ok, message


def table_rows(text: str, header_prefix: str):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("|") and header_prefix in line:
            headers = [x.strip() for x in line.strip("|").split("|")]
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                cells = [x.strip() for x in row.strip("|").split("|")]
                yield dict(zip(headers, cells))
            return
    raise ValueError(f"table not found: {header_prefix}")


def floatnum(value: str) -> float:
    x = float(value)
    require(math.isfinite(x), f"non-finite numeric value: {value}")
    return x


def parse_ci(value: str):
    m = re.fullmatch(rf"({NUM})\s*\[\s*({NUM})\s*;\s*({NUM})\s*\]", value)
    require(m is not None, f"invalid ratio/95% CI: {value}")
    gm, lo, hi = map(floatnum, m.groups())
    require(0 < lo <= gm <= hi, f"invalid ratio interval: {value}")
    return gm, lo, hi


def build():
    data = []
    for index, run in enumerate(RUNS):
        root = BASE / run
        report = (root / "p337_report.md").read_text(encoding="utf-8")
        machine = (root / "data/machine.txt").read_text(encoding="utf-8")
        manifest = (root / "data/raw_manifest.txt").read_text(encoding="utf-8")
        binary = (root / "binary.sha256").read_text(encoding="utf-8").strip().split()[0]
        expected_host = HOSTS[index]
        require(f"git HEAD: {HEAD}" in machine, f"{run}: machine HEAD mismatch")
        require(f"cpu: {expected_host} (4 logical cores)" in machine, f"{run}: CPU/logical core mismatch")
        require("os: Linux " in machine, f"{run}: OS is not Linux")
        require("THP enabled: always [madvise] never" in machine, f"{run}: THP madvise identity mismatch")
        mh = re.search(r"^binary sha256: ([0-9a-f]{64})$", machine, re.M)
        require(mh is not None and mh.group(1) == binary, f"{run}: binary sha256 disagreement")
        require(re.fullmatch(r"[0-9a-f]{64}", binary) is not None, f"{run}: invalid binary SHA-256")
        rid = re.search(r"^github_actions_run_id: (\d+)$", manifest, re.M)
        lines = re.search(r"^raw\.jsonl lines: (\d+)$", manifest, re.M)
        size = re.search(r"^raw\.jsonl bytes: (\d+)$", manifest, re.M)
        rawsha = re.search(r"^raw\.jsonl sha256: ([0-9a-f]{64})$", manifest, re.M)
        gzsize = re.search(r"^raw\.jsonl\.gz bytes: (\d+)$", manifest, re.M)
        gzsha = re.search(r"^raw\.jsonl\.gz sha256: ([0-9a-f]{64})$", manifest, re.M)
        require(all(x is not None for x in (rid, lines, size, rawsha, gzsize, gzsha)), f"{run}: incomplete/invalid raw manifest")
        require(rid.group(1) == RUN_IDS[index], f"{run}: run id/order mismatch")
        require(int(lines.group(1)) == 32400 and int(size.group(1)) > 2 * 1024 * 1024, f"{run}: raw retention size/lines invalid")
        require("retention 30 days" in manifest, f"{run}: raw artifact retention missing")
        require(f"HEAD `{HEAD}`" in report and expected_host in report, f"{run}: report provenance mismatch")
        ratios = {}
        report_rows = list(table_rows(report, "| cell | ops | final B |"))
        require(len(report_rows) == 6, f"{run}: expected six report ratio cells")
        for row in report_rows:
            cell = row["cell"]
            require(cell in CELLS, f"{run}: unexpected cell {cell}")
            if cell in ("realloc-x2-4mib-copied", "realloc-x2-4mib-copied-warm"):
                require(row["final B"] == "4194304", f"{run}/{cell}: x2 chain endpoint must be 4,194,304 B")
            if cell in ("realloc-x1p25-1mib-copied", "realloc-x1p25-1mib-copied-warm"):
                require(row["final B"] == "96256", f"{run}/{cell}: x1.25 chain endpoint must be 96,256 B")
            # Four non-mi arms each have geometric-mean paired ratios and CI against both baselines.
            colmap = {
                "sefer": ("sefer/mi gm [95% CI]", "sefer/mi gm [95% CI]"),
                "sefer-alloc-only": ("alloc-only/mi", "alloc-only/sefer"),
                "sefer-realloc-move": ("realloc-move/mi", "realloc-move/sefer"),
                "sefer-usable-prefix": ("usable/mi", "usable/sefer"),
            }
            for arm, (mi_col, sf_col) in colmap.items():
                # Report's first ratio is the sole CI-bearing ratio for sefer/mi.
                if arm == "sefer":
                    gm, lo, hi = parse_ci(row[mi_col])
                    ratios[(cell, arm, "mi")] = (gm, lo, hi)
                    # sefer/sefer is the exact identity, not an estimated contrast.
                    ratios[(cell, arm, "sefer")] = (1.0, 1.0, 1.0)
                else:
                    for baseline, col in (("mi", mi_col), ("sefer", sf_col)):
                        value = row[col]
                        m = re.fullmatch(rf"({NUM})\s*\[\s*({NUM})\s*;\s*({NUM})\s*\]", value)
                        require(m is not None, f"{run}/{cell}/{col}: expected paired ratio with CI, got {value}")
                        vals = tuple(map(floatnum, m.groups()))
                        require(0 < vals[1] <= vals[0] <= vals[2], f"{run}/{cell}/{col}: invalid interval")
                        ratios[(cell, arm, baseline)] = vals
            require((cell, "sefer", "sefer") in ratios, "missing identity ratio")
        require(set(k[0] for k in ratios) == set(CELLS), f"{run}: ratio cell coverage incomplete")
        # Validate all 30 summary entries and numeric means and per-launch ratios; these ratios are never used for CIs.
        with (root / "p337_summary.csv").open(newline="", encoding="utf-8") as f:
            summary = list(csv.DictReader(f))
        require(len(summary) == 30, f"{run}: summary must contain 30 cell/arm rows")
        seen = set()
        for r in summary:
            key = (r["cell"], r["arm"])
            require(key[0] in CELLS and key[1] in ARMS and key not in seen, f"{run}: invalid/duplicate summary key {key}")
            seen.add(key)
            require(int(r["n"]) == 1080, f"{run}/{key}: n must be 1080")
            for field in ("ns_per_op_mean", "ns_per_op_median", "ratio_vs_mi", "ratio_vs_sefer"):
                require(floatnum(r[field]) > 0, f"{run}/{key}: non-positive/non-numeric {field}")
        require(len(seen) == 30, f"{run}: summary matrix incomplete")
        phases = {}
        phase_rows = list(table_rows(report, "| cell | phase | minflt"))
        for row in phase_rows:
            if row["phase"] != "timed":
                continue
            cell = row["cell"]
            parts = {}
            fields = (("minflt", "minflt"), ("stime_us", "stime us"), ("rss_kb_delta", "RSS KiB Δ"), ("anon_huge_kb_delta", "anon huge KiB Δ"), ("anon_huge_kb_end", "anon huge KiB end"))
            for key, label in fields:
                column = next((k for k in row if k.startswith(label)), None)
                require(column is not None, f"{run}/{cell}/{key}: missing phase column")
                values = [floatnum(x.strip()) for x in row[column].split("/")]
                require(len(values) == 5, f"{run}/{cell}/{key}: expected five arm medians")
                parts[key] = dict(zip(ARMS, values))
            phases[cell] = parts
        require(set(phases) == set(CELLS), f"{run}: timed phase matrix incomplete")
        activation = {}
        act_rows = list(table_rows(report, "| arm | alloc attempts |"))
        for row in act_rows:
            arm = row["arm"]
            if arm in SEFER_ARMS:
                activation[arm] = {k: int(row[col]) for k, col in (("alloc_attempts", "alloc attempts"), ("alloc_bytes", "alloc bytes"), ("realloc_move_attempts", "realloc_move attempts"), ("realloc_move_bytes", "realloc_move bytes"))}
        require(set(activation) == set(SEFER_ARMS), f"{run}: activation totals missing")
        data.append({"run":run, "id":rid.group(1), "host":expected_host, "head":HEAD, "binary":binary, "rawsha":rawsha.group(1), "rawbytes":int(size.group(1)), "rawlines":int(lines.group(1)), "gzbytes":int(gzsize.group(1)), "gzsha":gzsha.group(1), "ratios":ratios, "phases":phases, "activation":activation})
    # Factual assertions are deliberately derived from all three report datasets.
    for d in data:
        for cell in ("realloc-x2-4mib-copied", "realloc-x2-4mib-copied-warm"):
            _, lo, hi = d["ratios"][(cell,"sefer-realloc-move","sefer")]
            require(hi < 1, f"{d['run']}/{cell}: realloc-move/sefer CI must be below 1")
        for cell in ("realloc-x1p25-1mib-copied", "realloc-x1p25-1mib-copied-warm"):
            _, lo, hi = d["ratios"][(cell,"sefer-realloc-move","sefer")]
            require(lo <= 1 <= hi, f"{d['run']}/{cell}: realloc-move/sefer CI must contain 1")
    counts = {"below":0,"contains":0,"above":0}
    for d in data:
        for cell in CELLS:
            _, lo, hi = d["ratios"][(cell,"sefer-usable-prefix","sefer")]
            counts["below" if hi < 1 else "above" if lo > 1 else "contains"] += 1
    require(sum(counts.values()) == 18, "aggregate interval count must cover 18 run×cell ensembles")
    return data, counts


def render(data, counts):
    md = ["# P337 cross-run performance board", "", "Ratios are paired geometric-mean timed ns/op ratios from the slot reports, with 95% two-sided Student-t CIs (df 8); they are not the per-launch point ratios in `p337_summary.csv`. Every ratio is **numerator arm / denominator arm**; `<1` means the numerator is faster. For the four Sefer arms, both denominators are reported: `arm/mi` and `arm/sefer`. `sefer/sefer` is the identity 1.000 [1.000; 1.000].", "", "## Run provenance and raw artifacts", "", "| Run | Host | HEAD | Run ID | Binary SHA-256 | Raw log SHA-256 | Raw lines | Raw bytes | Raw gzip bytes | Raw gzip SHA-256 | Retention |", "|---|---|---|---:|---|---|---:|---:|---:|---|---|"]
    for d in data:
        md.append(f"| {d['run']} | {d['host']} (4 logical cores; Linux; THP `[madvise]`) | `{d['head']}` | {d['id']} | `{d['binary']}` | `{d['rawsha']}` | {d['rawlines']} | {d['rawbytes']} | {d['gzbytes']} | `{d['gzsha']}` | 30 days |")
    md += ["", "## Paired timing ratios and intervals", "", "Each row names its numerator and denominator. Values are geometric-mean paired ratios [95% CI] from that run's slot report.", ""]
    for cell in CELLS:
        md += [f"### {cell}", "", "| Run | Numerator arm | arm / mi | arm / sefer |", "|---|---|---:|---:|"]
        for d in data:
            for arm in SEFER_ARMS:
                a = d['ratios'][(cell,arm,'mi')]
                b = d['ratios'][(cell,arm,'sefer')]
                fmt=lambda x: f"{x[0]:.3f} [{x[1]:.3f}; {x[2]:.3f}]"
                md.append(f"| {d['run']} | {arm} | {fmt(a)} | {fmt(b)} |")
        md.append("")
    md += ["## Narrow realloc-move vs current sefer: x2 cells", "", "Ratio is `sefer-realloc-move / sefer` (numerator / denominator); percent reduction is `100 × (1 − ratio)` with interval endpoints transformed as `[100×(1−CI high), 100×(1−CI low)]`. A positive reduction means the numerator arm is faster.", ""]
    for cell in ("realloc-x2-4mib-copied", "realloc-x2-4mib-copied-warm"):
        md += [f"### {cell}", "", "| Run | Numerator / denominator | Ratio [95% CI] | Reduction [95% CI] |", "|---|---|---:|---:|"]
        for d in data:
            gm, lo, hi = d['ratios'][(cell,'sefer-realloc-move','sefer')]
            md.append(f"| {d['run']} | sefer-realloc-move / sefer | {gm:.3f} [{lo:.3f}; {hi:.3f}] | {100*(1-gm):.1f}% [{100*(1-hi):.1f}%; {100*(1-lo):.1f}%] |")
        md.append("")
    md += ["## Unchanged comparison blocks", "", "‘Unchanged’ identifies the requested comparison scope only; it does not assert performance equivalence. The two x1.25 Small-chain cells end at 96,256 B (~94 KiB), **not 1 MiB**. The z1m cells are included unchanged for context.", ""]
    for cell in ("realloc-x1p25-1mib-copied", "realloc-x1p25-1mib-copied-warm", "z1m-warm", "z1m-fresh"):
        md += [f"### {cell}", "", "| Run | Numerator / denominator | Ratio [95% CI] |", "|---|---|---:|"]
        for d in data:
            for arm in SEFER_ARMS:
                gm,lo,hi=d['ratios'][(cell,arm,'sefer')]
                md.append(f"| {d['run']} | {arm} / sefer | {gm:.3f} [{lo:.3f}; {hi:.3f}] |")
        md.append("")
    md += ["## Timed-phase medians", "", "Probe-reported timed-phase medians; arm ordering is explicitly `mi`, `sefer`, `sefer-alloc-only`, `sefer-realloc-move`, `sefer-usable-prefix`. Units: minflt (faults), stime (µs), RSS delta (KiB), AnonHugePages delta/end (KiB).", "", "| Run | Cell | Measure | mi | sefer | sefer-alloc-only | sefer-realloc-move | sefer-usable-prefix |", "|---|---|---|---:|---:|---:|---:|---:|"]
    labels=(("minflt","minflt (faults)"),("stime_us","stime (µs)"),("rss_kb_delta","RSS delta (KiB)"),("anon_huge_kb_delta","AnonHugePages delta (KiB)"),("anon_huge_kb_end","AnonHugePages end (KiB)"))
    for d in data:
        for cell in CELLS:
            for key,label in labels:
                vals=d['phases'][cell][key]
                md.append(f"| {d['run']} | {cell} | {label} | " + " | ".join(f"{vals[a]:g}" for a in ARMS) + " |")
    md += ["", "## Activation totals per Sefer arm", "", "Totals are report-observed activation telemetry, presented by shoulder/origin; bytes are submitted bytes.", "", "| Run | Shoulder / origin (arm) | Alloc attempts | Alloc bytes | realloc_move attempts | realloc_move bytes |", "|---|---|---:|---:|---:|---:|"]
    names={"sefer":"default / none", "sefer-alloc-only":"alloc-only / alloc", "sefer-realloc-move":"realloc-move / payload-prefix", "sefer-usable-prefix":"usable-prefix / alloc + usable-prefix realloc_move"}
    for d in data:
        for arm in SEFER_ARMS:
            v=d['activation'][arm]
            md.append(f"| {d['run']} | {names[arm]} (`{arm}`) | {v['alloc_attempts']} | {v['alloc_bytes']} | {v['realloc_move_attempts']} | {v['realloc_move_bytes']} |")
    md += ["", "## Input-checked findings", "", "Assertions verified against every run: `sefer-realloc-move / sefer` 95% CIs are entirely below 1 for both cold and warm x2 cells (6/6 run×cell intervals); the same numerator/denominator CIs contain 1 for both x1.25 cells (6/6).", "", f"For `sefer-usable-prefix / sefer` over all 18 run×cell ensembles, computed intervals are {counts['below']} below 1, {counts['contains']} containing 1, and {counts['above']} above 1. Classification is based on the full reported CI, not point estimate.", "", "Chain endpoint checks: x2 = 4,194,304 B; x1.25 = 96,256 B (~94 KiB, not 1 MiB). No performance claim is made beyond the observed input intervals.", ""]
    markdown='\n'.join(md)
    out=io.StringIO(newline='')
    w=csv.writer(out,lineterminator='\n')
    w.writerow(("record_type","run","host","head","run_id","binary_sha256","raw_sha256","cell","arm","baseline","ratio_gm","ci_low","ci_high","measure","value","unit"))
    for d in data:
        for cell in CELLS:
            for arm in SEFER_ARMS:
                for base in ("mi","sefer"):
                    gm,lo,hi=d['ratios'][(cell,arm,base)]
                    w.writerow(("ratio",d['run'],d['host'],d['head'],d['id'],d['binary'],d['rawsha'],cell,arm,base,f"{gm:.9f}",f"{lo:.9f}",f"{hi:.9f}","paired geometric-mean timed ns/op ratio","",""))
            for measure,unit in labels:
                for arm in ARMS:
                    w.writerow(("phase",d['run'],d['host'],d['head'],d['id'],d['binary'],d['rawsha'],cell,arm,"","","","",measure,f"{d['phases'][cell][measure][arm]:g}",unit))
        for arm in SEFER_ARMS:
            for measure in ("alloc_attempts","alloc_bytes","realloc_move_attempts","realloc_move_bytes"):
                unit="attempts" if measure.endswith("attempts") else "bytes"
                w.writerow(("activation",d['run'],d['host'],d['head'],d['id'],d['binary'],d['rawsha'],"",arm,"","","","",measure,d['activation'][arm][measure],unit))
    return markdown, out.getvalue()


def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write",action="store_true")
    group.add_argument("--check",action="store_true")
    args=parser.parse_args()
    try:
        data,counts=build()
        outputs={BASE/"p337_board.md":render(data,counts)[0], BASE/"p337_board.csv":render(data,counts)[1]}
        if args.write:
            for path,text in outputs.items():
                path.write_text(text,encoding="utf-8",newline="")
            print("wrote p337_board.md and p337_board.csv")
        else:
            stale=[str(path.name) for path,text in outputs.items() if not path.exists() or path.read_bytes()!=text.encode("utf-8")]
            if stale:
                raise ValueError("generated output differs: " + ", ".join(stale))
            print("p337_board.md and p337_board.csv are current")
    except (OSError, ValueError, KeyError, csv.Error, AssertionError) as exc:
        print(f"p337_board: {exc}",file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
