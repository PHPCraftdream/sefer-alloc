#!/usr/bin/env python3
"""P463 phase-only collector/reducer; address attribution stays blocked without loss-free linkage."""
import copy
import csv
import io
import json
import re
import sys
import tempfile
from pathlib import Path

ARMS = ("sefer", "mi")
FIELDS = ("minflt", "majflt", "utime_us", "stime_us")
EVENTS = {
    "positive": ("mmap", "write", "madvise_dontneed", "rewrite"),
    "negative": ("mmap", "write", "rewrite"),
}


class Reject(Exception):
    pass


def require(ok, why):
    if not ok:
        raise Reject(why)


def integer(v, why="expected non-negative JSON integer"):
    require(type(v) is int and v >= 0, why)
    return v


def reject_constant(v):
    raise Reject("non-finite JSON constant: " + v)


def load_json(s):
    return json.loads(s, parse_constant=reject_constant)


def validate_phase(v, declared=None):
    require(
        type(v) is dict
        and set(v) == {"scope", "intervals", "sampler_rule", "range_attribution"},
        "phase schema",
    )
    require(
        v["scope"] == "whole_process_timer_window"
        and v["range_attribution"] == "not_collected",
        "phase scope",
    )
    require(type(v["sampler_rule"]) is str and v["sampler_rule"], "phase sampler_rule")
    spans = v["intervals"]
    require(
        type(spans) is list and len(spans) in (8, 13),
        "phase intervals unavailable or unsupported scale",
    )
    bounds = []
    for s in spans:
        require(
            type(s) is dict
            and set(s) == {"start_boundary", "end_boundary", "delta"},
            "phase interval schema",
        )
        a, b = s["start_boundary"], s["end_boundary"]
        require(type(a) is str and type(b) is str and a and b, "phase boundary schema")
        require(
            type(s["delta"]) is dict and set(s["delta"]) == set(FIELDS),
            "phase counter schema",
        )
        for f in FIELDS:
            integer(s["delta"][f], "phase counter must be a non-negative integer")
        bounds.append((a, b))
    scale = 1 if len(spans) == 8 else 2
    require(
        declared is None or declared == scale,
        "phase intervals do not match declared scale",
    )
    expected = (
        ["timer_start", "initial_wave_end"]
        + [f"replacement_{i * 1000}_end" for i in range(1, 5 * scale + 1)]
        + ["final_free_end", "timer_end"]
    )
    names = [bounds[0][0]] + [b for a, b in bounds]
    require(
        names == expected and bounds == list(zip(expected, expected[1:])),
        "phase boundaries do not match exact scale sequence",
    )
    return v


def judge_line(s):
    lines = [x for x in s.splitlines() if x.strip()]
    found = []
    for i, line in enumerate(lines):
        if line.startswith("{"):
            try:
                found.append((i, load_json(line)))
            except (json.JSONDecodeError, Reject) as e:
                raise Reject("malformed judge JSON line") from e
    require(
        len(found) == 1 and found[0][0] == len(lines) - 1,
        "judge stdout must contain exactly one final JSON line",
    )
    return found[0][1]


def status_file(p):
    require(
        re.fullmatch("0", p.read_text(encoding="utf8").strip()) is not None,
        "judge exit status is not zero",
    )


def parse_perf(p):
    if not p.exists():
        return {"available": False, "raw": None, "counts": None}
    raw = p.read_text(encoding="utf8")
    counts = {}
    for row in csv.reader(io.StringIO(raw)):
        event = next(
            (x.strip() for x in row if x.strip() in ("minor-faults", "major-faults")),
            None,
        )
        if event is None:
            continue
        k = "minor" if event == "minor-faults" else "major"
        first = row[0].strip() if row else ""
        count = int(first) if re.fullmatch(r"[0-9]+", first) else None
        if count is None:
            continue
        require(k not in counts or counts[k] == count, "conflicting duplicate perf counts")
        counts[k] = count
    return {"available": True, "raw": raw, "counts": counts if len(counts) == 2 else None}


