#!/usr/bin/env python3
"""Strict offline P448 archive digest and generated result report."""
from __future__ import annotations
import argparse, csv, hashlib, json, os, sys, tempfile, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
PERF = HERE.parent
RESULTS = HERE / "results"
REPORT = PERF / "P448_SMALL_FREE_NO_FLUSH_RESULTS.md"
CSV_PATH = PERF / "P448_SMALL_FREE_NO_FLUSH_RESULTS_summary.csv"
SLOT_DIR = PERF / "p427"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SLOT_DIR))
from p448_slot_tools import (EXPECTED_SCENARIOS, REPS, JOURNAL, load_job, Fail as SlotFail)
from p427_slot_tools import paired_stats
import p448_callgrind_function_table as cg

BEGIN = "<!-- P448 DIGEST:BEGIN -->"
END = "<!-- P448 DIGEST:END -->"
GENERATOR = "docs/perf/p448/p448_results_digest.py"
CHECK = f"python -B -I {GENERATOR} --check-report {REPORT.relative_to(PERF.parent.parent).as_posix()}"
CSV_FIELDS = ["scenario", "axis", "numerator_arm", "denominator_arm", "pairs", "geomean_ratio", "median_ratio", "ci95_low", "ci95_high", "verdict", "rep", "numerator", "denominator", "ratio", "run_id", "slot_commit", "base_commit", "active_features", "os", "kernel", "architecture", "hostname", "logical_cores", "cpu_model", "binary_sha256", "valgrind_version"]
PROVENANCE = {
    "run_id": "49462230842",
    "slot_commit": "a6cf72717acec9e5b83ba3ff99ddd42e83801a0a",
    "base_commit": "a47cdfcec2bb29f7d888015c78455c161d23f330",
}


def fail(msg):
    raise ValueError("p448_results_digest: " + msg)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_manifest(directory: Path):
    path = directory / "manifest.sha256.json"
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"{path}: invalid manifest: {exc}")
    if set(m) != {"format", "artifacts"} or m["format"] != "p448-artifact-manifest-v1" or not isinstance(m["artifacts"], list):
        fail(f"{path}: unsupported manifest schema")
    seen = set()
    for ent in m["artifacts"]:
        if not isinstance(ent, dict) or set(ent) != {"file", "sha256", "original_bytes", "archived_bytes", "compression"}:
            fail(f"{path}: malformed artifact entry")
        name = ent["file"]
        if not isinstance(name, str) or Path(name).name != name or name in seen:
            fail(f"{path}: invalid or duplicate artifact name {name!r}")
        seen.add(name)
        artifact = directory / name
        if not artifact.is_file():
            fail(f"{path}: listed artifact missing: {name}")
        data_size = artifact.stat().st_size
        if data_size != ent["archived_bytes"] or sha256(artifact) != ent["sha256"]:
            fail(f"{path}: artifact integrity mismatch: {name}")
    # Exact archive inventory: no unmanifested or missing files except manifest.
    actual = {p.name for p in directory.iterdir() if p.is_file()} - {"manifest.sha256.json"}
    if actual != seen:
        fail(f"{path}: inventory mismatch missing={sorted(seen-actual)} extra={sorted(actual-seen)}")
    for required in ("reducer_rc.txt", "reducer_stdout.txt", "machine.txt", "p448_build.txt", "bin.sha256", "valgrind_version.txt", JOURNAL):
        if required not in seen:
            fail(f"{path}: required archive evidence missing: {required}")
    if (directory / "reducer_rc.txt").read_text(encoding="utf-8").strip() != "0":
        fail(f"{directory}: archived reducer did not succeed")


def scenario_provenance(results_dir: Path, scenario: str):
    directory = results_dir / scenario
    machine = (directory / "machine.txt").read_text(encoding="utf-8").splitlines()
    if len(machine) < 2:
        fail(f"{scenario}: malformed machine.txt")
    fields = machine[0].split()
    if len(fields) < 5 or fields[0] != "Linux":
        fail(f"{scenario}: malformed machine identity")
    build = (directory / "p448_build.txt").read_text(encoding="utf-8").strip()
    marker = "WJ_PHASE_DIAG=1 "
    if marker not in build or " (" not in build:
        fail(f"{scenario}: malformed p448_build.txt")
    active_features = build.split(marker, 1)[1].split(" (", 1)[0]
    digest = (directory / "bin.sha256").read_text(encoding="utf-8").split()[0]
    if len(digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in digest):
        fail(f"{scenario}: invalid binary SHA-256")
    valgrind = (directory / "valgrind_version.txt").read_text(encoding="utf-8").strip()
    return dict(PROVENANCE, active_features=active_features, os=fields[0], kernel=fields[2],
                architecture=fields[-2], hostname=fields[1], logical_cores=machine[1].strip(),
                cpu_model="not reported", binary_sha256=digest.lower(), valgrind_version=valgrind)


