#!/usr/bin/env python3
"""P318 first-touch probe reducer. Cargo-free, git-free, dependency-free:
reads only the raw JSONL (raw or .gz, written by
docs/perf/p318/p318_driver.py via posix_spawn/wait4), the same-job p313 raw
JSONL, and machine.txt NEXT TO the p318 raw file. Never invokes cargo/git.

machine.txt (`Key: value`, strict): git HEAD, rustc, cpu
`<model> (<n> logical cores)`, os, `THP enabled:` RAW line (bracketed ACTIVE
mode required), optional `THP defrag:`, exactly ONE each of `p313 binary
sha256:` / `p318 binary sha256:` (64 hex, enforced per record). The probe's
`thp_mode_raw` must EQUAL the `THP enabled:` raw line exactly; the token
extracted from BOTH by the ONE shared rule (docs/perf/p318/thp_mode.py) must
be always | madvise | never; `madvise` is REQUIRED for the hypothesis
decision (any other active token -> hypothesis not evaluated on this host).

CLI: <p318-raw.jsonl[.gz]> --p313 <p313-raw.jsonl[.gz]> --report report.md
[--csv summary.csv] [--check]; or --selftest. --check re-reduces and
byte-compares the freshly built report/CSV against the existing files
WITHOUT overwriting. --selftest builds a synthetic positive fixture (36
p318 + 36 p313 records) plus negative controls; never run on real data.

P318 validation: EXACTLY 36 records (4 cells x 9 reps), file order = launch
order (rep-major, pos 0..3), schedule = manifest order rotated by rep index
(rep r starts at cell index (r-1) % 4), ONE p318 binary sha, exit 0,
nonzero wait4 CPU, stdout = one JSON line byte-equal to the nested `data`,
exact key set {cell,pages,touches,ns_per_cycle,ns_total,minflt_delta,
majflt_delta,rss_kb_before,rss_kb_after,anon_huge_pages_kb_before,
anon_huge_pages_kb_after,anon_huge_pages_kb_delta,huge_activation_kb_delta,
thp_mode_raw,thp_mode,pretouched,huge_not_obtained}, pages == 143 (small) /
512 (huge), touches == 143 (small) / EXACTLY 1 (huge: ONE timed touch),
finite positive ns_per_cycle/ns_total, non-negative integer faults,
nullable smaps ints with delta == after-before, thp_mode_raw == machine raw
line and thp_mode == shared-rule token from both, pretouched == is-control,
huge_not_obtained == true for the NOHUGEPAGE cells.

Minflt oracle (inclusive, hard-rejected otherwise): small143 [100, 200];
huge1 [0, 8]; resident143 / resident_huge1 [0, 8] (pre-touched controls).

Huge-activation rule: a huge-cell sample is ACCEPTED only if
huge_not_obtained is false AND `huge_activation_kb_delta` (the pre-pretouch
window for the resident controls) is exactly +2048 KiB AND the TIMED minflt
is in [0, 8]; huge1 additionally requires the TIMED anon_huge_pages_kb_delta
>= +2048. resident_huge1 may legitimately have a timed delta of 0; a timed
delta >= +2048 means activation was observed ONLY DURING the timer -> the
sample is REJECTED (pre-touch disproved). Other huge-cell failures are
counted SEPARATELY (reason echoed), excluded from all aggregates and the
hypothesis evaluation. If NO huge1 sample is accepted, hypothesis 1 is
"rejected on this host" (missing comparator — says nothing about the
physical price of huge pages); resident_huge1 needs pre-timer activation
for control comparability (else b_minus_c is unavailable).

P313 pairing (same job): only `realloc-x1p25-1mib-copied` (cold) and
`realloc-x1p25-1mib-copied-warm` (warm); per cell exactly 9 `sefer` + 9
`mi`, reps 1..9 once per arm, positive ns_per_op, ONE sha256 == machine
p313 sha. gap_ns(cell) = mean_rep(ns_per_op_sefer - ns_per_op_mi) * 32.
Cold and warm reported SEPARATELY, never averaged; cold is preregistered,
warm descriptive corroboration only.

Preregistered decisions (host class from machine.txt cpu, AMD vs Intel;
neither -> hypothesis not evaluated). a_minus_c / b_minus_c compare ELAPSED
TIME FOR ONE WHOLE TIMED CYCLE: median data.ns_total over accepted samples
minus the control median. ns_per_cycle is DESCRIPTIVE ONLY (per-rep ratios
not comparable across cells: denominators 143 vs 512 differ). Touches are
asymmetric BY DESIGN: a_minus_c = median small143 143-write ns_total -
median resident143 143-write ns_total; b_minus_c = median huge1 SINGLE-touch
ns_total - median resident_huge1 SINGLE-touch ns_total; reported explicitly,
never normalized away.
  AMD:   a_minus_c >= 0.70 * p313_cold_gap_ns.
  Intel: b_minus_c > a_minus_c.
Not met -> the report prints exactly `hypothesis 1 rejected on this host`.

Timer-resolution caveat: Rust `Instant` does not expose its resolution and
the worker does not query clock_getres, so NO exact resolution is claimed.
As a MINIMUM quantization check only, if any decision-relevant accepted
sample has ns_total <= 2 ns (at or below two 1-ns clock quanta; host
resolution NOT measured), the report emits
  `ns_total <= 2 ns (at or below two 1-ns clock quanta; host resolution not measured)`
labels the affected medians and a_minus_c/b_minus_c as LOWER BOUNDS, marks
the hypothesis result as a lower-bound hypothesis, and makes NO threshold
assertion for that rule.

Statistics (computed in code, never hand-typed): per-cell median of
ns_total over accepted samples plus the normalized ns_per_cycle median
(descriptive only); per-rep PAIRED log ratios of ns_total vs the resident
control, geometric mean with a 95% two-sided Student-t interval, t chosen
for df = n_pairs - 1 from the ACTUAL paired count (no CI for n < 2);
medians of minflt/majflt and nullable smaps fields. Report: Markdown +
deterministic summary CSV; --check byte-compares both.
"""
import argparse
import csv
import gzip
import io
import json
import math
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import thp_mode  # ONE shared THP raw-line parsing rule (no local re-parse)

