#!/usr/bin/env python3
"""P606 slot-2 manual-slot tooling: journal / collect / pack / selftest (stdlib).

ADAPTED FROM: docs/perf/p604/p604_slot_tools.py (FROZEN — never edited).
This is a THIN ADAPTED COPY, not an import: the p604 module hard-bakes its
6-arm tuple, 30-run count, P604 build-feature string, and its `collect`
validates P604-specific semantics via a same-directory import of
`p604_digest_rules`; importing it would force those baked-in expectations on
slot 2. The exact differences from the frozen P604 original:

  1. Arm list 4 not 6: sefer_stack_b, p606_u256k, p606_p256k, mi — imported
     as the SINGLE SOURCE OF TRUTH from docs/perf/p606/p606_mech_rules.py
     (SLOT2_ARMS / REPETITIONS / journal_order()); this module holds NO
     arm list of its own.
  2. 20 runs (4 arms x 5 reps), not 30 (6 x 5).
  3. Labels `p606s2_<arm>_rep<k>` (p606_slot2.yml), not `p604_<arm>_rep<k>`.
  4. Journal emitted from p606_mech_rules.journal_order() (cyclic rotation by
     (rep-1) of the 4 arms) — same rotation pattern, different tuple length.
  5. RESULTS dir docs/perf/p606/results_s2/ and archive name
     `p606s2-large_dense.tar.gz` (not the p604 results/ paths).
  6. pack additionally writes sidecars.sha256 (sha256 lines for the archive
     and the raw OUT sidecar files), mirroring the committed P604 results
     sidecar convention.
  7. Record validation is self-contained (no p604_digest_rules import); it
     keeps the same fail-closed checks that are arm-agnostic (scenario, arm
     identity, rc==0, one JSON line, tail_diag fields, D6 host THP non-null,
     xtable shape, klist sort/units).
  8. `--emit-fixtures` mode: deterministic (re)build of fixtures_s2/ records
     from the REAL relabeled P604 fixture records; `--selftest` asserts the
     committed fixtures are byte-identical to a fresh rebuild.

Units convention (unchanged from P604): klist start/size are BYTES with mods
= value % (2<<20); rss_kib/anon_huge_kib are KiB. Fixtures are "fixture, not
data" / "synthetic control, not data" and NEVER enter a results table.

Run:  python -B -I -X utf8 docs/perf/p606/p606_s2_tools.py journal [--out DIR]
      python -B -I -X utf8 docs/perf/p606/p606_s2_tools.py collect DIR
      python -B -I -X utf8 docs/perf/p606/p606_s2_tools.py pack DIR
      python -B -I -X utf8 docs/perf/p606/p606_s2_tools.py --emit-fixtures
      python -B -I -X utf8 docs/perf/p606/p606_s2_tools.py --selftest
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
import pathlib
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)   # -I strips it; needed for the mech-rules import

# Single source of truth for the slot-2 arm list, repetitions, and journal
# order (frozen constants + pure functions; same-directory import).
import p606_mech_rules as rules   # noqa: E402

SCENARIO = "large_dense"
ARMS = tuple(rules.SLOT2_ARMS)          # 4 arms, frozen order
DIAG_REPS = rules.REPETITIONS           # 5 -> 20 runs total
LABEL_PREFIX = "p606s2"                 # p606s2_<arm>_rep<k> (p606_slot2.yml)
FEATURES = ("production internals bench-internals alloc-decommit "
            "large-dense-levers")
RESULTS_DIR = os.path.join(HERE, "results_s2")
ARCHIVE_NAME = "p606s2-large_dense.tar.gz"
FIXTURES_DIR = os.path.join(HERE, "fixtures_s2")
# Raw OUT sidecar files verified at collect and hashed into sidecars.sha256.
SIDECARS = ("host.txt", "host_thp.txt", "commands.txt", "source_identity.txt",
            "diag_order.txt")
BANNER = "fixture, not data"
CONTROL_BANNER = "synthetic control, not data"
# Fixture record keys that are fixture-only metadata (stripped when the
# selftest materializes records as fake judge stdout).
FIXTURE_ONLY_KEYS = ("fixture_banner", "fixture_variant", "fixture_note")

# Provenance of fixture VALUES (docs/perf/P604_DENSE_THP_VMA_DETAIL_RESULTS.md
# cross-table; relabeled/rescaled, not re-measured): per arm, the class-none
# non-THP Rss in KiB for reps 1..5.
FIXTURE_NONE_KIB = {
    "sefer_stack_b": [554216, 558180, 562144, 587696, 613248],
    "p606_u256k_pass": [32400, 32600, 32768, 32900, 33100],
    "p606_u256k_fail": [541000, 542000, 542568, 543000, 544000],
    "p606_p256k_in_band": [555000, 559000, 562144, 570000, 612000],
    "p606_p256k_out_of_band": [395000, 398000, 400000, 402000, 405000],
    "mi": [300, 310, 320, 322, 328],
}


class Fail(Exception):
    """Any validation failure; the tool exits nonzero with this message."""


def need(cond, msg):
    if not cond:
        raise Fail(msg)


# ---------------------------------------------------------------------------
# Journal (the preregistered launch order)
# ---------------------------------------------------------------------------
def order_for(rep):
    """Cyclic rotation by (rep-1) of the frozen 4-arm tuple — delegated to
    the single source of truth (p606_mech_rules.journal_order)."""
    row = [a for a, r in rules.journal_order() if r == rep]
    need(len(row) == len(ARMS), f"journal_order rep {rep} malformed")
    return tuple(row)


def label_for(rep, arm):
    """Slot label passed as WJ_P601_LABEL by the workflow (p606_slot2.yml);
    never `sefer_control`."""
    return f"{LABEL_PREFIX}_{arm}_rep{rep}"


def seed_for(base_seed, rep):
    """Seed for rep k is BASE_SEED + k (p606_slot2.yml)."""
    return int(base_seed) + rep


def diag_order_text():
    """diag_order.txt content EXACTLY as the slot writes it: one line per
    rep, `<rep> <arm> ... <arm>` (cyclic rotation by (rep-1))."""
    return "".join(f"{rep} " + " ".join(order_for(rep)) + "\n"
                   for rep in range(1, DIAG_REPS + 1))


def journal(out=None, base_seed=1000, echo=True):
    """Print the 20-run journal (order + labels + seeds); if `out` is given,
    also write diag_order.txt (byte-identical to the slot's own emission)."""
    lines = []
    for rep in range(1, DIAG_REPS + 1):
        for arm in order_for(rep):
            lines.append(f"{rep} {arm} {label_for(rep, arm)} "
                         f"{seed_for(base_seed, rep)}")
    text = "\n".join(lines) + "\n"
    if echo:
        print(text, end="")
    if out is not None:
        need(os.path.isdir(out), f"journal: not a directory: {out}")
        with open(os.path.join(out, "diag_order.txt"), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(diag_order_text())
    return text


def read_order(out):
    """Parse and verify diag_order.txt against the frozen journal order."""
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


# ---------------------------------------------------------------------------
# Record shape checks (fail-closed, self-contained — no p604 import)
# ---------------------------------------------------------------------------
def check_xtable_shape(xt, where):
    """P604 cross-table shape (§5): sparse cells keyed '<bin>|<class>|<elig>',
    hg-only hg_zero_ah counter, dual-flagged scalar, and BOTH judge oracle
    flags present and literally true."""
    need(isinstance(xt, dict) and xt.get("label") == "live_peak",
         f"{where}: tail_xtable must exist at live_peak")
    cells = xt.get("cells")
    need(isinstance(cells, dict), f"{where}: tail_xtable.cells must be a dict")
    bins = ("lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib")
    for key, c in cells.items():
        parts = key.split("|")
        need(len(parts) == 3 and parts[0] in bins
             and parts[1] in ("hg", "nh", "none")
             and parts[2] in ("0", "1", "unknown"),
             f"{where}: bad cell key {key!r}")
        need(isinstance(c.get("vmas"), int) and c["vmas"] > 0,
             f"{where}: cell {key}: vmas must be a positive int")
        for k in ("rss_kib", "anon_huge_kib"):
            need(isinstance(c.get(k), int) and c[k] >= 0,
                 f"{where}: cell {key}: {k} must be a non-negative int")
        need(c["anon_huge_kib"] <= c["rss_kib"],
             f"{where}: cell {key}: AnonHugePages must not exceed Rss")
        if parts[1] == "hg":
            need(isinstance(c.get("hg_zero_ah"), int) and c["hg_zero_ah"] >= 0,
                 f"{where}: hg cell {key}: hg_zero_ah counter required")
        else:
            need("hg_zero_ah" not in c,
                 f"{where}: non-hg cell {key} must not carry hg_zero_ah")
    need(isinstance(xt.get("dual_flagged_vmas"), int)
         and xt["dual_flagged_vmas"] >= 0,
         f"{where}: tail_xtable.dual_flagged_vmas scalar must be published")
    need("vma_order_valid" in xt and xt["vma_order_valid"] is True,
         f"{where}: tail_xtable.vma_order_valid must be literally true")
    need("oracle_cells_match_bins" in xt and xt["oracle_cells_match_bins"] is True,
         f"{where}: tail_xtable.oracle_cells_match_bins must be literally true")


def check_klist(kl, where):
    """K example list shape: at most 16 examples sorted by non-THP Rss
    (rss_kib - anon_huge_kib) DESCENDING, ties by ascending start; mods are
    % (2<<20) on byte start/size (NOT vacuum %2048 units)."""
    need(isinstance(kl, dict) and kl.get("label") == "live_peak",
         f"{where}: tail_klist must exist at live_peak")
    ex = kl.get("examples")
    need(isinstance(ex, list) and len(ex) <= 16,
         f"{where}: tail_klist.examples must be a list of at most 16 examples")
    prev = None
    for e in ex:
        need(isinstance(e, dict), f"{where}: klist example must be an object")
        for k in ("start", "size", "rss_kib", "anon_huge_kib"):
            need(isinstance(e.get(k), int) and e[k] >= 0,
                 f"{where}: klist example field {k} must be a non-negative int")
        need(e.get("start_mod_2mib") == e["start"] % (2 << 20),
             f"{where}: klist start_mod_2mib must equal start % 2 MiB (bytes)")
        need(e.get("size_mod_2mib") == e["size"] % (2 << 20),
             f"{where}: klist size_mod_2mib must equal size % 2 MiB (bytes)")
        need(e.get("class") in ("hg", "nh", "none"),
             f"{where}: klist example class invalid")
        need(e.get("thp_eligible") in ("0", "1", "unknown"),
             f"{where}: klist example thp_eligible invalid")
        need(isinstance(e.get("prev_is_hg"), bool),
             f"{where}: klist prev_is_hg must be a bool")
        nontp = e["rss_kib"] - e["anon_huge_kib"]
        if prev is not None:
            need(prev[0] > nontp or (prev[0] == nontp and prev[1] <= e["start"]),
                 f"{where}: klist must be sorted by non-THP Rss DESCENDING "
                 "(ties by ascending start)")
        prev = (nontp, e["start"])


# ---------------------------------------------------------------------------
# collect: raw judge stdout -> diag.jsonl + manifest.json (fail-closed)
# ---------------------------------------------------------------------------
def read_identity(out, host_line):
    """Identity block for the collected manifest (commit SHA, feature set,
    host identification, rep count)."""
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
    need(cpu, f"collect: host.txt must carry a non-empty 'cpu=<model>; ' token")
    return {"slot_commit": commit, "features": FEATURES,
            "host": first.split("=", 1)[1].strip(), "cpu": cpu,
            "n_reps": DIAG_REPS}


def collect(out):
    """Normalize raw judge stdout into diag.jsonl + manifest.json.

    Expects per run: diag_large_dense_<arm>_rep<k>.stdout (exactly one JSON
    line) and .status (single integer rc, must be 0), diag_order.txt, the
    raw sidecar files (host.txt / host_thp.txt / commands.txt /
    source_identity.txt). Fails closed on any missing/extra run file, a
    missing sidecar, nonzero rc, schema mismatch, null D6 host THP, malformed
    cross-table cells, a false vma_order_valid flag, or a broken klist sort."""
    need(os.path.isdir(out), f"collect: not a directory: {out}")
    host = open(os.path.join(out, "host.txt"), encoding="utf-8").read().strip()
    need(bool(host), "collect: empty host identity")
    ident = read_identity(out, host)
    expected = read_order(out)
    wanted = {f"diag_{SCENARIO}_{arm}_rep{rep}.stdout" for rep, arm in expected}
    wanted_status = {f"diag_{SCENARIO}_{arm}_rep{rep}.status"
                     for rep, arm in expected}
    found = {n for n in os.listdir(out) if n.endswith(".stdout")}
    need(found == wanted,
         f"collect: output file set mismatch; missing={sorted(wanted - found)} "
         f"extra={sorted(found - wanted)}")
    found_status = {n for n in os.listdir(out) if n.endswith(".status")}
    need(found_status == wanted_status,
         f"collect: status file set mismatch; "
         f"missing={sorted(wanted_status - found_status)} "
         f"extra={sorted(found_status - wanted_status)}")
    for sc in SIDECARS:
        p = os.path.join(out, sc)
        need(os.path.isfile(p) and os.path.getsize(p) > 0,
             f"collect: missing/empty sidecar {sc}")
    rows, manifest_files = [], []
    for rep, arm in expected:
        base = f"diag_{SCENARIO}_{arm}_rep{rep}"
        path = os.path.join(out, base + ".stdout")
        status_path = os.path.join(out, base + ".status")
        status_lines = [l for l in open(status_path, encoding="utf-8")
                        .read().splitlines() if l.strip()]
        need(len(status_lines) == 1,
             f"{status_path}: expected exactly one non-empty line")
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
        for k in ("tail_phase_minflt", "tail_census", "tail_rollup",
                  "tail_host_thp"):
            need(isinstance(rec.get(k), (list, dict)),
                 f"{path}: missing/malformed diagnostic field {k}")
        thp = rec["tail_host_thp"]
        need(isinstance(thp, dict) and isinstance(thp.get("begin"), dict)
             and isinstance(thp.get("end"), dict),
             f"{path}: tail_host_thp begin/end")
        for side in ("begin", "end"):
            need(thp[side].get("enabled") is not None
                 and thp[side].get("defrag") is not None,
                 f"{path}: tail_host_thp.{side} enabled/defrag null (D6)")
        check_xtable_shape(rec.get("tail_xtable"), path)
        check_klist(rec.get("tail_klist"), path)
        rec["rep"], rec["slot_arm"] = rep, arm
        rec["label"], rec["host"] = label_for(rep, arm), host
        rows.append(rec)
        manifest_files.append(
            {"file": base + ".stdout",
             "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
             "status": base + ".status", "rc": rc})
    need(len(rows) == DIAG_REPS * len(ARMS), "collect: wrong record count")
    diag_path = os.path.join(out, "diag.jsonl")
    with open(diag_path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
    manifest = {"slot": "p606s2", "scenario": SCENARIO, "arms": list(ARMS),
                "diag_reps": DIAG_REPS, "series": "diag_only",
                "identity": ident, "records": manifest_files}
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8",
              newline="\n") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    return diag_path


# ---------------------------------------------------------------------------
# pack: flat tar.gz + results manifest.json + sidecars.sha256
# ---------------------------------------------------------------------------
def sha256_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def pack(collected, results_dir, archive_name=ARCHIVE_NAME):
    """Build the flat tar.gz archive + results manifest.json + sidecars.sha256
    in the same schema the P604 digest's verify_archives expects (flat plain
    FILE members: diag.jsonl + per-run diag_*.stdout; archive + per-member
    bytes/sha256; collected identity carried through). sidecars.sha256 lists
    the sha256 of the archive AND of the raw OUT sidecar files."""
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
         "pack: collected manifest.json missing/invalid identity block "
         "(run p606_s2_tools.py collect first)")
    blob = io.BytesIO()
    with tarfile.open(fileobj=blob, mode="w:gz") as tf:
        for n in sorted(members):
            ti = tarfile.TarInfo(n)
            ti.size = len(members[n])
            tf.addfile(ti, io.BytesIO(members[n]))
    ablob = blob.getvalue()
    rd.mkdir(parents=True, exist_ok=True)
    (rd / archive_name).write_bytes(ablob)
    manifest = {"slot": "p606s2", "scenario": SCENARIO,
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
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    # sidecars.sha256: archive hash + raw sidecar hashes (sha256sum format:
    # "<hex>  <name>", names relative to the OUT dir / results dir root).
    lines = [f"{hashlib.sha256(ablob).hexdigest()}  {archive_name}"]
    for sc in SIDECARS:
        sp = d / sc
        if sp.is_file():
            lines.append(f"{hashlib.sha256(sp.read_bytes()).hexdigest()}  {sc}")
    (rd / "sidecars.sha256").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8", newline="\n")
    return manifest


def verify_packed(results_dir, archive_name=ARCHIVE_NAME):
    """Verify a packed results dir fail-closed: manifest shape, archive
    bytes/sha256, member set/bytes/sha256, sidecars.sha256 lines."""
    rd = pathlib.Path(results_dir)
    m = json.loads((rd / "manifest.json").read_text(encoding="utf-8"))
    ablob = (rd / archive_name).read_bytes()
    meta = m["scenarios"][SCENARIO]
    need(len(ablob) == meta["archive_bytes"]
         and hashlib.sha256(ablob).hexdigest() == meta["archive_sha256"],
         "verify_packed: archive bytes/sha256 mismatch vs manifest")
    with tarfile.open(fileobj=io.BytesIO(ablob), mode="r:gz") as tf:
        got = {mi.name: tf.extractfile(mi).read() for mi in tf.getmembers()}
    need(set(got) == set(meta["members"]),
         "verify_packed: archive member set mismatch vs manifest")
    for n, b in got.items():
        desc = meta["members"][n]
        need(len(b) == desc["bytes"]
             and hashlib.sha256(b).hexdigest() == desc["sha256"],
             f"verify_packed: member {n} bytes/sha256 mismatch vs manifest")
    for ln in (rd / "sidecars.sha256").read_text(encoding="utf-8") \
            .splitlines():
        if not ln.strip():
            continue
        h, _, name = ln.partition("  ")
        need(len(h) == 64 and all(ch in "0123456789abcdef" for ch in h),
             f"verify_packed: bad sidecars.sha256 line {ln!r}")
    arc_line = [l for l in (rd / "sidecars.sha256")
                .read_text(encoding="utf-8").splitlines()
                if l.endswith("  " + archive_name)]
    need(arc_line and arc_line[0].split("  ")[0] == meta["archive_sha256"],
         "verify_packed: sidecars.sha256 archive hash mismatch")
    return m, got


# ---------------------------------------------------------------------------
# Fixtures: deterministic relabel of REAL P604 fixture records
# ---------------------------------------------------------------------------
def load_p604_fixture_records():
    """Read the REAL relabeled P604 fixture records (frozen file, read-only)
    to inherit the shared judge record shape with realistic field values."""
    src = os.path.join(HERE, os.pardir, "p604", "fixtures",
                       "p604_from_p404_large_dense.jsonl")
    need(os.path.isfile(src), f"missing real P604 fixture source: {src}")
    recs = {}
    with open(src, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                r = json.loads(ln)
                recs[(r["rep"], r["arm"])] = r
    return recs


def synth_fields(variant, rep, none_kib):
    """Build the arm/variant-specific diagnostic fields at the documented
    P604 cross-table magnitudes (fixture values, NOT observations).

    Cells (KiB): class-none non-THP Rss = none_kib; a ge_16mib hg cell with
    anon_huge_kib == rss_kib (fully huge) sized so the class-none SHARE of
    non-THP Rss lands on the variant's target; tail_census bins are the exact
    per-bin sums of the cells so the §7.1 cell-sum oracle holds by
    construction; the klist is judge-shaped (Rss-descending at non-ascending
    addresses, % 2 MiB byte mods)."""
    hg_nonhuge = 20          # hg cell's non-THP (AnonHugePages==0) part, KiB
    hg_total = {
        "sefer_stack_b": 20, "p606_p256k_in_band": 20,
        "p606_p256k_out_of_band": 20, "mi": 0,
        # pass control: none 32768 at ~5% of non-THP Rss
        "p606_u256k_pass": none_kib * 20 - hg_nonhuge,       # 5% <=> 20x
        # fail control: none at ~100% (hg cell negligible)
        "p606_u256k_fail": 0,
    }[variant]
    cells = {"ge_16mib|none|unknown":
             {"vmas": 1, "rss_kib": none_kib, "anon_huge_kib": 0}}
    if hg_total > 0 or variant in ("sefer_stack_b", "p606_p256k_in_band",
                                   "p606_p256k_out_of_band"):
        cells["ge_16mib|hg|1"] = {"vmas": 1, "rss_kib": hg_total + hg_nonhuge,
                                  "anon_huge_kib": hg_total, "hg_zero_ah": 1}
    bin_rss = sum(c["rss_kib"] for c in cells.values())
    bin_ah = sum(c["anon_huge_kib"] for c in cells.values())
    bin_vmas = sum(c["vmas"] for c in cells.values())
    census_bins = {"ge_16mib": {"mappings": bin_vmas, "rss_kib": bin_rss,
                                "anon_huge_kib": bin_ah}}
    for b in ("lt_2mib", "2_4mib", "4_8mib", "8_16mib"):
        census_bins[b] = {"mappings": 0, "rss_kib": 0, "anon_huge_kib": 0}
    rollup = {"label": "live_peak", "rss_kib": bin_rss, "rss_gap_pct": 0.0}
    # klist: hg example carries MORE non-THP Rss only when hg_nonhuge>0;
    # keep the Rss-DESCENDING convention with non-ascending starts.
    ex = [{"start": 8 * (2 << 20), "size": 20 * (2 << 20),
           "start_mod_2mib": 0, "size_mod_2mib": 0, "class": "none",
           "thp_eligible": "unknown", "rss_kib": none_kib,
           "anon_huge_kib": 0, "prev_is_hg": False}]
    if hg_total > 0 or hg_nonhuge:
        hgrss = hg_total + (hg_nonhuge if hg_total else 0)
        ex.append({"start": 2 * (2 << 20), "size": 4 * (2 << 20),
                   "start_mod_2mib": 0, "size_mod_2mib": 0, "class": "hg",
                   "thp_eligible": "1", "rss_kib": hgrss,
                   "anon_huge_kib": hg_total, "prev_is_hg": True})
    xtable = {"label": "live_peak", "cells": cells, "dual_flagged_vmas": 0,
              "vma_order_valid": True, "oracle_cells_match_bins": True}
    return {"tail_xtable": xtable,
            "tail_klist": {"label": "live_peak", "examples": ex},
            "tail_census": {"label": "live_peak", "bins": census_bins},
            "tail_rollup": rollup}


def build_fixture_records():
    """Deterministically build the fixtures_s2 records: REAL P604 fixture
    record shape (relabel arm/label/rep/seed) + variant-specific diagnostic
    fields at the documented P604 cross-table magnitudes."""
    srcs = load_p604_fixture_records()
    out = []
    for rep in range(1, DIAG_REPS + 1):
        for arm in ARMS:
            if arm == "sefer_stack_b":
                variant, src_arm = "sefer_stack_b", "sefer_stack_b"
            elif arm == "mi":
                variant, src_arm = "mi", "mi"
            elif arm == "p606_u256k":
                # default fixture variant is the pass control; the fail
                # control ships as a separate JSONL (synthetic control).
                variant, src_arm = "p606_u256k_pass", "sefer_stack_b"
            else:  # p606_p256k
                variant, src_arm = "p606_p256k_in_band", "sefer_stack_b"
            row = dict(srcs[(rep, src_arm)])
            row["arm"] = arm
            row["label"] = label_for(rep, arm)
            row["rep"] = rep
            row["seed"] = 1000 + rep
            row["checksum"] = f"s2-{arm}-{rep}"
            none_kib = FIXTURE_NONE_KIB[variant][rep - 1]
            row.update(synth_fields(variant, rep, none_kib))
            banner = CONTROL_BANNER if arm in ("p606_u256k", "p606_p256k") \
                else BANNER
            row["fixture_banner"] = banner
            row["fixture_variant"] = variant
            row["fixture_note"] = (f"{banner}; class-none median target "
                                   f"{FIXTURE_NONE_KIB[variant][2]} KiB")
            out.append(row)
        # The two extra SYNTHETIC control variants (u256k fail, p256k
        # out-of-band) ship as separate JSONL files for digest-side
        # classification checks; they reuse the base record shape.
        for variant in ("p606_u256k_fail", "p606_p256k_out_of_band"):
            row = dict(srcs[(rep, "sefer_stack_b")])
            row["arm"] = "p606_u256k" if variant == "p606_u256k_fail" \
                else "p606_p256k"
            row["label"] = label_for(rep, row["arm"])
            row["rep"] = rep
            row["seed"] = 1000 + rep
            row["checksum"] = f"s2-{variant}-{rep}"
            none_kib = FIXTURE_NONE_KIB[variant][rep - 1]
            row.update(synth_fields(variant, rep, none_kib))
            row["fixture_banner"] = CONTROL_BANNER
            row["fixture_variant"] = variant
            row["fixture_note"] = (f"{CONTROL_BANNER}; class-none median "
                                   f"target {FIXTURE_NONE_KIB[variant][2]} KiB")
            out.append(row)
    return out


def variant_records(records, variant):
    return [r for r in records if r["fixture_variant"] == variant]


FIXTURE_FILES = {
    # one JSONL per run form; the p606_u256k / p606_p256k run forms each ship
    # TWO variants (synthetic controls), clearly marked in fixture_variant.
    "p606s2_fixture_sefer_stack_b.jsonl": "sefer_stack_b",
    "p606s2_fixture_p606_u256k_pass.jsonl": "p606_u256k_pass",
    "p606s2_fixture_p606_u256k_fail.jsonl": "p606_u256k_fail",
    "p606s2_fixture_p606_p256k_in_band.jsonl": "p606_p256k_in_band",
    "p606s2_fixture_p606_p256k_out_of_band.jsonl": "p606_p256k_out_of_band",
    "p606s2_fixture_mi.jsonl": "mi",
}


def fixtures_text(records):
    lines = []
    for fname, variant in sorted(FIXTURE_FILES.items()):
        for r in variant_records(records, variant):
            r = dict(r)
            r["fixture_file"] = fname
            lines.append(json.dumps(r, separators=(",", ":")))
    return "\n".join(lines) + "\n"


def emit_fixtures():
    """(Re)write the fixture JSONL files + a machine-readable index."""
    records = build_fixture_records()
    os.makedirs(FIXTURES_DIR, exist_ok=True)
    index = {"banner": BANNER, "control_banner": CONTROL_BANNER,
             "schema": "fixtures_s2/README.md",
             "arms": list(ARMS), "reps": DIAG_REPS,
             "none_kib": FIXTURE_NONE_KIB,
             "files": FIXTURE_FILES,
             "fixture_only_keys": list(FIXTURE_ONLY_KEYS)}
    for fname, variant in sorted(FIXTURE_FILES.items()):
        recs = variant_records(records, variant)
        with open(os.path.join(FIXTURES_DIR, fname), "w", encoding="utf-8",
                  newline="\n") as f:
            for r in recs:
                r = dict(r)
                r["fixture_file"] = fname
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
    with open(os.path.join(FIXTURES_DIR, "fixtures_index.json"), "w",
              encoding="utf-8", newline="\n") as f:
        json.dump(index, f, indent=2, sort_keys=True)
        f.write("\n")
    print(f"emitted {len(records)} fixture records into fixtures_s2/ "
          f"({BANNER} / {CONTROL_BANNER})")


def load_fixtures():
    """Load all fixture JSONL files; returns the ordered record list."""
    recs = []
    for fname in sorted(FIXTURE_FILES):
        path = os.path.join(FIXTURES_DIR, fname)
        with open(path, encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    recs.append(json.loads(ln))
    return recs


def copy_smaps_example():
    """Write fixtures_s2/smaps_example.txt mirroring the frozen REAL-FORMAT
    p604 fixture example (read-only reuse of the committed bytes)."""
    src = os.path.join(HERE, os.pardir, "p604", "fixtures",
                       "smaps_example.txt")
    with open(src, "rb") as f:
        blob = f.read()
    with open(os.path.join(FIXTURES_DIR, "smaps_example.txt"), "wb") as f:
        f.write(blob)


# ---------------------------------------------------------------------------
# Selftest (fail-closed round-trip + negatives)
# ---------------------------------------------------------------------------
def _write_fake_out(root, records, order_rows):
    """Materialize a fake slot OUT dir from the fixture records."""
    os.makedirs(root, exist_ok=True)
    by = {}
    for r in records:
        core = {k: v for k, v in r.items()
                if k not in FIXTURE_ONLY_KEYS
                and k not in ("fixture_file", "label", "rep", "slot_arm",
                              "host")}
        by[r["fixture_variant"]] = core
    variant_of = {"sefer_stack_b": "sefer_stack_b", "mi": "mi",
                  "p606_u256k": "p606_u256k_pass",
                  "p606_p256k": "p606_p256k_in_band"}
    for rep, arm in order_rows:
        rec = dict(by[variant_of[arm]])
        rec["arm"], rec["seed"] = arm, 1000 + rep
        base = os.path.join(root, f"diag_{SCENARIO}_{arm}_rep{rep}")
        with open(base + ".stdout", "w", encoding="utf-8", newline="\n") as f:
            f.write("RESULT fake_judge=true\n"
                    + json.dumps(rec, separators=(",", ":")) + "\n")
        with open(base + ".status", "w", encoding="utf-8", newline="\n") as f:
            f.write("0\n")
    open(os.path.join(root, "host.txt"), "w", encoding="utf-8",
         newline="\n").write("host=synthetic-host; cpu=fake; kernel=fake\n")
    open(os.path.join(root, "host_thp.txt"), "w", encoding="utf-8",
         newline="\n").write("THP enabled: [always] madvise never\n")
    open(os.path.join(root, "commands.txt"), "w", encoding="utf-8",
         newline="\n").write("cargo build --release (fixture)\n")
    open(os.path.join(root, "source_identity.txt"), "w", encoding="utf-8",
         newline="\n").write("slot_commit=synthetic-commit\ntree=synthetic-tree\n")
    with open(os.path.join(root, "diag_order.txt"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write(diag_order_text())
    return root


def selftest():
    # (0) journal oracle: rotation equals the frozen journal_order() and the
    #     yml's documented rotation; labels + seeds correct.
    need(order_for(1) == tuple(ARMS), "journal rep1 = frozen arm order")
    for r in range(1, DIAG_REPS + 1):
        want = ARMS[((r - 1) % len(ARMS)):] + ARMS[:((r - 1) % len(ARMS))]
        need(order_for(r) == want, f"cyclic rotation at rep {r}")
        need(order_for(r) == tuple(a for a, rr in rules.journal_order()
                                   if rr == r),
             f"journal matches p606_mech_rules.journal_order at rep {r}")
        need(sorted(order_for(r)) == sorted(ARMS), f"permutation at rep {r}")
    need(all(label_for(r, a) == f"p606s2_{a}_rep{r}"
             for r in range(1, 6) for a in ARMS), "label form p606s2_*")
    need(seed_for(777, 3) == 780, "seed = BASE_SEED + rep")
    order_rows = [(rep, arm) for rep in range(1, DIAG_REPS + 1)
                  for arm in order_for(rep)]
    need(len(order_rows) == 20, "20 runs")
    print(f"PASS journal: 20 runs, labels p606s2_<arm>_rep<k>, seeds "
          f"BASE_SEED+k, rotation == p606_mech_rules.journal_order() and "
          f"== p606_slot2.yml diag_order.txt")

    # (1) fixtures: committed bytes == fresh deterministic rebuild.
    records = load_fixtures()
    fresh = fixtures_text(build_fixture_records())
    committed = ""
    for fname in sorted(FIXTURE_FILES):
        with open(os.path.join(FIXTURES_DIR, fname), encoding="utf-8") as f:
            committed += "".join(
                json.dumps({**json.loads(l), "fixture_file": fname},
                           separators=(",", ":")) + "\n" for l in f
                if l.strip())
    need(committed == fresh, "committed fixtures differ from fresh rebuild")
    banners = {r.get("fixture_banner") for r in records}
    need(banners <= {BANNER, CONTROL_BANNER}, "fixture banners present")
    base_none = sorted(FIXTURE_NONE_KIB["sefer_stack_b"])
    need(base_none[0] == 554216 and base_none[-1] == 613248
         and base_none[2] == 562144,
         "base magnitudes ~ P604 cross-table (median 562144, 554216-613248)")
    need(len(records) == 6 * DIAG_REPS, "6 variant files x 5 reps = 30 recs")
    print("PASS fixtures: byte-identical to fresh relabel/rescale, banners "
          "'fixture, not data' / 'synthetic control, not data', base "
          "class-none median 562144 KiB span 554216-613248 KiB")

    with tempfile.TemporaryDirectory(prefix="p606s2-selftest-") as td:
        # (2) collect round-trip on a fake OUT dir built from fixtures_s2.
        out = _write_fake_out(os.path.join(td, "run"), records, order_rows)
        jtext = journal(out, echo=False)   # rewrites diag_order.txt identically
        need(os.path.isfile(os.path.join(out, "diag_order.txt")),
             "journal wrote diag_order.txt")
        diag_path = collect(out)
        rows = [json.loads(l) for l in open(diag_path, encoding="utf-8")
                if l.strip()]
        need(len(rows) == 20, "collect record count == 20")
        need([r["slot_arm"] for r in rows] == [a for _, a in order_rows],
             "collect preserves journal order")
        need(all(r["label"] == label_for(r["rep"], r["slot_arm"])
                 for r in rows), "collect label injection")
        manifest = json.load(open(os.path.join(out, "manifest.json"),
                                  encoding="utf-8"))
        need(len(manifest["records"]) == 20, "manifest record count")
        mi = manifest["identity"]
        need(mi["slot_commit"] == "synthetic-commit"
             and mi["host"] == "synthetic-host" and mi["cpu"] == "fake"
             and mi["features"] == FEATURES and mi["n_reps"] == DIAG_REPS,
             f"collect identity block wrong: {mi}")
        print("PASS collect round-trip on fixtures_s2 (20 records, labels "
              "p606s2_*, identity carried)")

        # (3) pack round-trip: tar.gz + manifest.json + sidecars.sha256,
        #     re-verified against the manifest (sha256 of tar and members).
        results = os.path.join(td, "results")
        packed = pack(out, results)
        m2, members2 = verify_packed(results)
        need(m2["identity"]["slot_commit"] == "synthetic-commit",
             "packed manifest carries identity")
        sc = m2["scenarios"][SCENARIO]
        need(sc["member_count"] == 21 and set(members2) ==
             {"diag.jsonl"} | {f"diag_{SCENARIO}_{a}_rep{r}.stdout"
                               for r in range(1, 6) for a in ARMS},
             "pack member set = diag.jsonl + 20 stdout files")
        need(hashlib.sha256((pathlib.Path(results) / ARCHIVE_NAME)
                            .read_bytes()).hexdigest()
             == sc["archive_sha256"], "archive sha256 stable")
        print("PASS pack: archive+manifest+sidecars.sha256 built and "
              "re-verified (21 members, archive/member sha256s match)")

        # (4) negatives — each must fail closed.
        def expect_fail(mutate, what):
            bad = os.path.join(td, "bad_" + what.replace(" ", "_"))
            _write_fake_out(bad, records, order_rows)
            mutate(bad)
            try:
                collect(bad)
            except (Fail, OSError, ValueError):
                return
            raise Fail("negative accepted: " + what)

        def drop_file(root):
            os.remove(os.path.join(root,
                                   f"diag_{SCENARIO}_mi_rep1.stdout"))

        expect_fail(drop_file, "missing run file")

        def extra_stdout(root):
            open(os.path.join(root, f"diag_{SCENARIO}_bogus_rep1.stdout"),
                 "w").write("{}\n")

        expect_fail(extra_stdout, "extra unexpected member")

        def corrupt_bytes(root):
            p = os.path.join(root, f"diag_{SCENARIO}_mi_rep2.stdout")
            b = bytearray(open(p, "rb").read())
            b[len(b) // 2] ^= 0xFF
            open(p, "wb").write(bytes(b))

        expect_fail(corrupt_bytes, "corrupted stdout bytes")

        def swap_order(root):
            with open(os.path.join(root, "diag_order.txt"), "w",
                      encoding="utf-8", newline="\n") as f:
                f.write(f"1 {' '.join(reversed(ARMS))}\n"
                        + diag_order_text().split("\n", 1)[1])

        expect_fail(swap_order, "swapped journal order")

        def drop_sidecar(root):
            os.remove(os.path.join(root, "host_thp.txt"))

        expect_fail(drop_sidecar, "missing sidecar host_thp.txt")
        print("PASS collect negatives: missing run file / extra unexpected "
              "member / corrupted bytes / swapped journal order / missing "
              "sidecar all fail closed")

        def expect_pack_fail(mutate, what):
            import shutil
            bad = pathlib.Path(td) / ("badpack_" + what.replace(" ", "_"))
            shutil.copytree(results, bad)
            mutate(bad)
            try:
                verify_packed(bad)
            except (Fail, OSError, ValueError, KeyError, tarfile.TarError):
                return
            raise Fail("pack negative accepted: " + what)

        expect_pack_fail(lambda rd: (rd / ARCHIVE_NAME)
                         .write_bytes(b"garbage"), "corrupted archive")
        expect_pack_fail(lambda rd: json.dump(
            {**json.loads((rd / "manifest.json").read_text(encoding="utf-8")),
             "scenarios": {SCENARIO: {"archive_sha256": "0" * 64}}},
            (rd / "manifest.json").open("w")), "corrupted manifest sha256")
        print("PASS pack negatives: corrupted archive bytes / corrupted "
              "manifest sha256 fail closed")
    print(f"p606_s2_tools selftest: OK ({len(ARMS)} arms x {DIAG_REPS} reps = "
          f"20 runs, diag-only; journal+collect+pack+fixtures+negatives pass; "
          f"{BANNER})")


def main(argv):
    if "--selftest" in argv:
        selftest()
        return 0
    if "--emit-fixtures" in argv:
        emit_fixtures()
        copy_smaps_example()
        return 0
    parser = argparse.ArgumentParser(description="P606 slot-2 tooling")
    sub = parser.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("journal", help="emit the fixed 20-run journal")
    j.add_argument("--out", default=None)
    j.add_argument("--base-seed", default="1000")
    c = sub.add_parser("collect",
                       help="normalize judge stdout into diag.jsonl + manifest.json")
    c.add_argument("out")
    p = sub.add_parser("pack",
                       help="build tar.gz + manifest.json + sidecars.sha256")
    p.add_argument("out")
    p.add_argument("--results", default=RESULTS_DIR)
    args = parser.parse_args(argv)
    if args.cmd == "journal":
        journal(args.out, args.base_seed)
        return 0
    if args.cmd == "collect":
        print(collect(args.out))
        return 0
    if args.cmd == "pack":
        m = pack(args.out, args.results)
        print(f"packed {m['scenarios'][SCENARIO]['archive']} "
              f"({m['scenarios'][SCENARIO]['member_count']} members)")
        return 0
    raise Fail(f"unknown command: {args.cmd}")


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Fail as e:
        print(f"p606_s2_tools: FAIL: {e}", file=sys.stderr)
        sys.exit(1)
