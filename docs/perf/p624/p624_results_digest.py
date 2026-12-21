#!/usr/bin/env python3
"""P624 results package digest (task #547; P617 v2 revision 2 slot).

Reads a packed results directory (manifest.sha256.json + deterministic
tar.gz archives) via p624_pack_results.load_package, validates every task
with p624_strata.load_task (W for job warm, R for job repeat, reps=80),
and computes the per-class letter table via p624_strata.evaluate_tasks.
The P624 design is docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2). Standard library only; no cargo, no measurement, no network.

Modes (argparse):
  --check    recompute WITHOUT writing; regenerate every GENERATED block and
             the summary CSV in memory and compare byte-for-byte against the
             existing report and CSV; fail closed on any mismatch. Also checks
             CR bytes, formatting-literal leftovers, real archive hostname
             leakage and hand-written prose needle counts outside the blocks.
  --build    (default) update the GENERATED:P624:* blocks in the existing
             report (all markers must already be present, no stale blocks) and
             write the summary CSV.
  --selftest synthetic/temp and committed-fixture read-only checks.

GENERATED block names: identity, tasks, classes, oracles, outcomes, csv.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import importlib.util
import io
import json
import pathlib
import re
import shutil
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


HYGIENE = _load("digest_hygiene", HERE.parent / "digest_hygiene.py")
CORE = _load("p624_slot_core", HERE / "p624_slot_core.py")
STRATA = _load("p624_strata", HERE / "p624_strata.py")
PACK = _load("p624_pack_results", HERE / "p624_pack_results.py")

BLOCK_TAG = "P624"
BLOCK_NAMES = ("identity", "tasks", "classes", "oracles", "outcomes", "csv")
DEFAULT_RESULTS = HERE / "results"
CSV_HEADER = [
    "class", "is_target", "seen_tasks", "valid_tasks", "void_tasks",
    "w_valid", "r_valid", "status", "letter", "d_ii_scope", "d_ii_observed",
    "d_i", "d_ii", "d_iii", "d_iv", "r_anchor", "r_wall", "r_width",
    "r_shape", "r_residual", "s_state", "primary_w_id", "primary_r_id",
    "detail",
]
Fail = CORE.Fail
fail = CORE.fail


def yn(flag):
    return "yes" if flag else "no"


def clean_text(value):
    if value is None:
        return ""
    return str(value).replace("\r", " ").replace("\n", " ").strip()


def oracle_counts(records, scenario):
    """Checkable oracle facts recomputed from the records themselves."""
    o = {}
    o["records"] = len(records)
    o["grid"] = len({(r["rep"], r["arm"]) for r in records})
    o["v2_schema"] = sum(
        1 for r in records
        if r["schema"] == CORE.SCHEMA and r["schema_version"] == CORE.SCHEMA_VERSION
    )
    o["entrypoint"] = sum(1 for r in records if r["entrypoint"] == CORE.ENTRYPOINT)
    o["seed_formula"] = sum(1 for r in records if r["seed"] == r["rep"] * 7 + 3)
    sefer = [r for r in records if r["arm"] != "mi"]
    mi = [r for r in records if r["arm"] == "mi"]
    knob = [r for r in records if r["arm"] in CORE.KNOB_ARMS]
    plain = [r for r in records if r["arm"] in CORE.PLAIN_ARMS]
    o["window_budget"] = sum(
        1 for r in sefer
        if r["window"]["cache_budget_bytes"] == CORE.JOB_BUDGET[scenario]
    )
    o["window_budget_den"] = len(sefer)
    o["mi_budget_null"] = sum(
        1 for r in mi if r["window"]["cache_budget_bytes"] is None
    )
    o["mi_budget_den"] = len(mi)
    o["window_mode"] = sum(
        1 for r in records if r["window"]["mode"] == CORE.JOB_MODE[scenario]
    )
    o["window_repeat"] = sum(
        1 for r in records
        if r["window"]["repeat_chains"] == CORE.JOB_REPEAT[scenario]
    )
    o["window_ops"] = sum(
        1 for r in records if r["window"]["ops"] == CORE.JOB_OPS[scenario]
    )
    o["fresh_advice_knob"] = sum(
        1 for r in knob
        if r["path_oracle"]["observer_count"] == CORE.JOB_REPEAT[scenario]
    )
    o["fresh_advice_knob_den"] = len(knob)
    o["plain_recorded"] = sum(
        1 for r in plain
        if isinstance(r["path_oracle"]["observer_count"], int)
        and not isinstance(r["path_oracle"]["observer_count"], bool)
        and r["path_oracle"]["observer_count"] >= 0
    )
    o["plain_den"] = len(plain)
    o["census_calls"] = sum(
        1 for r in sefer
        if r["realloc_counters"]["realloc_calls"] == CORE.n_steps(scenario)
    )
    o["census_large"] = sum(
        1 for r in sefer
        if r["realloc_counters"]["realloc_inplace"]
        + r["realloc_counters"]["realloc_move_dest_large_realloc_move"]
        == CORE.n_large_steps(scenario)
    )
    o["census_den"] = len(sefer)
    o["o1_conflicts"] = sum(
        1 for r in sefer
        if r["config"]["config_conflicts_delta"] == 0
        and r["config"]["tuple_conflicts_delta"] == 0
    )
    o["o1_conflicts_den"] = len(sefer)
    o["split_fields"] = sum(
        1 for r in records
        if r["tick_ms"] == CORE.TICK_MS
        and r["faults_minor"] >= 0 and r["faults_major"] >= 0
        and r["user_ms"] % CORE.TICK_MS == 0
        and r["kernel_ms"] % CORE.TICK_MS == 0
    )
    o["split_fields_den"] = len(records)
    return o


def analyze_results(results_dir):
    """Verify the package, extract read-only-equivalent into temp, build task
    rows (strata.load_task per manifest task in order) and evaluate classes."""
    results = pathlib.Path(results_dir)
    host_values = set()
    with tempfile.TemporaryDirectory(prefix="p624_digest_") as tmp:
        pkg = PACK.load_package(results, tmp)
        man = pkg["manifest"]
        tasks = []
        for mt in pkg["tasks"]:
            side = "W" if mt["job"] == "warm" else "R"
            tdir = pathlib.Path(mt["extract_dir"])
            host_path = tdir / "host.txt"
            if host_path.is_file():
                try:
                    host_text = host_path.read_text(encoding="utf-8").strip()
                except (OSError, UnicodeDecodeError):
                    host_text = ""
                if host_text:
                    host_values.add(host_text)
                    if "=" in host_text:
                        token = host_text.split("=", 1)[1].strip()
                        if token:
                            host_values.add(token)
            task = STRATA.load_task(
                str(tdir), side, CORE.REPS, run_id=mt["run_id"],
                run_attempt=mt["run_attempt"], job=mt["job"], task_id=mt["task_id"],
            )
            task["manifest"] = dict(mt)
            task["run_label"] = mt["run_label"]
            task["run_id"] = mt["run_id"]
            task["run_attempt"] = mt["run_attempt"]
            task["job"] = mt["job"]
            task["class_scope"] = mt["class_scope"]
            tasks.append(task)
        ev = STRATA.evaluate_tasks(tasks, reps=CORE.REPS)
    low = " ".join((
        str(results).replace("\\", "/").lower(),
        str(man.get("carrier_archive_tag", "")).lower(),
        str(man.get("carrier_branch", "")).lower(),
    ))
    return {
        "manifest": man,
        "tasks": tasks,
        "rows": ev["rows"],
        "other_void_tasks": ev["other_void_tasks"],
        "host_values": sorted(host_values),
        "fixture": ("fixture" in low or "synthetic" in low),
    }


def _d_cells(row):
    flags = row.get("d_flags")
    if flags is None:
        return ["", "", "", ""]
    return [yn(flags[i]) for i in range(4)]


def _r_cells(row):
    prereqs = row.get("prereqs")
    if prereqs is None:
        return ["", "", "", "", ""]
    return [yn(prereqs[i]) for i in range(5)]


def csv_rows(rows):
    out = []
    for row in rows:
        flags = _d_cells(row)
        prereqs = _r_cells(row)
        out.append([
            row["class_key"],
            yn(row["is_target"]),
            str(row["seen_tasks"]),
            str(row["valid_tasks"]),
            str(row["void_tasks"]),
            str(row["w_valid"]),
            str(row["r_valid"]),
            row["status"],
            row["letter"] or "",
            row["d_ii_scope"],
            "" if row["d_ii_observed"] is None else yn(row["d_ii_observed"]),
            flags[0], flags[1], flags[2], flags[3],
            prereqs[0], prereqs[1], prereqs[2], prereqs[3], prereqs[4],
            row["s_state"] or "",
            row["primary_w_id"] or "",
            row["primary_r_id"] or "",
            row["detail"] or "",
        ])
    return out


def summary_csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for row in csv_rows(rows):
        if len(row) != len(CSV_HEADER):
            fail("internal error: CSV row width mismatch")
        writer.writerow(row)
    data = buf.getvalue().encode("utf-8")
    if b"\r" in data:
        fail("generated summary CSV contains a CR byte")
    return data


def _identity_block(info):
    man = info["manifest"]
    tasks = info["tasks"]
    rows = info["rows"]
    archives = man["archives"]
    tier1_members = sum(a["tier1_members"] for a in archives.values())
    tier2_members = sum(a["tier2_members"] for a in archives.values())
    tier1_bytes = sum(a["tier1_bytes"] for a in archives.values())
    tier2_bytes = sum(a["tier2_bytes"] for a in archives.values())
    data_members = sum(a["data_member_count"] for a in archives.values())
    archive_members = sum(a["member_count"] for a in archives.values())
    uncompressed_total = sum(a["uncompressed_bytes"] for a in archives.values())
    max_arc_name, max_arc = None, None
    for archive_name in sorted(archives):
        arc = archives[archive_name]
        if max_arc is None or arc["max_member_uncompressed_bytes"] > max_arc["max_member_uncompressed_bytes"]:
            max_arc_name, max_arc = archive_name, arc
    lines = [
        "### P624 package identity (GENERATED; all numbers below are computed from the archived raw records only)",
        "",
        "- manifest schema: %s (per-archive summaries only; no top-level per-member map)" % man["schema"],
        "- source_commit: %s; source_tree: %s; carrier_commit: %s; carrier_tree: %s; "
        "carrier_archive_tag: %s; carrier_branch: %s; runner: %s"
        % (man["source_commit"], man["source_tree"], man["carrier_commit"],
           man["carrier_tree"], man["carrier_archive_tag"], man["carrier_branch"],
           man["runner"]),
        "- package counts: tasks=%d, archives=%d, data members=%d, archive members=%d "
        "(incl. %d generated members.sha256), class rows=%d, oversize_excluded=%d"
        % (len(tasks), len(archives), data_members, archive_members, len(archives),
           len(rows), len(man["oversize_excluded"])),
        "- manifest size bound: manifest bytes must be strictly < %d bytes (200 KiB) per unique "
        "run_id dispatch and < %d bytes (2 MiB) total; checked in build and --check"
        % (PACK.MANIFEST_DISPATCH_LIMIT, PACK.MAX_UNCOMPRESSED),
        "- chronology: manifest tasks and archives are ordered by (run_id, run_attempt, job warm=0 "
        "repeat=1, task_id) numerically; duplicate (run_id, job) fails closed; any other manifest "
        "task order fails --check",
        "- in-archive members.sha256: one generated metadata member per archive (%d total, each "
        "< %d bytes) listing every data member sha256; included in member_count and max_member* "
        "but excluded from data tier counts/bytes and uncompressed_bytes"
        % (len(archives), PACK.TIER2_FLOOR),
        "- archive member totals: data_member_count=%d, member_count=%d (incl. members.sha256), "
        "uncompressed_bytes(data)=%d; largest member: %s (%d bytes) in %s"
        % (data_members, archive_members, uncompressed_total,
           max_arc["max_member"], max_arc["max_member_uncompressed_bytes"], max_arc_name),
        "- storage policy (manifest storage_policy + packer): per-file uncompressed size; "
        "tier 1 < %d bytes (200 KiB) verbatim in deterministic tar.gz; tier 2 %d..%d bytes "
        "(200 KiB..2 MiB) gzip-compressed in deterministic tar.gz; a file > %d bytes (2 MiB) "
        "stays OUT of the archive and its sha256, byte size, reproduction command and excerpt "
        "<= %d bytes (200 KiB) are committed with a persistent-medium note"
        % (PACK.TIER2_FLOOR, PACK.TIER2_FLOOR, PACK.MAX_UNCOMPRESSED,
           PACK.MAX_UNCOMPRESSED, PACK.EXCERPT_LIMIT),
        "- storage totals: tier1_members=%d tier1_bytes=%d tier2_members=%d tier2_bytes=%d "
        "(data members only; members.sha256 metadata excluded from tier counts/bytes)"
        % (tier1_members, tier1_bytes, tier2_members, tier2_bytes),
        "- retention: GitHub Actions artifacts live <= 90 days and are not a persistent medium; "
        "full > 2 MiB logs must be stored on a persistent medium and referenced by sha256; "
        "the committed archives, excerpts and manifest are the durable record",
        "- non-retroactive: merged P613/P617/P619 archives are NOT redone under this policy",
        "- host masking: manifest host fields use the mask %r; the real host string stays only "
        "inside each archive host.txt member (never printed here)" % man["host_mask"],
    ]
    if info["fixture"]:
        lines.append(
            "- SYNTHETIC FIXTURE WARNING: this results package is a synthetic fixture, NOT "
            "measured data; never cite these numbers as measurements"
        )
    lines.append("- all numbers below are computed from the archived raw records only")
    return "\n".join(lines)


def _tasks_block(info):
    tasks = info["tasks"]
    first_valid = {}
    for t in tasks:
        if t.get("status") == "VALID" and t.get("class_key") is not None:
            key = (t["class_key"], t["side"])
            if key not in first_valid:
                first_valid[key] = t["task_id"]
    lines = [
        "### P624 tasks (GENERATED; chronological manifest order (run_id, run_attempt, job "
        "warm=0 repeat=1, task_id); side W = job warm, R = job repeat; primary = first valid "
        "task of its class on its side; repeats never replace the primary)",
        "",
        "| task_id | run_label | run_id | run_attempt | job | side | class_key | status | reason | "
        "records | role | class_scope |",
        "|---|---|---:|---:|---|---|---|---|---|---:|---|---|",
    ]
    for t in tasks:
        status = t.get("status", "VOID")
        cls = t.get("class_key") or ""
        if status != "VALID":
            role = "VOID"
            reason = clean_text(t.get("reason"))
        elif first_valid.get((cls, t["side"])) == t["task_id"]:
            role = "primary"
            reason = ""
        else:
            role = "repeat"
            reason = ""
        records = len(t["records"]) if t.get("records") is not None else 0
        cells = [
            t["task_id"], t.get("run_label") or "", str(t.get("run_id") or ""),
            str(t.get("run_attempt") or ""), t.get("job") or "", t["side"], cls,
            status, reason, str(records), role, t.get("class_scope") or "",
        ]
        lines.append("| " + " | ".join(clean_text(c).replace("|", "\\|") for c in cells) + " |")
    return "\n".join(lines)


def _classes_block(info):
    lines = [
        "### P624 per-class letters (GENERATED; n_min=%d valid tasks per class; target classes "
        "in frozen order then other observed classes sorted; classes are never pooled)"
        % CORE.N_MIN,
        "",
        "| class | target | seen | valid | void | W valid | R valid | status/letter | detail |",
        "|---|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for row in info["rows"]:
        sl = ("letter=%s" % row["letter"]) if row["letter"] else row["status"]
        cells = [
            row["class_key"], yn(row["is_target"]), str(row["seen_tasks"]),
            str(row["valid_tasks"]), str(row["void_tasks"]), str(row["w_valid"]),
            str(row["r_valid"]), sl, row["detail"] or "",
        ]
        lines.append("| " + " | ".join(clean_text(c).replace("|", "\\|") for c in cells) + " |")
    lines += [
        "",
        "- outcome priority within each class: VOID > D > Z' > X/Y/Z'; D is evaluated first "
        "and suppresses X/Y/Z'",
        "- classes are never pooled or mixed; divergent letters across classes are the result "
        "'depends on class'",
    ]
    return "\n".join(lines)


def _oracles_block(info):
    lines = [
        "### P624 oracle facts recomputed from raw records (GENERATED; per task in chronological "
        "manifest order; reducer.txt is not trusted)",
        "",
    ]
    for t in info["tasks"]:
        tid = t["task_id"]
        side = t["side"]
        scen = t["scenario"]
        cls = t.get("class_key") or ""
        if t.get("status") != "VALID":
            lines.append("- %s (%s, scenario %s, class %s): VOID: %s"
                         % (tid, side, scen, cls, clean_text(t.get("reason"))))
            continue
        o = oracle_counts(t["records"], scen)
        lines += [
            "- %s (%s, scenario %s, class %s):" % (tid, side, scen, cls),
            "  - grid: %d records, %d unique (rep, arm) pairs; entrypoint %s: %d/%d"
            % (o["records"], o["grid"], CORE.ENTRYPOINT, o["entrypoint"], o["records"]),
            "  - v2 schema %r v%d: %d/%d records; per-rep seed == rep*7+3: %d/%d"
            % (CORE.SCHEMA, CORE.SCHEMA_VERSION, o["v2_schema"], o["records"],
               o["seed_formula"], o["records"]),
            "  - window.mode %r: %d/%d; window.repeat_chains == %d: %d/%d; "
            "window.ops == %d: %d/%d"
            % (CORE.JOB_MODE[scen], o["window_mode"], o["records"],
               CORE.JOB_REPEAT[scen], o["window_repeat"], o["records"],
               CORE.JOB_OPS[scen], o["window_ops"], o["records"]),
            "  - O1 config conflicts zero: %d/%d Sefer records; "
            "window.cache_budget_bytes == %d: %d/%d Sefer records; null mi budget: %d/%d"
            % (o["o1_conflicts"], o["o1_conflicts_den"], CORE.JOB_BUDGET[scen],
               o["window_budget"], o["window_budget_den"],
               o["mi_budget_null"], o["mi_budget_den"]),
            "  - O2 activation knob arms (%s) fresh-advice attempts == %d: %d/%d knob records; "
            "plain-arm advice counts recorded: %d/%d"
            % (", ".join(CORE.KNOB_ARMS), CORE.JOB_REPEAT[scen],
               o["fresh_advice_knob"], o["fresh_advice_knob_den"],
               o["plain_recorded"], o["plain_den"]),
            "  - O3 census realloc_calls == %d: %d/%d Sefer records; "
            "inplace + move_dest_large_realloc_move == %d: %d/%d"
            % (CORE.n_steps(scen), o["census_calls"], o["census_den"],
               CORE.n_large_steps(scen), o["census_large"], o["census_den"]),
            "  - O4 split fields tick_ms == %d, faults_nonnegative, user_ms/kernel_ms multiples "
            "of %d: %d/%d records"
            % (CORE.TICK_MS, CORE.TICK_MS, o["split_fields"], o["split_fields_den"]),
        ]
    return "\n".join(lines)


def _outcomes_block(info):
    lines = [
        "### P624 outcomes per class (GENERATED; D triggers active/descriptive per class; "
        "D(ii) active only in class %s; R prerequisites from the class primary Job R task)"
        % CORE.P609_WARM_CLASS,
        "",
    ]
    for row in info["rows"]:
        cls = row["class_key"]
        if row["letter"] is None:
            lines.append(
                "- %s: status=%s; letter=none; seen=%d valid=%d void=%d W=%d R=%d; detail: %s"
                % (cls, row["status"], row["seen_tasks"], row["valid_tasks"],
                   row["void_tasks"], row["w_valid"], row["r_valid"],
                   clean_text(row["detail"]))
            )
            continue
        flags = _d_cells(row)
        prereqs = _r_cells(row)
        scope = "active" if cls == CORE.P609_WARM_CLASS else "descriptive-only"
        lines.append(
            "- %s: letter=%s; D triggers d_i=%s d_ii=%s d_iii=%s d_iv=%s; "
            "d_ii_scope=%s; d_ii_observed=%s; R prerequisites anchor=%s wall=%s width=%s "
            "shape=%s residual=%s; s_state=%s; primary_w=%s; primary_r=%s; "
            "seen=%d valid=%d void=%d W=%d R=%d; detail: %s"
            % (cls, row["letter"], flags[0], flags[1], flags[2], flags[3],
               scope, yn(row["d_ii_observed"]), prereqs[0], prereqs[1], prereqs[2],
               prereqs[3], prereqs[4], row["s_state"], row["primary_w_id"],
               row["primary_r_id"], row["seen_tasks"], row["valid_tasks"],
               row["void_tasks"], row["w_valid"], row["r_valid"],
               clean_text(row["detail"]))
        )
    ref = CORE.P609_REFERENCE
    lines += [
        "",
        "- classes are never pooled, mixed or averaged: every letter is computed only from "
        "valid tasks of its own class; repeat tasks never replace the primary task",
        "- divergent letters across classes are the result 'depends on class', not a "
        "contradiction",
        "- D(ii) is a trigger ONLY in class %s; on every other class D(ii) is descriptive-only "
        "and never fires; D(i), D(iii), D(iv) are active in every class"
        % CORE.P609_WARM_CLASS,
        "- P609 archived reference (same-class reference for D(ii) only): "
        "sefer_hpbmin1/sefer %.4f [%.4f; %.4f]; sefer_hpbmin1/mi %.4f [%.4f; %.4f]; "
        "sefer/mi %.4f [%.4f; %.4f]"
        % (ref["sefer_hpbmin1/sefer"] + ref["sefer_hpbmin1/mi"] + ref["sefer/mi"]),
    ]
    return "\n".join(lines)


def _csv_block(csv_text):
    lines = [
        "### P624 summary CSV contents (GENERATED; one row per class, targets in frozen "
        "TARGET_CLASSES order then other observed classes sorted; every cell computed from "
        "the archived raw records)",
        "",
        "```",
        csv_text.rstrip("\n"),
        "```",
    ]
    return "\n".join(lines)


def generated_blocks(info, csv_text):
    bodies = {
        "identity": _identity_block(info),
        "tasks": _tasks_block(info),
        "classes": _classes_block(info),
        "oracles": _oracles_block(info),
        "outcomes": _outcomes_block(info),
        "csv": _csv_block(csv_text),
    }
    return [(name, bodies[name].rstrip("\n")) for name in BLOCK_NAMES]


def strip_generated_blocks(text, tag=BLOCK_TAG):
    pat = (r"<!-- GENERATED:%s:[^\n]*? BEGIN -->.*?"
           r"<!-- GENERATED:%s:[^\n]*? END -->" % (re.escape(tag), re.escape(tag)))
    return re.sub(pat, " ", text, flags=re.S)


def prose_needles(man):
    items = [
        ("source_commit", man["source_commit"], 1),
        ("carrier_commit", man["carrier_commit"], 1),
        ("n_min = 3", "n_min = %d" % CORE.N_MIN, 1),
        ("M = 60", "M = %d" % CORE.M_MAX, 1),
        ("R = 1024", "R = %d" % CORE.REPEAT_CHAINS, 1),
        ("anchor window", "[%.2f, %.2f]" % CORE.CONTROL_WINDOW, 1),
        ("P609 sefer_hpbmin1/sefer", "%.4f" % CORE.P609_REFERENCE["sefer_hpbmin1/sefer"][0], 1),
        ("P609 sefer_hpbmin1/mi", "%.4f" % CORE.P609_REFERENCE["sefer_hpbmin1/mi"][0], 1),
        ("P609 sefer/mi", "%.4f" % CORE.P609_REFERENCE["sefer/mi"][0], 1),
        ("record schema", CORE.SCHEMA, 1),
        ("NO default change", "NO default change", 1),
    ]
    if (CORE.N_MIN, CORE.M_MAX, CORE.REPEAT_CHAINS, CORE.CONTROL_WINDOW) != (
            3, 60, 1024, (0.98, 1.02)):
        fail("frozen P624 stratification constants moved; update prose needles")
    pts = tuple("%.4f" % CORE.P609_REFERENCE[k][0]
                for k in ("sefer_hpbmin1/sefer", "sefer_hpbmin1/mi", "sefer/mi"))
    if pts != ("0.5121", "1.4602", "2.8516"):
        fail("frozen P609 reference moved; update prose needles")
    if CORE.SCHEMA != "p617-global-allocator-record":
        fail("frozen schema string moved; update prose needles")
    for name, needle, count in items:
        if not isinstance(needle, str) or not needle:
            fail("prose needle %r is empty" % name)
    return items


def check_needle_counts(text, items):
    for name, needle, expected in items:
        got = text.count(needle)
        if got != expected:
            fail("prose constant %r occurs %d time(s), expected exactly %d"
                 % (name, got, expected))


FORMAT_LITERAL_RE = re.compile(r"%%|%[sd]")


def assert_no_format_literals(text, what):
    m = FORMAT_LITERAL_RE.search(text)
    if m:
        fail("%s: leftover formatting literal %r" % (what, m.group(0)))


def check_consistency(info, blocks, csv_data, report_text, csv_bytes,
                      report_name, csv_name):
    man = info["manifest"]
    csv_text = csv_data.decode("utf-8")
    blocks_text = "\n".join(body for _name, body in blocks)
    blob = csv_text + "\n" + blocks_text
    assert_no_format_literals(blob, "GENERATED blocks/CSV")
    for host_value in info["host_values"]:
        if host_value and host_value in blob:
            fail("real archive hostname leaked into GENERATED blocks/CSV")
    if b"\r" in report_text.encode("utf-8"):
        fail("CR byte in %s" % report_name)
    if b"\r" in csv_bytes:
        fail("CR byte in %s" % csv_name)
    HYGIENE.require_report_blocks(report_text, BLOCK_TAG, dict(blocks), fail,
                                  what="report %s" % report_name)
    if csv_bytes != csv_data:
        fail("%s missing or stale (bytes differ from regenerated summary CSV)" % csv_name)
    check_needle_counts(strip_generated_blocks(report_text), prose_needles(man))


def update_report_blocks(report_path, blocks):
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
        fail("report %s is missing GENERATED:%s blocks: %s" % (p.name, BLOCK_TAG, missing))
    if extra:
        fail("report %s has stale/unexpected GENERATED:%s blocks: %s"
             % (p.name, BLOCK_TAG, extra))
    for name, body in blocks:
        begin = HYGIENE.begin_marker(BLOCK_TAG, name)
        end = HYGIENE.end_marker(BLOCK_TAG, name)
        b, e = text.find(begin), text.find(end)
        if b < 0 or e < 0 or e < b:
            fail("report %s lacks the GENERATED:%s:%s markers" % (p.name, BLOCK_TAG, name))
        text = text[:b] + HYGIENE.render_block(BLOCK_TAG, name, body) + text[e + len(end):]
    found_after = HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail)
    if set(found_after) != expected:
        fail("report %s GENERATED block set changed unexpectedly" % p.name)
    for name, body in blocks:
        if found_after[name] != body:
            fail("report %s GENERATED block %s was not updated" % (p.name, name))
    if "\r" in text:
        fail("CR byte in report %s after update" % p.name)
    p.write_bytes(text.encode("utf-8"))


def write_summary_csv(csv_path, csv_data):
    p = pathlib.Path(csv_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if b"\r" in csv_data:
        fail("CR byte in generated summary CSV")
    p.write_bytes(csv_data)


def _copy_p617_archive(archive_path, dest):
    if not pathlib.Path(archive_path).is_file():
        fail("selftest: P617 archive fixture not found: %s" % archive_path)
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:gz") as tf:
        for info in tf.getmembers():
            if not info.isfile():
                continue
            rel = info.name
            if rel.startswith("/") or "\\" in rel or ":" in rel:
                fail("selftest: unsafe member name in P617 archive: %r" % rel)
            parts = rel.split("/")
            if any(part in ("", ".", "..") for part in parts):
                fail("selftest: unsafe member path in P617 archive: %r" % rel)
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            handle = tf.extractfile(info)
            if handle is None:
                fail("selftest: unreadable P617 archive member %r" % rel)
            target.write_bytes(handle.read())


def cmd_selftest():
    fixtures_results = HERE / "fixtures" / "results"
    # 1. block round-trip and mutation detection.
    blocks = {"identity": "line one\nline two", "csv": "class,status\nX\n"}
    text = "\n".join(HYGIENE.render_block(BLOCK_TAG, n, t) for n, t in blocks.items())
    parsed = HYGIENE.parse_generated_blocks(text, BLOCK_TAG, fail)
    if parsed != blocks:
        fail("selftest: GENERATED block round-trip mismatch")
    try:
        HYGIENE.require_report_blocks(text.replace("line two", "line 2"),
                                      BLOCK_TAG, blocks, fail)
    except Fail:
        pass
    else:
        fail("selftest: mutated GENERATED block was not detected")

    # 2. committed fixture results, read-only: expected rows + CSV determinism.
    PACK.verify_package(fixtures_results)
    info = analyze_results(fixtures_results)
    rows_by = {row["class_key"]: row for row in info["rows"]}
    expected = {
        CORE.TARGET_CLASSES[0]: {
            "seen": 3, "valid": 3, "void": 0, "w": 2, "r": 1,
            "status": "letter", "letter": "Y",
        },
        CORE.TARGET_CLASSES[1]: {
            "seen": 4, "valid": 3, "void": 1, "w": 1, "r": 2,
            "status": "letter", "letter": "X", "d_ii_scope": "descriptive-only",
            "d_ii_observed": True,
        },
        CORE.TARGET_CLASSES[2]: {
            "seen": 4, "valid": 4, "void": 0, "w": 2, "r": 2,
            "status": "letter", "letter": "X", "d_ii_scope": "active",
        },
        CORE.TARGET_CLASSES[3]: {
            "seen": 2, "valid": 2, "void": 0, "w": 0, "r": 2,
            "status": "insufficient data", "letter": None,
        },
        CORE.TARGET_CLASSES[4]: {
            "seen": 0, "valid": 0, "void": 0, "w": 0, "r": 0,
            "status": "not observed", "letter": None,
        },
        CORE.TARGET_CLASSES[5]: {
            "seen": 1, "valid": 1, "void": 0, "w": 1, "r": 0,
            "status": "insufficient data", "letter": None,
        },
    }
    if set(rows_by) != set(expected):
        fail("selftest: unexpected class rows from fixture results: %s" % sorted(rows_by))
    for cls, want in expected.items():
        row = rows_by[cls]
        got = {
            "seen": row["seen_tasks"], "valid": row["valid_tasks"],
            "void": row["void_tasks"], "w": row["w_valid"], "r": row["r_valid"],
            "status": row["status"], "letter": row["letter"],
        }
        for key, value in got.items():
            if value != want[key]:
                fail("selftest: class %s %s=%r != %r" % (cls, key, value, want[key]))
        if "d_ii_scope" in want and row["d_ii_scope"] != want["d_ii_scope"]:
            fail("selftest: class %s d_ii_scope=%r != %r"
                 % (cls, row["d_ii_scope"], want["d_ii_scope"]))
        if "d_ii_observed" in want and row["d_ii_observed"] != want["d_ii_observed"]:
            fail("selftest: class %s d_ii_observed=%r != %r"
                 % (cls, row["d_ii_observed"], want["d_ii_observed"]))
    csv1 = summary_csv_bytes(info["rows"])
    csv2 = summary_csv_bytes(info["rows"])
    if csv1 != csv2 or b"\r" in csv1:
        fail("selftest: summary CSV is not deterministic LF bytes")
    csv_text = csv1.decode("utf-8")
    for token in (CORE.TARGET_CLASSES[0], CORE.TARGET_CLASSES[2], "yes", "X", "Y"):
        if token not in csv_text:
            fail("selftest: summary CSV is missing expected token %r" % token)

    # 3. report blocks + CSV consistency; mutations fail.
    blocks_committed = generated_blocks(info, csv_text)
    report_text = (fixtures_results / "report.md").read_text(encoding="utf-8")
    csv_bytes = (fixtures_results / "summary.csv").read_bytes()
    check_consistency(info, blocks_committed, csv1, report_text, csv_bytes,
                      "report.md", "summary.csv")
    first_body = blocks_committed[0][1]
    mutated_block = report_text.replace(first_body, first_body + " MUTATED", 1)
    try:
        check_consistency(info, blocks_committed, csv1, mutated_block, csv_bytes,
                          "report.md", "summary.csv")
    except Fail:
        pass
    else:
        fail("selftest: mutated GENERATED block was not detected by consistency check")
    try:
        check_consistency(info, blocks_committed, csv1, report_text, csv_bytes + b"X",
                          "report.md", "summary.csv")
    except Fail:
        pass
    else:
        fail("selftest: mutated CSV was not detected by consistency check")
    needles = prose_needles(info["manifest"])
    needle = needles[2][1]
    mutated_prose = report_text.replace(needle, "n_min = 4", 1)
    try:
        check_consistency(info, blocks_committed, csv1, mutated_prose, csv_bytes,
                          "report.md", "summary.csv")
    except Fail:
        pass
    else:
        fail("selftest: mutated prose needle was not detected")

    # 4. formatting-literal and CR guards.
    assert_no_format_literals("point [95% interval] | df = 79", "selftest")
    for literal in ("%%", "%s", "%d"):
        try:
            assert_no_format_literals("value " + literal, "selftest")
        except Fail:
            pass
        else:
            fail("selftest: formatting literal %r was not rejected" % literal)
    try:
        check_consistency(info, blocks_committed, csv1, report_text + "\r",
                          csv_bytes, "report.md", "summary.csv")
    except Fail:
        pass
    else:
        fail("selftest: CR byte in report was not detected")
    try:
        check_consistency(info, blocks_committed, csv1, report_text, csv1 + b"\r",
                          "report.md", "summary.csv")
    except Fail:
        pass
    else:
        fail("selftest: CR byte in CSV was not detected")

    # 4b. mutating the task order of a temp fixture manifest copy fails closed.
    with tempfile.TemporaryDirectory(prefix="p624_digest_order_") as tmp_s:
        mutated = pathlib.Path(tmp_s) / "results"
        shutil.copytree(fixtures_results, mutated)
        mp = mutated / PACK.MANIFEST_NAME
        obj = json.loads(mp.read_text(encoding="utf-8"))
        obj["tasks"][0], obj["tasks"][1] = obj["tasks"][1], obj["tasks"][0]
        mp.write_bytes((json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8"))
        try:
            PACK.verify_package(mutated)
        except SystemExit as exc:
            if "chronological order" not in str(exc):
                fail("selftest: mutated manifest order wrong failure: %s" % exc)
        else:
            fail("selftest: mutated manifest task order was not rejected by verify")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = main(["--check", "--results", str(mutated)])
        if rc == 0 or "chronological order" not in err.getvalue():
            fail("selftest: digest --check did not fail closed on mutated manifest task order (rc=%r)" % rc)

    # 5. untrusted P617 archive fixture: fails P624 validation as VOID,
    # never crashes and never silently accepts P617 constants (R=512).
    p617_results = HERE.parent / "p617" / "results"
    with tempfile.TemporaryDirectory(prefix="p624_digest_selftest_") as tmp:
        warm_dir = pathlib.Path(tmp) / "p617-run2-warm"
        _copy_p617_archive(p617_results / "p617-run2-warm.tar.gz", warm_dir)
        warm_task = STRATA.load_task(str(warm_dir), "W", CORE.REPS)
        if warm_task["status"] != "VOID" or not warm_task["reason"]:
            fail("selftest: P617 warm archive was not rejected as VOID by P624 validation")
        repeat_archive = p617_results / "p617-run2-repeat.tar.gz"
        if repeat_archive.is_file():
            repeat_dir = pathlib.Path(tmp) / "p617-run2-repeat"
            _copy_p617_archive(repeat_archive, repeat_dir)
            records = [line for line in (repeat_dir / "raw.jsonl").read_text(
                encoding="utf-8").splitlines() if line.strip()]
            first = json.loads(records[0])
            if first["window"]["repeat_chains"] != 512:
                fail("selftest: expected P617 repeat archive repeat_chains == 512")
            repeat_task = STRATA.load_task(str(repeat_dir), "R", CORE.REPS)
            if repeat_task["status"] != "VOID" or not repeat_task["reason"]:
                fail("selftest: P617 repeat archive (R=512) was not rejected as VOID")
    print("p624_results_digest --selftest: PASS (block round-trip/mutation; fixture rows "
          "9V74=X,8573C=Y,7763=X,6973P-C insufficient,9V45 insufficient,6975P-C not "
          "observed; CSV determinism; block/CSV/prose mutations fail; format-literal and "
          "CR guards; manifest task-order tamper fails closed; P617 archive VOID; "
          "temp/read-only only)")
    return 0


def _resolve_paths(args):
    results = pathlib.Path(args.results)
    report = pathlib.Path(args.report) if args.report else results / "report.md"
    csv_path = pathlib.Path(args.csv) if args.csv else results / "summary.csv"
    return results, report, csv_path


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="P624 results package digest: recompute class letters and "
                    "oracles from archived raw records; build or check report blocks/CSV")
    ap.add_argument("--results", default=str(DEFAULT_RESULTS))
    ap.add_argument("--report")
    ap.add_argument("--csv")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        try:
            return cmd_selftest()
        except (Exception, SystemExit) as exc:
            print("p624_results_digest: FAIL: %s" % exc, file=sys.stderr)
            return 1
    results, report_path, csv_path = _resolve_paths(args)
    try:
        info = analyze_results(results)
        csv_data = summary_csv_bytes(info["rows"])
        csv_text = csv_data.decode("utf-8")
        blocks = generated_blocks(info, csv_text)
        if args.check:
            if not report_path.is_file():
                fail("report not found: %s" % report_path)
            if not csv_path.is_file():
                fail("summary CSV not found: %s" % csv_path)
            report_text = report_path.read_text(encoding="utf-8")
            csv_bytes = csv_path.read_bytes()
            check_consistency(info, blocks, csv_data, report_text, csv_bytes,
                              report_path.name, csv_path.name)
            manifest_path = results / "manifest.sha256.json"
            if b"\r" in manifest_path.read_bytes():
                fail("CR byte in %s" % manifest_path.name)
            print("p624_results_digest --check: PASS (%d GENERATED blocks match %s and "
                  "%d class rows match %s; package verified; prose needles exact; no CR; "
                  "no formatting literals; no host leakage)"
                  % (len(blocks), report_path.name, len(info["rows"]), csv_path.name))
            return 0
        update_report_blocks(report_path, blocks)
        write_summary_csv(csv_path, csv_data)
        print("p624_results_digest --build: wrote %d GENERATED blocks in %s and summary "
              "CSV %s (%d class rows, %d tasks, source_commit=%s)"
              % (len(blocks), report_path.name, csv_path.name, len(info["rows"]),
                 len(info["tasks"]), info["manifest"]["source_commit"]))
        return 0
    except (Exception, SystemExit) as exc:
        print("p624_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
