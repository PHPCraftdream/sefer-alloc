#!/usr/bin/env python3
"""P617 results packer: pack the six unpacked CI artifact dirs of slot
p762-p617-slot-run2-20261220 into the deterministic tar.gz archives under
docs/perf/p617/results/ and regenerate manifest.sha256.json.

A separate file (not folded into p617_results_digest.py, which must
stay under the 1000-line repo limit) follows the P619 precedent; P613/P615 pack inside their digests. Stdlib only; never
executes a binary; writes only under --out-dir.

Determinism (P613 flat-name convention, kept EXACTLY so regeneration is
byte-identical to the committed archives): per archive the 22 top-level
text sidecars, sorted member names, uid/gid 0, uname/gname "", mtime 0,
mode 0644, gzip mtime 0, gzip filename "". The archives in results/ are
regenerable from a clone ONLY with the original artifact directories
(they are external CI artifacts, not committed); `--check`-style
verification of the committed archives against the manifest works from a
clean clone (see results/README.md).

Usage:
  python -B -I -X utf8 docs/perf/p617/p617_pack_results.py \
      --art-root <DIR-with-p617-run2-warm/...> \
      --source-commit <SHA> --source-tree <SHA> --carrier-tree <SHA> \
      --archive-tag archive/p762-p617-slot-run2-20261220
  python -B -I -X utf8 docs/perf/p617/p617_pack_results.py --selftest
"""
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import sys
import tarfile

HERE = pathlib.Path(__file__).resolve().parent

spec = importlib.util.spec_from_file_location(
    "p617_pack_hygiene", HERE.parent / "digest_hygiene.py")
HYGIENE = importlib.util.module_from_spec(spec)
sys.modules.setdefault("p617_pack_hygiene", HYGIENE)
spec.loader.exec_module(HYGIENE)

RUNS = (("run2", 50691168885), ("rep1", 50691815439), ("rep2", 50692457976))
JOBS = ("warm", "repeat")
CARRIER_BRANCH = "p762-p617-slot-run2-20261220"
RUN1_VOID = {
    "run_id": 50677777549,
    "status": "void",
    "archive": "none",
    "archive_tag": "archive/p757-p617-slot-run1-20261220",
    "artifact_tags": ["/.rush/art/p617-run1-warm", "/.rush/art/p617-run1-repeat"],
    "reason": "oracle O3 rejected the run: the judge post-timer proc_stats::sample() "
              "read sat inside the realloc-counter window; parse_stat Vec growth "
              "performs exactly 4 realloc-move legs (64+128+256+512=960 bytes) per "
              "window -- the run-1 artifacts are cited ONLY as evidence of the "
              "defect, not as results",
}
HOST_MARKER = "[masked runner hostname -- see host.txt inside the archive]"
# Compressed-archive size guard (2 MiB), mirroring the P613/P615/P619
# precedent: the packer FAILS CLOSED instead of writing an over-bound
# archive. NOTE: this measures the COMPRESSED archive bytes, not the
# CLAUDE.md uncompressed raw-log tier (see results/README.md).
ARCHIVE_TIER_BOUND = 2 * 1024 * 1024


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def archive_gz_bytes(members):
    """Deterministic tar.gz over sorted (name, bytes); isolated for --selftest.
    Flat member names (P613 convention), uid/gid 0, mtime 0, gzip mtime 0."""
    blob = HYGIENE.tar_bytes_deterministic(sorted(members))
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0) as g:
        g.write(blob)
    return buf.getvalue()


def read_machine(text):
    """Parse machine.txt key: value lines (the literal 'MemTotal: MemTotal:'
    duplicate the frozen writer emitted is kept verbatim here; the digest
    normalizes it for display)."""
    d = {}
    for line in text.splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            d[key.strip()] = val.strip()
    return d


