#!/usr/bin/env python3
"""P318 first-touch probe CI-only launch driver: one child process per cell
run, ONE release binary `p318_first_touch_probe <cell>` (single sha256).

Cargo-free, git-free, dependency-free: the driver only posix_spawn/wait4s the
already-built probe binary and appends strict JSONL records to `--out`,
flushed line by line so FILE ORDER IS THE ACTUAL LAUNCH ORDER. The workflow
gzip-compresses the raw output and writes the `machine.txt` identity file
next to it (consumed by p318_reducer.py; the driver cannot produce HEAD /
rustc lines without invoking git/cargo, which it must not).

Schedule (default): REPS=9 repetitions x the four cells
  small143 | huge1 | resident143 | resident_huge1
Each rep launches each cell EXACTLY once, in the manifest order ROTATED by
the rep index (rep r starts at cell index (r-1) % 4), so every cell appears
at every launch position across the 9 reps (twice, plus once for the first
rotation), balancing warm-up/positional bias across cells. `pos` is the
position within the rep (0..3) and `order` echoes the rotated cell order.
Total: 9 x 4 = 36 records.

Probe stdout contract (exactly one JSON line, mirrors
examples/p318_first_touch_probe.rs):
  {cell, pages, touches, ns_per_cycle, ns_total, minflt_delta, majflt_delta,
   rss_kb_before, rss_kb_after, anon_huge_pages_kb_before,
   anon_huge_pages_kb_after, anon_huge_pages_kb_delta,
   huge_activation_kb_delta, thp_mode_raw, thp_mode,
   pretouched, huge_not_obtained}
`pages` is the probe-reported cycle count (143 for the small cells, 512 = a
2 MiB huge page in 4 KiB pages for the huge cells); `touches` is the timed
write count per cell (143 for the small cells, EXACTLY 1 for the huge cells
— each huge cell does exactly one timed touch). `rss_kb_*` and
`anon_huge_pages_kb_*` are strict /proc/self/smaps_rollup reads in KiB and
may be null (smaps unavailable — never a fake 0); `anon_huge_pages_kb_delta`
is the saturating after-before difference (null when either boundary is
null). `thp_mode_raw` is the RAW `/sys/kernel/mm/transparent_hugepage/enabled`
string exactly as the probe read it (e.g. `always [madvise] never`);
`thp_mode` is the bracketed ACTIVE token extracted by the ONE shared rule in
docs/perf/p318/thp_mode.py (the driver re-parses the raw only to check the
token echoes it; no divergent local parser). `pretouched` is true
exactly for the resident controls. `huge_activation_kb_delta` is the
activation-window AnonHugePages delta (pre-pretouch window for the resident
controls): +2048 KiB iff one 2 MiB huge page was obtained there. The timed
`anon_huge_pages_kb_delta` for a pre-touched control may legitimately be 0.
`huge_not_obtained` is true whenever the ACTIVATION delta is missing or below
one 2 MiB huge page (2048 KiB) — it is NOT derived from the timed delta.

usage: p318_driver.py --bin <p318_first_touch_probe> --out raw.jsonl [--reps 9]
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import thp_mode  # ONE shared THP raw-line parsing rule (no local re-parse)

CELLS = ("small143", "huge1", "resident143", "resident_huge1")
SMALL_PAGES = 143      # mirrors examples/p318_first_touch_probe/cells.rs
HUGE_PAGES = 512       # 2 MiB / 4 KiB
CELL_PAGES = {"small143": SMALL_PAGES, "resident143": SMALL_PAGES,
              "huge1": HUGE_PAGES, "resident_huge1": HUGE_PAGES}
# timed touch count per cell: the huge cells do exactly ONE timed write;
# the small cells keep 143 touches. The resident controls PRE-TOUCH their
# 512 pages BEFORE the timer starts, so the timed region stays as stated.
CELL_TOUCHES = {"small143": SMALL_PAGES, "resident143": SMALL_PAGES,
                "huge1": 1, "resident_huge1": 1}
DATA_KEYS = ("cell", "pages", "touches", "ns_per_cycle", "ns_total",
             "minflt_delta", "majflt_delta", "rss_kb_before", "rss_kb_after",
             "anon_huge_pages_kb_before", "anon_huge_pages_kb_after",
             "anon_huge_pages_kb_delta", "huge_activation_kb_delta",
             "thp_mode_raw", "thp_mode", "pretouched", "huge_not_obtained")
NULLABLE_INT_KEYS = ("rss_kb_before", "rss_kb_after",
                     "anon_huge_pages_kb_before", "anon_huge_pages_kb_after",
                     "anon_huge_pages_kb_delta", "huge_activation_kb_delta")
INT_KEYS = ("minflt_delta", "majflt_delta")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rotated(rep):
    """Manifest order rotated by the rep index: rep 1 starts at cell 0."""
    k = (rep - 1) % len(CELLS)
    return CELLS[k:] + CELLS[:k]


def launch(argv, bin_sha):
    fd_out, p_out = tempfile.mkstemp(prefix="p318_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p318_err_")
    try:
        pid = os.posix_spawn(
            argv[0], argv, os.environ.copy(),
            file_actions=[
                (os.POSIX_SPAWN_OPEN, 1, p_out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
                (os.POSIX_SPAWN_OPEN, 2, p_err, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
            ],
        )
        _, status, ru = os.wait4(pid, 0)
        exit_code = os.waitstatus_to_exitcode(status)
        with os.fdopen(fd_out, "r", encoding="utf8", errors="replace") as f:
            out_text = f.read()
        with os.fdopen(fd_err, "r", encoding="utf8", errors="replace") as f:
            err_text = f.read()
    finally:
        for p in (p_out, p_err):
            try:
                os.unlink(p)
            except OSError:
                pass
    rec = {
        "family": "p318",
        "cell": None,
        "rep": None,
        "pos": None,
        "order": None,
        "bin": os.path.basename(argv[0]),
        "bin_sha256": bin_sha,
        "argv": argv,
        "exit": exit_code,
        "rusage": {
            "utime_s": ru.ru_utime,
            "stime_s": ru.ru_stime,
            "minflt": ru.ru_minflt,
            "maxrss_kb": ru.ru_maxrss,
        },
        "stdout": out_text,
    }
    if exit_code != 0:
        rec["stderr"] = err_text[-4000:]
    return rec


def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _num_pos(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v > 0 and v != float("inf"))


def validate_probe(rec, where):
    """Strict per-launch validation: exit 0, ONE stdout JSON line whose parse
    is byte-equal to the nested `data`, exact key set, per-key types, cell /
    pages / pretouched / huge-flag oracles."""
    if rec["exit"] != 0:
        sys.stderr.write(f"{where}: exit {rec['exit']}: {rec.get('stderr', '')}\n")
        raise SystemExit(3)
    ru = rec["rusage"]
    if not (_num_pos(ru["utime_s"]) or _num_pos(ru["stime_s"])) \
            or ru["utime_s"] + ru["stime_s"] <= 0:
        raise SystemExit(f"{where}: zero wait4 CPU")
    if not _nonneg_int(ru["minflt"]) or not _nonneg_int(ru["maxrss_kb"]) \
            or ru["maxrss_kb"] <= 0:
        raise SystemExit(f"{where}: bad wait4 rusage")
    lines = [l for l in rec["stdout"].splitlines() if l.strip()]
    if len(lines) != 1:
        raise SystemExit(f"{where}: expected exactly one stdout line, got {len(lines)}")
    try:
        data = json.loads(lines[0])
    except json.JSONDecodeError as e:
        raise SystemExit(f"{where}: stdout is not one JSON line: {e}")
    rec["data"] = data
    if not isinstance(data, dict) or set(data) != set(DATA_KEYS):
        raise SystemExit(f"{where}: probe JSON keys must be exactly {DATA_KEYS}, "
                         f"got {sorted(data) if isinstance(data, dict) else data!r}")
    cell = rec["cell"]
    if data["cell"] != cell:
        raise SystemExit(f"{where}: cell echo {data['cell']!r} != {cell!r}")
    if not _nonneg_int(data["pages"]) or data["pages"] != CELL_PAGES[cell] \
            or not _nonneg_int(data["touches"]) or data["touches"] == 0 \
            or data["touches"] != CELL_TOUCHES[cell]:
        raise SystemExit(f"{where}: pages/touches {data['pages']!r}/"
                         f"{data['touches']!r} != "
                         f"{CELL_PAGES[cell]}/{CELL_TOUCHES[cell]}")
    if not _num_pos(data["ns_per_cycle"]) or not _num_pos(data["ns_total"]):
        raise SystemExit(f"{where}: ns_per_cycle/ns_total must be finite and positive")
    for k in INT_KEYS:
        if not _nonneg_int(data[k]):
            raise SystemExit(f"{where}: {k} must be a non-negative integer, got {data[k]!r}")
    for k in NULLABLE_INT_KEYS:
        v = data[k]
        if not (v is None or _nonneg_int(v)):
            raise SystemExit(f"{where}: {k} must be null or a non-negative integer, got {v!r}")
    pre, post = data["anon_huge_pages_kb_before"], data["anon_huge_pages_kb_after"]
    delta = data["anon_huge_pages_kb_delta"]
    if delta is not None and not (pre is not None and post is not None
                                  and delta == post - pre):
        raise SystemExit(f"{where}: anon_huge_pages_kb_delta {delta!r} must equal "
                         f"after-before ({post!r}-{pre!r})")
    raw, tok = data["thp_mode_raw"], data["thp_mode"]
    if not isinstance(raw, str) or not raw:
        raise SystemExit(f"{where}: thp_mode_raw must be a non-empty string")
    if not isinstance(tok, str) or not tok:
        raise SystemExit(f"{where}: thp_mode must be a non-empty string")
    try:
        parsed_tok = thp_mode.parse_thp_token(raw)
    except ValueError as e:
        raise SystemExit(f"{where}: {e}")
    if parsed_tok != tok:
        raise SystemExit(f"{where}: thp_mode {tok!r} != token parsed by the "
                         f"shared rule from thp_mode_raw {raw!r}")
    is_control = cell in ("resident143", "resident_huge1")
    if data["pretouched"] is not is_control:
        raise SystemExit(f"{where}: pretouched {data['pretouched']!r} must be "
                         f"{is_control} for cell {cell}")
    hno = data["huge_not_obtained"]
    if not isinstance(hno, bool):
        raise SystemExit(f"{where}: huge_not_obtained must be a bool, got {hno!r}")
    if not is_control and cell in ("small143", "resident143") and not hno:
        raise SystemExit(f"{where}: huge_not_obtained must be true for the "
                         f"NOHUGEPAGE cell {cell}")


def run(out, probe_bin, probe_sha, reps):
    n = 0
    with open(out, "w", encoding="utf8") as fo:
        for rep in range(1, reps + 1):
            order = rotated(rep)
            for pos, cell in enumerate(order):
                argv = [probe_bin, cell]
                rec = launch(argv, probe_sha)
                rec.update(cell=cell, rep=rep, pos=pos, order=",".join(order))
                validate_probe(rec, f"p318 {cell} rep {rep} pos {pos}")
                fo.write(json.dumps(rec) + "\n")
                fo.flush()
                n += 1
            print(f"p318_driver: rep {rep}/{reps} done ({n} launches)", flush=True)
    want = reps * len(CELLS)
    print(f"p318_driver: wrote {out} ({n} launches = {reps} reps x "
          f"{len(CELLS)} cells; expect {want})")
    if n != want:
        raise SystemExit(f"launch count {n} != expected {want}")


def _selftest_rec(cell, **over):
    """One synthetic launch record whose probe JSON passes validate_probe."""
    pages, touches = CELL_PAGES[cell], CELL_TOUCHES[cell]
    data = {
        "cell": cell, "pages": pages, "touches": touches,
        "ns_per_cycle": 5.0, "ns_total": 5.0 * pages,
        "minflt_delta": 143 if cell in ("small143", "resident143") else 1,
        "majflt_delta": 0, "rss_kb_before": 1200, "rss_kb_after": 1200 + pages * 4,
        "anon_huge_pages_kb_before": 0,
        "anon_huge_pages_kb_after": 2048 if cell in ("huge1", "resident_huge1") else 0,
        "anon_huge_pages_kb_delta": 2048 if cell in ("huge1", "resident_huge1") else 0,
        "huge_activation_kb_delta": 2048 if cell in ("huge1", "resident_huge1") else 0,
        "thp_mode_raw": "always [madvise] never", "thp_mode": "madvise",
        "pretouched": cell in ("resident143", "resident_huge1"),
        "huge_not_obtained": cell in ("small143", "resident143"),
    }
    data.update(over)
    rec = {
        "family": "p318", "cell": cell, "rep": 1, "pos": 0,
        "order": ",".join(CELLS), "bin": "p318_first_touch_probe",
        "bin_sha256": "0" * 64, "argv": ["p318_first_touch_probe", cell],
        "exit": 0,
        "rusage": {"utime_s": 0.001, "stime_s": 0.001, "minflt": 60,
                   "maxrss_kb": 4096},
        "stdout": json.dumps(data), "data": data,
    }
    return rec


def selftest():
    """Focused validation controls only — never launches the probe."""
    print("p318_driver selftest: thp_mode shared rule")
    thp_mode.selftest()
    for cell in CELLS:
        validate_probe(_selftest_rec(cell), f"selftest positive {cell}")
    print("p318_driver selftest ok: all four positive cells validate")

    def neg(name, cell, **over):
        try:
            validate_probe(_selftest_rec(cell, **over), f"selftest {name}")
        except SystemExit:
            print(f"p318_driver selftest ok: {name} rejected")
            return
        raise SystemExit(f"p318_driver selftest: {name} was NOT rejected")

    neg("touches=512 on huge1 (must be exactly 1)", "huge1", touches=512)
    neg("touches=1 on small143 (must be 143)", "small143", touches=1)
    neg("pages wrong", "huge1", pages=143)
    neg("thp raw without brackets", "huge1",
        thp_mode_raw="always madvise never")
    neg("thp token not echoed by raw", "huge1",
        thp_mode_raw="always [madvise] never", thp_mode="always")
    neg("thp token not allowed", "huge1",
        thp_mode_raw="always [weird] never", thp_mode="weird")
    neg("raw/token null", "huge1", thp_mode_raw=None, thp_mode=None)
    # NOTE: huge-activation / timed-minflt oracles are enforced by the
    # reducer (p318_reducer.py), not by the driver; see p318_selftest.py.
    neg("pretouched wrong for control", "resident_huge1", pretouched=False)
    neg("ns_total non-positive", "huge1", ns_total=0)
    print("p318_driver selftest: all controls passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", help="path to the single p318_first_touch_probe binary")
    ap.add_argument("--out", help="raw JSONL output path")
    ap.add_argument("--reps", type=int, default=9)
    ap.add_argument("--selftest", action="store_true",
                    help="run focused validation controls only; no launches")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.bin or not args.out:
        ap.error("--bin and --out are required (or --selftest)")
    if args.reps <= 0:
        raise SystemExit("--reps must be positive")
    if not os.path.isfile(args.bin):
        raise SystemExit(f"{args.bin}: not a file")
    run(args.out, args.bin, sha256_file(args.bin), args.reps)


if __name__ == "__main__":
    main()
