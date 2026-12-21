#!/usr/bin/env python3
"""P619 results packer (phase 2): pack the three unpacked CI artifact dirs of
slot p756-p619-slot-run1-20261220 into one deterministic tar.gz under
docs/perf/p619/results/, plus flat readable excerpts, plus
manifest.sha256.json.

Never executes a binary; never writes outside docs/perf/p619/results/.
Usage:
  python -B -I -X utf8 docs/perf/p619/p619_pack_results.py \
      --run1 <DIR> --rep1 <DIR> --rep2 <DIR> [--out-dir docs/perf/p619/results]
"""
import argparse
import gzip
import hashlib
import io
import json
import os
import tarfile

RUNS = (("run1", 50677677953), ("rep1", 50678983706), ("rep2", 50680152891))
SKIP_NAMES = {"g1_wild_judge"}
SKIP_SUFFIX = ".stderr"
ARCHIVE_NAME = "p619-slot-runs-50677677953-50678983706-50680152891.tar.gz"
# Compressed-archive size guard (2 MiB), mirroring the P613/P615 precedent:
# the packer FAILS CLOSED instead of committing an over-bound archive.
# NOTE: this measures the COMPRESSED archive bytes, not the CLAUDE.md
# uncompressed raw-log tier (see results/README.md storage-policy section).
ARCHIVE_TIER_BOUND = 2 * 1024 * 1024
EXCERPT_FILES = ("p619_reduced_summary.txt", "diag.jsonl", "journal.jsonl")
DIAG_KEEP = 6  # head+tail lines kept per large file excerpt


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def excerpt(src, dst, keep=DIAG_KEEP):
    lines = io.open(src, encoding="utf-8").read().splitlines()
    total = len(lines)
    if total <= 2 * keep:
        body = lines
        marker = "complete (%d lines)" % total
    else:
        body = lines[:keep] + ["... [%d lines omitted] ..." % (total - 2 * keep)] + lines[-keep:]
        marker = "truncated head+%d/tail+%d of %d lines" % (keep, keep, total)
    with io.open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write("# excerpt of %s (%s); full file: sha256 in manifest.sha256.json\n" % (os.path.basename(src), marker))
        f.write("\n".join(body) + "\n")
    return total


