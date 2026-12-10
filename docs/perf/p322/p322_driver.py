#!/usr/bin/env python3
"""P322 G1 seed-sweep driver (task #322): cargo-free, git-free, stdlib-only.

Launches the ONE release binary `examples/g1_wild_judge` (built by the slot
workflow with `--features production`) as

    <absolute-bin> <scenario> <sefer|mi|sys> <seed> [scale]

one FRESH process per arm, strictly sequential (no parallelism, no warmup),
and appends strict JSONL records to `--out`, flushed line by line so FILE
ORDER IS THE ACTUAL LAUNCH ORDER.

Judge stdout contract (mirrors examples/g1_wild_judge/enabled.rs:980-988):
the judge prints diagnostic `RESULT ...` lines (feature-gated; a plain
`production` build prints none) and then EXACTLY ONE JSON object line with at
least the keys scenario, arm, seed, scale, ops, ns_per_op, peak_rss, end_rss,
checksum (extra keys allowed). The driver parses the LAST JSON object of
stdout (never the first) and stores the FULL stdout verbatim, losslessly —
a failed judge still yields a complete record with its exit code and stdout.

THP fields (#395): for all P322 arms (`sefer`, `mi`, `sys` — none is
`sefer_pool`), the new producer emits `thp_req_applies=false` with
`thp_req=null, thp_res=null`. Legacy records may carry numeric
`thp_req`/`thp_res`, but such values are not used as evidence.

Effective seed: the judge XORs the seed with 1 (enabled.rs:612 `Rng(seed | 1)`),
so only ODD seeds give distinct streams. The schedule uses exactly the 16 odd
seeds 1,3,...,31 (legacy 1 included); even aliases are rejected upstream of
any reduction.

Schedule (default, scenarios="wild"): for every scenario x scale(0.25, 1) x
seed(16) cell, SIX repetitions. Each repetition runs the three arms
`sefer,mi,sys` once each — one of the six permutations of the triple —
rotated deterministically from (scenario, scale, seed): permutation index =
(sha256("scenario|scale|seed") % 6 + rep - 1) mod 6, so each arm occupies
each launch position exactly twice per cell across the 6 repetitions.
Planned launches N = len(scenarios) * 2 * 16 * 6 * 3 = len(scenarios) * 576
(printed by the driver).

--max-minutes <M>: time cap. The cap is checked ONLY BETWEEN COMPLETE BLOCKS
(a block = one (scenario, scale, seed, rep) triplet = all three arms), so a
stopped run keeps whole triplets only — never a partial triplet, never a
selection of "fast" seeds. The raw file then carries an explicit
`{"kind":"status","incomplete":true,...}` trailer record; the reducer accepts
such a partial run ONLY as incomplete (no score, no LOSS) and demands exactly
N records plus the full planned set for any scored output.

Record schema (one JSON object per line):
  {schema, family, scenario, scale, seed, effective_seed, rep, pos, arm,
   order, bin, bin_sha256, argv, exit, rusage{utime_s,stime_s,minflt,majflt,
   maxrss_kb}, stdout, judge, stderr_tail}
`order` echoes the declared triple for that repetition; `pos` is 0..2;
`argv` is the ABSOLUTE argv with argv[0]'s basename == `bin`; `judge` is the
parsed judge JSON (null for a failed launch). Exactly ONE binary sha256 is
recorded for the whole run (manifest line).

First raw line is the manifest record
  {schema, family, kind:"manifest", scenarios, scales, seeds, reps, arms,
   planned_n, bin, bin_sha256}
and the last line is the status record
  {schema, family, kind:"status", incomplete, records, planned_n,
   completed_blocks}.

usage: p322_driver.py --bin <g1_wild_judge> --out raw.jsonl
                      [--scenarios wild,phase,...] [--max-minutes M]
                      [--selftest]
"""
import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import time

SCENARIOS = ("wild", "phase", "growmix", "regrow", "grow64", "grow1k", "large")
SCALES = (0.25, 1.0)
SEEDS = tuple(range(1, 32, 2))            # 16 odd seeds; effective seed = seed|1
ARMS = ("sefer", "mi", "sys")
REPS = 6
BIN_BASENAME = "g1_wild_judge"
JUDGE_KEYS = ("scenario", "arm", "seed", "scale", "ops", "ns_per_op",
              "peak_rss", "end_rss", "checksum")
PERMS = ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0))
# Strict wrapper schema (judge JSON MAY carry extra feature-gated keys).
LAUNCH_KEYS = {"schema", "family", "scenario", "scale", "seed",
               "effective_seed", "rep", "pos", "arm", "order", "bin",
               "bin_sha256", "argv", "exit", "rusage", "stdout", "judge"}
RUSAGE_KEYS = {"utime_s", "stime_s", "minflt", "majflt", "maxrss_kb"}
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")


