#!/usr/bin/env python3
"""P624 results report supplement (GENERATED:P624R blocks).

A small wrapper around the existing digest docs/perf/p624/p624_results_digest.py.
It loads the digest module (unmodified), re-uses its analyze_results() package
loader, and emits EXTRA generated blocks tagged GENERATED:P624R:<name> (the
existing digest only knows tag P624 and ignores these). The supplement never
writes the P624 blocks and never modifies any file except the --report target
markers it owns.

Modes (argparse):
  --build    replace the GENERATED:P624R:* blocks in the existing report
             (all 8 markers must already be present; no stale blocks).
  --check    recompute every P624R block in memory and compare exactly; also
             fail closed on CR bytes, formatting literals, real host leakage,
             digest prose needles inside P624R bodies and prose-constant count
             drift on the report with BOTH block tags stripped.
  --selftest in-memory marker round-trip and mutation detection only.

Standard library only; no cargo, no measurement, no network. Run with
`python -B -I -X utf8 docs/perf/p624/p624_results_report.py`.
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


DIGEST = _load("p624_results_digest", HERE / "p624_results_digest.py")
CORE = DIGEST.CORE
STRATA = DIGEST.STRATA
PACK = DIGEST.PACK
HYGIENE = DIGEST.HYGIENE
ANALYSIS = _load("p624_slot_analysis", HERE / "p624_slot_analysis.py")
ORDER_AUDIT = _load("p624_order_audit", HERE / "p624_order_audit.py")

Fail = CORE.Fail
fail = CORE.fail

BLOCK_TAG = "P624R"
BLOCK_NAMES = (
    "dispatches", "hosts", "o5r", "storage", "freq", "anchors", "dtriggers",
    "job_r",
)
PILOT1_VOID_RUN_ID = 50802616891
PILOT1_FIX_PR = 648
DEFAULT_RESULTS = HERE / "results"


def yn(flag):
    return "yes" if flag else "no"


def share(k, total):
    if total <= 0:
        fail("share denominator is %d" % total)
    return "%d/%d = %.1f%%" % (k, total, 100.0 * k / total)


def _mtask(t):
    return t.get("manifest", {})


def _mt(t, key):
    v = _mtask(t).get(key, "")
    return "" if v is None else str(v)


def _first_valid(ordered, cls, side):
    for t in ordered:
        if t.get("status") == "VALID" and t.get("class_key") == cls \
                and t.get("side") == side:
            return t
    return None


def _anchor_fmt(point_lo_hi_ok):
    point, lo, hi, ok = point_lo_hi_ok
    return "%.4f [%.4f; %.4f] -> %s window 0.98..1.02" % (
        point, lo, hi, "inside" if ok else "outside")


# --------------------------------------------------------------- block bodies
def _dispatches_block(info):
    tasks = STRATA.order_tasks(info["tasks"])
    run_ids = sorted({int(t["run_id"]) for t in tasks})
    valid = sum(1 for t in tasks if t.get("status") == "VALID")
    total = len(tasks)
    lines = [
        "### P624 dispatches and void pilot (GENERATED; unique run_id values "
        "from manifest tasks in numeric order; pilot 1 is NOT data)",
        "",
        "- dispatches: %d unique run_id; run_ids: %s; tasks=%d (valid=%d, "
        "void=%d)"
        % (len(run_ids), ", ".join(str(r) for r in run_ids), total, valid,
           total - valid),
        "- void pilot 1: run %d — VOID, not data, no archive in this package; "
        "both jobs failed at Normalize collect (O5r machine.txt missing a CPU "
        "model field); fixed by workflow PR %d; no letter"
        % (PILOT1_VOID_RUN_ID, PILOT1_FIX_PR),
    ]
    return "\n".join(lines)


def _hosts_block(info):
    tasks = STRATA.order_tasks(info["tasks"])
    lines = [
        "### P624 host passports (GENERATED; parsed from each task's "
        "machine.txt fields in the manifest; runner hostnames are masked by "
        "the packer; the real host string stays only inside archive host.txt "
        "members)",
        "",
    ]
    for t in tasks:
        mt = _mtask(t)
        masked = mt.get("host") == PACK.HOST_MARKER
        lines.append(
            "- %s (%s/%s, run %s): class=%s; cpu_model=%s; vCPUs=%s; "
            "MemTotal=%s; kernel=%s; THP enabled=%s; THP defrag=%s; "
            "microcode=%s; NUMA=%s; runner_image=%s; host masked=%s"
            % (t["task_id"], t["side"], _mt(t, "job"), t["run_id"],
               _mt(t, "class_key"), _mt(t, "cpu_model"), _mt(t, "cpu_vcpus"),
               _mt(t, "memtotal"), _mt(t, "kernel"), _mt(t, "thp_enabled"),
               _mt(t, "thp_defrag"), _mt(t, "cpu_microcode"), _mt(t, "numa"),
               _mt(t, "runner_image"), yn(masked)))
    return "\n".join(lines)


def _o5r_block(info):
    tasks = STRATA.order_tasks(info["tasks"])
    parsed = sum(1 for t in tasks if t.get("class_key") is not None)
    lines = [
        "### P624 O5r per-task CPU class recording (GENERATED; machine.txt "
        "present and class parsed via the frozen normalization for every "
        "task; class is the normalized CPU model)",
        "",
        "- O5r class parsed: %d/%d tasks" % (parsed, len(tasks)),
    ]
    for t in tasks:
        lines.append(
            "- %s (%s/%s, run %s): class_key=%s; machine.txt class parsed=%s; "
            "task status=%s"
            % (t["task_id"], t["side"], _mt(t, "job"), t["run_id"],
               t.get("class_key") or "", yn(t.get("class_key") is not None),
               t.get("status", "VOID")))
    return "\n".join(lines)


def _storage_block(info, results_dir):
    man = info["manifest"]
    archives = man["archives"]
    results = pathlib.Path(results_dir)
    manifest_path = results / PACK.MANIFEST_NAME
    if not manifest_path.is_file():
        fail("manifest file not found: %s" % PACK.MANIFEST_NAME)
    manifest_bytes = manifest_path.stat().st_size
    dispatches = len({t["run_id"] for t in man["tasks"]})
    if dispatches <= 0:
        fail("manifest has no dispatches")
    names = sorted(archives)
    comp = [(results / n).stat().st_size for n in names]
    comp_total = sum(comp)
    tier1_members = sum(archives[n]["tier1_members"] for n in names)
    tier1_bytes = sum(archives[n]["tier1_bytes"] for n in names)
    tier2_members = sum(archives[n]["tier2_members"] for n in names)
    tier2_bytes = sum(archives[n]["tier2_bytes"] for n in names)
    data_members = sum(archives[n]["data_member_count"] for n in names)
    member_count = sum(archives[n]["member_count"] for n in names)
    uncompressed = sum(archives[n]["uncompressed_bytes"] for n in names)
    raw = {}
    for n in names:
        a = archives[n]
        if a["max_member"] != "raw.jsonl" or a["tier2_members"] != 1 \
                or a["tier2_bytes"] != a["max_member_uncompressed_bytes"]:
            fail("archive %s tier2 bookkeeping is not a single raw.jsonl" % n)
        raw[n] = a["tier2_bytes"]
    raw_vals = sorted(raw.values())
    raw_min, raw_max, raw_sum = raw_vals[0], raw_vals[-1], sum(raw_vals)
    raw_ok = all(v < PACK.MAX_UNCOMPRESSED for v in raw_vals)
    if not raw_ok:
        fail("a raw.jsonl member reaches or exceeds the 2 MiB tier bound")
    max_arc = max(names, key=lambda n: archives[n]["max_member_uncompressed_bytes"])
    per_dispatch_ok = manifest_bytes < PACK.MANIFEST_DISPATCH_LIMIT * dispatches
    total_ok = manifest_bytes < PACK.MAX_UNCOMPRESSED
    if not per_dispatch_ok or not total_ok:
        fail("manifest size bound violated")
    total_all = comp_total + manifest_bytes
    lines = [
        "### P624 storage policy and sizes (GENERATED; per-file uncompressed "
        "size from the manifest; archive and manifest bytes from the "
        "committed package files)",
        "",
        "- per-file policy (uncompressed size decides the tier): tier 1 "
        "< %d B verbatim; tier 2 %d..%d B gzip-compressed; a file > %d B is "
        "excluded from archives and committed with an excerpt <= %d B; "
        "oversize_excluded entries=%d"
        % (PACK.TIER2_FLOOR, PACK.TIER2_FLOOR, PACK.MAX_UNCOMPRESSED,
           PACK.MAX_UNCOMPRESSED, PACK.EXCERPT_LIMIT,
           len(man["oversize_excluded"])),
        "- task raw.jsonl: count=%d; min=%d B; max=%d B; all < %d B (2 MiB): "
        "%s; sum=%d B; largest member=%s (%d B) in %s"
        % (len(raw_vals), raw_min, raw_max, PACK.MAX_UNCOMPRESSED, yn(raw_ok),
           raw_sum, archives[max_arc]["max_member"],
           archives[max_arc]["max_member_uncompressed_bytes"], max_arc),
        "- tiers (data members only): tier1_members=%d tier1_bytes=%d; "
        "tier2_members=%d tier2_bytes=%d; generated members.sha256=%d "
        "excluded from tier counts/bytes; data_member_count=%d; "
        "member_count=%d incl. members.sha256; uncompressed_bytes(data)=%d"
        % (tier1_members, tier1_bytes, tier2_members, tier2_bytes,
           len(names), data_members, member_count, uncompressed),
        "- manifest: bytes=%d; unique dispatches=%d; bytes per dispatch=%.1f; "
        "per-dispatch budget < %d B per dispatch: %s (strict: bytes < limit * "
        "dispatches); total budget < %d B: %s (strict)"
        % (manifest_bytes, dispatches, manifest_bytes / dispatches,
           PACK.MANIFEST_DISPATCH_LIMIT, yn(per_dispatch_ok),
           PACK.MAX_UNCOMPRESSED, yn(total_ok)),
        "- added archives: count=%d; compressed bytes=%d = %.6f MB (decimal) "
        "= %.6f MiB (binary); per-archive compressed min=%d B max=%d B; "
        "manifest bytes=%d; archives+manifest total=%d B = %.6f MB (decimal)"
        % (len(names), comp_total, comp_total / 1e6, comp_total / 1048576,
           min(comp), max(comp), manifest_bytes, total_all,
           total_all / 1e6),
        "- retention: GitHub Actions artifacts live <= 90 days and are not a "
        "persistent medium; committed archives, manifest, digest report/CSV "
        "and plan are the durable record; P613/P617/P619 archives are not "
        "redone",
    ]
    return "\n".join(lines)


def _freq_block(info):
    man = info["manifest"]
    tasks = info["tasks"]
    campaign = {}
    for t in tasks:
        cls = t.get("class_key")
        if cls is not None:
            campaign[cls] = campaign.get(cls, 0) + 1
    audit = ORDER_AUDIT.build_audit()
    prev = audit["cpu_counts"]
    prev_total = audit["cpu_total"]
    camp_total = len(tasks)
    order = list(CORE.TARGET_CLASSES)
    order += sorted(k for k in set(campaign) | set(prev)
                    if k not in order)
    lines = [
        "### P624 class frequencies vs the previous archived 21-task table "
        "(GENERATED; campaign counts from manifest tasks; previous counts "
        "recomputed from committed P609/P615/P617 archives by "
        "p624_order_audit.build_audit)",
        "",
        "| class | campaign tasks | campaign share | previous tasks | "
        "previous share | campaign minus previous |",
        "|---|---:|---|---:|---|---:|",
    ]
    c_total = camp_total
    p_total = prev_total
    c_sum = p_sum = 0
    for cls in order:
        c = campaign.get(cls, 0)
        p = prev.get(cls, 0)
        c_sum += c
        p_sum += p
        lines.append(
            "| %s | %s | %s | %s | %s | %+d |"
            % (cls, c, share(c, c_total), p, share(p, p_total), c - p))
    lines.append(
        "| total | %s | %s | %s | %s | %+d |"
        % (c_sum, share(c_sum, c_total), p_sum, share(p_sum, p_total),
           c_sum - p_sum))
    return "\n".join(lines)


def _anchors_block(info):
    ordered = STRATA.order_tasks(info["tasks"])
    lines = [
        "### P624 control anchors per class and job (GENERATED; primary "
        "valid task per class on each side in chronological order; window "
        "0.98..1.02; repeats never replace primary)",
        "",
    ]
    for row in info["rows"]:
        cls = row["class_key"]
        pw = _first_valid(ordered, cls, "W")
        pr = _first_valid(ordered, cls, "R")
        w_rep = max(0, row["w_valid"] - 1) if pw is not None else 0
        r_rep = max(0, row["r_valid"] - 1) if pr is not None else 0
        if pw is not None:
            w_fmt = _anchor_fmt(ANALYSIS.control_anchor(pw["by"], CORE.REPS))
        else:
            w_fmt = "n/a"
        if pr is not None:
            r_fmt = _anchor_fmt(ANALYSIS.control_anchor(pr["by"], CORE.REPS))
        else:
            r_fmt = "n/a"
        status = ("letter=" + row["letter"]) if row["letter"] else row["status"]
        line = (
            "- %s: seen=%d valid=%d (W=%d, R=%d); primary_w=%s; W anchor %s; "
            "W repeats=%d; primary_r=%s; R anchor %s; R repeats=%d; "
            "status=%s"
            % (cls, row["seen_tasks"], row["valid_tasks"], row["w_valid"],
               row["r_valid"], pw["task_id"] if pw else "none", w_fmt, w_rep,
               pr["task_id"] if pr else "none", r_fmt, r_rep, status))
        if pw is not None:
            _, _, _, ok = ANALYSIS.control_anchor(pw["by"], CORE.REPS)
            if not ok and w_rep < 2:
                line += ("; note: fewer than two valid Job W repeats "
                         "(repeat allowance unexhausted)")
        lines.append(line)
    return "\n".join(lines)


def _dtriggers_block(info):
    ordered = STRATA.order_tasks(info["tasks"])
    lines = [
        "### P624 D triggers per class (GENERATED; D evaluated first on the "
        "class primary Job W task; D(ii) active only in class %s and "
        "descriptive-only elsewhere; window 0.98..1.02; thresholds 0.90 and "
        "1.10 from frozen constants)" % CORE.P609_WARM_CLASS,
        "",
    ]
    for row in info["rows"]:
        cls = row["class_key"]
        pw = _first_valid(ordered, cls, "W")
        status = ("letter=" + row["letter"]) if row["letter"] else row["status"]
        if pw is None:
            lines.append(
                "- %s: primary_w=none; D triggers n/a (no valid Job W task); "
                "status=%s" % (cls, status))
            continue
        ev = ANALYSIS.d_evaluation(pw["by"], CORE.REPS, cls)
        v = ev["values"]
        obs_ii = ev["d_ii_observed"]
        active = cls == CORE.P609_WARM_CLASS
        i_fires = v["hs_hi"] > CORE.WIN_UPPER
        iii_fires = v["sm_hi"] <= CORE.GAP_UPPER
        iv_outside = not v["ctrl_ok"]
        if active:
            ii_trig = yn(bool(ev["flags"][1])) if row["letter"] else "not applied"
        else:
            ii_trig = "descriptive-only/not a trigger" if row["letter"] \
                else "not applied"
        lines.append(
            "- %s: (i) sefer_hpbmin1/sefer upper=%.4f vs 0.90 (>? %s); "
            "(ii) sefer_hpbmin1/mi upper=%.4f vs 1.10 (observed<=? %s; "
            "scope=%s; trigger=%s); (iii) sefer/mi upper=%.4f vs 1.10 (<=? "
            "%s); (iv) anchor %.4f [%.4f; %.4f] vs window 0.98..1.02 "
            "(outside? %s); %s; %s"
            % (cls, v["hs_hi"], yn(i_fires), v["hm_hi"], yn(obs_ii),
               "active" if active else "descriptive-only", ii_trig,
               v["sm_hi"], yn(iii_fires), v["ctrl_point"], v["ctrl_lo"],
               v["ctrl_hi"], yn(iv_outside),
               "applied_flags=(i=%s, ii=%s, iii=%s, iv=%s)"
               % tuple(yn(f) for f in ev["flags"])
               if row["letter"] else "flags=not applied (no letter)",
               "letter=%s; D cause=(%s)"
               % (row["letter"], ",".join(
                   lab for lab, f in zip(("i", "ii", "iii", "iv"), ev["flags"])
                   if f) or "none")
               if row["letter"]
               else "no letter (status=%s); D flags not applied" % row["status"]))
    return "\n".join(lines)


def _job_r_block(info):
    ordered = STRATA.order_tasks(info["tasks"])
    lines = [
        "### P624 Job R split and adequacy per class (GENERATED; primary "
        "Job R task of each class; adequacy gate every arm median "
        "repeated-window wall >= 100 ms AND bootstrap CI width <= 0.20; "
        "residual sefer_hpbmin1/mi upper > 1.10; split S point/interval; "
        "classes with no letter are listed descriptively as not evaluated)",
        "",
    ]
    for row in info["rows"]:
        cls = row["class_key"]
        if row["letter"] is None:
            lines.append(
                "- %s: status=%s; no letter -> Job R gate/split not applied"
                % (cls, row["status"]))
            continue
        pw = _first_valid(ordered, cls, "W")
        pr = _first_valid(ordered, cls, "R")
        if pw is None or pr is None:
            fail("class %s has a letter but no valid primary W/R task" % cls)
        split = ANALYSIS.split_share_ci(
            ANALYSIS.split_share_pairs(pr["by"], CORE.REPS))
        point, lo, hi, ok, why = split
        wall_ok, width_ok, meds, width, _w = ANALYSIS.adequacy_gate(
            pr["by"], CORE.REPS, split)
        shape_ok, _s = ANALYSIS.regime_shape_gate(pw["by"], pr["by"], CORE.REPS)
        hm = CORE.ratio_ci(pr["by"], CORE.REPS, "sefer_hpbmin1", "mi",
                           ORDER_AUDIT.tcrit_975(CORE.REPS - 1))
        res_ok = hm[2] > CORE.GAP_UPPER
        r_point, r_lo, r_hi, r_inside = ANALYSIS.control_anchor(
            pr["by"], CORE.REPS)
        if ok:
            split_text = "%.4f [%.4f; %.4f]" % (point, lo, hi)
            width_text = "%.4f" % width
        else:
            split_text = "not computable (%s)" % why
            width_text = "n/a"
        min_wall = min(meds.values()) / 1e6
        lines.append(
            "- %s: primary_r=%s; R anchor %.4f [%.4f; %.4f] -> %s window "
            "0.98..1.02; split S %s; adequacy min arm median wall=%.1f ms "
            "(>=100 ms? %s); CI width=%s (<=0.20? %s); regime-shape=%s; "
            "residual sefer_hpbmin1/mi upper=%.4f (>1.10? %s); arm medians "
            "ms: sefer=%.1f, sefer_control=%.1f, sefer_rmmin1=%.1f, "
            "sefer_hpbmin1=%.1f, mi=%.1f; prereqs=(anchor=%s, wall=%s, "
            "width=%s, shape=%s, residual=%s); s_state=%s; letter=%s"
            % (cls, pr["task_id"], r_point, r_lo, r_hi,
               "inside" if r_inside else "outside", split_text, min_wall,
               yn(wall_ok), width_text, yn(width_ok), yn(shape_ok), hm[2],
               yn(res_ok),
               meds["sefer"] / 1e6, meds["sefer_control"] / 1e6,
               meds["sefer_rmmin1"] / 1e6, meds["sefer_hpbmin1"] / 1e6,
               meds["mi"] / 1e6, yn(r_inside), yn(wall_ok), yn(width_ok),
               yn(shape_ok), yn(res_ok), row["s_state"], row["letter"]))
    return "\n".join(lines)


def generated_blocks(info, results_dir):
    bodies = {
        "dispatches": _dispatches_block(info),
        "hosts": _hosts_block(info),
        "o5r": _o5r_block(info),
        "storage": _storage_block(info, results_dir),
        "freq": _freq_block(info),
        "anchors": _anchors_block(info),
        "dtriggers": _dtriggers_block(info),
        "job_r": _job_r_block(info),
    }
    return [(name, bodies[name].rstrip("\n")) for name in BLOCK_NAMES]


# --------------------------------------------------------------------- CLI
def _strip_both(text):
    text = DIGEST.strip_generated_blocks(text, "P624")
    return DIGEST.strip_generated_blocks(text, BLOCK_TAG)


def check_report(info, blocks, report_path):
    p = pathlib.Path(report_path)
    if not p.is_file():
        fail("report not found: %s" % report_path)
    raw = p.read_bytes()
    if b"\r" in raw:
        fail("CR byte in report %s" % p.name)
    text = raw.decode("utf-8")
    HYGIENE.require_report_blocks(text, BLOCK_TAG, dict(blocks), fail,
                                  what="report %s" % p.name)
    bodies_text = "\n".join(body for _name, body in blocks)
    for name, needle, _count in DIGEST.prose_needles(info["manifest"]):
        if needle in bodies_text:
            fail("P624R block body contains digest prose needle %r" % name)
    for hv in info["host_values"]:
        if hv and hv in text:
            fail("real archive hostname leaked into the report")
    DIGEST.assert_no_format_literals(bodies_text, "P624R blocks")
    stripped = _strip_both(text)
    DIGEST.check_needle_counts(stripped, DIGEST.prose_needles(info["manifest"]))
    for needle in ("task #551", "card 165"):
        got = stripped.count(needle)
        if got != 1:
            fail("prose constant %r occurs %d time(s), expected exactly 1"
                 % (needle, got))
    for needle in (str(PILOT1_VOID_RUN_ID), "PR %d" % PILOT1_FIX_PR):
        got = text.count(needle)
        if got != 1:
            fail("report constant %r occurs %d time(s), expected exactly 1"
                 % (needle, got))


def update_report(report_path, blocks):
    p = pathlib.Path(report_path)
    if not p.is_file():
        fail("report not found: %s" % report_path)
    raw = p.read_bytes()
    if b"\r" in raw:
        fail("CR byte in report %s" % p.name)
    text = raw.decode("utf-8")
    expected = {name for name, _body in blocks}
    found = HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail)
    missing = sorted(expected - set(found))
    extra = sorted(set(found) - expected)
    if missing:
        fail("report %s is missing GENERATED:%s blocks: %s"
             % (p.name, BLOCK_TAG, missing))
    if extra:
        fail("report %s has stale/unexpected GENERATED:%s blocks: %s"
             % (p.name, BLOCK_TAG, extra))
    for name, body in blocks:
        begin = HYGIENE.begin_marker(BLOCK_TAG, name)
        end = HYGIENE.end_marker(BLOCK_TAG, name)
        b, e = text.find(begin), text.find(end)
        if b < 0 or e < 0 or e < b:
            fail("report %s lacks the GENERATED:%s:%s markers"
                 % (p.name, BLOCK_TAG, name))
        text = text[:b] + HYGIENE.render_block(BLOCK_TAG, name, body) \
            + text[e + len(end):]
    if "\r" in text:
        fail("CR byte in report %s after update" % p.name)
    p.write_bytes(text.encode("utf-8"))


def cmd_selftest():
    blocks = {"dispatches": "line one\nline two", "freq": "| class | n |"}
    text = "\n".join(
        HYGIENE.render_block(BLOCK_TAG, n, t) for n, t in blocks.items())
    parsed = HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail)
    if parsed != blocks:
        fail("selftest: GENERATED block round-trip mismatch")
    stripped = _strip_both(text)
    if "GENERATED" in stripped or "line one" in stripped:
        fail("selftest: strip helper did not remove P624R blocks")
    try:
        HYGIENE.require_report_blocks(
            text.replace("line two", "line 2"), BLOCK_TAG, blocks, fail)
    except Fail:
        pass
    else:
        fail("selftest: mutated GENERATED block was not detected")
    print("p624_results_report --selftest: PASS (P624R marker round-trip, "
          "strip helper and mutation detection; in-memory only)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="P624 results report supplement: build or check the "
                    "EXTRA GENERATED:P624R blocks around the existing digest")
    ap.add_argument("--results", default=str(DEFAULT_RESULTS))
    ap.add_argument("--report")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        try:
            return cmd_selftest()
        except (Exception, SystemExit) as exc:
            print("p624_results_report: FAIL: %s" % exc, file=sys.stderr)
            return 1
    if not args.build and not args.check:
        ap.error("exactly one of --build or --check is required")
    report_path = pathlib.Path(args.report) if args.report \
        else pathlib.Path(args.results) / "report.md"
    try:
        info = DIGEST.analyze_results(args.results)
        blocks = generated_blocks(info, args.results)
        if args.check:
            check_report(info, blocks, report_path)
            print("p624_results_report --check: PASS (%d GENERATED:%s blocks "
                  "match %s; prose constants exact; no CR; no host leakage; "
                  "no formatting literals)"
                  % (len(blocks), BLOCK_TAG, pathlib.Path(report_path).name))
            return 0
        update_report(report_path, blocks)
        print("p624_results_report --build: wrote %d GENERATED:%s blocks in %s"
              % (len(blocks), BLOCK_TAG, pathlib.Path(report_path).name))
        return 0
    except (Exception, SystemExit) as exc:
        print("p624_results_report: FAIL: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