def pack_archive(d):
    """Collect the archive members and skip statistics from one artifact dir."""
    members, timing = [], []
    total_files = 0
    for p in sorted(d.iterdir()):
        if p.name == "bin":
            continue                      # binaries: sha256 lines in bin.sha256
        if not p.is_file():
            raise SystemExit("p617_pack_results: FAIL: unexpected non-file "
                             "entry %r in %s" % (p.name, d))
        total_files += 1
        if p.name.startswith("timing_"):
            timing.append((p.name, p.read_bytes()))
            continue
        members.append((p.name, p.read_bytes()))
    if len(members) != 22:
        raise SystemExit("p617_pack_results: FAIL: %s: expected 22 sidecar "
                         "members, found %d" % (d, len(members)))
    timing_agg = hashlib.sha256()
    for name, _data in sorted(timing):
        timing_agg.update(("%s %s\n" % (name, sha256_bytes(_data))).encode())
    return members, timing, total_files, timing_agg.hexdigest()


def run_identity(d, run_id):
    """Per-job identity from the artifact sidecars (machine.txt is the
    passport; the runner hostname is deliberately NOT copied into the
    manifest -- it stays only inside the archive member host.txt, same
    redaction choice as P619)."""
    mac = read_machine((d / "machine.txt").read_text(encoding="utf-8"))
    return {
        "artifact_dir": d.name,
        "artifact_tag": "/.rush/art/" + d.name,
        "bin_sha256": (d / "bin.sha256").read_text(encoding="utf-8").strip(),
        "cargo_lock_sha256": mac["Cargo.lock SHA-256"].split()[0],
        "carrier_commit_git_head": mac["git HEAD"],
        "cpu": mac["cpu"],
        "dispatch_seed": mac["dispatch_seed"],
        "features": mac["features"],
        "host": HOST_MARKER,
        "kernel": mac["kernel"],
        "libmimalloc_sys": (d / "libmimalloc-sys.txt").read_text(
            encoding="utf-8").strip(),
        "memtotal": mac["MemTotal"],
        "run_id": run_id,
        "rustc": mac["rustc"],
        "scenario": mac["scenario"],
        "thp_defrag": mac["THP defrag"],
        "thp_enabled": mac["THP enabled"],
    }


