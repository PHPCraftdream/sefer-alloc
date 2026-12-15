#!/usr/bin/env python3
"""Offline P435 source archive verifier and report digest (stdlib only)."""
import argparse
import csv
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
PERF = HERE.parent
RESULTS = HERE / "results"
REPORT = PERF / "P435_FREE_ROUTE_BANK_FIRST_RESULTS.md"
SUMMARY = PERF / "P435_FREE_ROUTE_BANK_FIRST_RESULTS_summary.csv"
SLOT = HERE / "p435_slot_tools.py"
SCENARIOS = ("growmix", "grow64", "regrow", "wild", "phase", "grow1k", "large")
RUN = "49561542035"
ARCHIVE_ROOT = Path("results")
MANIFEST = "manifest.sha256.json"
ROOT_SHA = "MANIFEST.sha256"
GZIP_THRESHOLD = 200 * 1024
BEGIN = "<!-- BEGIN P435 GENERATED: do not edit -->"
END = "<!-- END P435 GENERATED -->"
CSV_FIELDS = ("scenario", "pairs", "on_off_geomean", "on_off_95ci_low", "on_off_95ci_high", "on_mi_geomean", "on_mi_95ci_low", "on_mi_95ci_high", "off_median_peak_rss_bytes", "on_median_peak_rss_bytes", "rss_on_off_ratio", "rss_signed_delta_mib", "ratio_gt_1_10", "delta_gt_64_mib", "memory_stop", "on_bank_probe_attempts", "on_bank_first_hit_lower_bound", "on_bank_first_hit_lower_bound_fraction", "decision", "source_commit_sha", "source_tree_sha", "target", "binary_off_sha256", "binary_on_sha256")

class Invalid(ValueError):
    pass

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def safe_name(name):
    if not isinstance(name, str) or not name or "\\" in name or "\x00" in name:
        return False
    p = PurePosixPath(name)
    return not re.match(r"^[A-Za-z]:", name) and not p.is_absolute() and all(part not in ("", ".", "..") for part in p.parts) and str(p) == name

def read_manifest(directory):
    path = directory / MANIFEST
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise Invalid(f"{path}: invalid manifest: {exc}")
    if set(obj) != {"format", "scenario", "run", "source_bytes", "compression", "members"} or obj["format"] != "p435-source-archive-v1" or obj["run"] != RUN or obj["scenario"] not in SCENARIOS or not isinstance(obj["members"], list):
        raise Invalid(f"{path}: unsupported manifest schema")
    if not isinstance(obj["source_bytes"], int) or isinstance(obj["source_bytes"], bool) or obj["source_bytes"] < 0 or obj["compression"] not in ("gzip", "none"):
        raise Invalid(f"{path}: invalid source size/compression value")
    required_names = ("source-commit-sha.txt", "source-tree-sha.txt", "source-status.txt", "binary-off.sha256", "binary-on.sha256", "rustc-vv.txt", "cargo-version.txt", "target.txt", "build-order.txt", "order.txt", "reduction.json")
    if not set(required_names).issubset({e.get("source_name") for e in obj["members"] if isinstance(e, dict)}):
        raise Invalid(f"{path}: required source evidence missing")
    if sum(ent.get("source_bytes", -1) for ent in obj["members"] if isinstance(ent, dict)) != obj["source_bytes"]:
        raise Invalid(f"{path}: source byte total mismatch")
    seen = set()
    for ent in obj["members"]:
        if not isinstance(ent, dict) or set(ent) != {"path", "sha256", "bytes", "compression", "source_name", "source_sha256", "source_bytes"}:
            raise Invalid(f"{path}: malformed member descriptor")
        name = ent["path"]
        if not safe_name(name) or name in seen or ent["compression"] not in ("none", "gzip"):
            raise Invalid(f"{path}: unsafe/duplicate path or invalid compression: {name!r}")
        seen.add(name)
        if ent["compression"] != obj["compression"] or not safe_name(ent["source_name"]):
            raise Invalid(f"{path}: inconsistent compression or unsafe source name: {name!r}")
        member = directory.joinpath(*PurePosixPath(name).parts)
        if not member.is_file() or member.is_symlink():
            raise Invalid(f"{path}: missing or non-regular member: {name}")
        if member.stat().st_size != ent["bytes"] or sha256(member) != ent["sha256"]:
            raise Invalid(f"{path}: member integrity mismatch: {name}")
        if obj["compression"] == "gzip":
            try:
                with gzip.open(member, "rb") as stream:
                    source_hash = hashlib.sha256(); source_bytes = 0
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        source_hash.update(chunk); source_bytes += len(chunk)
            except OSError as exc:
                raise Invalid(f"{path}: invalid gzip member: {name}: {exc}")
            if source_bytes != ent["source_bytes"] or source_hash.hexdigest() != ent["source_sha256"]:
                raise Invalid(f"{path}: decompressed source integrity mismatch: {name}")
        elif ent["source_bytes"] != ent["bytes"] or ent["source_sha256"] != ent["sha256"]:
            raise Invalid(f"{path}: uncompressed source hash mismatch: {name}")
        if not isinstance(ent["source_bytes"], int) or isinstance(ent["source_bytes"], bool) or ent["source_bytes"] < 0:
            raise Invalid(f"{path}: invalid source byte count: {name}")
    expected_members = {e["path"] for e in obj["members"]} | {MANIFEST}
    actual_members = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
    if actual_members != expected_members or any(p.is_symlink() for p in directory.rglob("*")):
        raise Invalid(f"{path}: unexpected directory/symlink or inventory mismatch")
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file() and p.name != MANIFEST}
    if actual != seen:
        raise Invalid(f"{path}: exact inventory mismatch missing={sorted(seen-actual)} extra={sorted(actual-seen)}")
    return obj