def validate_address_evidence(e):
    require(
        type(e) is dict
        and set(e) == {
            "expected_event_count",
            "observed_event_count",
            "loss_count",
            "events",
        },
        "address evidence schema",
    )
    expected = integer(e["expected_event_count"])
    observed = integer(e["observed_event_count"])
    require(type(e["loss_count"]) is int and e["loss_count"] == 0, "loss_count must be known zero")
    require(expected == observed, "expected_event_count must equal observed_event_count")
    events = e["events"]
    require(type(events) is list and len(events) == observed, "event count mismatch")
    allowed_cache = {"fresh", "hit", "deposit", "evict", "reject", "no-event", "unknown"}
    required = {
        "event", "address", "length", "generation", "sequence", "phase",
        "classification", "cache_event", "reservation_link", "reservation_address",
        "reservation_generation",
    }
    allowed_phases = {
        f"{a}->{b}"
        for n in (1, 2)
        for a, b in zip(
            ["timer_start", "initial_wave_end"]
            + [f"replacement_{i * 1000}_end" for i in range(1, 5 * n + 1)]
            + ["final_free_end", "timer_end"],
            (["timer_start", "initial_wave_end"]
             + [f"replacement_{i * 1000}_end" for i in range(1, 5 * n + 1)]
             + ["final_free_end", "timer_end"])[1:],
        )
    }
    for i, event in enumerate(events):
        require(type(event) is dict and set(event) == required, "event schema")
        require(type(event["event"]) is str and event["event"], "event name must be nonempty string")
        for name in ("address", "length", "generation"):
            require(type(event[name]) is int and event[name] > 0, name + " must be positive integer")
        require(type(event["sequence"]) is int and event["sequence"] == i, "sequence must be contiguous increasing from 0")
        require(
            type(event["reservation_address"]) is int
            and type(event["reservation_generation"]) is int
            and event["reservation_address"] == event["address"]
            and event["reservation_generation"] == event["generation"],
            "fault address must map to exact reservation generation",
        )
        require(type(event["phase"]) is str and event["phase"] in allowed_phases, "phase must identify registered boundary interval")
        require(type(event["classification"]) is str and event["classification"] in ("a", "b", "c", "d", "e"), "classification must be P455 category a-e")
        require(event["cache_event"] is None or (type(event["cache_event"]) is str and event["cache_event"] in allowed_cache), "cache_event invalid")
        link = event["reservation_link"]
        require(type(link) is str and bool(link.strip()) and link.strip().lower() != "unknown", "reservation_link must be nonempty and known")
    return e


def address_verdict(e):
    try:
        validate_address_evidence(e)
    except Reject:
        return "BLOCKED_UNKNOWN_TRACE"
    return "VALIDATED_EVENTS_ONLY"


def validate_control(v):
    require(
        type(v) is dict
        and set(v) == {"calibration_only", "scope", "status", "positive", "negative"},
        "control schema",
    )
    require(v["calibration_only"] is True and v["status"] == "passed", "control status")
    for name, expected in EVENTS.items():
        c = v[name]
        require(
            type(c) is dict and set(c) >= {"address", "length", "generation", "events"},
            "control schema",
        )
        ident = tuple(c[k] for k in ("address", "length", "generation"))
        require(
            all(type(x) is int and x > 0 for x in ident),
            "control address/length/generation invalid",
        )
        ev = c["events"]
        require(type(ev) is list and ev, "empty control events")
        require(
            tuple(e.get("event") for e in ev if type(e) is dict) == expected,
            "address event sequence/schema",
        )
        for i, e in enumerate(ev):
            require(
                type(e) is dict
                and set(e) == {"event", "address", "length", "generation", "sequence", "rc"},
                "address event schema",
            )
            require(
                (e["address"], e["length"], e["generation"]) == ident,
                "event address/length/generation mismatch",
            )
            require(
                type(e["sequence"]) is int and e["sequence"] == i,
                "sequence must be contiguous increasing from 0",
            )
            require(type(e["rc"]) is int, "event syscall result invalid")
            if e["event"] in ("mmap", "write", "rewrite") or (
                name == "positive" and e["event"] == "madvise_dontneed"
            ):
                require(e["rc"] == 0, "failed mmap/write/rewrite/release rc")
    return v