REPS = 9
# Two-sided 95% Student-t critical values, df = n_pairs - 1, n = 2..9.
# Huge-cell rejection (activation rule) can lower the paired count below 9,
# so the CI must use the t value for the ACTUAL df, never a fixed df-8 value.
T95_BY_DF = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
             6: 2.447, 7: 2.365, 8: 2.306}
HUGE_OBTAINED_KB = 2048          # one 2 MiB huge page, KiB (probe constant)
SMALL_PAGES = 143
HUGE_PAGES = 512
CELLS = ("small143", "huge1", "resident143", "resident_huge1")
CELL_PAGES = {"small143": SMALL_PAGES, "resident143": SMALL_PAGES,
              "huge1": HUGE_PAGES, "resident_huge1": HUGE_PAGES}
# timed write count per cell: huge cells do EXACTLY ONE timed touch; the
# resident controls pre-touch their 512 pages BEFORE the timer starts.
CELL_TOUCHES = {"small143": SMALL_PAGES, "resident143": SMALL_PAGES,
                "huge1": 1, "resident_huge1": 1}
CONTROLS = ("resident143", "resident_huge1")
PAIR = {"small143": "resident143", "huge1": "resident_huge1"}
X125_COLD = "realloc-x1p25-1mib-copied"
X125_WARM = "realloc-x1p25-1mib-copied-warm"
X125_CELLS = (X125_COLD, X125_WARM)
AMD_THRESHOLD = 0.70
# Explicit minflt oracle bounds (inclusive), per cell. Applied to every
# record EXCEPT counted huge-cell rejects (whose faults belong to the
# no-huge-page regime and are reported separately).
MINFLT_BOUNDS = {"small143": (100, 200), "huge1": (0, 8),
                 "resident143": (0, 8), "resident_huge1": (0, 8)}
DATA_KEYS = ("cell", "pages", "touches", "ns_per_cycle", "ns_total",
             "minflt_delta", "majflt_delta", "rss_kb_before", "rss_kb_after",
             "anon_huge_pages_kb_before", "anon_huge_pages_kb_after",
             "anon_huge_pages_kb_delta", "huge_activation_kb_delta",
             "thp_mode_raw", "thp_mode", "pretouched", "huge_not_obtained")
NULLABLE_INT_KEYS = ("rss_kb_before", "rss_kb_after",
                     "anon_huge_pages_kb_before", "anon_huge_pages_kb_after",
                     "anon_huge_pages_kb_delta", "huge_activation_kb_delta")
INT_KEYS = ("minflt_delta", "majflt_delta")
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
# Full P313 probe JSON schema (production emit() ALWAYS appends a top-level
# `thp_config` — null for sefer/mi), enforced on every x1.25-cell p313 row.
P313_DATA_KEYS = ("arm", "workload", "cell", "ops", "ns_per_op", "checksum",
                  "phases", "sefer_stats", "realloc", "thp_config")
CPU_RE = re.compile(r"^(.*) \((\d+) logical cores\)$")
TIMER_QUANTA_WARNING = ("ns_total <= 2 ns (at or below two 1-ns clock "
                        "quanta; host resolution not measured)")


# ── parsing ──────────────────────────────────────────────────────────────────
def parse_jsonl(path):
    opener = gzip.open if path.endswith(".gz") else open
    recs = []
    with opener(path, "rt", encoding="utf8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{i + 1}: {e}")
    return recs


