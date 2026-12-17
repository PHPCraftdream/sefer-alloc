#!/usr/bin/env python3
"""P603 manual-slot tooling: journal / collect / selftest (stdlib only).

P603 Variant A (docs/perf/P603_DENSE_THP_BACKING_DESIGN.md §7.2): a
diagnostic-only copy of the P601 slot shape on the `large_dense` scenario —
6 arms, 5 diagnostic reps each (30 judge runs), NO clean series, NO
`sefer_control`. Every run carries G1_TAIL_DIAG=1, so each record carries the
P404-style tail_* fields (D1 census, D3 phases, D5 rollup, D6 host THP).
This tool never executes the judge; it only emits the fixed balanced run
order (`journal`), normalizes raw judge stdout into diag.jsonl plus a
manifest.json (`collect`), builds the archived evidence pair
results/p603-large_dense.tar.gz + manifest.json from a collected dir
(`pack`, called by the digest's --pack mode), and proves all paths on
synthetic fixtures (`--selftest`). All validation fails closed BEFORE any
judge output is published.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)   # -I strips it; needed for the digest import

# Fixed arm set, preregistered order of first appearance (§7.2). The journal
# is a balanced rotation of this tuple; no `sefer_control`, no clean series.
ARMS = ("sefer", "sefer_thp2", "sefer_thp2_cache2g",
        "sefer_thp2_cache2g_prefix", "sefer_stack_b", "mi")
SCENARIO = "large_dense"
DIAG_REPS = 5
# THP2-enabled arms (P600/P601 contract carried over; sefer_stack_b is also a
# THP2 arm per the P600 serialization).
THP_ARMS = {"sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
            "sefer_stack_b"}
# Fixed build feature string recorded in the collected manifest identity
# (p603_slot.yml Diag build; a superset covering all six arms' gates).
FEATURES = ("production internals bench-internals alloc-decommit "
            "large-dense-levers")


class Fail(Exception):
    """Any validation failure; the tool exits nonzero with this message."""


def need(cond, msg):
    if not cond:
        raise Fail(msg)


def order_for(rep):
    """Fixed preregistered order: cyclic rotation by (rep-1); the 5