def collect(outdir):
    root = Path(outdir)
    cp = root / "calibration.json"
    cs = root / "calibration.status"
    raw = cp.read_text(encoding="utf8") if cp.exists() else None
    cal = None
    try:
        require(
            raw is not None
            and cs.exists()
            and cs.read_text(encoding="utf8").strip() == "0",
            "calibration unavailable",
        )
        cal = validate_control(load_json(raw))
    except (Reject, json.JSONDecodeError):
        pass
    records = []
    for rep in range(1, 11):
        for arm in ARMS:
            stem = f"large_dense_{arm}_rep{rep}"
            sp = root / (stem + ".stdout")
            st = root / (stem + ".status")
            require(sp.is_file() and st.is_file(), "missing judge stdout/status: " + stem)
            status_file(st)
            obj = judge_line(sp.read_text(encoding="utf8"))
            if (
                type(obj) is not dict
                or obj.get("scenario") != "large_dense"
                or obj.get("arm") != arm
            ):
                raise Reject("judge scenario/arm mismatch: " + stem)
            require(
                "rep" not in obj
                or (type(obj["rep"]) is int and obj["rep"] == rep),
                "judge scenario/arm/rep mismatch: " + stem,
            )
            ops = integer(obj.get("ops"), "judge ops must be a positive integer")
            require(ops > 0, "zero activation")
            scale = obj.get("scale")
            require(type(scale) is int and scale in (1, 2), "judge scale must be 1 or 2")
            phase = validate_phase(obj.get("p455_phase_accounting"), scale)
            files = [root / (stem + s) for s in (".syscalls.stdout", ".syscalls.stderr", ".loss")]
            records.append(
                {
                    "scenario": "large_dense",
                    "arm": arm,
                    "rep": rep,
                    "exit_status": 0,
                    "ops": ops,
                    "activation_count": ops,
                    "scale": scale,
                    "phase": phase,
                    "perf_stat": parse_perf(root / (stem + ".perf.csv")),
                    "syscalls": {
                        "stdout": files[0].read_text(encoding="utf8") if files[0].exists() else None,
                        "stderr": files[1].read_text(encoding="utf8") if files[1].exists() else None,
                    },
                    "loss_raw": files[2].read_text(encoding="utf8") if files[2].exists() else None,
                    "calibration": {
                        "json": cal,
                        "raw": raw,
                        "exit_status": cs.read_text(encoding="utf8").strip() if cs.exists() else None,
                    },
                    "trace_status_raw": (
                        (root / "trace-status.txt").read_text(encoding="utf8")
                        if (root / "trace-status.txt").exists()
                        else None
                    ),
                    "p429_windows": obj.get("p429_windows"),
                }
            )
    require(len(records) == 20, "judge matrix incomplete")
    require(len({r["scale"] for r in records}) == 1, "judge matrix mixes scales")
    return records


def reduce_records(records):
    require(
        type(records) is list and len(records) == 20,
        "record matrix must contain exactly 20 records",
    )
    expected = [(a, n) for n in range(1, 11) for a in ARMS]
    actual = []
    for r in records:
        if (
            type(r) is dict
            and type(r.get("arm")) is str
            and type(r.get("rep")) is int
        ):
            actual.append((r.get("arm"), r.get("rep")))
        else:
            actual.append(None)
    require(actual == expected, "duplicate/missing/mismatched record matrix")
    require(len({r.get("scale") for r in records}) == 1, "record matrix mixes scales")
    phases = {}
    residuals = {}
    p429 = {}
    address_status = "BLOCKED_UNKNOWN_TRACE"
    for i, r in enumerate(records):
        key = expected[i]
        require(
            r.get("scenario") == "large_dense"
            and type(r.get("exit_status")) is int
            and r.get("exit_status") == 0,
            "scenario/status",
        )
        ops = integer(
            r.get("ops", r.get("activation_count")),
            "judge ops must be a positive integer",
        )
        require(ops > 0, "zero activation")
        scale = r.get("scale")
        require(type(scale) is int and scale in (1, 2), "record scale must be 1 or 2")
        ph = validate_phase(r.get("phase"), scale)
        phases[f"{key[0]}:{key[1]}"] = ph
        if address_verdict(r.get("address_fault_events")) != "VALIDATED_EVENTS_ONLY":
            address_status = "BLOCKED_UNKNOWN_TRACE"
        perf = r.get("perf_stat")
        counts = perf.get("counts") if type(perf) is dict else None
        if type(counts) is dict and all(
            type(counts.get(k)) is int and counts[k] >= 0 for k in ("minor", "major")
        ):
            before = {
                "minflt": sum(s["delta"]["minflt"] for s in ph["intervals"]),
                "majflt": sum(s["delta"]["majflt"] for s in ph["intervals"]),
            }
            residuals[f"{key[0]}:{key[1]}"] = {
                "minor": counts["minor"] - before["minflt"],
                "major": counts["major"] - before["majflt"],
            }
        if r.get("p429_windows") is not None:
            p429[f"{key[0]}:{key[1]}"] = r["p429_windows"]
    return {
        "phase_status": "VALIDATED",
        "address_status": address_status,
        "causal_decision": "NONE",
        "address_percentage": None,
        "phase_records": phases,
        "perf_minus_getrusage_signed_residuals": residuals,
        "residual_scope_note": (
            "Descriptive only: perf stat wrapper/process scope differs from judge "
            "getrusage boundary scope; never qualify or convert to exact pass."
        ),
        "p429_windows_separate": p429,
        "address_note": (
            "strace lacks loss counters and fault-address/touch linkage; "
            "UNKNOWN is not zero events."
        ),
    }