def effective_seed(seed):
    return seed | 1


def rotation_offset(scenario, scale, seed):
    """Deterministic per-cell permutation rotation (driver == reducer)."""
    d = hashlib.sha256(f"{scenario}|{scale}|{seed}".encode("utf8")).digest()
    return int.from_bytes(d[:8], "big") % REPS


def cell_order(scenario, scale, seed, rep):
    k = (rotation_offset(scenario, scale, seed) + rep - 1) % REPS
    return tuple(ARMS[i] for i in PERMS[k])


def planned_blocks(scenarios, seeds=SEEDS):
    """Deterministic block order: scenario-major, then scale, seed, rep."""
    for sc in scenarios:
        for scale in SCALES:
            for seed in seeds:
                for rep in range(1, REPS + 1):
                    yield (sc, scale, seed, rep)


# the reducer rebuilds the plan from the manifest's seed list
planned_blocks_scenarios = planned_blocks


def planned_n(scenarios):
    return len(scenarios) * len(SCALES) * len(SEEDS) * REPS * len(ARMS)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_record(scenario, scale, seed, rep, pos, arm, order, argv, bin_sha256,
                exit_code, rusage, stdout, judge=None, stderr_tail=None):
    """THE one record builder. The reducer's --selftest builds its positive
    fixtures with THIS function — never a hand-written divergent shape."""
    assert os.path.isabs(argv[0]), f"argv[0] must be absolute, got {argv[0]!r}"
    assert os.path.basename(argv[0]) == BIN_BASENAME, \
        f"argv[0] basename {os.path.basename(argv[0])!r} != {BIN_BASENAME!r}"
    assert tuple(order) == cell_order(scenario, scale, seed, rep)
    assert order[pos] == arm
    rec = {
        "schema": "p322/1",
        "family": "p322",
        "scenario": scenario,
        "scale": scale,
        "seed": seed,
        "effective_seed": effective_seed(seed),
        "rep": rep,
        "pos": pos,
        "arm": arm,
        "order": ",".join(order),
        "bin": BIN_BASENAME,
        "bin_sha256": bin_sha256,
        "argv": list(argv),
        "exit": exit_code,
        "rusage": {
            "utime_s": rusage.ru_utime,
            "stime_s": rusage.ru_stime,
            "minflt": rusage.ru_minflt,
            "majflt": rusage.ru_majflt,
            "maxrss_kb": rusage.ru_maxrss,
        },
        "stdout": stdout,
        "judge": judge,
    }
    if exit_code != 0 and stderr_tail is not None:
        rec["stderr_tail"] = stderr_tail
    return rec


def parse_judge_stdout(text):
    """Contract: every non-empty line is either `RESULT ...` or JSON; exactly
    ONE JSON object line; it must be the LAST non-empty line. Returns
    (judge_dict_or_None, reason_or_None). A judge without JSON (crash) is
    (None, reason) — the caller decides whether that is fatal (it is not at
    launch time: the raw record keeps exit/stdout regardless)."""
    lines = [l for l in text.split("\n") if l.strip()]
    judge = None
    json_lines = 0
    for l in lines:
        try:
            v = json.loads(l)
        except json.JSONDecodeError:
            if not l.lstrip().startswith("RESULT"):
                return None, f"non-JSON, non-RESULT stdout line: {l[:120]!r}"
            continue
        if not isinstance(v, dict):
            return None, f"stdout JSON line is not an object: {l[:120]!r}"
        judge = v
        json_lines += 1
    if json_lines == 0:
        return None, "no JSON object line in stdout"
    if lines and not isinstance(judge, dict):
        return None, "last stdout line is not the JSON object"
    # the JSON object must be the last non-empty line
    try:
        json.loads(lines[-1])
    except json.JSONDecodeError:
        return None, (f"trailing non-JSON stdout after the judge object: "
                      f"{lines[-1][:120]!r}")
    return judge, None