def build_manifest(art_root, args):
    archives, members, runs, gzs = {}, {}, {}, {}
    carrier_heads = set()
    for label, run_id in RUNS:
        for job in JOBS:
            name = "p617-%s-%s.tar.gz" % (label, job)
            d = art_root / name[:-7]
            if not d.is_dir():
                raise SystemExit("p617_pack_results: FAIL: artifact dir not "
                                 "found: %s" % d)
            mem, timing, total_files, timing_agg = pack_archive(d)
            host_txt = dict(mem)["host.txt"].decode("utf-8").strip()
            if not host_txt or HOST_MARKER == host_txt:
                raise SystemExit("p617_pack_results: FAIL: %s: host masking "
                                 "marker must differ from the real hostname "
                                 "in host.txt" % d.name)
            ident = run_identity(d, run_id)
            carrier_heads.add(ident["carrier_commit_git_head"])
            gz = archive_gz_bytes(mem)
            if len(gz) >= ARCHIVE_TIER_BOUND:
                raise SystemExit("p617_pack_results: FAIL: archive %s is %d "
                                 "bytes >= the %d-byte compressed-archive bound "
                                 "(P613/P615/P619-precedent guard, NOT the "
                                 "CLAUDE.md uncompressed tier): do NOT commit it"
                                 % (name, len(gz), ARCHIVE_TIER_BOUND))
            archives[name] = {
                "run_id": run_id,
                "job": "%s-%s" % (label, job),
                "artifact_dir": d.name,
                "artifact_files_total": total_files,
                "bytes": len(gz),
                "sha256": sha256_bytes(gz),
                "uncompressed_bytes": sum(len(b) for _n, b in mem),
                "member_count": len(mem),
                "raw_jsonl_lines": sum(
                    1 for _n, b in mem if _n == "raw.jsonl"
                    for _ in b.decode("utf-8").splitlines() if _),
                "order_lines": sum(
                    1 for _n, b in mem if _n == "order.txt"
                    for _ in b.decode("utf-8").splitlines()),
                "smoke_jsonl_lines": sum(
                    1 for _n, b in mem if _n == "smoke.jsonl"
                    for _ in b.decode("utf-8").splitlines()),
                "timing_files_skipped": len(timing),
                "timing_skipped_bytes": sum(len(b) for _n, b in timing),
                "timing_skipped_sha256": timing_agg,
            }
            gzs[name] = gz
            members.update({"%s/%s" % (name[:-7], n): {
                "bytes": len(b), "sha256": sha256_bytes(b)}
                for n, b in sorted(mem)})
            runs[d.name] = ident
    if len(carrier_heads) != 1:
        raise SystemExit("p617_pack_results: FAIL: machine.txt git HEAD is not "
                         "one commit across the six jobs: %r" % carrier_heads)
    man = {
        "source_commit": args.source_commit,
        "source_tree": args.source_tree,
        "carrier_commit": carrier_heads.pop(),
        "carrier_tree": args.carrier_tree,
        "carrier_branch": CARRIER_BRANCH,
        "carrier_archive_tag": args.archive_tag,
        "carrier_note": "carrier differs from source ONLY by the workflow file "
                        "-- two different trees committed separately",
        "runner": args.runner,
        "runner_label_note": "runner hostnames are deliberately NOT copied into "
                             "this manifest (P619 redaction precedent): the "
                             "host.txt member inside each archive says the same "
                             "hostname string in all SIX jobs across THREE CPU "
                             "classes, so the host field does not identify a "
                             "host -- the machine.txt cpu/kernel/MemTotal line "
                             "is the recorded passport; masked as %r here"
                             % HOST_MARKER,
        "host_passport_note": "three runs landed on THREE different CPU classes: "
                              "run2 = AMD EPYC 7763 (both jobs), rep1 = AMD EPYC "
                              "7763 (warm) + Intel Xeon Platinum 8573C (repeat), "
                              "rep2 = AMD EPYC 7763 (warm) + AMD EPYC 9V45 "
                              "(repeat); all jobs 4 logical cores, ~16 GiB, THP "
                              "madvise -- recorded as passport, not inference",
        "run1_void": RUN1_VOID,
        "pack_rules": {
            "members": "the 22 text sidecars per job (raw.jsonl, reducer.txt, "
                       "p617_validation.txt, p617_identity.txt, machine.txt, "
                       "host.txt, bin.sha256, order.txt, status.txt, "
                       "selftest.txt, libmimalloc-sys.txt, smoke.jsonl, 5x "
                       "smoke-*.out, 5x smoke-*.err) -- flat member names (P613 "
                       "convention); EXCLUDED: bin/ (binaries; sha256 in "
                       "bin.sha256 and runs[].bin_sha256) and ALL timing_* "
                       "launch guts (.stdout/.stderr/.status; per-archive "
                       "count/total-bytes/aggregate-sha256 in "
                       "archives[].timing_*)",
            "deterministic": "sorted member names, uid/gid 0, mtime 0, gzip "
                             "mtime 0, mode 0644",
            "tier_guard": "compressed archive must stay under 2 MiB; "
                          "uncompressed content size recorded per archive in "
                          "archives[].uncompressed_bytes",
        },
        "archives": archives,
        "members": members,
        "runs": runs,
    }
    return man, gzs


def readme_figures(man):
    """Figures quoted in results/README.md, computed from the manifest
    (shared with the digest --check; kept here because the digest is near
    the 1000-line repo cap)."""
    arcs = man["archives"]
    comp = sorted(a["bytes"] for a in arcs.values())
    unc = sorted(a["uncompressed_bytes"] for a in arcs.values())
    raw = sorted(m["bytes"] for k, m in man["members"].items()
                 if k.endswith("/raw.jsonl"))
    kib = lambda b: b / 1024.0
    return {
        "comp_min": min(comp), "comp_max": max(comp),
        "unc_min_kib": "%.1f" % kib(min(unc)), "unc_max_kib": "%.1f" % kib(max(unc)),
        "unc_min": min(unc), "unc_max": max(unc),
        "raw_min_kib": "%.1f" % kib(min(raw)), "raw_max_kib": "%.1f" % kib(max(raw)),
        "raw_min": min(raw), "raw_max": max(raw),
        "unc_total": sum(a["uncompressed_bytes"] for a in arcs.values()),
        "comp_total": sum(a["bytes"] for a in arcs.values()),
        "cpus": sorted({r["cpu"].replace(" (4 logical cores)", "")
                        for r in man["runs"].values()}),
        "memtotals": sorted({r["memtotal"].split(":")[-1].strip()
                             for r in man["runs"].values()}),
    }