def fixture_phase(scale=1):
    n = (
        ["timer_start", "initial_wave_end"]
        + [f"replacement_{i * 1000}_end" for i in range(1, 5 * scale + 1)]
        + ["final_free_end", "timer_end"]
    )
    return {
        "scope": "whole_process_timer_window",
        "sampler_rule": "boundary snapshot precedes sampler",
        "range_attribution": "not_collected",
        "intervals": [
            {
                "start_boundary": a,
                "end_boundary": b,
                "delta": {f: (1 if f in ("minflt", "majflt") else 0) for f in FIELDS},
            }
            for a, b in zip(n, n[1:])
        ],
    }


def fixture_control():
    def c(names, addr):
        return {
            "address": addr,
            "length": 4096,
            "generation": 1,
            "events": [
                {
                    "event": n,
                    "address": addr,
                    "length": 4096,
                    "generation": 1,
                    "sequence": i,
                    "rc": 0,
                }
                for i, n in enumerate(names)
            ],
        }

    return {
        "calibration_only": True,
        "scope": "syscall tracing/control only",
        "status": "passed",
        "positive": c(EVENTS["positive"], 1),
        "negative": c(EVENTS["negative"], 2),
    }


def fixture_records(p, c, scale=1):
    return [
        {
            "scenario": "large_dense",
            "arm": a,
            "rep": n,
            "exit_status": 0,
            "ops": 1,
            "scale": scale,
            "phase": p,
            "perf_stat": {"available": False, "counts": None},
            "calibration": {"json": c},
        }
        for n in range(1, 11)
        for a in ARMS
    ]