def launch(argv):
    """posix_spawn + wait4; stdout/stderr via temp files so the judge never
    blocks on a full pipe and the driver keeps stdout losslessly."""
    fd_out, p_out = tempfile.mkstemp(prefix="p322_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p322_err_")
    try:
        pid = os.posix_spawn(
            argv[0], argv, os.environ.copy(),
            file_actions=[
                (os.POSIX_SPAWN_OPEN, 1, p_out,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
                (os.POSIX_SPAWN_OPEN, 2, p_err,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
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
    return exit_code, ru, out_text, err_text


def probe_rep(scenario, scale=0.25, seed=1):
    """Rep whose deterministic rotation puts `sefer` at position 0, so a
    probe record (arm sefer, pos 0) carries coherent schedule metadata and
    passes validate_record. Pure metadata around ONE real launch: the judge
    is still spawned exactly once, and the probe rep is NOT part of N
    (probe.jsonl is never read by the reducer)."""
    for rep in range(1, REPS + 1):
        order = cell_order(scenario, scale, seed, rep)
        if order[0] == "sefer":
            return rep, order
    raise SystemExit(f"probe_rep: no rotation puts sefer first for "
                     f"{scenario} scale {scale} seed {seed}")


def probe(bin_path, out_path, scenarios):
    """CI preflight: ONE real judge launch (first requested scenario, arm
    sefer, seed 1, scale 0.25), spawn/wait4 exactly once, validated by the
    SAME validate_record as the main loop. The record is saved to `out_path`
    EVEN ON FAILURE (so the artifact carries the evidence) and the job then
    fails immediately. The probe record is NOT part of N and is never
    scored (the reducer only reads the driver's raw.jsonl manifest/status
    file, never probe.jsonl)."""
    scenario = scenarios[0]
    argv = [os.path.abspath(bin_path), scenario, "sefer", "1", repr(0.25)]
    exit_code, ru, out_text, err_text = launch(argv)
    judge, parse_reason = parse_judge_stdout(out_text)
    rep, order = probe_rep(scenario)
    rec = make_record(scenario, 0.25, 1, rep, 0, "sefer", order, argv,
                      sha256_file(bin_path), exit_code, ru, out_text,
                      judge=judge,
                      stderr_tail=None if exit_code == 0
                      else err_text[-4000:])
    with open(out_path, "w", encoding="utf8") as fo:
        fo.write(json.dumps(rec) + "\n")
    try:
        validate_record(rec, "preflight probe")
    except SystemExit as e:
        raise SystemExit(f"p322_driver: PREFLIGHT PROBE FAILED (record kept "
                         f"in {out_path}; exit {exit_code}, "
                         f"{parse_reason or 'parsed'}): {e}")
    print(f"p322_driver: preflight probe ok ({scenario} sefer seed 1 scale "
          f"0.25, exit 0, judge schema valid) -> {out_path}; not part of N "
          "and never scored")


def run(out_path, bin_path, bin_sha, scenarios, max_minutes=None):
    n = 0
    blocks_done = 0
    incomplete = False
    start = time.monotonic()
    with open(out_path, "w", encoding="utf8") as fo:
        manifest = {
            "schema": "p322/1",
            "family": "p322",
            "kind": "manifest",
            "scenarios": list(scenarios),
            "scales": list(SCALES),
            "seeds": list(SEEDS),
            "reps": REPS,
            "arms": list(ARMS),
            "planned_n": planned_n(scenarios),
            "bin": BIN_BASENAME,
            "bin_sha256": bin_sha,
        }
        fo.write(json.dumps(manifest) + "\n")
        fo.flush()
        for (sc, scale, seed, rep) in planned_blocks(scenarios):
            if max_minutes is not None and blocks_done > 0 \
                    and (time.monotonic() - start) / 60.0 > max_minutes:
                incomplete = True
                sys.stderr.write(
                    f"p322_driver: --max-minutes {max_minutes} reached "
                    f"({blocks_done} complete blocks); stopping BETWEEN "
                    "blocks, no partial triplet, no seed selection\n")
                break
            order = cell_order(sc, scale, seed, rep)
            for pos, arm in enumerate(order):
                argv = [os.path.abspath(bin_path), sc, arm, str(seed),
                        repr(scale)]
                exit_code, ru, out_text, err_text = launch(argv)
                judge, parse_reason = parse_judge_stdout(out_text)
                rec = make_record(sc, scale, seed, rep, pos, arm, order,
                                  argv, bin_sha, exit_code, ru, out_text,
                                  judge=judge,
                                  stderr_tail=None if exit_code == 0
                                  else err_text[-4000:])
                validate_record(rec, f"{sc} scale {scale} seed {seed} rep "
                                     f"{rep} arm {arm}")
                fo.write(json.dumps(rec) + "\n")
                fo.flush()
                n += 1
                if exit_code != 0:
                    sys.stderr.write(
                        f"p322_driver: {sc} scale {scale} seed {seed} rep "
                        f"{rep} arm {arm}: EXIT {exit_code} "
                        f"({parse_reason or 'no parse'}) — record kept\n")
            blocks_done += 1
            if blocks_done % 16 == 0:
                print(f"p322_driver: {blocks_done} blocks, {n} launches, "
                      f"{(time.monotonic() - start) / 60.0:.1f} min elapsed",
                      flush=True)
        want = planned_n(scenarios)
        status = {
            "schema": "p322/1",
            "family": "p322",
            "kind": "status",
            "incomplete": incomplete,
            "records": n,
            "planned_n": want,
            "completed_blocks": blocks_done,
        }
        fo.write(json.dumps(status) + "\n")
        fo.flush()
    print(f"p322_driver: planned N = {want} launches "
          f"({len(scenarios)} scenarios x {len(SCALES)} scales x "
          f"{len(SEEDS)} seeds x {REPS} reps x {len(ARMS)} arms)")
    print(f"p322_driver: wrote {out_path}: {n} launches in {blocks_done} "
          f"blocks; incomplete={incomplete}")
    if not incomplete and n != want:
        raise SystemExit(f"launch count {n} != planned {want}")


# ── --selftest (validation controls only; never launches the judge) ──────────
class _FakeRusage:
    def __init__(self):
        self.ru_utime = 1.0
        self.ru_stime = 0.1
        self.ru_minflt = 2000
        self.ru_majflt = 0
        self.ru_maxrss = 262144


def judge_stdout(scenario, arm, seed, scale, ops, ns_per_op, checksum):
    """Plausible FULL production judge JSON line, mirroring the unconditional
    suffix of examples/g1_wild_judge/enabled.rs (pool_req/pool_res at :815,
    anon_huge_peak/anon_huge_end at :823-829, user_ms/kernel_ms/faults at
    :834-836, final object at :980-988), PLUS the #316-style extra keys
    `smaps_errors` and `thp_config` to prove extra judge keys are accepted."""
    return ("RESULT example_diag=1\n"
            + json.dumps({
                "scenario": scenario, "arm": arm, "seed": seed,
                "scale": scale, "ops": ops, "ns_per_op": ns_per_op,
                "peak_rss": 4096, "end_rss": 512, "checksum": checksum,
                "pool_req": 8388608, "pool_res": 8388608,
                "thp_req": 2, "thp_res": 2, "thp_hinted": 1,
                "anon_huge_peak": 262144000, "anon_huge_end": 0,
                "user_ms": 980, "kernel_ms": 42, "faults": 1435,
                "smaps_errors": [], "thp_config": None})
            + "\n")


def validate_record(rec, where="record"):
    """THE shared single-launch validator: used by the normal run loop, by
    the --probe-only preflight and by the reducer selftest on every positive
    fixture record. Mirrors the reducer's validate_launch contract (strict
    wrapper keys, judge extras allowed, absolute argv shape, judge echo,
    positive finite ns_per_op) without needing the manifest."""
    if not isinstance(rec, dict) or rec.get("schema") != "p322/1" \
            or rec.get("family") != "p322":
        raise SystemExit(f"{where}: not a p322/1 launch record")
    extra = set(rec) - LAUNCH_KEYS - {"stderr_tail"}
    missing = LAUNCH_KEYS - set(rec)
    if extra or missing:
        raise SystemExit(f"{where}: launch keys must be EXACTLY "
                         f"{sorted(LAUNCH_KEYS)} (+ stderr_tail ONLY for a "
                         f"failed launch); unknown {sorted(extra)}, missing "
                         f"{sorted(missing)}")
    if "stderr_tail" in rec and rec.get("exit") == 0:
        raise SystemExit(f"{where}: stderr_tail is only allowed on a FAILED "
                         "launch (exit != 0)")
    sc, scale, seed = rec["scenario"], rec["scale"], rec["seed"]
    rep, pos, arm = rec["rep"], rec["pos"], rec["arm"]
    want_order = cell_order(sc, scale, seed, rep)
    if rec["order"] != ",".join(want_order):
        raise SystemExit(f"{where}: declared order {rec['order']!r} != the "
                         f"deterministic rotation {','.join(want_order)!r}")
    if arm != want_order[pos]:
        raise SystemExit(f"{where}: arm {arm!r} != order[{pos}] "
                         f"{want_order[pos]!r}")
    if rec["effective_seed"] != effective_seed(seed):
        raise SystemExit(f"{where}: effective_seed {rec['effective_seed']!r} "
                         f"!= {effective_seed(seed)} (judge seed|1)")
    if rec["bin"] != BIN_BASENAME:
        raise SystemExit(f"{where}: bin basename {rec['bin']!r}")
    if not isinstance(rec["bin_sha256"], str) \
            or not SHA_RE.fullmatch(rec["bin_sha256"]):
        raise SystemExit(f"{where}: bin_sha256 must be 64 hex")
    argv = rec["argv"]
    if not (isinstance(argv, list) and argv
            and all(isinstance(a, str) for a in argv)):
        raise SystemExit(f"{where}: argv must be a list of strings")
    if not os.path.isabs(argv[0]):
        raise SystemExit(f"{where}: argv[0] must be ABSOLUTE, got {argv[0]!r}")
    if os.path.basename(argv[0]) != BIN_BASENAME:
        raise SystemExit(f"{where}: basename(argv[0]) "
                         f"{os.path.basename(argv[0])!r} != {BIN_BASENAME!r}")
    if argv[1:] != [sc, arm, str(seed), repr(scale)]:
        raise SystemExit(f"{where}: argv {argv!r} must be [bin, {sc!r}, "
                         f"{arm!r}, {seed!r}, {scale!r}]")
    if rec["exit"] != 0:
        raise SystemExit(f"{where}: nonzero child exit {rec['exit']!r}")
    ru = rec["rusage"]
    if not isinstance(ru, dict) or set(ru) != RUSAGE_KEYS:
        raise SystemExit(f"{where}: rusage keys must be exactly "
                         f"{sorted(RUSAGE_KEYS)}, got "
                         f"{sorted(ru) if isinstance(ru, dict) else ru!r}")
    if ru["utime_s"] < 0 or ru["stime_s"] < 0 \
            or ru["utime_s"] + ru["stime_s"] <= 0:
        raise SystemExit(f"{where}: wait4 CPU must be positive")
    for k in ("minflt", "majflt", "maxrss_kb"):
        if not (isinstance(ru[k], int) and not isinstance(ru[k], bool)
                and ru[k] >= 0):
            raise SystemExit(f"{where}: rusage {k} must be a non-negative int")
    if ru["maxrss_kb"] <= 0:
        raise SystemExit(f"{where}: maxrss_kb must be positive")
    out = rec["stdout"]
    if not isinstance(out, str) or not out.strip():
        raise SystemExit(f"{where}: stdout must be a non-empty string")
    lines = [l for l in out.split("\n") if l.strip()]
    try:
        parsed = json.loads(lines[-1])
    except json.JSONDecodeError as e:
        raise SystemExit(f"{where}: last stdout line is not JSON: {e}")
    if parsed != rec["judge"]:
        raise SystemExit(f"{where}: parsed stdout JSON != nested judge record")
    j = rec["judge"]
    if not isinstance(j, dict):
        raise SystemExit(f"{where}: judge record must be a JSON object")
    for k in JUDGE_KEYS:
        if k not in j:
            raise SystemExit(f"{where}: judge JSON missing key {k!r} "
                             f"(required: {JUDGE_KEYS}; extras allowed)")
    # #395 thp-source truthing: a P322 launch (thp_req_applies present) must
    # declare applies=false with req/res JSON null. Legacy records without
    # the flag keep their numeric thp_req/thp_res as legacy values only —
    # their presence is NOT proof THP was actually applied.
    if "thp_req_applies" in j:
        if not isinstance(j["thp_req_applies"], bool):
            raise SystemExit(f"{where}: thp_req_applies must be a strict "
                             f"bool, got {j['thp_req_applies']!r}")
        if j["thp_req_applies"]:
            raise SystemExit(f"{where}: thp_req_applies must be false for a "
                             "P322 launch")
        if "thp_req" not in j or "thp_res" not in j:
            raise SystemExit(f"{where}: with thp_req_applies=false, BOTH "
                             f"thp_req and thp_res keys must be PRESENT and "
                             f"JSON null (missing keys are NOT null; got "
                             f"thp_req {'absent' if 'thp_req' not in j else j['thp_req']!r}, "
                             f"thp_res {'absent' if 'thp_res' not in j else j['thp_res']!r})")
        if j["thp_req"] is not None or j["thp_res"] is not None:
            raise SystemExit(f"{where}: with thp_req_applies=false, thp_req "
                             f"and thp_res must both be JSON null (got "
                             f"{j['thp_req']!r}, {j['thp_res']!r})")
    else:
        for k in ("thp_req", "thp_res"):
            if k not in j:
                continue  # absent stays optional (prior subset schema)
            v = j[k]
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                raise SystemExit(f"{where}: legacy {k} must be a non-negative "
                                 f"int when present, got {v!r} (explicit "
                                 "null is NOT a legacy value)")
    if "thp_hinted" in j:
        hv = j["thp_hinted"]
        if isinstance(hv, bool) or not isinstance(hv, int) or hv < 0:
            raise SystemExit(f"{where}: thp_hinted must be a non-negative "
                             f"int when present, got {hv!r}")
    if j["scenario"] != sc or j["arm"] != arm:
        raise SystemExit(f"{where}: judge scenario/arm echo mismatch")
    if j["seed"] != seed:
        raise SystemExit(f"{where}: judge seed echo {j['seed']!r} != {seed}")
    if not (isinstance(j["scale"], (int, float))
            and not isinstance(j["scale"], bool)
            and abs(j["scale"] - scale) < 1e-9):
        raise SystemExit(f"{where}: judge scale echo {j['scale']!r} != {scale}")
    if not (isinstance(j["ops"], int) and not isinstance(j["ops"], bool)
            and j["ops"] > 0):
        raise SystemExit(f"{where}: ops {j['ops']!r} must be a positive int")
    nsp = j["ns_per_op"]
    if not (isinstance(nsp, (int, float)) and not isinstance(nsp, bool)
            and nsp > 0 and math.isfinite(nsp)):
        raise SystemExit(f"{where}: ns_per_op {nsp!r} must be finite positive")
    for k in ("peak_rss", "end_rss"):
        if not (isinstance(j[k], int) and not isinstance(j[k], bool)
                and j[k] >= 0):
            raise SystemExit(f"{where}: judge {k} must be a non-negative int")
    ck = j["checksum"]
    if isinstance(ck, bool) or not ((isinstance(ck, int) and ck >= 0)
                                    or (isinstance(ck, str)
                                        and re.fullmatch(r"[0-9]+", ck))):
        raise SystemExit(f"{where}: checksum must be an int or decimal "
                         f"string, got {ck!r}")


def selftest_record(scenario="wild", scale=1.0, seed=1, rep=1, pos=0,
                    arm="sefer", stdout=None, exit_code=0, bin_sha256="a" * 64,
                    **over):
    """Positive fixture built by the SAME make_record the driver uses."""
    order = cell_order(scenario, scale, seed, rep)
    if pos < len(order):
        arm = order[pos]
    if stdout is None:
        stdout = judge_stdout(scenario, arm, seed, scale, 1000000, 100.0,
                              18265433678542711001)
    argv = ["/abs/target/release/examples/" + BIN_BASENAME, scenario, arm,
            str(seed), repr(scale)]
    ru = _FakeRusage()
    rec = make_record(scenario, scale, seed, rep, order.index(arm), arm,
                      order, argv, bin_sha256, exit_code, ru,
                      stdout if exit_code == 0 else "",
                      judge=(json.loads([l for l in stdout.split("\n")
                                         if l.strip()][-1]))
                      if exit_code == 0 and stdout.strip() else None,
                      stderr_tail="boom" if exit_code != 0 else None)
    for k, v in over.items():
        if k == "_replace":
            rec.update(v)
        else:
            raise SystemExit(f"selftest_record: unknown override {k!r}")
    return rec


def selftest():
    print("p322_driver selftest: schedule invariants")
    assert len(SEEDS) == 16 and all(s % 2 == 1 for s in SEEDS)
    eff = {effective_seed(s) for s in SEEDS}
    assert len(eff) == 16, f"seed aliases collide: {sorted(eff)}"
    assert planned_n(("wild",)) == 576
    assert planned_n(SCENARIOS) == 7 * 576
    for sc in SCENARIOS:
        for scale in SCALES:
            for seed in SEEDS:
                counts = {arm: {p: 0 for p in range(3)} for arm in ARMS}
                for rep in range(1, REPS + 1):
                    order = cell_order(sc, scale, seed, rep)
                    assert sorted(order) == sorted(ARMS)
                    for p, arm in enumerate(order):
                        counts[arm][p] += 1
                for arm in ARMS:
                    assert all(c == 2 for c in counts[arm].values()), \
                        f"position imbalance {sc} {scale} {seed} {arm}"
    print("p322_driver selftest ok: 16 distinct odd seeds; every arm twice "
          "in every position per cell")

    print("p322_driver selftest: scenario list validation")
    for bad in ("wild,,phase", "wild,", ",wild", ",", "wild,burst",
                "wild,wild"):
        try:
            parse_scenarios(bad)
        except SystemExit:
            continue
        raise SystemExit(f"p322_driver selftest: {bad!r} was NOT rejected")
    assert parse_scenarios(" wild , phase ") == ("wild", "phase")
    print("p322_driver selftest ok: malformed/duplicate/unknown lists "
          "rejected")

    print("p322_driver selftest: judge stdout parsing")
    good = judge_stdout("wild", "sefer", 1, 1.0, 1000, 5.0, 42)
    j, why = parse_judge_stdout(good)
    assert why is None and j["checksum"] == 42 and j["arm"] == "sefer", why
    j, why = parse_judge_stdout(good + "RESULT trailing_diag=1\n")
    assert why is not None, "trailing junk after JSON must be rejected"
    two = (json.dumps({"a": 1}) + "\n" + good)
    j, why = parse_judge_stdout(two)
    assert why is None and j["checksum"] == 42, \
        "last JSON object must win over earlier JSON-looking lines"
    j, why = parse_judge_stdout("panic: unknown scenario\n")
    assert j is None and why is not None, "no-JSON stdout must parse as failed"

    print("p322_driver selftest: positive record via make_record + validate_record")
    rec = selftest_record()
    assert rec["bin"] == BIN_BASENAME
    assert os.path.basename(rec["argv"][0]) == rec["bin"]
    assert os.path.isabs(rec["argv"][0])
    assert rec["effective_seed"] == 1 and rec["order"] == rec["order"]
    validate_record(rec, "selftest positive")
    j = rec["judge"]
    # the fixture judge stdout is the FULL production record: the required
    # subset plus the unconditional suffix and #316-style extra keys
    for k in ("pool_req", "pool_res", "thp_req", "thp_res", "thp_hinted",
              "anon_huge_peak", "anon_huge_end", "user_ms", "kernel_ms",
              "faults", "smaps_errors", "thp_config"):
        assert k in j, f"fixture judge missing production/extra key {k}"
    print("p322_driver selftest ok: validate_record accepts the full "
          "production fixture (subset + suffix + extras)")

    def neg(name, mutate):
        r = selftest_record()
        mutate(r)
        try:
            validate_record(r, f"selftest {name}")
        except SystemExit:
            print(f"p322_driver selftest ok: {name} rejected")
            return
        raise SystemExit(f"p322_driver selftest: {name} was NOT rejected")

    neg("unknown extra wrapper key", lambda r: r.update(harness_extra=1))
    neg("relative argv[0]", lambda r: r.update(argv=["rel/" + BIN_BASENAME]
                                                + r["argv"][1:]))
    neg("ns_per_op non-finite",
        lambda r: (r["judge"].update(ns_per_op=float("inf")),
                   r.update(stdout=json.dumps(r["judge"]) + "\n")))
    neg("stderr_tail on success", lambda r: r.update(stderr_tail="x"))

    print("p322_driver selftest: thp_req_applies validation (#395)")
    # positive: legacy numeric thp_req/thp_res without the flag stays accepted
    # (fixture is legacy 2/2); those values are legacy only, never proof
    validate_record(selftest_record(), "selftest legacy numeric")
    def mutate_judge(rec, callback):
        """IN PLACE: modify rec['judge'] via callback, then synchronize
        rec['stdout'] so the last non-empty stdout line still parses to the
        nested judge record (the RESULT prefix, if present, is preserved)."""
        callback(rec["judge"])
        lines = [l for l in rec["stdout"].split("\n") if l.strip()]
        keep = [l for l in lines if l.lstrip().startswith("RESULT")]
        if not keep:
            keep = lines[:-1]  # preserve any non-final legal prefix lines
        rec["stdout"] = "\n".join(keep + [json.dumps(rec["judge"])]) + "\n"
        return rec
    def with_judge(mut):
        return mutate_judge(selftest_record(), mut)
    def new_style():
        def mut(j):
            j.pop("thp_req"), j.pop("thp_res"), j.pop("thp_hinted")
            j.update(thp_req_applies=False, thp_req=None, thp_res=None)
        return with_judge(mut)
    validate_record(new_style(), "selftest applies=false/null")
    # the mutated record's stdout must still parse back to the nested judge
    pj, pw = parse_judge_stdout(new_style()["stdout"])
    assert pw is None and pj == new_style()["judge"], pw
    print("p322_driver selftest ok: legacy numeric 2/2 and "
          "thp_req_applies=false with null req/res both accepted")
    neg("applies=false with numeric req",
        lambda r: mutate_judge(r, lambda j: j.update(thp_req_applies=False)))
    neg("applies=false with thp_req key missing",
        lambda r: mutate_judge(r, lambda j: (j.update(thp_req_applies=False,
                                                      thp_res=None),
                                             j.pop("thp_req"))))
    neg("applies=false with thp_res key missing",
        lambda r: mutate_judge(r, lambda j: (j.update(thp_req_applies=False,
                                                      thp_req=None),
                                             j.pop("thp_res"))))
    neg("thp_req_applies null",
        lambda r: mutate_judge(r, lambda j: j.update(thp_req_applies=None,
                                                      thp_req=None,
                                                      thp_res=None)))
    neg("thp_req_applies=true",
        lambda r: mutate_judge(r, lambda j: j.update(thp_req_applies=True,
                                                      thp_req=None,
                                                      thp_res=None)))
    neg("thp_req_applies wrong bool type",
        lambda r: mutate_judge(r, lambda j: j.update(thp_req_applies="false")))
    neg("legacy thp_req null without flag",
        lambda r: mutate_judge(r, lambda j: j.update(thp_req=None)))
    neg("legacy thp_res non-numeric",
        lambda r: mutate_judge(r, lambda j: j.update(thp_res="2")))
    neg("bad thp_hinted",
        lambda r: mutate_judge(r, lambda j: j.update(thp_hinted=-1)))
    print("p322_driver selftest ok: thp_req_applies negative cases rejected")
    print("p322_driver selftest: CLI mode validation (no spawn)")
    # the exact workflow preflight argv: --probe-only WITHOUT --out must be
    # accepted (this used to fail before any spawn)
    a = build_parser().parse_args(["--bin", "/abs/g1_wild_judge",
                                   "--probe-only", "--probe-out",
                                   "probe.jsonl", "--scenarios", "wild"])
    require_cli_args(a)
    assert a.probe_only and a.out is None and a.probe_out == "probe.jsonl"
    # normal mode still requires --out
    a2 = build_parser().parse_args(["--bin", "/abs/g1_wild_judge",
                                    "--scenarios", "wild"])
    try:
        require_cli_args(a2)
    except SystemExit as e:
        assert "--out is required" in str(e), str(e)
        print("p322_driver selftest ok: normal mode without --out rejected")
    else:
        raise SystemExit("p322_driver selftest: normal mode without --out "
                         "was NOT rejected")
    # --bin is always required
    try:
        require_cli_args(build_parser().parse_args(["--probe-only",
                                                    "--probe-out", "p"]))
    except SystemExit as e:
        assert "--bin is required" in str(e), str(e)
        print("p322_driver selftest ok: missing --bin rejected")
    else:
        raise SystemExit("p322_driver selftest: missing --bin was NOT rejected")
    print("p322_driver selftest ok: probe-only mode needs no --out")

    print("p322_driver selftest: probe schedule metadata")
    for sc in SCENARIOS:
        rep, order = probe_rep(sc)
        assert order[0] == "sefer", (sc, rep, order)
        # synthetically rebuild the probe record (NO judge launch) and run
        # the SAME validator the preflight uses
        argv = ["/abs/target/release/examples/" + BIN_BASENAME, sc, "sefer",
                "1", repr(0.25)]
        prec = make_record(sc, 0.25, 1, rep, 0, "sefer", order, argv,
                           "a" * 64, 0, _FakeRusage(), judge_stdout(
                               sc, "sefer", 1, 0.25, 1000000, 100.0,
                               18265433678542711001),
                           judge=json.loads(judge_stdout(
                               sc, "sefer", 1, 0.25, 1000000, 100.0,
                               18265433678542711001).strip().split("\n")[-1]))
        validate_record(prec, f"selftest probe {sc}")
    print("p322_driver selftest ok: probe rep puts sefer first for ALL "
          "scenarios and the probe record passes validate_record")
    print("p322_driver selftest: all controls passed")


def parse_scenarios(s):
    if not s or not s.strip():
        raise SystemExit("--scenarios must be a non-empty comma string")
    parts = [p.strip() for p in s.split(",")]
    if any(not p for p in parts):
        raise SystemExit(f"malformed --scenarios list {s!r}: empty element "
                         "(e.g. 'wild,,phase' or a trailing comma)")
    seen, out = set(), []
    for p in parts:
        if p not in SCENARIOS:
            raise SystemExit(f"unknown scenario {p!r}; allowed: {SCENARIOS}")
        if p in seen:
            raise SystemExit(f"duplicate scenario {p!r}")
        seen.add(p)
        out.append(p)
    return tuple(out)


def build_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", help="path to the single g1_wild_judge binary")
    ap.add_argument("--out", help="raw JSONL output path")
    ap.add_argument("--scenarios", default="wild",
                    help="comma-separated subset of "
                         + ",".join(SCENARIOS) + " (no duplicates)")
    ap.add_argument("--max-minutes", type=float, default=None,
                    help="time cap; stops BETWEEN complete (seed x rep) "
                         "blocks only and marks the run incomplete")
    ap.add_argument("--probe-only", action="store_true",
                    help="ONE preflight launch (first requested scenario, "
                         "sefer, seed 1, scale 0.25), validated by the same "
                         "record validator; fails the job on error and is "
                         "never scored")
    ap.add_argument("--probe-out", default="probe.jsonl",
                    help="preflight probe record path (default probe.jsonl)")
    ap.add_argument("--selftest", action="store_true",
                    help="schedule + parsing controls only; no launches")
    return ap


def require_cli_args(args):
    """CLI mode validation ONLY (no filesystem access, no spawning):
    --bin is ALWAYS required; --out is required in normal mode but NOT in
    --probe-only preflight mode (the workflow passes --probe-out instead)."""
    if not getattr(args, "bin", None):
        raise SystemExit("--bin is required (absolute path to the single "
                         "g1_wild_judge binary)")
    if not getattr(args, "probe_only", False) \
            and not getattr(args, "out", None):
        raise SystemExit("--out is required in normal mode (or use "
                         "--probe-only, which needs only --probe-out)")


def main():
    ap = build_parser()
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    require_cli_args(args)
    scenarios = parse_scenarios(args.scenarios)
    if not os.path.isfile(args.bin):
        raise SystemExit(f"{args.bin}: not a file")
    if os.path.basename(args.bin) != BIN_BASENAME:
        raise SystemExit(f"binary basename must be {BIN_BASENAME}, got "
                         f"{os.path.basename(args.bin)!r}")
    if not os.path.isabs(args.bin):
        raise SystemExit(f"--bin must be an ABSOLUTE path, got {args.bin!r}")
    if args.probe_only:
        probe(args.bin, args.probe_out, scenarios)
        return
    if args.max_minutes is not None and args.max_minutes <= 0:
        raise SystemExit("--max-minutes must be positive")
    run(args.out, args.bin, sha256_file(args.bin), scenarios,
        args.max_minutes)


if __name__ == "__main__":
    main()