def parse_identity(path):
    """Strict machine.txt: required identity lines, bracketed active THP
    mode (via the ONE shared rule), exactly one `p313 binary sha256:` and
    one `p318 binary sha256:`."""
    id_ = {}
    shas = {}
    with open(path, "r", encoding="utf8") as f:
        for line in f:
            m = re.match(r"^([A-Za-z0-9 ]+): (.*)$", line.rstrip("\n"))
            if not m:
                continue
            key = m.group(1).lower().replace(" ", "_")
            val = m.group(2)
            if key in ("p313_binary_sha256", "p318_binary_sha256"):
                assert SHA_RE.fullmatch(val), \
                    f"{path}: {key.replace('_', ' ')} must be 64 hex, got {val!r}"
                assert key not in shas, f"{path}: duplicate {key}"
                shas[key] = val
            else:
                assert key not in id_, f"{path}: duplicate {key}"
                id_[key] = val
    for k in ("git_head", "rustc", "cpu", "os", "thp_enabled"):
        assert k in id_, f"{path}: missing machine line for {k}"
    assert CPU_RE.match(id_["cpu"]), \
        f"{path}: cpu must be `<model> (<n> logical cores)`, got {id_['cpu']!r}"
    # ONE shared THP rule: exact raw line kept, bracketed token extracted.
    id_["thp_mode_raw"] = id_["thp_enabled"]
    try:
        id_["thp_mode"] = thp_mode.parse_thp_token(id_["thp_enabled"])
    except ValueError as e:
        raise AssertionError(f"{path}: {e}")
    assert set(shas) == {"p313_binary_sha256", "p318_binary_sha256"}, \
        f"{path}: need exactly one p313 and one p318 binary sha256, got {sorted(shas)}"
    id_.update(shas)
    return id_


def cpu_class(id_):
    model = id_["cpu"].upper()  # Intel hosts print `INTEL(R) XEON(R) ...`
    if "AMD" in model:
        return "AMD"
    if "INTEL" in model:
        return "Intel"
    return None