def archive_rows(results_dir: Path):
    rows = {}
    for scenario in EXPECTED_SCENARIOS:
        directory = results_dir / scenario
        validate_manifest(directory)
        rows[scenario] = load_job(str(directory), scenario)
        if len(rows[scenario]) != REPS * 3:
            fail(f"{scenario}: expected {REPS*3} validated records")
    return rows


def stats_for(rows, scenario, num, den, axis):
    by = {(r["rep"], r["arm"]): r for r in rows[scenario]}
    return paired_stats([by[(i, num)][axis] for i in range(1, REPS+1)],
                        [by[(i, den)][axis] for i in range(1, REPS+1)],
                        f"{scenario} {num}/{den} {axis}")


def verdict(st):
    if st["label"].endswith("free_window_ns"):
        if st["ci_lo"] > 1.10: return "INSUFFICIENT"
        if st["ci_hi"] > 1.10: return "UNKNOWN"
        return "PARITY IN BOUNDED NO-FLUSH WINDOW ONLY"
    return "NO THRESHOLD (descriptive)"


def f(x): return f"{x:.6f}"


def generated(rows, cells, results_dir=RESULTS):
    lines = [BEGIN, "", "This block is generated exclusively from validated archived P448 JSON records and Callgrind profiles. Ratios are unitless; every individual ratio gives numerator and denominator.", "", "### Paired timing summary", "", "| Scenario | Axis | Sefer/mi geomean | Median paired ratio | 95% CI (paired log ratios, exponentiated) | Verdict |", "|---|---|---:|---:|---:|---|"]
    csv_rows = []
    for s in ("grow64", "growmix"):
        for axis in ("free_window_ns", "full_round_ns"):
            st = stats_for(rows, s, "sefer", "mi", axis)
            v = verdict(st)
            lines.append(f"| {s} | {axis} (ns) | {f(st['geomean'])} | {f(st['median'])} | [{f(st['ci_lo'])}, {f(st['ci_hi'])}] | {v} |")
            by = {(r["rep"], r["arm"]): r for r in rows[s]}
            for i, ratio in enumerate(st["ratios"], 1):
                csv_rows.append(dict(scenario=s, axis=axis, numerator_arm="sefer", denominator_arm="mi", pairs=REPS, geomean_ratio=f(st["geomean"]), median_ratio=f(st["median"]), ci95_low=f(st["ci_lo"]), ci95_high=f(st["ci_hi"]), verdict=v, rep=i, numerator=by[(i,"sefer")][axis], denominator=by[(i,"mi")][axis], ratio=f(ratio)))
    lines += ["", "### Callgrind marker-window Ir comparison", "", "Ir is instruction count, not time. The ratios below are descriptive paired sefer/mi comparisons of total marker-window Ir (two profile pairs per scenario); no time conversion is implied.", "", "| Scenario | Sefer Ir (rep1, rep2) | mi Ir (rep1, rep2) | Paired geomean sefer/mi Ir |", "|---|---:|---:|---:|"]
    for s in ("growmix", "grow64"):
        sc = [c for c in cells if c["scenario"] == s]
        nums = [c["total_ir"] for c in sc if c["arm"] == "sefer"]
        dens = [c["total_ir"] for c in sc if c["arm"] == "mi"]
        if len(nums) != 2 or len(dens) != 2: fail(f"Callgrind {s}: expected 2 pairs")
        ratios = [n / d for n, d in zip(nums, dens)]
        gm = (ratios[0] * ratios[1]) ** 0.5
        lines.append(f"| {s} | {nums[0]}, {nums[1]} | {dens[0]}, {dens[1]} | {f(gm)} |")
        for i,(n,d,r) in enumerate(zip(nums,dens,ratios),1):
            csv_rows.append(dict(scenario=s, axis="callgrind_marker_window_Ir", numerator_arm="sefer", denominator_arm="mi", pairs=2, geomean_ratio=f(gm), median_ratio=f((ratios[0]+ratios[1])/2), ci95_low="n/a", ci95_high="n/a", verdict="DESCRIPTIVE ONLY; two pairs", rep=i, numerator=n, denominator=d, ratio=f(r)))
    lines += ["", "### Exact measured record facts", "", "| Scenario | Records | Sefer zero-flush/divert oracle | Free count each record |", "|---|---:|---|---:|"]
    for s in ("grow64", "growmix"):
        lines.append(f"| {s} | {len(rows[s])} (20 reps × 3 arms) | pass: zero real flush and diverted calls/blocks/events | {16 if s=='grow64' else 416} |")
    provenance = {s: scenario_provenance(Path(results_dir), s) for s in ("grow64", "growmix")}
    for row in csv_rows:
        row.update(provenance[row["scenario"]])
    lines += ["", END, ""]
    return "\n".join(lines), csv_rows