def check_results_readme(man, readme_path, fail):
    """results/README.md quotes a few derived figures and a run x job passport
    table; --check compares them to the manifest-computed values (exact
    substring, at least once; the table cell-for-cell)."""
    text = readme_path.read_text(encoding="utf-8")
    f = readme_figures(man)
    need = [
        ("compressed range", "%d\u2013%d B" % (f["comp_min"], f["comp_max"])),
        ("uncompressed KiB range", "%s\u2013%s KiB" % (f["unc_min_kib"], f["unc_max_kib"])),
        ("raw.jsonl KiB range", "%s\u2013%s KiB" % (f["raw_min_kib"], f["raw_max_kib"])),
        ("uncompressed total", str(f["unc_total"])),
        ("compressed total", str(f["comp_total"])),
        ("uncompressed B range", "%d\u2013%d B" % (f["unc_min"], f["unc_max"])),
        ("raw.jsonl B range", "%d\u2013%d B" % (f["raw_min"], f["raw_max"])),
    ] + [("cpu %s" % c, c) for c in f["cpus"]] \
       + [("memtotal %s" % v, v) for v in f["memtotals"]]
    for name, needle in need:
        if needle not in text:
            fail("--check: results/README.md %s value %r (computed from the "
                 "manifest) not found verbatim" % (name, needle))
    # structural counts the README quotes, verified against the manifest:
    arcs = man["archives"]
    checks = [
        ("22 sidecars per archive", {a["member_count"] for a in arcs.values()} == {22}, "22"),
        ("132 members total", len(man["members"]) == 132, "132"),
        ("1200 timing files per archive",
         {a["timing_files_skipped"] for a in arcs.values()} == {1200}, "1200"),
        ("400 raw.jsonl records per archive",
         {a["raw_jsonl_lines"] for a in arcs.values()} == {400}, "400 JSONL records"),
        ("400 order.txt lines per archive",
         {a["order_lines"] for a in arcs.values()} == {400}, "400 lines"),
    ]
    for name, ok, needle in checks:
        if not ok:
            fail("--check: manifest does not support the README claim %r" % name)
        if needle not in text:
            fail("--check: results/README.md %s value %r not found verbatim" % (name, needle))
    # the host-passport table, cell-for-cell against manifest runs[]:
    rows = re.findall(
        r"^\| (run2|rep1|rep2)(?: \((\d+)\))? \| (warm|repeat) \| (.+?) \| (.+?) \| "
        r"4 logical \| always \[madvise\] never \|$", text, re.M)
    if len(rows) != 6:
        fail("--check: results/README.md host-passport table has %d parsed rows, expected 6"
             % len(rows))
    seen = set()
    for label, run_id, job, cpu, memtotal in rows:
        rec = man["runs"].get("p617-%s-%s" % (label, job))
        if rec is None:
            fail("--check: results/README.md table row %s/%s has no manifest run" % (label, job))
        if run_id and int(run_id) != rec["run_id"]:
            fail("--check: results/README.md table %s/%s run id %s != manifest %s"
                 % (label, job, run_id, rec["run_id"]))
        if cpu.strip() != rec["cpu"].replace(" (4 logical cores)", ""):
            fail("--check: results/README.md table %s/%s cpu %r != manifest %r"
                 % (label, job, cpu.strip(), rec["cpu"]))
        if memtotal.strip() != rec["memtotal"].split(":")[-1].strip():
            fail("--check: results/README.md table %s/%s MemTotal %r != manifest %r"
                 % (label, job, memtotal.strip(), rec["memtotal"]))
        seen.add((label, job))
    if seen != {(l, j) for l in ("run2", "rep1", "rep2") for j in ("warm", "repeat")}:
        fail("--check: results/README.md host-passport table does not cover all six run x job cells")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="P617 results packer: six artifact dirs -> deterministic "
                    "tar.gz archives + manifest.sha256.json")
    ap.add_argument("--art-root", required=True,
                    help="directory containing p617-run2-warm, p617-run2-repeat,"
                         " p617-rep1-warm, p617-rep1-repeat, p617-rep2-warm,"
                         " p617-rep2-repeat")
    ap.add_argument("--source-commit", required=True)
    ap.add_argument("--source-tree", required=True)
    ap.add_argument("--carrier-tree", required=True,
                    help="`git rev-parse <carrier-commit>^{tree}` -- recorded, "
                         "not inferred from the artifacts")
    ap.add_argument("--archive-tag", required=True)
    ap.add_argument("--runner", default="ubuntu-latest")
    ap.add_argument("--out-dir",
                    default=os.path.join("docs", "perf", "p617", "results"))
    args = ap.parse_args(argv)
    art_root = pathlib.Path(args.art_root)
    out = pathlib.Path(args.out_dir)
    man, gzs = build_manifest(art_root, args)
    for name, gz in sorted(gzs.items()):
        (out / name).write_bytes(gz)
    with io.open(out / "manifest.sha256.json", "w", encoding="utf-8",
                 newline="\n") as f:
        json.dump(man, f, indent=2, sort_keys=True)
        f.write("\n")
    print("packed %d archives -> %s (manifest.sha256.json regenerated; "
          "carriers: %s)" % (len(gzs), out, man["carrier_commit"]))
    return 0


