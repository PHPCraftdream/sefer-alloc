#!/usr/bin/env python3
"""P604 manual-slot tooling: journal / collect / selftest (stdlib only).

P604 (docs/perf/P604_DENSE_THP_VMA_DETAIL_DESIGN.md §5-§6): the per-VMA
cross-table diagnostic slot — a docs-tree-only copy of the P603 slot shape
on the `large_dense` scenario: 6 arms, 5 diagnostic reps each (30 judge
runs), NO clean series, NO `sefer_control`. Every run carries
G1_TAIL_DIAG=1, so each record carries the P404-style tail_* fields (D1
census, D3 phases, D5 rollup, D6 host THP) PLUS the new P604 cross-table
fields (§5): `tail_xtable` (sparse cells keyed bin|class|THPeligible,
dual-flagged scalar, fail-closed VMA address-order flag) and `tail_klist`
(up to 16 largest non-THP VMA examples sorted by non-THP Rss DESCENDING,
ties by ascending start; NO address-order requirement on the K list —
address order start >= prev_end stays mandatory ONLY for the per-VMA fold).
Units: klist start/size are BYTES; rss_kib/anon_huge_kib are KiB. This tool
never executes the
judge; it only emits the fixed balanced run order (`journal`), normalizes
raw judge stdout into diag.jsonl plus a manifest.json (`collect`), builds
the archived evidence pair results/p604-large_dense.tar.gz + manifest.json
from a collected dir (`pack`, called by the digest's --pack mode), and
proves all paths on synthetic fixtures (`--selftest`). All validation fails
closed BEFORE any judge output is published. No p603 file is imported.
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

# Fixed arm set, preregistered order of first appearance (§6, same 6 arms
# as P603: sefer is the intra-slot comparator, mi the near-fully-huge
# control). The journal is a balanced rotation of this tuple.
ARMS = ("sefer", "sefer_thp2", "sefer_thp2_cache2g",
        "sefer_thp2_cache2g_prefix", "sefer_stack_b", "mi")
SCENARIO = "large_dense"
DIAG_REPS = 5
THP_ARMS = {"sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix",
            "sefer_stack_b"}
# Fixed build feature string recorded in the collected manifest identity
# (p604_slot.yml Diag build; same superset covering all six arms' gates).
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
    commit SHA, feature set, host identification, sample count)."""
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
    """Slot label passed as WJ_P601_LABEL by the workflow (p604-specific,
    never `sefer_control`)."""
    return f"p604_{arm}_rep{rep}"


def check_xtable_shape(xt, where):
    """Fail-closed shape check of the NEW P604 cross-table field (§5):
    sparse cells keyed '<bin>|<class>|<elig>' with vmas/rss_kib/anon_huge_kib
    (non-hg cells must NOT carry the hg-only hg_zero_ah counter), the
    dual-flagged scalar, and the fail-closed VMA address-order flag."""
    need(isinstance(xt, dict) and xt.get("label") == "live_peak",
         f"{where}: tail_xtable must exist at live_peak")
    cells = xt.get("cells")
    need(isinstance(cells, dict), f"{where}: tail_xtable.cells must be a dict")
    import p604_digest_rules as rules
    for key, c in cells.items():
        try:
            b, cls, elig = rules.parse_cell_key(key)
        except ValueError as e:
            raise Fail(f"{where}: {e}")
        need(isinstance(c.get("vmas"), int) and c["vmas"] > 0,
             f"{where}: cell {key}: vmas must be a positive int (sparse emission)")
        for k in ("rss_kib", "anon_huge_kib"):
            need(isinstance(c.get(k), int) and c[k] >= 0,
                 f"{where}: cell {key}: {k} must be a non-negative int")
        need(c["anon_huge_kib"] <= c["rss_kib"],
             f"{where}: cell {key}: AnonHugePages must not exceed Rss")
        if cls == "hg":
            need(isinstance(c.get("hg_zero_ah"), int) and c["hg_zero_ah"] >= 0,
                 f"{where}: hg cell {key}: hg_zero_ah counter required (§5)")
        else:
            need("hg_zero_ah" not in c,
                 f"{where}: non-hg cell {key} must not carry hg_zero_ah")
    need("dual_flagged_vmas" in xt and isinstance(xt["dual_flagged_vmas"], int)
         and xt["dual_flagged_vmas"] >= 0,
         f"{where}: tail_xtable.dual_flagged_vmas scalar must be published "
         "(§7 oracle item 5)")
    need(xt.get("vma_order_valid") is True,
         f"{where}: tail_xtable.vma_order_valid must be literally true "
         f"(§5.3e fail-closed address-order check: start >= prev_end, else "
         f"the rep is INVALID); got {xt.get('vma_order_valid')!r}")
    # Fail-closed oracle flags emitted by the judge (tail_diag.rs): both must
    # be PRESENT and literally true; a missing flag is a fail too (fail-
    # closed; xtable is always required by this schema).
    need("vma_order_valid" in xt,
         f"{where}: tail_xtable.vma_order_valid missing (fail-closed: the "
         "judge must emit it)")
    need("oracle_cells_match_bins" in xt,
         f"{where}: tail_xtable.oracle_cells_match_bins missing (fail-closed: "
         "the judge must emit it)")
    need(xt.get("oracle_cells_match_bins") is True,
         f"{where}: tail_xtable.oracle_cells_match_bins must be literally "
         f"true (§7.1 per-bin cell sums == D1 bin totals), got "
         f"{xt.get('oracle_cells_match_bins')!r}")