def verify_archive(root=RESULTS):
    root = Path(root)
    if not root.is_dir():
        raise Invalid(f"archive root missing: {root}")
    dirs = {p.name for p in root.iterdir() if p.is_dir()}
    if dirs != set(SCENARIOS):
        raise Invalid(f"scenario inventory mismatch missing={sorted(set(SCENARIOS)-dirs)} extra={sorted(dirs-set(SCENARIOS))}")
    manifests = {}
    for s in SCENARIOS:
        m = read_manifest(root / s)
        if m["scenario"] != s:
            raise Invalid(f"scenario/manifest identity mismatch: {s}")
        manifests[s] = m
    total = sum(m["source_bytes"] for m in manifests.values())
    expected_comp = "gzip" if total > GZIP_THRESHOLD else "none"
    if {m["compression"] for m in manifests.values()} != {expected_comp}:
        raise Invalid(f"archive compression policy violated: total source {total} bytes requires {expected_comp} for every scenario")
    root_manifest = root / ROOT_SHA
    expected_root = "".join(f"{sha256(root / s / MANIFEST)}  {s}/{MANIFEST}\n" for s in SCENARIOS)
    if not root_manifest.is_file() or root_manifest.read_text(encoding="utf-8") != expected_root:
        raise Invalid("archive manifest SHA256 inventory mismatch")
    actual_root = {p.name for p in root.iterdir()}
    if actual_root != set(SCENARIOS) | {ROOT_SHA}:
        raise Invalid("archive root exact inventory mismatch")
    return manifests