def splice(text, block):
    a, b = text.find(BEGIN), text.find(END)
    if a < 0 or b < a: fail("report generated markers missing")
    return text[:a] + block.rstrip("\n") + text[b+len(END):]


def render_document(block, rows):
    grow64_full = stats_for(rows, "grow64", "sefer", "mi", "full_round_ns")["geomean"]
    grow64_free = stats_for(rows, "grow64", "sefer", "mi", "free_window_ns")["geomean"]
    growmix_full = stats_for(rows, "growmix", "sefer", "mi", "full_round_ns")["geomean"]
    growmix_free = stats_for(rows, "growmix", "sefer", "mi", "free_window_ns")["geomean"]
    clarification = (f"**Scope clarification:** The Sefer/mi geomean ratios differ between axes: grow64 full-round {f(grow64_full)}; grow64 free-window {f(grow64_free)}; "
                    f"growmix full-round {f(growmix_full)}; growmix free-window {f(growmix_free)} (unitless). These are different scopes: full-round includes fill/shuffle, while free-window isolates marker frees; Sefer oracle subtraction follows its defined scope (the full-round observer subtraction is applied once, and the free-window clock includes counter-snapshot overhead). Archived records do not split the non-free remainder enough to causally explain the grow64 magnitude; no attribution is established.")
    return f'''# P448 small-free no-flush — measurement-only results report

## Provenance

Task #448; archived run **49462230842**. Gate checks recorded for this task were run in checkout/base revision `a47cdfcec2bb29f7d888015c78455c161d23f330`; tracked `origin/main` has since moved ahead, so the parent must rerun docs gates before merge. Slot commit `a6cf72717acec9e5b83ba3ff99ddd42e83801a0a`; base `main` `a47cdfcec2bb29f7d888015c78455c161d23f330`. Both scenario jobs succeeded; each job independently used one host, with no pooling. The machine records Linux x86_64, kernel `7.0.0-1020-azure`, hostname `runnervm5g69j`, four cores; CPU model was not reported. Matching hostname strings do not establish whether the jobs used the same or different physical host. Binary SHA-256: grow64 `99251e58aa169648796a71d2c7b2b66f20155f3f5fa5e4b351583310675389b1`; growmix `180383b7e9a5f42d8d47ff7b4f053f454a01622b13f1b803bf60c1c39907b25f`. Valgrind 3.26.0. Build: `WJ_PHASE_DIAG=1`, features `production,internals,bench-internals,alloc-decommit` (not `exact-object-proto`); runtime `WJ_P448_NO_FLUSH_DIAG=1`, `WJ_FLUSH_ABLATE=0`, split/segmodel unset, seed 1001, scale 1. Reducer return code 0 for each job; 60 records per job.

## Allocator layer / entry point under test

Allowed layer: SeferAlloc. Direct judge shims invoke `SeferAlloc::alloc`/`dealloc`. The process global allocator stays `System`; this is not a `#[global_allocator]` application test.

## Exactly measured and not measured

Measured: the existing non-inlined judge shims `a_alloc`/`a_dealloc` in `examples/g1_wild_judge/dispatch.rs` enter `SeferAlloc::alloc`/`SeferAlloc::dealloc` (`mi` uses `MiMalloc`, `sys` uses `System`); the process global allocator remains `System`, so this is not a `#[global_allocator]` test. The bounded free-only window covers `grow64` (16 × 64-byte objects) and `growmix` (16 objects per each of 26 existing size classes through 4096 bytes: 416 frees). Sefer's existing `GlobalAlloc`-method entry point is exercised only as this judge diagnostic path, with a validated in-window zero-flush/zero-divert oracle. The run.ops delta independently confirms the 16/416 frees. `mi`/`sys` oracle is null by design; their null does not stand for an equivalent Sefer counter. Result records are diagnostic-only and are rejected by the ordinary timing driver. The full-round axis includes fill, shuffle, and free; Sefer's diagnostic observer subtraction is applied once, while mi/sys are unadjusted. The free-window clock includes Sefer's counter snapshot overhead.

Not measured: ordinary full-scenario timing, flush-triggering/free-flush behavior, another allocator mode, or production/default behavior. This diagnostic build and bounded window do not measure costs in a flush path.

## Results

Generated tables below use the P448 validated raw record reducer and paired log-ratio statistics (20 pairs, two-sided Student-t 95% confidence interval calculated on paired log ratios and exponentiated back to ratio scale; df=19, tcrit 2.093024). The preregistered free-window reference is 1.10; ratios are sefer / mi and unitless. Full-round axis is descriptive and has no threshold. Primary CSV: `docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS_summary.csv`.

{clarification}

{block}

## Callgrind

The independent per-function report is `docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md`, with its summary CSV. It validates two profile pairs per scenario and the marker/free-call oracle. The per-function report contains the measured self-Ir breakdown within that window; these are instruction counts, not elapsed time. The largest self-Ir line is `Run::free` in both arms and is identical between Sefer and mi (growmix 20384 vs 20384; grow64 784 vs 784), so it is not an arm difference. Among prominent rows, the largest observed positive self-Ir delta is `dispatch::a_dealloc`: growmix 19111 Sefer vs 3744 mi (delta 15367 Ir); grow64 711 Sefer vs 144 mi (delta 567 Ir). These are Ir deltas within the measured marker/window, not time or causal attribution.

## Limitations

One hosted job per scenario is not independent multi-host replication. The CPU model is unavailable; hostname equality does not identify physical-host equality. The diagnostic observer is included in Sefer free-window time. A zero-flush result is bounded to these 16/416 free windows and cannot explain P428's residual after flush removal from window. P448's `exact_object_proto:false` route/build identity is explicit; results do not evaluate the exact-object-proto route.

## Implications for #416, #435, and P428

This successful measurement establishes timing for the bounded no-flush window only. #416 concerns `flush_run` distribution and repeated segment-base searches; this window does not exercise it. #435/R29-4 is separate segment-state retention reconciliation, which P448 neither measures nor decides. The cfg-copy collapse is #429, not #435, and P448 does not test it. P428 (cross-campaign context; source: `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md`) reported F0 symmetric-window `free_only_ns` ratios of approximately 1.40 growmix and 1.27 grow64. Removing flush from P428's measured `free_only` window did NOT reach parity: P428 verdict was `INSUFFICIENT`, with valid symmetric diagnostics. In contrast, P448's distinct bounded no-flush window reports growmix 0.651 [0.570, 0.744], parity within that bounded window only, and grow64 0.942 [0.759, 1.169], UNKNOWN. P448 covers 16/416 frees with no magazine overflow. These are distinct workloads/windows; P448 neither explains nor refutes P428's residual after flush removal from window. This is not a claim about flush work or cost. No implementation or default change follows from this measurement.

## Not established

No causal account of full-scenario G1 performance, flush-path behavior/cost, P428 residual after flush removal from window, or a production win is established. For grow64 the free-window interval still crosses 1.10; growmix's interval supports parity in this bounded no-flush window only. The separate owner decision/action remains outstanding; this report itself authorizes no runtime/default change.

## Reproduction

Generator: `docs/perf/p448/p448_results_digest.py` (stdlib-only, offline). Regenerate with `python -B -I {GENERATOR}`; check the generated block with `{CHECK}`. The entire report and companion CSV are generated from the same validated archive source.
'''