def check_klist(kl, where):
    """Fail-closed shape check of the K example list (§5 item 2).
    Convention (fixed with review issue 1): examples are sorted by non-THP
    Rss (rss_kib − anon_huge_kib) DESCENDING, ties by ascending start; the
    validator must NOT require address order for the K list (address order
    start >= prev_end is mandatory ONLY for the per-VMA fold, checked
    fail-closed in the judge) but MUST fail closed when the Rss-descending
    sort invariant is violated. Units (review issue 2): start/size are
    BYTES; rss_kib/anon_huge_kib are KiB (D1)."""
    need(isinstance(kl, dict) and kl.get("label") == "live_peak",
         f"{where}: tail_klist must exist at live_peak")
    ex = kl.get("examples")
    need(isinstance(ex, list) and len(ex) <= 16,
         f"{where}: tail_klist.examples must be a list of at most 16 examples")
    import p604_digest_rules as rules
    prev = None   # (non-THP Rss, start) of the previous example
    for e in ex:
        need(isinstance(e, dict), f"{where}: klist example must be an object")
        for k in ("start", "size", "rss_kib", "anon_huge_kib"):
            need(isinstance(e.get(k), int) and e[k] >= 0,
                 f"{where}: klist example field {k} must be a non-negative int")
        need(e.get("start_mod_2mib") == e["start"] % (2 << 20),
             f"{where}: klist start_mod_2mib must equal start % 2 MiB (bytes)")
        need(e.get("size_mod_2mib") == e["size"] % (2 << 20),
             f"{where}: klist size_mod_2mib must equal size % 2 MiB (bytes)")
        need(e.get("class") in rules.CLASSES,
             f"{where}: klist example class must be one of {rules.CLASSES}")
        need(e.get("thp_eligible") in rules.ELIGS,
             f"{where}: klist example thp_eligible must be one of {rules.ELIGS}")
        need(isinstance(e.get("prev_is_hg"), bool),
             f"{where}: klist prev_is_hg must be a bool (descriptive, not in key)")
        nontp = e["rss_kib"] - e["anon_huge_kib"]
        if prev is not None:
            need(prev[0] > nontp or (prev[0] == nontp and prev[1] <= e["start"]),
                 f"{where}: klist must be sorted by non-THP Rss DESCENDING "
                 "(ties by ascending start); violated pair")
        prev = (nontp, e["start"])