def cmd_selftest():
    """Memory-only checks: the 2 MiB tier-bound guard both sides, archive
    determinism (same members -> identical bytes; a mutated member changes
    the bytes), and the host masking marker is non-empty."""
    blob = io.BytesIO()
    with tarfile.open(fileobj=blob, mode="w") as tf:
        ti = tarfile.TarInfo("p617-0/pad.bin")
        ti.size = ARCHIVE_TIER_BOUND
        tf.addfile(ti, io.BytesIO(b"".join(
            hashlib.sha256(b"%d" % i).digest()
            for i in range(ARCHIVE_TIER_BOUND // 32))))
    gz = archive_gz_bytes([("pad.bin", blob.getvalue())])
    if len(gz) < ARCHIVE_TIER_BOUND:
        raise SystemExit("p617_pack_results --selftest: FAIL: synthetic "
                         "oversized archive is not over the bound (%d bytes)"
                         % len(gz))
    tiny = archive_gz_bytes([("a.txt", b"hi\n"), ("b.txt", b"ho\n")])
    if len(tiny) >= ARCHIVE_TIER_BOUND:
        raise SystemExit("p617_pack_results --selftest: FAIL: tiny archive "
                         "over the bound")
    if archive_gz_bytes([("a.txt", b"hi\n"), ("b.txt", b"ho\n")]) != tiny:
        raise SystemExit("p617_pack_results --selftest: FAIL: archive bytes "
                         "are not deterministic")
    if archive_gz_bytes([("a.txt", b"hi\n"), ("b.txt", b"ho!\n")]) == tiny:
        raise SystemExit("p617_pack_results --selftest: FAIL: a mutated member "
                         "did not change the archive bytes")
    if (not HOST_MARKER or not HOST_MARKER.strip()
            or "/" in HOST_MARKER or "\\" in HOST_MARKER
            or "=" in HOST_MARKER):
        raise SystemExit("p617_pack_results --selftest: FAIL: host masking "
                         "marker must be non-empty and structurally clean "
                         "(no paths, no key=value text); the real-hostname "
                         "inequality is checked on artifacts in the packing "
                         "path")
    print("p617_pack_results --selftest: PASS (tier-bound guard both sides, "
          "determinism and mutation sensitivity on synthetic blobs, host "
          "masking marker sanity; memory only)")
    return 0


if __name__ == "__main__":
    if "--selftest" in (sys.argv[1:] or []):
        raise SystemExit(cmd_selftest())
    raise SystemExit(main())