# ── small numeric helpers ────────────────────────────────────────────────────
def median(xs):
    t = sorted(xs)
    assert t, "median expects a non-empty sample"
    return (t[len(t) // 2 - 1] + t[len(t) // 2]) / 2 if len(t) % 2 == 0 \
        else t[len(t) // 2]


def gm_ci(logs):
    """Geometric mean and 95% two-sided Student-t interval of a log-ratio
    sample, with the t critical value chosen for df = n - 1 (n = 2..9).
    Returns (gm, lo, hi, n, df, t); for n == 1 the interval is undefined and
    (gm, None, None, 1, None, None) is returned; n == 0 returns None."""
    n = len(logs)
    if n == 0:
        return None
    m = sum(logs) / n
    gm = math.exp(m)
    if n == 1:
        return (gm, None, None, 1, None, None)
    assert n - 1 in T95_BY_DF, f"no tabulated t for df {n - 1}"
    t = T95_BY_DF[n - 1]
    sd = math.sqrt(sum((v - m) ** 2 for v in logs) / (n - 1))
    half = t * sd / math.sqrt(n)
    return (gm, math.exp(m - half), math.exp(m + half), n, n - 1, t)


def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _num_pos(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v > 0 and v != float("inf"))


def rotated(rep):
    k = (rep - 1) % len(CELLS)
    return CELLS[k:] + CELLS[:k]


def _fmt(v):
    return "—" if v is None else format(v, "g")


# ── p318 validation ──────────────────────────────────────────────────────────
def validate_p318(recs, id_):
    """Validate all 36 records; returns (by_cell, rejects): by_cell maps
    cell -> {rep: data} of ACCEPTED samples; rejects is a list of
    (where, cell, reason) for separately counted huge-cell rejects."""
    want_total = REPS * len(CELLS)
    assert len(recs) == want_total, \
        f"p318 record count {len(recs)} != {want_total} (4 cells x {REPS} reps)"
    p318_sha = id_["p318_binary_sha256"]
    by_cell = {c: {} for c in CELLS}
    rejects = []

    def ck(cond, msg):
        assert cond, msg

    for i, r in enumerate(recs):
        rep, pos = i // len(CELLS) + 1, i % len(CELLS)
        where = f"p318 rec {i} rep {rep} pos {pos}"
        order = rotated(rep)
        ck(r.get("family") == "p318", f"{where}: family {r.get('family')!r}")
        ck(r.get("rep") == rep and r.get("pos") == pos,
           f"{where}: rep/pos fields out of file order")
        ck(r.get("order") == ",".join(order),
           f"{where}: order {r.get('order')!r} != rotated {','.join(order)!r}")
        cell = r.get("cell")
        ck(cell in CELLS and cell == order[pos],
           f"{where}: unknown cell or cell != rotated schedule")
        ck(cell not in by_cell or rep not in by_cell[cell],
           f"{where}: duplicate (cell, rep)")
        ck(r.get("exit") == 0, f"{where}: nonzero child exit")
        ru = r.get("rusage")
        ck(isinstance(ru, dict), f"{where}: no wait4 rusage")
        ck((_num_pos(ru.get("utime_s")) or _num_pos(ru.get("stime_s")))
           and ru["utime_s"] >= 0 and ru["stime_s"] >= 0,
           f"{where}: wait4 CPU must be > 0 and non-negative")
        ck(_nonneg_int(ru.get("minflt")) and _nonneg_int(ru.get("maxrss_kb"))
           and ru["maxrss_kb"] > 0, f"{where}: bad wait4 rusage")
        ck(r.get("bin") == "p318_first_touch_probe", f"{where}: bin basename")
        ck(r.get("bin_sha256") == p318_sha, f"{where}: p318 binary sha mismatch")
        argv = r.get("argv")
        ck(isinstance(argv, list) and len(argv) == 2 and argv[1] == cell,
           f"{where}: argv must be [p318_first_touch_probe, {cell!r}], got {argv!r}")
        lines = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
        ck(len(lines) == 1,
           f"{where}: stdout must have exactly one non-empty line, got {len(lines)}")
        try:
            parsed = json.loads(lines[0])
        except json.JSONDecodeError as e:
            raise AssertionError(f"{where}: stdout is not valid JSON: {e}")
        ck(parsed == r.get("data"), f"{where}: parsed stdout != nested data")
        d = r["data"]
        ck(isinstance(d, dict), f"{where}: no parsed probe data")
        ck(set(d) == set(DATA_KEYS), f"{where}: probe JSON schema {sorted(d)}")
        ck(d["cell"] == cell, f"{where}: cell echo")
        ck(d["pages"] == CELL_PAGES[cell],
           f"{where}: pages {d['pages']!r} != {CELL_PAGES[cell]}")
        ck(d["touches"] == CELL_TOUCHES[cell],
           f"{where}: touches {d['touches']!r} != {CELL_TOUCHES[cell]} "
           "(huge cells do exactly ONE timed touch; controls pre-touch "
           "512 pages BEFORE the timer)")
        ck(_num_pos(d["ns_per_cycle"]) and _num_pos(d["ns_total"]),
           f"{where}: ns_per_cycle/ns_total must be finite and positive")
        for k in INT_KEYS:
            ck(_nonneg_int(d[k]),
               f"{where}: {k} must be a non-negative integer, got {d[k]!r}")
        for k in NULLABLE_INT_KEYS:
            ck(d[k] is None or _nonneg_int(d[k]),
               f"{where}: {k} must be null or a non-negative integer, got {d[k]!r}")
        pre, post, delta = (d["anon_huge_pages_kb_before"],
                            d["anon_huge_pages_kb_after"],
                            d["anon_huge_pages_kb_delta"])
        ck(delta is None or (pre is not None and post is not None
                             and delta == post - pre),
           f"{where}: anon_huge_pages_kb_delta must equal after-before when present")
        ck(isinstance(d["thp_mode_raw"], str) and d["thp_mode_raw"]
           and d["thp_mode_raw"] == id_["thp_mode_raw"],
           f"{where}: thp_mode_raw {d['thp_mode_raw']!r} != machine 'THP "
           f"enabled:' raw line {id_['thp_mode_raw']!r}")
        ck(isinstance(d["thp_mode"], str) and d["thp_mode"]
           and d["thp_mode"] == id_["thp_mode"],
           f"{where}: thp_mode token {d['thp_mode']!r} != machine token "
           f"{id_['thp_mode']!r} (shared rule docs/perf/p318/thp_mode.py)")
        ck(isinstance(d["pretouched"], bool)
           and d["pretouched"] == (cell in CONTROLS),
           f"{where}: pretouched must be {cell in CONTROLS} for {cell}")
        hno = d["huge_not_obtained"]
        ck(isinstance(hno, bool), f"{where}: huge_not_obtained must be a bool")
        if cell in ("small143", "resident143"):
            ck(hno, f"{where}: huge_not_obtained must be true for {cell}")
        # ── classification ──────────────────────────────────────────────
        accepted, reason = True, None
        act = d["huge_activation_kb_delta"]
        lo, hi = MINFLT_BOUNDS[cell]
        if cell in ("huge1", "resident_huge1"):
            if hno:
                accepted, reason = False, "huge_not_obtained"
            elif act != HUGE_OBTAINED_KB:
                accepted = False
                reason = (f"activation delta {act!r} != {HUGE_OBTAINED_KB} KiB "
                          "(huge_activation_kb_delta)")
            elif cell == "huge1" and not (isinstance(delta, int)
                                          and not isinstance(delta, bool)
                                          and delta >= HUGE_OBTAINED_KB):
                accepted = False
                reason = (f"timed anon_huge_pages_kb_delta {delta!r} < "
                          f"{HUGE_OBTAINED_KB} KiB for huge1")
            elif cell == "resident_huge1" and isinstance(delta, int) \
                    and not isinstance(delta, bool) and delta >= HUGE_OBTAINED_KB:
                accepted = False
                reason = (f"activation observed ONLY during the timer "
                          f"(timed anon_huge_pages_kb_delta {delta!r} >= "
                          f"{HUGE_OBTAINED_KB} KiB) — pre-touch disproved "
                          "for resident_huge1")
            elif not (lo <= d["minflt_delta"] <= hi):
                accepted = False
                reason = (f"timed minflt {d['minflt_delta']} outside "
                          f"[{lo}, {hi}] for {cell}")
        else:
            ck(lo <= d["minflt_delta"] <= hi,
               f"{where}: minflt oracle for {cell}: {d['minflt_delta']} "
               f"outside [{lo}, {hi}]")
        if accepted:
            by_cell[cell][rep] = d
        else:
            rejects.append((where, cell, reason))
    return by_cell, rejects


# ── p313 pairing ─────────────────────────────────────────────────────────────
def reduce_p313(recs, id_):
    """x1.25 cold/warm gap: per cell exactly 9 sefer + 9 mi, reps 1..9 once
    per arm, positive ns_per_op, ONE sha256 == machine p313 sha. Returns
    {'cold': ns, 'warm': ns}; each gap = mean paired ns_per_op diff * 32."""
    p313_sha = id_["p313_binary_sha256"]
    shas = {r.get("bin_sha256") for r in recs}
    assert shas == {p313_sha}, \
        f"p313 raw must carry exactly ONE binary sha256 == machine p313 sha, got {shas!r}"
    by_cell = {c: {} for c in X125_CELLS}
    for r in recs:
        cell = r.get("cell")
        if cell not in X125_CELLS:
            continue
        arm, rep = r.get("arm"), r.get("rep")
        assert r.get("family") == "p313" and r.get("bin") == "p313_fault_probe" \
            and r.get("exit") == 0, f"p313 {cell}: family/bin/exit"
        assert arm in ("sefer", "mi"), f"p313 {cell}: arm {arm!r}"
        assert rep in range(1, REPS + 1), f"p313 {cell}: rep {rep!r}"
        lines = [l for l in str(r.get("stdout", "")).split("\n") if l.strip()]
        assert len(lines) == 1, \
            f"p313 {cell}: stdout must have exactly one non-empty line, got {len(lines)}"
        try:
            parsed = json.loads(lines[0])
        except json.JSONDecodeError as e:
            raise AssertionError(f"p313 {cell}: stdout is not valid JSON: {e}")
        assert parsed == r.get("data"), f"p313 {cell}: parsed stdout != nested data"
        d = r.get("data")
        assert isinstance(d, dict) and set(d) == set(P313_DATA_KEYS), \
            f"p313 {cell}: probe JSON schema {sorted(d) if isinstance(d, dict) else d!r}"
        assert d["arm"] == arm and d["cell"] == cell, f"p313 {cell}: arm/cell echo"
        assert d["ops"] == 32, f"p313 {cell}: ops {d['ops']!r} != 32 (x1.25 chain)"
        nspo = d["ns_per_op"]
        assert _num_pos(nspo), f"p313 {cell}: bad ns_per_op {nspo!r}"
        dmap = by_cell[cell].setdefault(arm, {})
        assert rep not in dmap, f"p313 {cell}: duplicate {arm} rep {rep}"
        dmap[rep] = nspo
    gaps = {}
    for cell in X125_CELLS:
        for arm in ("sefer", "mi"):
            reps = by_cell[cell].get(arm, {})
            assert set(reps) == set(range(1, REPS + 1)), \
                f"p313 {cell}: {arm} must have exactly reps 1..{REPS}, got {sorted(reps)}"
        gaps[cell] = sum(by_cell[cell]["sefer"][r] - by_cell[cell]["mi"][r]
                         for r in range(1, REPS + 1)) / REPS * 32
    return {"cold": gaps[X125_COLD], "warm": gaps[X125_WARM]}


# ── statistics + decision ────────────────────────────────────────────────────
def _cell_stats(by_cell):
    stats = {}
    for cell in CELLS:
        acc = by_cell[cell]
        reps = sorted(acc)
        ns = [acc[r]["ns_total"] for r in reps]        # one full timed cycle
        nspc = [acc[r]["ns_per_cycle"] for r in reps]  # normalized, descriptive
        # Only treatment cells have a paired ratio vs their resident control;
        # controls have no pairing of their own (gm stays None).
        if cell in PAIR:
            ctl_reps = by_cell[PAIR[cell]]
            logs = [math.log(acc[r]["ns_total"] / ctl_reps[r]["ns_total"])
                    for r in reps if r in ctl_reps]
            gm = gm_ci(logs)
        else:
            gm = None
        stats[cell] = {
            "n_accepted": len(ns), "n_rejected": REPS - len(ns),
            "median_ns": median(ns) if ns else None,
            "min_ns_total": min(ns) if ns else None,
            "median_ns_per_cycle": median(nspc) if nspc else None,
            "minflt_med": median([acc[r]["minflt_delta"] for r in reps]) if ns else None,
            "majflt_med": median([acc[r]["majflt_delta"] for r in reps]) if ns else None,
            "gm": gm,
        }
    return stats


def _low_quantum(stats, cells):
    """True when ANY accepted sample of `cells` timed at or below 2 ns.
    Rust Instant resolution is NOT queried by the worker; this is a minimum
    quantization check only, never an exact-resolution calibration."""
    return any(stats[c]["min_ns_total"] is not None
               and stats[c]["min_ns_total"] <= 2 for c in cells)


def decide(stats, gaps, id_):
    host = cpu_class(id_)
    thp_tok = id_["thp_mode"]
    sm, rm = stats["small143"]["median_ns"], stats["resident143"]["median_ns"]
    a = sm - rm if sm is not None and rm is not None else None
    b_ok = stats["huge1"]["n_accepted"] > 0 \
        and stats["resident_huge1"]["n_accepted"] > 0
    b = stats["huge1"]["median_ns"] - stats["resident_huge1"]["median_ns"] \
        if b_ok else None
    # median_ns = median of data.ns_total (ONE WHOLE TIMED CYCLE); the
    # normalized ns_per_cycle median is descriptive only, never a rule input.
    reject = "hypothesis 1 rejected on this host"
    lines, met = [], False
    if thp_tok != "madvise":
        lines.append(f"THP active token `{thp_tok}` (raw machine line "
                     f"`{id_['thp_mode_raw']}`) is not `madvise` — hypothesis 1 "
                     "NOT evaluated on this host (decision requires madvise).")
        return {"host": host, "a_minus_c": a, "b_minus_c": b, "met": None,
                "low_quantum": False, "text": lines}
    if host is None:
        lines.append(f"Host class: undetermined (cpu `{id_['cpu']}` is neither "
                     "AMD nor Intel) — no host-class decision; hypothesis 1 "
                     "not evaluated on this host.")
        return {"host": host, "a_minus_c": a, "b_minus_c": b, "met": None,
                "low_quantum": False, "text": lines}
    rule_cells = (("small143", "resident143") if host == "AMD"
                  else ("huge1", "resident_huge1"))
    lowq = _low_quantum(stats, rule_cells)
    if stats["huge1"]["n_accepted"] == 0 or stats["resident_huge1"]["n_accepted"] == 0:
        lines.append(f"Host class: {host}. No accepted huge activation on this host "
                     f"(huge1 accepted {stats['huge1']['n_accepted']}/{REPS}, "
                     f"resident_huge1 accepted {stats['resident_huge1']['n_accepted']}/{REPS}): "
                     f"{reject} — missing comparator (this says nothing about the "
                     "physical price of huge pages).")
        return {"host": host, "a_minus_c": a, "b_minus_c": b, "met": False,
                "low_quantum": lowq, "text": lines}
    if host == "AMD":
        thr = AMD_THRESHOLD * gaps["cold"]
        if lowq:
            met = None
            lines.append(f"Host class: {host}. WARNING: {TIMER_QUANTA_WARNING}. "
                         f"a_minus_c = {a:.1f} ns (median small143 full-cycle "
                         "ns_total - median resident143 full-cycle ns_total) is a "
                         "LOWER BOUND; this is a lower-bound hypothesis only — "
                         "NO threshold assertion is made (the timer resolution is "
                         "unqueried, so a quantization-limited cycle cannot be "
                         "compared against the p313 cold gap; the worker does not "
                         "query clock_getres).")
        else:
            met = a >= thr
            lines.append(
                f"Host class: AMD. PREREGISTERED rule (cold comparator): "
                f"a_minus_c = {a:.1f} ns (median small143 full-cycle ns_total - "
                f"median resident143 full-cycle ns_total) vs threshold {AMD_THRESHOLD} x "
                f"p313 cold gap (ns_per_op x 32 steps, per chain) = {thr:.1f} ns -> rule "
                f"{'MET: hypothesis 1 confirmed on this host' if met else f'NOT met: {reject}'}. "
                f"Warm-gap corroboration (descriptive only): threshold would be "
                f"{AMD_THRESHOLD * gaps['warm']:.1f} ns -> "
                f"{'met' if a >= AMD_THRESHOLD * gaps['warm'] else 'not met'} on the warm cell.")
    else:  # Intel
        if lowq:
            met = None
            lines.append(f"Host class: {host}. WARNING: {TIMER_QUANTA_WARNING}. "
                         f"b_minus_c = {b:.1f} ns and a_minus_c = {a:.1f} ns "
                         "(full-cycle ns_total medians; asymmetric touches: one "
                         "huge write vs one resident_huge1 write) are LOWER "
                         "BOUNDS; this is a lower-bound hypothesis only — NO "
                         "threshold assertion is made (the timer resolution is "
                         "unqueried; the b > a comparison is not asserted; the "
                         "worker does not query clock_getres).")
        else:
            met = b > a
            lines.append(
                f"Host class: Intel. PREREGISTERED rule: b_minus_c = {b:.1f} vs "
                f"a_minus_c = {a:.1f} ns (full-cycle ns_total medians) -> "
                f"{'MET: hypothesis 1 confirmed on this host' if met else f'NOT met: {reject}'}.")
    return {"host": host, "a_minus_c": a, "b_minus_c": b, "met": met,
            "low_quantum": lowq, "text": lines}


# ── report + CSV builders (deterministic) ────────────────────────────────────
def reduce_all(p318_path, p313_path):
    id_ = parse_identity(os.path.join(
        os.path.dirname(os.path.abspath(p318_path)), "machine.txt"))
    recs = parse_jsonl(p318_path)
    by_cell, rejects = validate_p318(recs, id_)
    stats = _cell_stats(by_cell)
    gaps = reduce_p313(parse_jsonl(p313_path), id_)
    dec = decide(stats, gaps, id_)
    return id_, recs, stats, rejects, gaps, dec


def build_report(p318_path, p313_path):
    id_, recs, stats, rejects, gaps, dec = reduce_all(p318_path, p313_path)
    md = [
        "# P318 first-touch probe — huge-page first-touch cost (paired vs resident controls)", "",
        "Derived only from the p318 raw JSONL, the same-job p313 raw JSONL and",
        "machine.txt (one child process per cell run, ONE p318 binary; sha256",
        f"`{id_['p318_binary_sha256']}`; p313 binary sha256 `{id_['p313_binary_sha256']}`).",
        "", f"HEAD `{id_['git_head']}`, {id_['rustc']}, CPU: {id_['cpu']}, OS: {id_['os']},",
        f"THP enabled (raw): {id_['thp_mode_raw']} (active token `{id_['thp_mode']}` "
        "by the shared rule docs/perf/p318/thp_mode.py; probe thp_mode_raw must "
        "equal this raw line exactly).",
        f"{REPS} repetitions x 4 cells (small143 / huge1 / resident143 /",
        "resident_huge1), 36 records: manifest order rotated by rep index,",
        "every cell once per rep at every launch position. Decision inputs",
        "use data.ns_total — elapsed ns for ONE FULL TIMED CYCLE — per-cell",
        "medians and paired differences vs the control; ns_per_cycle is",
        "descriptive only (page denominators differ, 143 vs 512). Per-cell",
        "ratio vs its resident control: per-rep PAIRED log ratios of",
        "ns_total, geometric mean with a 95% two-sided Student-t interval,",
        f"t chosen for the ACTUAL df (full n_pairs = {REPS} -> df 8, t = "
        f"{T95_BY_DF[8]:.3f}; df 1..8 -> t = "
        + ", ".join(f"{d}:{t:.3f}" for d, t in sorted(T95_BY_DF.items())) +
        "); a single surviving pair (n=1) has no interval.", "",
        "Huge-activation rule: a huge-cell sample is accepted only if",
        "`huge_not_obtained` is false AND `huge_activation_kb_delta`",
        "(pre-pretouch window) is exactly +2048 KiB AND the timed minflt is",
        "in [0, 8]; huge1 additionally requires the timed AnonHugePages",
        "delta >= +2048 KiB. resident_huge1 has a pre-pretouch activation",
        "(+2048) and its TIMED delta may be 0; a timed delta >= +2048 means",
        "activation was observed ONLY during the timer -> REJECTED (pre-",
        "touch disproved). Rejected huge samples are counted separately and",
        "NEVER mixed into the statistics or the decision. Touch asymmetry:",
        "small143/resident143 do 143 timed writes; huge1/resident_huge1 do",
        "EXACTLY ONE timed write each (controls pre-touch 512 pages BEFORE",
        "the timer); ns_total compares one full timed cycle per cell.",
        "Minflt oracle: small143 [100, 200]; huge1, resident143,",
        "resident_huge1 [0, 8].", "",
        "| cell | pages | touches | accepted | rejected | median ns (full cycle, ns_total) | median ns/cycle (normalized, descriptive) | minflt med | majflt med | ratio vs control gm [95% CI] |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for cell in CELLS:
        s = stats[cell]
        g = s["gm"]
        if g is None:
            r = "—"
        elif g[1] is None:
            r = f"{g[0]:.3f} (n=1, no CI)"
        else:
            r = (f"{g[0]:.3f} [{g[1]:.3f}; {g[2]:.3f}] "
                 f"(n={g[3]}, df={g[4]}, t={g[5]:.3f})")
        md.append(f"| {cell} | {CELL_PAGES[cell]} | {CELL_TOUCHES[cell]} | "
                  f"{s['n_accepted']} | {s['n_rejected']} | "
                  f"{_fmt(s['median_ns'])} | "
                  f"{_fmt(s['median_ns_per_cycle'])} | "
                  f"{_fmt(s['minflt_med'])} | {_fmt(s['majflt_med'])} | {r} |")
    md += ["", "Separately counted rejected huge samples "
               "(excluded from ALL statistics above and from the decision):"]
    if rejects:
        md.append("")
        md += [f"- `{w}` — {c}: {reason}" for w, c, reason in rejects]
    else:
        md.append("")
        md.append("- none")
    md += [
        "", "P313 preregistered gap source (same job, cells",
        f"`{X125_COLD}` and `{X125_WARM}`, exactly 9 sefer + 9 mi each):",
        f"per-rep paired mean difference of ns_per_op x 32. Cold and warm are",
        "reported separately (never averaged): cold gap "
        f"{gaps['cold']:.1f} ns, warm gap {gaps['warm']:.1f} ns.", "",
        "Decision:",
    ]
    md += [f"- {t}" for t in dec["text"]]
    if dec.get("low_quantum"):
        md += ["", f"WARNING: {TIMER_QUANTA_WARNING} — affected medians and "
                   "a_minus_c/b_minus_c are LOWER BOUNDS; the hypothesis result "
                   "is a lower-bound hypothesis and no threshold assertion is "
                   "made. Rust `Instant` does not expose its resolution and the "
                   "worker does not query clock_getres; this warning is a "
                   "minimum quantization check only, NOT an actual timer "
                   "calibration."]
    md += [
        "", f"a_minus_c = {_fmt(None if dec['a_minus_c'] is None else round(dec['a_minus_c'], 1))} ns "
            "(median small143 ns_total - median resident143 ns_total; one "
            "full timed cycle each, 143 vs 143 touches), "
            f"b_minus_c = {_fmt(None if dec['b_minus_c'] is None else round(dec['b_minus_c'], 1))} ns "
            "(median huge1 ns_total - median resident_huge1 ns_total; one "
            "full timed cycle each, EXPLICITLY ASYMMETRIC touches: exactly 1 "
            "vs 1 timed write). ns_per_cycle medians above feed no decision.",
        "", "Notes: the missing-comparator rejection does NOT imply a physical",
        "huge-page price; smaps nulls mean unavailable, never 0; the warm",
        "p313 gap is descriptive only — the threshold uses the cold cell.",
    ]
    return "\n".join(md) + "\n"


CSV_HEADER = ("cell", "pages", "touches", "accepted", "rejected",
              "median_ns_total_ns", "median_ns_per_cycle_descriptive",
              "minflt_med", "majflt_med", "gm_ratio_vs_control",
              "ci_lo", "ci_hi", "p313_gap_ns")


def build_csv(p318_path, p313_path):
    id_, _recs, stats, _rejects, gaps, dec = reduce_all(p318_path, p313_path)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for cell in CELLS:
        s = stats[cell]
        gm = s["gm"] or (None, None, None)
        gap = gaps["cold"] if cell in ("small143", "huge1") else None
        w.writerow([cell, CELL_PAGES[cell], CELL_TOUCHES[cell],
                    s["n_accepted"], s["n_rejected"],
                    "" if s["median_ns"] is None else format(s["median_ns"], ".6f"),
                    "" if s["median_ns_per_cycle"] is None else format(s["median_ns_per_cycle"], ".6f"),
                    "" if s["minflt_med"] is None else format(s["minflt_med"], "g"),
                    "" if s["majflt_med"] is None else format(s["majflt_med"], "g"),
                    "" if gm[0] is None else format(gm[0], ".6f"),
                    "" if gm[1] is None else format(gm[1], ".6f"),
                    "" if gm[2] is None else format(gm[2], ".6f"),
                    "" if gap is None else format(gap, ".6f")])
    w.writerow(["metric", "value"])
    for k, v in (("host_class", dec["host"] or "undetermined"),
                 ("p313_gap_cold_ns", format(gaps["cold"], ".6f")),
                 ("p313_gap_warm_ns", format(gaps["warm"], ".6f")),
                 ("a_minus_c_ns_full_cycle", "" if dec["a_minus_c"] is None
                  else format(dec["a_minus_c"], ".6f")),
                 ("b_minus_c_ns_full_cycle", "" if dec["b_minus_c"] is None
                  else format(dec["b_minus_c"], ".6f")),
                 ("hypothesis1_met", "" if dec["met"] is None else str(dec["met"])),
                 ("low_quantum_warning", "1" if dec.get("low_quantum") else "0"),
                 ("decision", " | ".join(dec["text"]))):
        w.writerow([k, v])
    return buf.getvalue()


# ── --check (byte-compare, never overwrite) ──────────────────────────────────
def check(p318_path, p313_path, report_path, csv_path=None):
    try:
        md = build_report(p318_path, p313_path)
        with open(report_path, "r", encoding="utf8", newline="") as f:
            if f.read() != md:
                return False
        if csv_path is not None:
            body = build_csv(p318_path, p313_path)
            with open(csv_path, "r", encoding="utf8", newline="") as f:
                if f.read() != body:
                    return False
        return True
    except (AssertionError, SystemExit):
        return False


# ── --selftest (fixtures + negative controls live in p318_selftest.py) ───────
def selftest():
    import p318_selftest
    p318_selftest.run()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", help="p318 raw.jsonl or raw.jsonl.gz")
    ap.add_argument("--p313", help="p313 raw.jsonl or raw.jsonl.gz (same job)")
    ap.add_argument("--report", help="Markdown report path (write / compare)")
    ap.add_argument("--csv", help="deterministic summary CSV path (write / compare)")
    ap.add_argument("--check", action="store_true",
                    help="byte-compare freshly built report (and CSV) against "
                         "the pre-existing files without overwriting")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.input or not args.p313:
        ap.error("p318 raw input and --p313 required (or --selftest)")
    if args.check:
        assert args.report, "--check requires --report"
        ok = check(args.input, args.p313, args.report, args.csv)
        assert ok, f"--check: mismatch for {args.input}"
        print(f"p318 --check: ok ({args.input})")
        return
    md = build_report(args.input, args.p313)
    sys.stdout.write(md)
    if args.report:
        with open(args.report, "w", encoding="utf8", newline="") as f:
            f.write(md)
    if args.csv:
        with open(args.csv, "w", encoding="utf8", newline="") as f:
            f.write(build_csv(args.input, args.p313))


if __name__ == "__main__":
    main()