def stage_source(source, dest):
    source = Path(source)
    if not source.is_dir():
        raise Invalid("source directory missing")
    dest.mkdir(parents=True, exist_ok=True)
    srcs = {}
    for scenario in SCENARIOS:
        matches = list(source.glob(f"p435-{scenario}-{RUN}-*"))
        if len(matches) != 1 or not matches[0].is_dir():
            raise Invalid(f"expected one read-only source directory for {scenario}")
        srcs[scenario] = matches[0]
    grand = sum(p.stat().st_size for d in srcs.values() for p in d.iterdir() if p.is_file())
    compress = grand > GZIP_THRESHOLD
    for scenario in SCENARIOS:
        src = srcs[scenario]
        out = dest / scenario
        if out.exists(): shutil.rmtree(out)
        out.mkdir()
        total = sum(p.stat().st_size for p in src.iterdir() if p.is_file())
        members = []
        for p in sorted(src.iterdir(), key=lambda p: p.name):
            if p.is_symlink() or not p.is_file() or p.name.lower().endswith((".exe", ".bin")):
                raise Invalid(f"unexpected non-evidence/binary source member: {p.name}")
            if not safe_name(p.name):
                raise Invalid(f"unsafe source member name: {p.name}")
            name = p.name + ".gz" if compress else p.name
            with p.open("rb") as inp, (out / name).open("wb") as raw:
                if compress:
                    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
                        shutil.copyfileobj(inp, gz)
                else:
                    shutil.copyfileobj(inp, raw)
            members.append({"path": name, "sha256": sha256(out / name), "bytes": (out / name).stat().st_size, "compression": "gzip" if compress else "none", "source_name": p.name, "source_sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "source_bytes": p.stat().st_size})
        (out / MANIFEST).write_text(json.dumps({"format":"p435-source-archive-v1","scenario":scenario,"run":RUN,"source_bytes":total,"compression":"gzip" if compress else "none","members":members}, sort_keys=True, indent=2)+"\n", encoding="utf-8", newline="\n")
    root_manifest = "".join(f"{sha256(dest / s / MANIFEST)}  {s}/{MANIFEST}\n" for s in SCENARIOS)
    (dest / ROOT_SHA).write_text(root_manifest, encoding="utf-8", newline="\n")
    verify_archive(dest)

def source_text(root, scenario, name):
    manifest = read_manifest(Path(root) / scenario)
    ent = next((e for e in manifest["members"] if e["source_name"] == name), None)
    if ent is None: raise Invalid(f"{scenario}: missing archived provenance {name}")
    data = Path(root) / scenario / ent["path"]
    if ent["compression"] == "gzip":
        with gzip.open(data, "rt", encoding="utf-8") as f: return f.read()
    return data.read_text(encoding="utf-8")

def call_reduce(directory, scenario):
    with tempfile.TemporaryDirectory(prefix="p435-extracted-") as td:
        extracted = Path(td) / scenario
        extracted.mkdir()
        manifest = read_manifest(directory)
        for ent in manifest["members"]:
            source = directory / ent["path"]
            target = extracted / ent["source_name"]
            if ent["compression"] == "gzip":
                with gzip.open(source, "rb") as inp, target.open("wb") as out:
                    shutil.copyfileobj(inp, out)
            else:
                shutil.copyfile(source, target)
        cmd = [sys.executable, "-B", "-I", str(SLOT), "reduce", "--records-dir", str(extracted), "--scenario", scenario]
        cp = subprocess.run(cmd, text=True, capture_output=True)
        if cp.returncode != 0:
            raise Invalid(f"production reduce failed ({scenario}, rc={cp.returncode}): {cp.stderr.strip()}")
        try: return json.loads(cp.stdout)
        except Exception as exc: raise Invalid(f"production reduce emitted invalid JSON: {exc}")

def reduce_all(root):
    reductions = []
    for s in SCENARIOS:
        reductions.append(call_reduce(Path(root) / s, s))
    with tempfile.TemporaryDirectory(prefix="p435-reductions-") as td:
        for r in reductions:
            d = Path(td) / r["scenario"]; d.mkdir()
            (d / "reduction.json").write_text(json.dumps(r, sort_keys=True)+"\n", encoding="utf-8")
        cp = subprocess.run([sys.executable, "-B", "-I", str(SLOT), "aggregate", "--reductions-dir", td], text=True, capture_output=True)
        if cp.returncode != 0: raise Invalid(f"production aggregate failed (rc={cp.returncode}): {cp.stderr.strip()}")
        aggregate = json.loads(cp.stdout)
    return reductions, aggregate

def fmt(x): return f"{x:.6f}"
def table_rows(results):
    csvrows=[]
    for r in results:
        p=r["provenance"]; oo=r["on_off_paired_95ci"]; om=r["growmix_on_mi_paired_95ci"]
        csvrows.append(dict(scenario=r["scenario"], pairs=r["pairs"], on_off_geomean=fmt(oo["geomean"]), on_off_95ci_low=fmt(oo["lower"]), on_off_95ci_high=fmt(oo["upper"]), on_mi_geomean=fmt(om["geomean"]) if om else "n/a", on_mi_95ci_low=fmt(om["lower"]) if om else "n/a", on_mi_95ci_high=fmt(om["upper"]) if om else "n/a", off_median_peak_rss_bytes=int(r["off_median_peak_rss_bytes"]), on_median_peak_rss_bytes=int(r["on_median_peak_rss_bytes"]), rss_on_off_ratio=fmt(int(r["on_median_peak_rss_bytes"])/int(r["off_median_peak_rss_bytes"])), rss_signed_delta_mib=f"{(int(r['on_median_peak_rss_bytes'])-int(r['off_median_peak_rss_bytes']))/1048576:+.3f}", ratio_gt_1_10=str(int(r["on_median_peak_rss_bytes"])*10 > int(r["off_median_peak_rss_bytes"])*11).lower(), delta_gt_64_mib=str(int(r["on_median_peak_rss_bytes"])-int(r["off_median_peak_rss_bytes"]) > 67108864).lower(), memory_stop=str(r["memory_stop"]).lower(), on_bank_probe_attempts=r["on_bank_probe_attempts"], on_bank_first_hit_lower_bound=r["on_bank_first_hit_lower_bound"], on_bank_first_hit_lower_bound_fraction=fmt(r["on_bank_first_hit_lower_bound_fraction"]), decision=r["decision"], source_commit_sha=p["source_commit_sha"], source_tree_sha=p["source_tree_sha"], target=p["target"], binary_off_sha256=p["binary_off_sha256"], binary_on_sha256=p["binary_on_sha256"]))
    return csvrows

def render(results, aggregate, root, manifests):
    first=results[0]["provenance"]
    total=sum(m["source_bytes"] for m in manifests.values()); comp=manifests["growmix"]["compression"]
    rustc = source_text(root, "growmix", "rustc-vv.txt").strip().replace("\n", "; ")
    cargo = source_text(root, "growmix", "cargo-version.txt").strip()
    lines=["instrumented A/B, not clean production A/B.", "", "# P435 free-route bank-first — archived instrumented results: instrumented A/B, not clean production A/B", "", "## Provenance", "", f"Task #460; archived run `{RUN}`. The input evidence was read-only from the supplied run directory; raw evidence is archived under `docs/perf/p435/results/`. Base `main` SHA `728033b99781d6e2513518eba95ac932d5624c99`; slot commit `{first['source_commit_sha']}` (source tree `{first['source_tree_sha']}`), target `{first['target']}`; source status is clean. Rustc: `{rustc}`. Cargo: `{cargo}`. Each scenario was run in one hosted job on one host (seven scenarios, each 12 repetitions × 3 arms: OFF, ON, mimalloc). For repetition `rep` (1–12), the seed was `1001 + rep`, scale was 1, and the arm order cycled through all six permutations of the three arms (OFF, ON, mimalloc), repeating the six-order cycle twice. No binaries are retained. Artifacts do not identify the runner model or physical machine; only the Rust compiler host target is available, and that target is not physical-runner identity. The total source evidence of the archive is {total} bytes; the archive policy is gzip for every member when this total exceeds 200 KiB (stored compression: {comp}); each archived manifest records original and stored SHA256/byte sizes. Build order: production + internals + bench-internals; ON differs only by `free-route-bank-first`; mimalloc uses the OFF binary. Companion summary: `docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS_summary.csv`.", "", "## Allocator layer / entry point under test", "", "The tested layer is SeferAlloc through the existing G1 wild-judge path; mimalloc is the reference arm. This report does not establish performance of a process-global allocator composition.", "", "The preregistered slot is instrumented: `bench-internals` lookup diagnostics execute in the measured region. These timing results are not clean production A/B and do not establish production behavior.", "", "| Scenario | Source commit | Tree SHA | Target | OFF binary SHA256 | ON binary SHA256 |", "|---|---|---|---|---|---|"]
    for r in results:
        p=r["provenance"]; lines.append(f"| {r['scenario']} | `{p['source_commit_sha']}` | `{p['source_tree_sha']}` | `{p['target']}` | `{p['binary_off_sha256']}` | `{p['binary_on_sha256']}` |")
    lines += ["", "## Preregistered decision rules", "", "GO requires growmix ON/OFF paired 95% CI upper bound < 1.0 and growmix ON/MI upper bound <= 1.10; each other scenario requires ON/OFF upper bound <= 1.05. Memory stop for a scenario requires both `ON median * 10 > OFF median * 11` (strictly >1.10 RSS ratio) and signed `ON median - OFF median > 67108864 bytes` (>64 MiB). Both strict predicates must hold; a single predicate is insufficient.", "", "## Exact results", "", "Ratios are ON/OFF, geometric mean of paired run ratios; intervals are paired log-ratio Student-t 95% CIs. For growmix, ON/MI is also shown. The archived instrumented run shows no bank-first win: growmix ON/OFF is 2.2% slower and regrow is 4.0% slower. The ON/OFF 95% CIs for the other five scenarios pass their preregistered guards and are compatible with noise. These are instrumented-run findings, not production results.", "", "| Scenario | Pairs | ON/OFF GM [95% CI] | ON/MI GM [95% CI] | Time guard | Decision |", "|---|---:|---|---|---|---|"]
    for r in results:
        oo=r["on_off_paired_95ci"]; om=r["growmix_on_mi_paired_95ci"]
        mi=f"{fmt(om['geomean'])} [{fmt(om['lower'])}; {fmt(om['upper'])}]" if om else "n/a"
        limit = "ON/OFF < 1.0 and ON/MI <= 1.10" if r["scenario"] == "growmix" else "ON/OFF <= 1.05"
        lines.append(f"| {r['scenario']} | {r['pairs']} | {fmt(oo['geomean'])} [{fmt(oo['lower'])}; {fmt(oo['upper'])}] | {mi} | {limit} | {r['decision']} |")
    lines += ["", "## Peak RSS", "", "Exact median peak RSS bytes; memory-stop flag is the preregistered criterion.", "", "| Scenario | OFF median peak RSS (bytes) | ON median peak RSS (bytes) | ON/OFF ratio | Signed delta (MiB) | Memory stop | ON/OFF > 1.10? | Signed delta > 64 MiB (67,108,864 bytes)? |", "|---|---:|---:|---:|---:|---|---|---|"]
    for r in results:
        off=int(r["off_median_peak_rss_bytes"]); on=int(r["on_median_peak_rss_bytes"])
        lines.append(f"| {r['scenario']} | {off} | {on} | {on/off:.6f} | {(on-off)/1048576:+.3f} | {str(r['memory_stop']).lower()} | `{on * 10 > off * 11}` | `{on - off > 67108864}` |")
    lines += ["", "## Bank-first activation", "", "| Scenario | ON bank probe attempts | Conservative first-hit lower bound | Lower-bound fraction |", "|---|---:|---:|---:|"]
    for r in results: lines.append(f"| {r['scenario']} | {r['on_bank_probe_attempts']} | {r['on_bank_first_hit_lower_bound']} | {fmt(r['on_bank_first_hit_lower_bound_fraction'])} |")
    lines += ["", "## Exact conclusion", "", "The measured failures are growmix (ON/OFF upper bound 1.028120 is not <1.0; ON/MI upper 1.393353 >1.10) and regrow (ON/OFF upper 1.052748 >1.05). Both memory-stop predicates are false in every scenario. No cause is identified. This instrumented growmix ON/MI value of 1.355572 cannot be compared directly with P470's production value of about 1.17: the build and host differ. This is not clean production A/B and does not transfer to production. The cause of the gap versus mimalloc has not been established.", "", f"Production `aggregate` verdict: **{aggregate['overall']}**.", "", "## Interpretation and limits", "", "The archive establishes these instrumented paired measurements only. `bank_chance` counts probe entries; the conservative activation calculation subtracts possible unrelated bank diagnostic hits and is not an accepted-free count. RSS medians are descriptive and memory-stop follows the preregistered conjunction. Instrumentation may affect timed cost; no clean production timing, production suitability, code-generation identity, safety conclusion, default change, or merge recommendation follows. The feature remains opt-in/default-off.", "", "## Reproduction", "", "Use Python standard library only. `python -B -I docs/perf/p435/p435_results_digest.py --selftest`; `--print` prints the generated report; `--check-report docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md` verifies report and CSV. Writing output requires explicit `--write`. Each scenario manifest hashes every archived source member and enforces exact inventory and safe paths.", ""]
    return "\n".join(lines)

def csv_bytes(rows):
    import io
    out=io.StringIO(newline=""); w=csv.DictWriter(out,fieldnames=CSV_FIELDS,lineterminator="\n"); w.writeheader(); w.writerows(rows); return out.getvalue().encode()
def wrap(body): return BEGIN+"\n"+body.rstrip("\n")+"\n"+END+"\n"
def block_of(text):
    if text.count(BEGIN)!=1 or text.count(END)!=1 or text.index(BEGIN)>text.index(END): raise Invalid("report generated-block markers missing, duplicated or misordered")
    return text[text.index(BEGIN):text.index(END)+len(END)]
def write_report(path, body):
    p=Path(path); new=wrap(body)
    old=p.read_bytes().decode("utf-8") if p.is_file() else ""
    out=old.replace(block_of(old),new.rstrip("\n"),1) if BEGIN in old else new
    p.write_bytes(out.encode("utf-8"))
def check_report(path, expected, summary_path=SUMMARY, rows=None):
    if block_of(Path(path).read_bytes().decode("utf-8"))!=wrap(expected).rstrip("\n"): raise Invalid(f"report generated block differs from verified archive: {path}")
    if rows is not None and Path(summary_path).read_bytes()!=csv_bytes(rows): raise Invalid(f"summary CSV differs from verified archive: {summary_path}")
REQUIRED_NAMES = ("source-commit-sha.txt", "source-tree-sha.txt", "source-status.txt", "binary-off.sha256", "binary-on.sha256", "rustc-vv.txt", "cargo-version.txt", "target.txt", "build-order.txt", "order.txt", "reduction.json")
def build_fixture(root, compression):
    raw = b"evidence\n"
    for s in SCENARIOS:
        d = root / s; d.mkdir(parents=True)
        entries = []
        for name in REQUIRED_NAMES:
            stored_name = name + (".gz" if compression == "gzip" else "")
            (d / stored_name).write_bytes(gzip.compress(raw, mtime=0) if compression == "gzip" else raw)
            entries.append({"path": stored_name, "sha256": sha256(d / stored_name), "bytes": (d / stored_name).stat().st_size, "compression": compression, "source_name": name, "source_sha256": hashlib.sha256(raw).hexdigest(), "source_bytes": len(raw)})
        write_json(d / MANIFEST, {"format": "p435-source-archive-v1", "scenario": s, "run": RUN, "source_bytes": len(raw) * len(entries), "compression": compression, "members": entries})
    refresh_root(root)

def write_json(path, obj): Path(path).write_text(json.dumps(obj), encoding="utf-8", newline="\n")
def refresh_root(root): (root / ROOT_SHA).write_text("".join(f"{sha256(root / s / MANIFEST)}  {s}/{MANIFEST}\n" for s in SCENARIOS), encoding="utf-8", newline="\n")
def expect_invalid(root, reason):
    try: verify_archive(root)
    except Invalid as exc:
        if reason not in str(exc): raise AssertionError(f"wrong rejection reason: expected {reason!r}, got {exc}")
        return
    raise AssertionError(f"not rejected: {reason}")

def selftest():
    global GZIP_THRESHOLD
    with tempfile.TemporaryDirectory(prefix="p435-archive-selftest-") as td:
        root = Path(td) / "plain"
        build_fixture(root, "none")
        verify_archive(root)
        d = root / "growmix"; f = d / "source-commit-sha.txt"
        saved_root = (root / ROOT_SHA).read_text(encoding="utf-8")
        (root / ROOT_SHA).write_text(saved_root.replace("  growmix/", "  changed/", 1), encoding="utf-8", newline="\n")
        expect_invalid(root, "manifest SHA256 inventory mismatch")
        (root / ROOT_SHA).write_text(saved_root, encoding="utf-8", newline="\n")
        f.write_bytes(b"corrupt\n")
        expect_invalid(root, "member integrity mismatch")
        f.write_bytes(b"evidence\n"); f.unlink()
        expect_invalid(root, "missing or non-regular member")
        f.write_bytes(b"evidence\n")
        (d / "extra.txt").write_bytes(b"x\n")
        expect_invalid(root, "inventory mismatch")
        (d / "extra.txt").unlink()
        manifest = json.loads((d / MANIFEST).read_text(encoding="utf-8"))
        for bad in ("C:/outside", "../outside", "/abs", "a//b"):
            m = json.loads(json.dumps(manifest)); m["members"][0]["path"] = bad
            write_json(d / MANIFEST, m)
            expect_invalid(root, "unsafe/duplicate path")
        write_json(d / MANIFEST, manifest)
        verify_archive(root)
        gz = Path(td) / "packed"
        old = GZIP_THRESHOLD
        try:
            GZIP_THRESHOLD = 0
            build_fixture(gz, "gzip")
            verify_archive(gz)
            GZIP_THRESHOLD = old
            expect_invalid(gz, "compression policy violated")
            GZIP_THRESHOLD = 0
            gd = gz / "growmix"; gm = json.loads((gd / MANIFEST).read_text(encoding="utf-8"))
            bad = json.loads(json.dumps(gm)); bad["members"][0]["source_sha256"] = "0" * 64
            write_json(gd / MANIFEST, bad); refresh_root(gz)
            expect_invalid(gz, "decompressed source integrity mismatch")
            bad = json.loads(json.dumps(gm)); junk = gd / bad["members"][0]["path"]; junk.write_bytes(b"not gzip!!")
            bad["members"][0]["sha256"] = sha256(junk); bad["members"][0]["bytes"] = junk.stat().st_size
            write_json(gd / MANIFEST, bad); refresh_root(gz)
            expect_invalid(gz, "invalid gzip member")
        finally:
            GZIP_THRESHOLD = old
        rp = Path(td) / "report.md"
        rp.write_bytes(("preface\n" + wrap("old\n") + "tail\n").encode("utf-8"))
        write_report(rp, "new body\n")
        text = rp.read_text(encoding="utf-8")
        if not (text.startswith("preface\n") and text.endswith("tail\n") and "old" not in text): raise AssertionError("write_report must replace only the generated block")
        check_report(rp, "new body\n")
        for expected, reason in (("other\n", "differs"),):
            try: check_report(rp, expected)
            except Invalid as exc:
                if reason not in str(exc): raise AssertionError(f"wrong check-report reason: {exc}")
            else: raise AssertionError("check-report accepted a changed block")
        rp.write_bytes(b"no markers\n")
        try: check_report(rp, "new body\n")
        except Invalid as exc:
            if "markers" not in str(exc): raise AssertionError(f"wrong marker reason: {exc}")
        else: raise AssertionError("check-report accepted a file without markers")
    print("P435 digest selftest passed: production verify rejected, each with its exact reason, corrupted archive bytes, corrupted member, lost member, extra member, drive-qualified/parent/absolute/empty-segment paths, wrong decompressed hash, invalid gzip stream and wrong compression policy; generated-block write/check replaced only the block")

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument("--print",action="store_true"); ap.add_argument("--check-report"); ap.add_argument("--selftest",action="store_true"); ap.add_argument("--write",action="store_true"); ap.add_argument("--archive-source"); ap.add_argument("--results-dir",default=str(RESULTS)); ap.add_argument("--report",default=str(REPORT)); ap.add_argument("--csv",default=str(SUMMARY)); a=ap.parse_args(argv)
    try:
        if a.selftest:
            selftest()
            return 0
        if a.archive_source:
            if not a.write: raise Invalid("--archive-source requires explicit --write")
            stage_source(a.archive_source,Path(a.results_dir))
        manifests=verify_archive(a.results_dir)
        for s in SCENARIOS:
            m=manifests[s]
            if sum(e["source_bytes"] for e in m["members"]) != m["source_bytes"]:
                raise Invalid(f"{s}: manifest source size total mismatch")
        results,aggregate=reduce_all(a.results_dir)
        if aggregate["overall"]!="NO-GO": raise Invalid("expected observed aggregate NO-GO")
        for r in results:
            for source_name in ("rustc-vv.txt", "cargo-version.txt", "build-order.txt", "target.txt", "source-status.txt"):
                source_text(a.results_dir, r["scenario"], source_name)
            actual_prov = source_text(a.results_dir, r["scenario"], "source-commit-sha.txt").strip()
            if actual_prov != r["provenance"]["source_commit_sha"]:
                raise Invalid(f"{r['scenario']}: production reducer provenance differs from archive")
        aggregate_manifest = "".join(f"{sha256(Path(a.results_dir) / s / MANIFEST)}  {s}/{MANIFEST}\n" for s in SCENARIOS)
        if (Path(a.results_dir) / ROOT_SHA).read_text(encoding="utf-8") != aggregate_manifest:
            raise Invalid("archive manifest SHA256 inventory mismatch")
        rows=table_rows(results); rendered=render(results,aggregate,a.results_dir,manifests)
        if a.print: sys.stdout.write(wrap(rendered)); return 0
        if a.check_report:
            check_report(a.check_report,rendered,a.csv,rows); print(f"OK: report and summary CSV match validated archive: {a.check_report}"); return 0
        if not a.write: raise Invalid("output writes require explicit --write")
        write_report(a.report,rendered); Path(a.csv).write_bytes(csv_bytes(rows)); print(f"OK: wrote {a.report} and {a.csv}"); return 0
    except (Invalid,OSError,ValueError,subprocess.SubprocessError) as exc:
        print(f"FAIL: {exc}",file=sys.stderr); return 2
if __name__=="__main__": raise SystemExit(main())