def collect(out):
    """Normalize raw judge stdout into diag.jsonl + manifest.json.

    Expects per run: diag_large_dense_<arm>_rep<k>.stdout (exactly one JSON
    line; rep/slot_arm/label/host are injected here), .status (single integer
    rc, must be 0). Fails closed on any missing/extra file, nonzero rc,
    schema mismatch, missing tail_* fields, null D6 host THP, malformed
    cross-table cells, or a false vma_order_valid flag."""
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
        check_xtable_shape(rec.get("tail_xtable"), path)
        check_klist(rec.get("tail_klist"), path)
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
    manifest = {"slot": "p604", "scenario": SCENARIO, "arms": list(ARMS),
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
    p604_results_digest.verify_archives expects: members are FLAT plain FILES
    (diag.jsonl + the per-run diag_*.stdout), and the manifest carries the
    archive + per-member bytes/sha256 plus the collected identity block
    carried through from `collect`. Returns the results manifest dict."""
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
         f"(run p604_slot_tools.py collect first)")
    blob = io.BytesIO()
    with tarfile.open(fileobj=blob, mode="w:gz") as tf:
        for n in sorted(members):
            ti = tarfile.TarInfo(n)
            ti.size = len(members[n])
            tf.addfile(ti, io.BytesIO(members[n]))
    ablob = blob.getvalue()
    rd.mkdir(parents=True, exist_ok=True)
    (rd / archive_name).write_bytes(ablob)
    manifest = {"slot": "p604", "scenario": SCENARIO,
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
            # Synthetic P604 cross-table fields (fixture, not data): one
            # sparse hg|1 cell plus scalars; shape is what check_xtable_shape
            # and check_klist enforce.
            rec["tail_xtable"] = {"label": "live_peak",
                                  "cells": {"4_8mib|hg|1": {"vmas": 3, "rss_kib": 3072,
                                                            "anon_huge_kib": 0,
                                                            "hg_zero_ah": 3}},
                                  "dual_flagged_vmas": 0, "vma_order_valid": True,
                                  "oracle_cells_match_bins": True}
            # K-list in the Rss-DESCENDING convention (bytes units): the top
            # example carries more non-THP Rss at a HIGHER address than the
            # second — address order is intentionally NOT ascending.
            rec["tail_klist"] = {"label": "live_peak", "examples": [
                {"start": 8 * 1024 * 1024, "size": 4 * 1024 * 1024,
                 "start_mod_2mib": 0, "size_mod_2mib": 0, "class": "hg",
                 "thp_eligible": "1", "rss_kib": 3072, "anon_huge_kib": 0,
                 "prev_is_hg": False},
                {"start": 2 * 1024 * 1024, "size": 2 * 1024 * 1024,
                 "start_mod_2mib": 0, "size_mod_2mib": 0, "class": "none",
                 "thp_eligible": "unknown", "rss_kib": 512, "anon_huge_kib": 0,
                 "prev_is_hg": True}]}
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
    need("sefer_control" not in ARMS, "no sefer_control in P604")
    for r in range(1, DIAG_REPS + 1):
        shift = (r - 1) % len(ARMS)
        want = ARMS[shift:] + ARMS[:shift]
        need(order_for(r) == want, f"cyclic rotation order at rep {r}")
        need(sorted(order_for(r)) == sorted(ARMS), f"permutation at rep {r}")
    counts = {a: 0 for a in ARMS}
    positions = {a: set() for a in ARMS}
    parities = {a: set() for a in ARMS}
    for r in range(1, DIAG_REPS + 1):
        for pos, arm in enumerate(order_for(r)):
            counts[arm] += 1
            positions[arm].add(pos)
            parities[arm].add(pos % 2)
    need(all(v == DIAG_REPS for v in counts.values()), "per-label total balance")
    need(all(len(p) >= 3 for p in positions.values()),
         f"truly balanced: every arm at >= 3 distinct positions, got {positions}")
    need(all(len(p) == 2 for p in parities.values()),
         f"cyclic rotation: every arm occupies BOTH odd and even positions "
         f"across the 5 reps, got {parities}")
    print(f"PASS order invariants: pure cyclic rotation, per-rep permutations, "
          f"and every arm at both position parities across the 5 reps {parities}")
    need(not any(all(order_for(r)[0] == a for r in range(1, DIAG_REPS + 1))
                 for a in ARMS), "no fixed first arm")
    with tempfile.TemporaryDirectory(prefix="p604-selftest-") as td:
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
        mi = manifest["identity"]
        need(mi["slot_commit"] == "synthetic-commit" and mi["host"] == "synthetic-host"
             and mi["cpu"] == "fake"
             and mi["features"] == FEATURES and mi["n_reps"] == DIAG_REPS,
             f"collect identity block wrong: {mi}")
        print("PASS collect round-trip on synthetic fixtures (30 records, "
              "labels p604_<arm>_rep<k>, identity carried)")
        # pack round-trip via the digest's verify_archives.
        import p604_results_digest as digest  # noqa: E402
        pack(out, os.path.join(td, "results"), digest.ARCHIVE_NAME)
        m2, members2, rows2 = digest.verify_archives(
            pathlib.Path(td, "results", "manifest.json"),
            pathlib.Path(td, "results", digest.ARCHIVE_NAME))
        need(m2["identity"]["slot_commit"] == "synthetic-commit",
             "packed manifest carries identity")
        sc = m2["scenarios"][SCENARIO]
        need(sc["member_count"] == 31 and set(sc["members"]) ==
             {"diag.jsonl"} | {f"diag_{SCENARIO}_{a}_rep{r}.stdout"
                               for r in range(1, 6) for a in ARMS},
             "pack member set = diag.jsonl + 30 per-run stdout files")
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

        def bad_cell(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_rep2.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            rec["tail_xtable"] = {"label": "live_peak", "cells": {
                "4_8mib|bogus|0": {"vmas": 1, "rss_kib": 1, "anon_huge_kib": 0}},
                "dual_flagged_vmas": 0, "vma_order_valid": True}
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(bad_cell, "bad cell key")

        def order_invalid(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_thp2_rep2.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            rec["tail_xtable"]["vma_order_valid"] = False
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(order_invalid, "vma order invalid")

        def oracle_false(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_thp2_rep2.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            rec["tail_xtable"]["oracle_cells_match_bins"] = False
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(oracle_false, "oracle_cells_match_bins false")

        def oracle_missing(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_thp2_rep3.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            del rec["tail_xtable"]["oracle_cells_match_bins"]
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(oracle_missing, "oracle_cells_match_bins missing")

        def vacuum_mod(root):
            # start 0x7f0000100000: % 2048 == 0 but % (2<<20) == 1048576 —
            # reporting start_mod_2mib == 0 means the mods used % 2048.
            p = os.path.join(root, f"diag_{SCENARIO}_mi_rep5.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            e = rec["tail_klist"]["examples"][0]
            e["start"] = 0x7F0000100000
            e["start_mod_2mib"] = 0
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(vacuum_mod, "vacuum units start_mod_2mib %2048 basis")

        # Positive: the fixture K-list is already judge-shaped (Rss-descending
        # at NON-ascending addresses) and passed collect above; the negative
        # below breaks the Rss-sort invariant and must fail closed.
        print("PASS klist convention: judge-shaped Rss-DESCENDING K-list "
              "(non-ascending addresses) passes check_klist")

        def broken_klist_sort(root):
            p = os.path.join(root, f"diag_{SCENARIO}_mi_rep1.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            ex = rec["tail_klist"]["examples"]
            ex[0], ex[1] = ex[1], ex[0]   # ascending Rss now: invariant broken
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(broken_klist_sort, "klist rss-sort invariant broken")

        def missing_xtable(root):
            p = os.path.join(root, f"diag_{SCENARIO}_mi_rep4.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            rec.pop("tail_xtable")
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(missing_xtable, "missing tail_xtable")

        def missing_dual(root):
            p = os.path.join(root, f"diag_{SCENARIO}_sefer_stack_b_rep5.stdout")
            lines = open(p, encoding="utf-8").read().splitlines()
            rec = json.loads(lines[-1])
            del rec["tail_xtable"]["dual_flagged_vmas"]
            open(p, "w", encoding="utf-8", newline="\n").write(
                lines[0] + "\n" + json.dumps(rec) + "\n")

        expect_fail(missing_dual, "missing dual_flagged_vmas scalar")
    print("p604_slot_tools selftest: OK "
          f"({len(ARMS)} arms x {DIAG_REPS} reps, diag-only, order+collect+xtable"
          f"+pack+negative all pass)")


def main(argv):
    if "--selftest" in argv:
        selftest()
        return 0
    parser = argparse.ArgumentParser(description="P604 slot tooling")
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
    """--pack DIR (digest worker mode): build results/p604-large_dense.tar.gz
    + manifest.json from a COLLECTED dir via p604_slot_tools.pack (flat
    plain-file members: diag.jsonl + per-run *.stdout; archive + member
    hashes and the collected identity carried through to the CSV)."""
    import p604_results_digest as dg
    d = pathlib.Path(dirpath)
    dg.need(d.is_dir(), f"--pack: not a directory: {dirpath}")
    m = pack(d, dg.RESULTS, dg.ARCHIVE_NAME)
    print(f"packed {dg.relpath(dg.ARCHIVE)} + {dg.relpath(dg.MANIFEST)} "
          f"({m['scenarios'][SCENARIO]['member_count']} members, "
          f"identity slot_commit={m.get('identity', {}).get('slot_commit')!r})")


def selftest_pack(fixture_blob):
    """Digest selftest part: pack/verify round-trip + fail-closed negatives,
    on a synthetic archive in a temp dir (paths parameterized; nothing
    written to results/)."""
    import io
    import shutil
    import tarfile
    import p604_results_digest as dg
    with tempfile.TemporaryDirectory(prefix="p604-pack-") as td:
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

        def corrupt_manifest(resdir):
            m = json.loads((resdir / "manifest.json").read_text(encoding="utf-8"))
            m["scenarios"][SCENARIO]["archive_sha256"] = "0" * 64
            (resdir / "manifest.json").write_text(json.dumps(m), encoding="utf-8")

        expect_pack_fail(corrupt_manifest, "corrupted manifest sha256")
        print("PASS pack negatives: tampered member / missing member / extra member / "
              "corrupted archive bytes / corrupted manifest all fail closed")


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Fail as e:
        print(f"p604_slot_tools: FAIL: {e}", file=sys.stderr)
        sys.exit(1)