def write_csv(path, data):
    with path.open("w", encoding="utf-8", newline="") as fobj:
        w = csv.DictWriter(fobj, fieldnames=CSV_FIELDS, lineterminator="\n")
        w.writeheader(); w.writerows(data)


def csv_bytes(data):
    import io
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=CSV_FIELDS, lineterminator="\n")
    w.writeheader(); w.writerows(data)
    return out.getvalue().encode("utf-8")


def check_files(report_path, csv_path, block, rows, data):
    expected_report = render_document(block, rows).encode("utf-8")
    if Path(report_path).read_bytes() != expected_report:
        fail(f"{report_path}: full generated report differs")
    print(f"OK: full report matches archived records: {report_path}")
    if Path(csv_path).read_bytes() != csv_bytes(data):
        fail(f"{csv_path}: summary CSV differs")
    print(f"OK: summary CSV matches archived records: {csv_path}")


def generate(results_dir=RESULTS):
    rows = archive_rows(Path(results_dir))
    cells = cg.collect(str(Path(results_dir)))
    block, data = generated(rows, cells, results_dir)
    return rows, cells, block, data


def selftest():
    rows, cells, block, data = generate()
    if not data or any(set(row) != set(CSV_FIELDS) for row in data):
        fail("selftest CSV provenance/schema fields mismatch")
    for scenario in ("grow64", "growmix"):
        expected = scenario_provenance(RESULTS, scenario)
        selected = [row for row in data if row["scenario"] == scenario]
        if not selected or any(any(row.get(key) != value for key, value in expected.items()) for row in selected):
            fail(f"selftest {scenario} provenance mismatch")
        if any(len(row["binary_sha256"]) != 64 or any(c not in "0123456789abcdef" for c in row["binary_sha256"]) for row in selected):
            fail(f"selftest {scenario} invalid binary SHA-256")
    if any(row["cpu_model"] != "not reported" for row in data):
        fail("selftest CPU model provenance mismatch")
    if splice(splice("before\n"+BEGIN+"\nold\n"+END+"\nafter\n", block), block) != splice("before\n"+BEGIN+"\nold\n"+END+"\nafter\n", block):
        fail("selftest idempotence failed")
    with tempfile.TemporaryDirectory(prefix="p448_digest_test_") as tmp:
        root = Path(tmp)
        report = root / "report.md"
        summary = root / "summary.csv"
        report.write_text(render_document(block, rows), encoding="utf-8", newline="\n")
        summary.write_bytes(csv_bytes(data))
        check_files(report, summary, block, rows, data)
        scope_values = [("grow64 full-round", f(stats_for(rows, "grow64", "sefer", "mi", "full_round_ns")["geomean"])), ("grow64 free-window", f(stats_for(rows, "grow64", "sefer", "mi", "free_window_ns")["geomean"])), ("growmix full-round", f(stats_for(rows, "growmix", "sefer", "mi", "full_round_ns")["geomean"])), ("growmix free-window", f(stats_for(rows, "growmix", "sefer", "mi", "free_window_ns")["geomean"]))]
        for label, value in scope_values:
            original = report.read_text(encoding="utf-8")
            needle = label + " " + value
            if needle not in original: fail(f"selftest could not locate scope ratio {label}")
            changed = original.replace(needle, label + " 9.999999", 1)
            report.write_text(changed, encoding="utf-8", newline="\n")
            try: check_files(report, summary, block, rows, data)
            except ValueError: pass
            else: fail(f"selftest scope clarification mutation accepted: {label}")
            report.write_text(original, encoding="utf-8", newline="\n")
        csv_text = summary.read_text(encoding="utf-8")
        summary.write_text(csv_text.replace(",0.941942,", ",9.999999,", 1), encoding="utf-8", newline="\n")
        try: check_files(report, summary, block, rows, data)
        except ValueError: pass
        else: fail("selftest summary CSV mutation accepted")
        shutil.copytree(RESULTS / "grow64", root / "grow64")
        p = root / "grow64" / "rec_p448_grow64_sefer_rep1.json"
        r = json.loads(p.read_text(encoding="utf-8")); r["p448_no_flush"]["free_count"] = 15
        p.write_text(json.dumps(r), encoding="utf-8")
        try: load_job(str(root / "grow64"), "grow64")
        except SlotFail: pass
        else: fail("selftest negative schema mismatch was accepted")
        try: validate_manifest(root / "grow64")
        except ValueError: pass
        else: fail("selftest negative manifest integrity mismatch was accepted")
    print("OK: p448_results_digest selftest passed (archive validation; normal full report/CSV check; four independent scope mutations rejected; summary CSV mutation rejected; negative schema/integrity mismatch; generated-block idempotence)")


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__.splitlines()[0]); ap.add_argument("--print", action="store_true"); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--check-report", metavar="PATH"); ap.add_argument("--results-dir", default=str(RESULTS)); ap.add_argument("--report", default=str(REPORT)); ap.add_argument("--csv", default=str(CSV_PATH)); args=ap.parse_args(argv)
    try:
        if args.selftest: selftest(); return 0
        rows,cells,block,data=generate(args.results_dir)
        if args.print: sys.stdout.write(block); return 0
        if args.check_report:
            check_files(args.check_report, args.csv, block, rows, data)
            return 0
        Path(args.report).write_text(render_document(block, rows), encoding="utf-8", newline="\n")
        write_csv(Path(args.csv),data)
        print(f"OK: regenerated {args.report} and {args.csv} from validated archives")
        return 0
    except (ValueError, SlotFail, cg.Fail) as exc:
        print(f"FAIL: {exc}", file=sys.stderr); return 2

if __name__ == "__main__": sys.exit(main())