diagnostic reps are the first 5 rows of the 6x6 cyclic Latin square (the
6th row is unused — NOT a full Latin square; diag-only, no timing claim of
any kind). Every arm occupies BOTH odd and even positions across the 5
reps (checked in the selftest)."""
    shift = (rep - 1) % len(ARMS)
    return ARMS[shift:] + ARMS[:shift]


def journal(out):
    """Emit diag_order.txt (one line per rep: `<rep> <arm> ... <arm>`) and a
    small manifest of the fixed preregistration for the record."""
    need(os.path.isdir(out), f"journal: not a directory: {out}")
    order_path = os.path.join(out, "diag_order.txt")
    with open(order_path, "w", encoding="utf-8", newline="\n") as f:
        for rep in range(1, DIAG_REPS + 1):
            f.write(f"{rep} " + " ".join(order_for(rep)) + "\n")
    with open(os.path.join(out, "journal_manifest.txt"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write(f"scenario={SCENARIO}\narms={','.join(ARMS)}\n"
                f"diag_reps={DIAG_REPS}\nseries=diag_only\n")
    return order_path


def read_order(out):
    path = os.path.join(out, "diag_order.txt")
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    need(len(lines) == DIAG_REPS, f"{path}: journal repeat count mismatch")
    expected = []
    for rep, line in enumerate(lines, 1):
        fields = line.split()
        need(len(fields) == len(ARMS) + 1 and fields[0] == str(rep),
             f"{path}: malformed journal line {rep}")
        need(tuple(fields[1:]) == order_for(rep),
             f"{path}: balanced order mismatch at rep {rep}")
        expected.extend((rep, arm) for arm in order_for(rep))
    return expected


def read_identity(out, host_line):
    """Identity block for the collected manifest (CLAUDE.md summary-CSV rule:
    commit SHA, feature set, host identification, sample count). Parses
    $OUT/source_identity.txt ('slot_commit=...') and $OUT/host.txt
    ('host=<name>; cpu=...'); features are the slot's fixed build feature
    string (FEATURES). Fails closed if any part is missing."""
    ipath = os.path.join(out, "source_identity.txt")
    need(os.path.isfile(ipath),
         f"collect: missing {ipath} (Source identity step must run first)")
    commit = None
    for ln in open(ipath, encoding="utf-8").read().splitlines():
        if ln.startswith("slot_commit="):
            commit = ln.split("=", 1)[1].strip()
    need(commit, f"collect: no slot_commit= line in {ipath}")
    first = host_line.split(";", 1)[0].strip()
    need(first.startswith("host="),
         f"collect: host.txt must start with 'host=<name>; ...', got {host_line!r}")
    cpu = None
    for tok in host_line.split(";"):
        tok = tok.strip()
        if tok.startswith("cpu="):
            cpu = tok.split("=", 1)[1].strip()
    need(cpu, f"collect: host.txt must carry a non-empty 'cpu=<model>; ' token, "
              f"got {host_line!r}")
    return {"slot_commit": commit, "features": FEATURES,
            "host": first.split("=", 1)[1].strip(), "cpu": cpu,
            "n_reps": DIAG_REPS}


def label_for(rep, arm):
    """Slot label passed as WJ_P601_LABEL by the workflow (p603-specific,
    never `sefer_control`)."""
    return f"p603_{arm}_rep{rep}"


def collect(out):
    """Normalize raw judge stdout into diag.jsonl + manifest.json.

    Expects per run: diag_large_dense_<arm>_rep<k>.stdout (exactly one JSON
    line; rep/slot_arm/label/host are injected here), .status (single integer
    rc, must be 0) and .label files written by the workflow. Fails closed on
    any missing/extra file, nonzero rc, schema mismatch, missing tail_* fields
    or null D6 host THP."""
    need(os.path.isdir(out), f"collect: not a directory: {out}")
    host = open(os.path.join(out, "host.txt"), encoding="utf-8").read().strip()
    need(bool(host), "collect: empty host identity")
    ident = read_identity(out, host)
    expected = read_order(out)
    wanted = {f"diag_{SCENARIO}_{arm}_rep{rep}.stdout" for rep, arm in expected}
    wanted_status = {f"diag_{SCENARIO}_{arm}_rep{rep}.status" for rep, arm in expected}
    found = {n for n in os.listdir(out) if n.endswith(".stdout")}
    need(found == wanted,
         f"collect: output file set mismatch; missing={sorted(wanted - found)} "
         f"extra={sorted(found - wanted)}")
    found_status = {n for n in os.listdir(out) if n.endswith(".status")}
    need(found_status == wanted_status,
         f"collect: status file set mismatch; missing={sorted(wanted_status - found_status)} "
         f"extra={sorted(found_status - wanted_status)}")
    rows, manifest_files = [], []
    for rep, arm in expected:
        base = f"diag_{SCENARIO}_{arm}_rep{rep}"
        path = os.path.join(out, base + ".stdout")
        status_path = os.path.join(out, base + ".status")
        status_lines = [l for l in open(status_path, encoding="utf-8").read().splitlines()
                        if l.strip()]
        need(len(status_lines) == 1, f"{status_path}: expected exactly one non-empty line")
        try:
            rc = int(status_lines[0].strip(), 10)
        except ValueError:
            raise Fail(f"{status_path}: return code must be a single integer")
        need(rc == 0, f"{status_path}: nonzero return code {rc}")
        text = open(path, encoding="utf-8").read()
        json_lines = [l for l in text.splitlines() if l.lstrip().startswith("{")]
        need(len(json_lines) == 1, f"{path}: expected exactly one JSON line")
        try:
            rec = json.loads(json_lines[0])
        except ValueError as e:
            raise Fail(f"{path}: invalid JSON: {e}")
        need(isinstance(rec, dict), f"{path}: record must be a JSON object")
        need(not ({"rep", "slot_arm", "label", "host"} & set(rec)),
             f"{path}: raw stdout carries injected keys")
        need(rec.get("scenario") == SCENARIO, f"{path}: scenario mismatch")
        need(rec.get("arm") == arm, f"{path}: arm mismatch")
        for k in ("seed", "scale", "ops", "checksum"):
            need(k in rec and rec[k] is not None, f"{path}: missing {k}")
        # Diagnostic fields (G1_TAIL_DIAG=1): D3 phases, D1 census, D5 rollup,
        # D6 host THP with NON-NULL enabled/defrag (§8 oracle item 3).
        for k in ("tail_phase_minflt", "tail_census", "tail_rollup", "tail_host_thp"):
            need(isinstance(rec.get(k), (list, dict)),
                 f"{path}: missing/malformed diagnostic field {k}")
        thp = rec["tail_host_thp"]
        need(isinstance(thp, dict) and isinstance(thp.get("begin"), dict)
             and isinstance(thp.get("end"), dict), f"{path}: tail_host_thp begin/end")
        for side in ("begin", "end"):
            need(thp[side].get("enabled") is not None
                 and thp[side].get("defrag") is not None,
                 f"{path}: tail_host_thp.{side} enabled/defrag null (D6)")
        rec["rep"], rec["slot_arm"], rec["label"], rec["host"] = rep, arm, label_for(rep, arm), host
        rows.append(rec)
        manifest_files.append({"file": base + ".stdout",
                               "sha256": hashlib.sha256(
                                   open(path, "rb").read()).hexdigest(),
                               "status": base + ".status", "rc": rc})
    need(len(rows) == DIAG_REPS * len(ARMS), "collect: wrong record count")
    diag_path = os.path.join(out, "diag.jsonl")
    with open(diag_path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
    manifest = {"slot": "p603", "scenario": SCENARIO, "arms": list(ARMS),
                "diag_reps": DIAG_REPS, "series": "diag_only",
                "identity": ident,
                "records": manifest_files}
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8",
              newline="\n") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    return diag_path


def pack(collected, results_dir, archive_name):
    """Build the flat tar.gz archive + results manifest.json in the schema
    p603_results_digest.verify_archives expects: members are FLAT plain FILES
    (diag.jsonl + the per-run diag_*.stdout), and the manifest carries the
    archive + per-member bytes/sha256 plus the collected identity block
    (slot_commit/features/host/n_reps) carried through from `collect`.
    Returns the results manifest dict."""
    import io
    d = pathlib.Path(collected)
    rd = pathlib.Path(results_dir)
    need(d.is_dir(), f"pack: not a directory: {collected}")
    diag = d / "diag.jsonl"
    need(diag.is_file(), f"pack: missing collected diag.jsonl in {collected}")
    members = {"diag.jsonl": diag.read_bytes()}
    for n in sorted(os.listdir(d)):
        p = d / n
        if n.endswith(".stdout") and p.is_file():
            members[n] = p.read_bytes()
    src = json.loads((d / "manifest.json").read_text(encoding="utf-8")) \
        if (d / "manifest.json").is_file() else {}
    ident = src.get("identity")
    need(isinstance(ident, dict) and ident.get("slot_commit") and ident.get("host")
         and ident.get("features"),
         f"pack: collected manifest.json missing/invalid identity block "
         f"(run p603_slot_tools.py collect first)")
    blob = io.BytesIO()
    with tarfile.open(fileobj=blob, mode="w:gz") as tf:
        for n in sorted(members):
            ti = tarfile.TarInfo(n)
            ti.size = len(members[n])
            tf.addfile(ti, io.BytesIO(members[n]))
    ablob = blob.getvalue()
    rd.mkdir(parents=True, exist_ok=True)
    (rd / archive_name).write_bytes(ablob)
    manifest = {"slot": "p603", "scenario": SCENARIO,
                "diag_repeats": DIAG_REPS, "arms": list(ARMS),
                "identity": dict(ident),
                "scenarios": {SCENARIO: {
                    "archive": archive_name,
                    "archive_bytes": len(ablob),
                    "archive_sha256": hashlib.sha256(ablob).hexdigest(),
                    "member_count": len(members),
                    "members": {n: {"bytes": len(b),
                                    "sha256": hashlib.sha256(b).hexdigest()}
                                for n, b in sorted(members.items())}}}}
    (rd / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8",
        newline="\n")
    return manifest


def _write_fixtures(root):
    """Synthetic fixture workspace: the single shared model for selftest."""
    os.makedirs(root, exist_ok=True)
    open(os.path.join(root, "host.txt"), "w", encoding="utf-8",
         newline="\n").write("host=synthetic-host; cpu=fake; kernel=fake\n")
    open(os.path.join(root, "source_identity.txt"), "w", encoding="utf-8",
         newline="\n").write("slot_commit=synthetic-commit\ntree=synthetic-tree\n")
    for rep in range(1, DIAG_REPS + 1):
        for arm in order_for(rep):
            rec = {"scenario": SCENARIO, "arm": arm, "seed": 100 + rep,
                   "scale": 1, "ops": 1000, "checksum": f"ck{rep}",
                   "peak_rss": 200000000 + rep,
                   "tail_phase_minflt": [{"label": "initial_wave", "minflt_delta": 1},
                                         {"label": "live_peak", "minflt_delta": 2},
                                         {"label": "final_frees", "minflt_delta": 3}],
                   "tail_census": {"label": "live_peak", "bins": {}},
                   "tail_rollup": {"label": "live_peak", "rss_kib": 1},
                   "tail_host_thp": {"begin": {"enabled": "always", "defrag": "defer+madvise"},
                                     "end": {"enabled": "always", "defrag": "defer+madvise"}}}
            if arm in THP_ARMS:
                rec["thp_config"] = {"advised_bytes_delta": 12345}
            base = os.path.join(root, f"diag_{SCENARIO}_{arm}_rep{rep}")
            with open(base + ".stdout", "w", encoding="utf-8", newline="\n") as f:
                f.write("RESULT fake_judge=true\n"
                        + json.dumps(rec, separators=(",", ":")) + "\n")
            with open(base + ".status", "w", encoding="utf-8", newline="\n") as f:
                f.write("0\n")
    return root


def selftest():
    # Order oracle: journal emission, balanced rotation invariants, collect
    # round-trip on synthetic fixtures, and negative fail-closed cases.
    need(len(ARMS) == 6 and len(set(ARMS)) == 6, "arm table")
    need("sefer_control" not in ARMS, "no sefer_control in P603")
    for r in range(1, DIAG_REPS + 1):
        shift = (r - 1) % len(ARMS)
        want = ARMS[shift:] + ARMS[:shift]
        need(order_for(r) == want, f"cyclic rotation order at rep {r}")
        need(sorted(order_for(r)) == sorted(ARMS), f"permutation at rep {r}")
    counts = {a: 0 for a in ARMS}
    halves = {a: [0, 0] for a in ARMS}
    positions = {a: set() for a in ARMS}
    parities = {a: set() for a in ARMS}
    for r in range(1, DIAG_REPS + 1):
        for pos, arm in enumerate(order_for(r)):
            counts[arm] += 1
            halves[arm][0 if pos < len(ARMS) // 2 else 1] += 1
            positions[arm].add(pos)
            parities[arm].add(pos % 2)
    need(all(v == DIAG_REPS for v in counts.values()), "per-label total balance")
    need(all(sum(h) == DIAG_REPS for h in halves.values()), "per-label half accounting")
    need(all(len(p) >= 3 for p in positions.values()),
         f"truly balanced: every arm at >= 3 distinct positions, got {positions}")
    need(all(len(p) == 2 for p in parities.values()),
         f"cyclic rotation: every arm occupies BOTH odd and even positions "
         f"across the 5 reps, got {parities}")
    print(f"PASS order invariants: pure cyclic rotation, per-rep permutations, "
          f"and every arm at both position parities across the 5 reps {parities}")
    need(not any(all(order_for(r)[0] == a for r in range(1, DIAG_REPS + 1))
                 for a in ARMS), "no fixed first arm")
    need(any(order_for(r).index(a) >= len(ARMS) // 2
             for a in ARMS for r in range(1, DIAG_REPS + 1)),
         "arms reach late positions")
    with tempfile.TemporaryDirectory(prefix="p603-selftest-") as td:
        out = _write_fixtures(os.path.join(td, "run"))
        jpath = journal(out)
        need(os.path.isfile(jpath), "journal wrote order file")
        diag_path = collect(out)
        rows = [json.loads(l) for l in open(diag_path, encoding="utf-8")
                if l.strip()]
        need(len(rows) == DIAG_REPS * len(ARMS), "collect record count")
        need([r["slot_arm"] for r in rows] == [a for rep in range(1, DIAG_REPS + 1)
                                               for a in order_for(rep)],
             "collect preserves journal order")
        need(all(r["label"] == label_for(r["rep"], r["slot_arm"]) for r in rows),
             "collect label injection")
        manifest = json.load(open(os.path.join(out, "manifest.json"),
                                  encoding="utf-8"))
        need(len(manifest["records"]) == 30, "manifest record count")
        need(all(rec["rc"] == 0 for rec in manifest["records"]), "manifest rc")
        mi = manifest["identity"]
        need(mi["slot_commit"] == "synthetic-commit" and mi["host"] == "synthetic-host"
             and mi["cpu"] == "fake"
             and mi["features"] == FEATURES and mi["n_reps"] == DIAG_REPS,
             f"collect identity block wrong: {mi}")
        need(all(r["host"] == "host=synthetic-host; cpu=fake; kernel=fake"
                 for r in rows), "collect host injection")
        # pack round-trip: synthetic archive in a temp results dir (never
        # docs/perf/p603/results/), matching verify_archives' schema.
        import p603_results_digest as digest  # noqa: E402
        packed = pack(out, os.path.join(td, "results"),
                      digest.ARCHIVE_NAME)
        m2, members2, rows2 = digest.verify_archives(
            pathlib.Path(td, "results", "manifest.json"),
            pathlib.Path(td, "results", digest.ARCHIVE_NAME))
        need(members2["diag.jsonl"] == open(diag_path, "rb").read(),
             "packed diag.jsonl round-trips byte-exact")
        need(m2["identity"]["slot_commit"] == "synthetic-commit",
             "packed manifest carries identity")
        sc = packed["scenarios"][SCENARIO]
        need(sc["member_count"] == 31 and set(sc["members"]) ==
             {"diag.jsonl"} | {f"diag_{SCENARIO}_{a}_rep{r}.stdout"
                               for r in range(1, 6) for a in ARMS},
             "pack member set = diag.jsonl + 30 per-run stdout files")
        collect(out)   # second collect: regenerated outputs must be intact
        diag_lines = [l for l in open(diag_path, encoding="utf-8") if l.strip()]
        need(len(diag_lines) == 30,
             f"regenerated diag.jsonl must have 30 lines, "
             f"got {len(diag_lines)}")
        man2 = json.load(open(os.path.join(out, "manifest.json"),
                              encoding="utf-8"))
        need(len(man2["records"]) == 30,
             f"regenerated manifest.json must parse with 30 records, "
             f"got {len(man2['records'])}")
        print("PASS pack: archive+manifest built in schema verify_archives "
              "accepts (diag.jsonl + 30 stdout members, identity carried)")

        def expect_fail(mutate, what):
            bad = os.path.join(td, "bad_" + what.replace(" ", "_"))
            _write_fixtures(bad)
            journal(bad)
            mutate(bad)
            try:
                collect(bad)
            except (Fail, OSError, ValueError):
                return
            raise Fail("negative accepted: " + what)

        def flip_order(root):
            with open(os.path.join(root, "diag_order.txt"), "w",
                      encoding="utf-8", newline="\n") as f:
                f.write(f"1 {' '.join(reversed(ARMS))}\n")

        expect_fail(flip_order, "order mismatch")

        def extra_stdout(root):
            open(os.path.join(root, f"diag_{SCENARIO}_bogus_rep1.stdout"), "w").write("{}\n")

        expect_fail(extra_stdout, "extra stdout file")

        def bad_rc(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_rep1.status")
            open(p, "w", encoding="utf-8", newline="\n").write("3\n")

        expect_fail(bad_rc, "nonzero rc")

        def two_json(root):
            p = os.path.join(root, f"diag_{SCENARIO}_mi_rep2.stdout")
            open(p, "a", encoding="utf-8", newline="\n").write('{"x":1}\n')

        expect_fail(two_json, "two JSON lines")

        def null_d6(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_thp2_rep1.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            rec["tail_host_thp"]["begin"]["enabled"] = None
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(null_d6, "null D6 enabled")

        def missing_tail(root):
            p = os.path.join(root, f"diag_{SCENARIO}_mi_rep3.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            rec.pop("tail_census")
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(missing_tail, "missing tail_census")

        def arm_mismatch(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_rep4.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            rec["arm"] = "mi"
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(arm_mismatch, "arm identity mismatch")
    print("p603_slot_tools selftest: OK "
          f"({len(ARMS)} arms x {DIAG_REPS} reps, diag-only, order+collect+negative all pass)")


def main(argv):
    if "--selftest" in argv:
        selftest()
        return 0
    parser = argparse.ArgumentParser(description="P603 slot tooling")
    sub = parser.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("journal", help="emit the fixed balanced diag run order")
    j.add_argument("--out", required=True)
    c = sub.add_parser("collect", help="normalize judge stdout into diag.jsonl + manifest.json")
    c.add_argument("out")
    args = parser.parse_args(argv)
    if args.cmd == "journal":
        journal(args.out)
        return 0
    if args.cmd == "collect":
        print(collect(args.out))
        return 0
    raise Fail(f"unknown command: {args.cmd}")


# ---------------------------------------------------------------------------
# Pack helpers shared with the digest worker.
# ---------------------------------------------------------------------------
def pack_mode(dirpath):
    """--pack DIR (digest worker mode): build results/p603-large_dense.tar.gz
    + manifest.json from a COLLECTED dir via p603_slot_tools.pack (flat
    plain-file members: diag.jsonl + per-run *.stdout; archive + member
    hashes and the collected identity carried through to the CSV)."""
    import p603_results_digest as dg
    d = pathlib.Path(dirpath)
    dg.need(d.is_dir(), f"--pack: not a directory: {dirpath}")
    m = pack(d, dg.RESULTS, dg.ARCHIVE_NAME)
    print(f"packed {dg.relpath(dg.ARCHIVE)} + {dg.relpath(dg.MANIFEST)} "
          f"({m['scenarios'][SCENARIO]['member_count']} members, "
          f"identity slot_commit={m.get('identity', {}).get('slot_commit')!r})")


def selftest_pack(fixture_blob):
    """Digest selftest part (i): pack/verify round-trip + fail-closed
    negatives, on a synthetic archive in a temp dir (paths parameterized;
    nothing written to results/). Prints the digest's pack PASS lines."""
    import io
    import shutil
    import tarfile
    import p603_results_digest as dg
    with tempfile.TemporaryDirectory(prefix="p603-pack-") as td:
        td = pathlib.Path(td)
        collected = td / "collected"
        collected.mkdir()
        blob = fixture_blob
        (collected / "diag.jsonl").write_bytes(blob)
        src_manifest = {"identity": {"slot_commit": "synthetic", "features": "f",
                                     "host": "h"}}
        (collected / "manifest.json").write_text(
            json.dumps(src_manifest), encoding="utf-8")
        results_dir = td / "results"
        packed = pack(collected, results_dir, dg.ARCHIVE_NAME)
        man = results_dir / "manifest.json"
        arc = results_dir / dg.ARCHIVE_NAME
        m2, members2, rows2 = dg.verify_archives(man, arc)
        dg.need(members2["diag.jsonl"] == blob,
                "packed diag.jsonl round-trips byte-exact")
        dg.need(m2.get("identity", {}).get("slot_commit") == "synthetic",
                "packed manifest carries identity")
        print("PASS pack: synthetic archive+manifest verify_archives clean "
              f"({packed['scenarios'][SCENARIO]['member_count']} members)")

        def rewrite_tar(resdir, members_d):
            buf_ = io.BytesIO()
            with tarfile.open(fileobj=buf_, mode="w:gz") as t:
                for n in sorted(members_d):
                    ti = tarfile.TarInfo(n)
                    ti.size = len(members_d[n])
                    t.addfile(ti, io.BytesIO(members_d[n]))
            (resdir / dg.ARCHIVE_NAME).write_bytes(buf_.getvalue())

        def tar_members(resdir):
            with tarfile.open(resdir / dg.ARCHIVE_NAME, "r:gz") as t:
                return {mi.name: t.extractfile(mi).read() for mi in t.getmembers()}

        def edit_members(resdir, fn):
            rewrite_tar(resdir, fn(tar_members(resdir)))

        def expect_pack_fail(mutate, what):
            bad_dir = td / ("bad_" + what.replace(" ", "_"))
            shutil.copytree(results_dir, bad_dir)
            mutate(bad_dir)
            try:
                dg.verify_archives(bad_dir / "manifest.json",
                                   bad_dir / dg.ARCHIVE_NAME)
            except (ValueError, KeyError, OSError, tarfile.TarError):
                return
            dg.fail("pack negative accepted: " + what)

        expect_pack_fail(lambda rd: edit_members(
            rd, lambda m: {**m, "diag.jsonl": m["diag.jsonl"] + b"\n"}),
            "tampered member hash")
        expect_pack_fail(lambda rd: edit_members(
            rd, lambda m: {n: b for n, b in m.items() if n != "diag.jsonl"}),
            "missing member")
        expect_pack_fail(lambda rd: edit_members(
            rd, lambda m: {**m, "sneaky.txt": b"x"}), "extra member")

        def corrupt_bytes(resdir):
            b = bytearray((resdir / dg.ARCHIVE_NAME).read_bytes())
            b[len(b) // 2] ^= 0xFF
            (resdir / dg.ARCHIVE_NAME).write_bytes(bytes(b))

        expect_pack_fail(corrupt_bytes, "corrupted archive bytes")
        print("PASS pack negatives: tampered member / missing member / extra member / "
              "corrupted archive bytes all fail closed")


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Fail as e:
        print(f"p603_slot_tools: FAIL: {e}", file=sys.stderr)
        sys.exit(1)