def archive_bytes(tar_blob):
    """Deterministic gzip of the sorted-member tar; isolated for --selftest."""
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0) as g:
        g.write(tar_blob)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run1", required=True)
    ap.add_argument("--rep1", required=True)
    ap.add_argument("--rep2", required=True)
    ap.add_argument("--out-dir", default=os.path.join("docs", "perf", "p619", "results"))
    ap.add_argument("--source-commit", required=True,
                    help="the SOURCE (main) commit the carrier branched from -- "
                         "recorded, not inferred")
    ap.add_argument("--source-tree", required=True,
                    help="the SOURCE tree (distinct from the carrier tree)")
    ap.add_argument("--runner", required=True,
                    help="GitHub-hosted runner label (e.g. ubuntu-latest)")
    a = ap.parse_args()
    dirs = {"run1": a.run1, "rep1": a.rep1, "rep2": a.rep2}
    out = a.out_dir
    os.makedirs(out, exist_ok=True)
    members = {}
    skipped_stderr = 0
    skipped_bytes = 0
    raw_counts = {}
    journal_counts = {}
    for key, run_id in RUNS:
        d = dirs[key]
        prefix = "p619-%d" % run_id
        raw = 0
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name)
            if not os.path.isfile(p):
                continue
            if name in SKIP_NAMES:
                continue
            if name.endswith(SKIP_SUFFIX):
                skipped_stderr += 1
                skipped_bytes += os.path.getsize(p)
                continue
            raw += name.startswith("raw-")
            if name == "journal.jsonl":
                journal_counts[key] = sum(1 for _ in io.open(p, encoding="utf-8"))
            with open(p, "rb") as f:
                data = f.read()
            members["%s/%s" % (prefix, name)] = data
        raw_counts[key] = raw
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name in sorted(members):
            data = members[name]
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            ti.mtime = 0
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = ""
            ti.mode = 0o644
            tf.addfile(ti, io.BytesIO(data))
    gz_bytes = archive_bytes(buf.getvalue())
    if len(gz_bytes) >= ARCHIVE_TIER_BOUND:
        raise SystemExit("p619_pack_results: FAIL: archive %d bytes >= the %d-byte "
                         "compressed-archive bound (P613/P615-precedent guard, "
                         "NOT the CLAUDE.md uncompressed tier): do NOT "
                         "commit it" % (len(gz_bytes), ARCHIVE_TIER_BOUND))
    gz_path = os.path.join(out, ARCHIVE_NAME)
    with open(gz_path, "wb") as f:
        f.write(gz_bytes)
    # flat readable excerpts (<200 KiB tier: reduced summary as-is;
    # 200 KiB-2 MiB tier files: truncated excerpts with marker)
    excerpts = {}
    for key, run_id in RUNS:
        prefix = "p619-%d" % run_id
        for name in EXCERPT_FILES:
            src = os.path.join(dirs[key], name)
            dst = os.path.join(out, "%s.%s" % (prefix, name.replace(".jsonl", "_excerpt.txt")))
            if name == "p619_reduced_summary.txt":
                with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
                    fdst.write(fsrc.read())
                excerpts[os.path.basename(dst)] = {"kind": "verbatim copy", "sha256": sha256_file(dst)}
            else:
                total = excerpt(src, dst)
                excerpts[os.path.basename(dst)] = {
                    "kind": "truncated excerpt with marker",
                    "source_lines": total,
                    "sha256": sha256_file(dst),
                }
    # manifest
    ident = {}
    for key, run_id in RUNS:
        d = dirs[key]

        def rd(name):
            return io.open(os.path.join(d, name), encoding="utf-8").read().strip()

        ident[key] = {
            "run_id": run_id,
            "artifact_dir": os.path.basename(d.rstrip("/\\")),
            "commit": rd("commit.txt"),
            "tree": rd("tree.txt"),
            "binary_sha256": rd("binary.sha256"),
            "cargo_lock_sha256": rd("cargo-lock.sha256"),
            "passport": rd("passport.txt"),
            "cpu": next(
                (ln.split(":", 1)[1].strip() for ln in rd("lscpu.txt").splitlines() if ln.startswith("Model name:")),
                rd("lscpu.txt"),
            ),
            "kernel_release": rd("kernel.txt").split()[2],
            "thp": rd("thp.txt"),
            "libc": rd("libc.txt"),
            "rustc": rd("rustc.txt"),
            "cargo": rd("cargo.txt"),
            "mimalloc": rd("mimalloc-version.txt"),
            "features": rd("features.txt"),
        }
    man = {
        "archive": {
            "name": ARCHIVE_NAME,
            "bytes": os.path.getsize(gz_path),
            "sha256": sha256_file(gz_path),
        },
        "archive_tag": "archive/p756-p619-slot-run1-20261220",
        "carrier_branch": "p756-p619-slot-run1-20261220",
        "carrier_commit": ident["run1"]["commit"],
        "carrier_tree": ident["run1"]["tree"],
        "source_commit": a.source_commit,
        "source_tree": a.source_tree,
        "runner": a.runner,
        "run_ids": {key: ident[key]["run_id"] for key, _ in RUNS},
        "members_per_run": {
            key: sum(1 for n in members if n.startswith("p619-%d/" % rid))
            for key, rid in RUNS},
        "runs": ident,
        "pack_rules": {
            "members": "every artifact file EXCEPT g1_wild_judge (the judge binary; sha256 in runs[].binary_sha256) and the zero-byte *.stderr sidecars",
            "deterministic": "sorted member names, uid/gid 0, mtime 0, gzip mtime 0",
        },
        "skipped_stderr_count": skipped_stderr,
        "skipped_stderr_bytes": skipped_bytes,
        "raw_json_counts": raw_counts,
        "journal_entry_counts": journal_counts,
        "excerpts": excerpts,
        "members": {
            name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in sorted(members.items())
        },
    }
    with io.open(os.path.join(out, "manifest.sha256.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(man, f, indent=2, sort_keys=True)
        f.write("\n")
    print("packed %d members -> %s (%d bytes)" % (len(members), gz_path, os.path.getsize(gz_path)))


def cmd_selftest():
    """Synthetic check of the tier-bound guard only (temp memory; no dirs)."""
    blob = io.BytesIO()
    with tarfile.open(fileobj=blob, mode="w") as tf:
        ti = tarfile.TarInfo("p619-0/pad.bin")
        ti.size = ARCHIVE_TIER_BOUND
        tf.addfile(ti, io.BytesIO(b"".join(hashlib.sha256(b"%d" % i).digest()
                   for i in range(ARCHIVE_TIER_BOUND // 32))))
    gz = archive_bytes(blob.getvalue())
    if len(gz) < ARCHIVE_TIER_BOUND:
        raise SystemExit("p619_pack_results --selftest: FAIL: synthetic oversized "
                         "archive is not over the bound (%d bytes)" % len(gz))
    if len(archive_bytes(io.BytesIO(b"").getvalue())) >= ARCHIVE_TIER_BOUND:
        raise SystemExit("p619_pack_results --selftest: FAIL: tiny archive "
                         "over the bound")
    print("p619_pack_results --selftest: PASS (tier-bound guard on synthetic "
          "blobs, memory only)")
    return 0


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        raise SystemExit(cmd_selftest())
    main()