def selftest():
    phase, control = fixture_phase(), fixture_control()
    require(len(phase["intervals"]) == 8, "scale 1 exact phase count")
    validate_phase(phase)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        def populate(cal_text=None, cal_status="0\n"):
            for rep in range(1, 11):
                for arm in ARMS:
                    stem = f"large_dense_{arm}_rep{rep}"
                    obj = {
                        "scenario": "large_dense",
                        "arm": arm,
                        "rep": rep,
                        "ops": 1,
                        "scale": 1,
                        "p455_phase_accounting": phase,
                    }
                    (root / (stem + ".stdout")).write_text(
                        "RESULT\n" + json.dumps(obj) + "\n",
                        encoding="utf8",
                    )
                    (root / (stem + ".status")).write_text("0\n", encoding="utf8")
                    for suffix, body in (
                        (".syscalls.stdout", ""),
                        (".syscalls.stderr", ""),
                        (".loss", "loss_unknown=true\n"),
                    ):
                        (root / (stem + suffix)).write_text(body, encoding="utf8")
            if cal_text is None:
                cal_text = json.dumps(control)
            (root / "calibration.json").write_text(cal_text, encoding="utf8")
            (root / "calibration.status").write_text(cal_status, encoding="utf8")
            (root / "large_dense_sefer_rep1.perf.csv").write_text(
                "11,,minor-faults,1000,100.0,,\n12,,major-faults,1000,100.0,,\n",
                encoding="utf8",
            )

        def write_stdout(stem, text):
            (root / (stem + ".stdout")).write_text(text, encoding="utf8")

        def expect_reject(name, fn, reason):
            try:
                fn()
            except Reject as e:
                require(str(e) == reason, name + " exact reject reason: " + str(e))
            else:
                raise SystemExit("selftest failed: " + name)

        populate()
        rec = collect(root)
        require(len(rec) == 20, "collector matrix count")
        path = root / "records.jsonl"
        path.write_text(
            "".join(json.dumps(x, allow_nan=False, sort_keys=True) + "\n" for x in rec),
            encoding="utf8",
        )
        reread = [
            load_json(x)
            for x in path.read_text(encoding="utf8").splitlines()
            if x.strip()
        ]
        report = reduce_records(reread)
        require(
            report["phase_status"] == "VALIDATED"
            and report["address_status"] == "BLOCKED_UNKNOWN_TRACE",
            "collector->records.jsonl->reducer",
        )
        require(len(report["phase_records"]) == 20, "phase record count")
        require(
            report["perf_minus_getrusage_signed_residuals"]
            == {"sefer:1": {"minor": 3, "major": 4}},
            "perf field0 counts and descriptive residuals",
        )
        populate()
        (root / "large_dense_sefer_rep1.perf.csv").write_text(
            "<not supported>,,minor-faults,1000,100.0,,\n"
            "<not supported>,,major-faults,1000,100.0,,\n",
            encoding="utf8",
        )
        rec = collect(root)
        require(
            rec[0]["perf_stat"]["available"] is True
            and rec[0]["perf_stat"]["counts"] is None,
            "unsupported perf count unavailable",
        )
        report = reduce_records(rec)
        require(
            report["phase_status"] == "VALIDATED"
            and report["perf_minus_getrusage_signed_residuals"] == {},
            "unsupported perf count produces no residual",
        )
        populate()
        (root / "trace-status.txt").write_text(
            "availability=available\nloss_counters=unavailable; no completeness claim\n",
            encoding="utf8",
        )
        (root / "large_dense_sefer_rep1.syscalls.stdout").write_text(
            "mmap(...) = 0x1\n",
            encoding="utf8",
        )
        (root / "large_dense_sefer_rep1.loss").unlink()
        rec = collect(root)
        require(
            all("address_fault_events" not in r for r in rec),
            "collector never manufactures address fault events",
        )
        report = reduce_records(rec)
        require(
            report["phase_status"] == "VALIDATED"
            and report["address_status"] == "BLOCKED_UNKNOWN_TRACE",
            "strace/trace-status cannot unblock address; missing loss marker",
        )

        populate(cal_text="{bad json}\n")
        rec = collect(root)
        require(
            rec[0]["calibration"]["json"] is None
            and rec[0]["calibration"]["raw"] == "{bad json}\n",
            "invalid calibration raw retained",
        )
        require(
            reduce_records(rec)["phase_status"] == "VALIDATED",
            "invalid calibration does not invalidate phase evidence",
        )
        populate(cal_status="2\n")
        rec = collect(root)
        require(
            rec[0]["calibration"]["json"] is None
            and rec[0]["calibration"]["exit_status"] == "2",
            "nonzero calibration status retained",
        )
        require(
            reduce_records(rec)["phase_status"] == "VALIDATED",
            "nonzero calibration status does not discard phase evidence",
        )
        (root / "calibration.json").unlink()
        (root / "calibration.status").unlink()
        rec = collect(root)
        require(
            rec[0]["calibration"]
            == {"json": None, "raw": None, "exit_status": None},
            "missing calibration retained absent",
        )
        require(
            reduce_records(rec)["phase_status"] == "VALIDATED",
            "missing calibration does not discard phase evidence",
        )

        stem = "large_dense_sefer_rep1"
        populate()
        (root / (stem + ".status")).write_text("2\n", encoding="utf8")
        expect_reject(
            "bad collector status",
            lambda: collect(root),
            "judge exit status is not zero",
        )
        populate()
        (root / (stem + ".stdout")).unlink()
        expect_reject(
            "missing stdout",
            lambda: collect(root),
            "missing judge stdout/status: " + stem,
        )
        populate()
        (root / (stem + ".status")).unlink()
        expect_reject(
            "missing status",
            lambda: collect(root),
            "missing judge stdout/status: " + stem,
        )

        def bad_obj(**changes):
            obj = {
                "scenario": "large_dense",
                "arm": "sefer",
                "rep": 1,
                "ops": 1,
                "scale": 1,
                "p455_phase_accounting": phase,
            }
            obj.update(changes)
            return "RESULT\n" + json.dumps(obj) + "\n"

        populate()
        write_stdout(stem, bad_obj(scenario="large"))
        expect_reject(
            "collector scenario mismatch",
            lambda: collect(root),
            "judge scenario/arm mismatch: " + stem,
        )
        populate()
        write_stdout(stem, bad_obj(arm="mi"))
        expect_reject(
            "collector arm mismatch",
            lambda: collect(root),
            "judge scenario/arm mismatch: " + stem,
        )
        populate()
        write_stdout(stem, bad_obj(rep=99))
        expect_reject(
            "collector explicit rep mismatch",
            lambda: collect(root),
            "judge scenario/arm/rep mismatch: " + stem,
        )
        populate()
        write_stdout(stem, "RESULT\n{bad json}\n")
        expect_reject(
            "collector malformed JSON",
            lambda: collect(root),
            "malformed judge JSON line",
        )
        populate()
        write_stdout(
            stem,
            "RESULT\n{\"scenario\":\"large_dense\"}\n{\"scenario\":\"large_dense\"}\n",
        )
        expect_reject(
            "collector multiple JSON",
            lambda: collect(root),
            "judge stdout must contain exactly one final JSON line",
        )
        phase2_local = fixture_phase(2)
        populate()
        write_stdout(stem, bad_obj(scale=1, p455_phase_accounting=phase2_local))
        expect_reject(
            "collector scale 1 with 13 intervals",
            lambda: collect(root),
            "phase intervals do not match declared scale",
        )
        populate()
        write_stdout(stem, bad_obj(scale=2))
        expect_reject(
            "collector scale 2 with 8 intervals",
            lambda: collect(root),
            "phase intervals do not match declared scale",
        )
        populate()
        write_stdout(stem, bad_obj(scale=2, p455_phase_accounting=phase2_local))
        expect_reject(
            "collector mixed scales in one matrix",
            lambda: collect(root),
            "judge matrix mixes scales",
        )
        populate()
        no_scale = json.loads(bad_obj().split("\n")[1])
        del no_scale["scale"]
        write_stdout(stem, "RESULT\n" + json.dumps(no_scale) + "\n")
        expect_reject(
            "collector missing scale",
            lambda: collect(root),
            "judge scale must be 1 or 2",
        )

    cases = []
    for who in ("positive", "negative"):
        def empty(c, w=who):
            c[w]["events"] = []

        cases.append(("empty " + who, empty, "empty control events", "control"))

    def duplicate(c):
        c["positive"]["events"][1]["sequence"] = 0

    def missing(c):
        c["positive"]["events"].pop(1)

    cases += [
        ("duplicate sequence", duplicate, "sequence must be contiguous increasing from 0", "control"),
        ("missing sequence", missing, "address event sequence/schema", "control"),
    ]
    for n in ("mmap", "write", "rewrite", "madvise_dontneed"):
        def failed(c, name=n):
            cn = "positive" if name == "madvise_dontneed" else "negative"
            next(e for e in c[cn]["events"] if e["event"] == name)["rc"] = -1

        cases.append(("failed " + n, failed, "failed mmap/write/rewrite/release rc", "control"))

    def zero(r):
        r[0]["ops"] = 0

    def badlabel(r):
        r[0]["phase"]["intervals"][2]["end_boundary"] = "replacement_9000_end"

    cases += [
        ("zero activation", zero, "zero activation", "records"),
        (
            "invalid phase labels",
            badlabel,
            "phase boundaries do not match exact scale sequence",
            "records",
        ),
        ("missing matrix record", lambda r: r.pop(), "record matrix must contain exactly 20 records", "records"),
    ]
    for name, mut, reason, kind in cases:
        try:
            if kind == "control":
                c = copy.deepcopy(control)
                mut(c)
                validate_control(c)
            else:
                r = fixture_records(copy.deepcopy(phase), control)
                mut(r)
                reduce_records(r)
        except Reject as e:
            require(str(e) == reason, name + " exact reject reason: " + str(e))
        else:
            raise SystemExit("selftest failed: " + name)
    for token in ("NaN", "Infinity"):
        try:
            load_json('{"x":' + token + "}")
        except Reject as e:
            require(str(e) == "non-finite JSON constant: " + token, "nonfinite exact reject")
        else:
            raise SystemExit("selftest failed: " + token)
    for text, reason in (
        ("{bad json}\n", "malformed judge JSON line"),
        ("{}\n{}\n", "judge stdout must contain exactly one final JSON line"),
        ("{}\nRESULT\n{}\n", "judge stdout must contain exactly one final JSON line"),
    ):
        try:
            judge_line(text)
        except Reject as e:
            require(str(e) == reason, "judge JSON exact rejection")
        else:
            raise SystemExit("selftest failed: judge JSON")
    r = fixture_records(phase, control)
    r[0]["scenario"] = "large"
    try:
        reduce_records(r)
    except Reject as e:
        require(str(e) == "scenario/status", "scenario identity exact rejection")
    else:
        raise SystemExit("selftest failed: scenario identity")
    r = fixture_records(phase, control)
    r[0]["rep"] = 2
    try:
        reduce_records(r)
    except Reject as e:
        require(
            str(e) == "duplicate/missing/mismatched record matrix",
            "mismatched rep exact rejection",
        )
    else:
        raise SystemExit("selftest failed: mismatched rep")
    r = fixture_records(phase, control)
    r[0]["exit_status"] = False
    try:
        reduce_records(r)
    except Reject as e:
        require(str(e) == "scenario/status", "exit status exact rejection")
    else:
        raise SystemExit("selftest failed: exit status")
    r = fixture_records(phase, control)
    r[1] = copy.deepcopy(r[0])
    try:
        reduce_records(r)
    except Reject as e:
        require(
            str(e) == "duplicate/missing/mismatched record matrix",
            "duplicate record exact rejection",
        )
    else:
        raise SystemExit("selftest failed: duplicate record")
    r = fixture_records(phase, control)
    r[0]["scale"] = 2
    try:
        reduce_records(r)
    except Reject as e:
        require(str(e) == "record matrix mixes scales", "mixed scale exact rejection")
    else:
        raise SystemExit("selftest failed: mixed record scales")
    r = fixture_records(phase, control, scale=2)
    try:
        reduce_records(r)
    except Reject as e:
        require(
            str(e) == "phase intervals do not match declared scale",
            "declared scale vs 8 intervals exact rejection",
        )
    else:
        raise SystemExit("selftest failed: declared scale mismatch")
    r = fixture_records(phase, control)
    del r[0]["scale"]
    try:
        reduce_records(r)
    except Reject as e:
        require(str(e) == "record matrix mixes scales", "missing record scale rejection")
    else:
        raise SystemExit("selftest failed: missing record scale")
    bad = copy.deepcopy(phase)
    bad["intervals"][0]["delta"]["minflt"] = True
    try:
        validate_phase(bad)
    except Reject as e:
        require(
            str(e) == "phase counter must be a non-negative integer",
            "bool phase counter exact rejection",
        )
    else:
        raise SystemExit("selftest failed: bool phase counter")
    phase2 = fixture_phase(2)
    require(len(phase2["intervals"]) == 13, "scale 2 exact phase count")
    validate_phase(phase2)
    validate_phase(phase2, 2)
    require(
        reduce_records(fixture_records(phase2, control, scale=2))["phase_status"] == "VALIDATED",
        "scale 2 matrix accepted end to end",
    )
    altered = copy.deepcopy(phase2)
    altered["intervals"][2]["end_boundary"] = "replacement_9000_end"
    try:
        validate_phase(altered)
    except Reject as e:
        require(
            str(e) == "phase boundaries do not match exact scale sequence",
            "scale 2 boundary order rejection",
        )
    else:
        raise SystemExit("selftest failed: scale 2 boundary order")
    valid_event = {
        "event": "fault",
        "address": 4096,
        "length": 4096,
        "generation": 1,
        "sequence": 0,
        "phase": "timer_start->initial_wave_end",
        "classification": "a",
        "cache_event": "fresh",
        "reservation_link": "reservation:4096:generation:1",
        "reservation_address": 4096,
        "reservation_generation": 1,
    }
    valid_evidence = {
        "expected_event_count": 1,
        "observed_event_count": 1,
        "loss_count": 0,
        "events": [valid_event],
    }
    require(address_verdict(valid_evidence) == "VALIDATED_EVENTS_ONLY", "valid synthetic structured address status")
    require(
        reduce_records(fixture_records(phase, control))["causal_decision"] == "NONE",
        "structured address evidence never makes causal decision",
    )
    address_cases = []
    for field in ("event", "address", "length", "generation", "phase", "classification", "reservation_link"):
        def missing_field(e, key=field):
            del e["events"][0][key]
        reason = "event schema" if field != "reservation_link" else "event schema"
        address_cases.append(("missing address field " + field, missing_field, reason))
    def empty_link(e):
        e["events"][0]["reservation_link"] = ""
    def unknown_link(e):
        e["events"][0]["reservation_link"] = "unknown"
    def missing_sequence(e):
        del e["events"][0]["sequence"]
    def duplicate_sequence(e):
        e["expected_event_count"] = e["observed_event_count"] = 2
        e["events"].append(copy.deepcopy(e["events"][0]))
    def out_of_order(e):
        e["expected_event_count"] = e["observed_event_count"] = 2
        second = copy.deepcopy(e["events"][0])
        second["sequence"] = 2
        e["events"].append(second)
    address_cases += [
        ("empty reservation link", empty_link, "reservation_link must be nonempty and known"),
        ("unknown reservation link", unknown_link, "reservation_link must be nonempty and known"),
        ("missing address sequence", missing_sequence, "event schema"),
        ("duplicate event sequence", duplicate_sequence, "sequence must be contiguous increasing from 0"),
        ("out-of-order event sequence", out_of_order, "sequence must be contiguous increasing from 0"),
    ]
    for name, mut, reason in address_cases:
        evidence = copy.deepcopy(valid_evidence)
        mut(evidence)
        try:
            validate_address_evidence(evidence)
        except Reject as ex:
            require(str(ex) == reason, name + " exact reject reason: " + str(ex))
        else:
            raise SystemExit("selftest failed: " + name)
    for label, evidence in (
        ("missing loss", {"expected_event_count": 1, "observed_event_count": 1, "loss_count": None, "events": [valid_event]}),
        ("missing event count", {"expected_event_count": 2, "observed_event_count": 1, "loss_count": 0, "events": [valid_event]}),
        ("unknown evidence", None),
        ("raw strace text", "mmap(...) = 0x1\\n"),
    ):
        require(address_verdict(evidence) == "BLOCKED_UNKNOWN_TRACE", label + " evidence")
    print(
        "SYNTHETIC slot-emulation PASS; phase_status=VALIDATED "
        "address_status=BLOCKED_UNKNOWN_TRACE; structured_address=VALIDATED_EVENTS_ONLY; causal_decision=NONE; residuals=+3/+4; "
        "collector/reducer rejections asserted; invalid/missing calibration preserves phase; "
        "unsupported perf count unavailable no residual; "
        "scale1=8 intervals scale2=13 intervals; missing loss remains blocked"
    )


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        selftest()
        return
    if len(args) == 2 and args[0] == "collect":
        rec = collect(args[1])
        out = Path(args[1]) / "records.jsonl"
        out.write_text(
            "".join(json.dumps(r, allow_nan=False, sort_keys=True) + "\n" for r in rec),
            encoding="utf8",
        )
        print(f"collected {len(rec)} records: {out}")
        return
    if len(args) == 2 and args[0] == "reduce":
        rec = [
            load_json(x)
            for x in Path(args[1]).read_text(encoding="utf8").splitlines()
            if x.strip()
        ]
        print(json.dumps(reduce_records(rec), sort_keys=True))
        return
    raise Reject("usage: collect <outdir> | reduce <records.jsonl> | --selftest")


if __name__ == "__main__":
    try:
        main()
    except (Reject, OSError, json.JSONDecodeError) as e:
        print("p463 reducer: REJECT: " + str(e), file=sys.stderr)
        sys.exit(1)
