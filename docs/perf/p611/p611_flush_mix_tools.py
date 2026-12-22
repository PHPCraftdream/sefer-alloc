#!/usr/bin/env python3
"""P611 C1 `flush-mix` cheap pre-check TOOLING (task #559).

Stdlib only; imports the FROZEN strict Callgrind parser from
`docs/perf/p426/p426_callgrind.py` (never re-implements it). Two
subcommands plus a selftest:

  identity  write/validate the strict build-identity JSON (fail-closed
            input validation before any measurement is spent)
  judge     PASS / NO-GO / INVALID from raw Callgrind profiles and the
            bench-internals judge records (exit 0 for PASS and NO-GO,
            exit 1 for INVALID)
  --selftest  synthetic fixtures in temp dirs only (marked NOT DATA via
            the reserved creator constant and an explicit root
            `"not_data": true` marker; the real `judge` path rejects
            them unless an explicit emulator/selftest flag or env is
            set), plus a static contract check of the workflow yml.

All numbers are Callgrind instruction counts (Ir) of the WHOLE measured
process (`profile.total_ir`, the raw collected total from the profile
header), never time and never a single symbol's self Ir.
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p426"))
import p426_callgrind as p426  # noqa: E402

# ---------------------------------------------------------------------------
# FROZEN criteria (declared BEFORE any data; task #559 / P611 C1 design §4.1)
# ---------------------------------------------------------------------------
SCENARIOS = ("growmix", "wild", "phase")
BUILDS = ("base", "c1")
# The Ir comparison uses the shipping builds. Under bench-internals the base
# lookup is instrumented (canonical_base_of plus thread-local windows) and C1
# bypasses it, so that comparison would show a saving production does not have.
# The counter build only proves that the C1 path ran.
BASE_FEATURES = "production"
C1_FEATURES = BASE_FEATURES + " flush-mix"
COUNTER_FEATURES = "production internals bench-internals flush-mix"
# Event counts of the C1 and counter builds may differ through time-driven
# decay only; a larger gap means they did not run the same path.
EVENT_TOLERANCE_PCT = 1
# Design P611 §4.1(i) frozen bar: per-overflow-flush-event saving >= 20 Ir,
# measured on the WHOLE-PATH Callgrind total Ir of growmix. (The design
# §C1 falsification "<5 kills" is NOT a second threshold here; the frozen
# precheck threshold is 20 per the task wording; <20 => NO-GO.)
MIN_SAVING_IR_PER_EVENT = 20
# Wild/phase no-growth tolerance: 5 basis points = 0.05%. Frozen BEFORE any
# data. Justification: exact deterministic Callgrind Ir still differs between
# two binaries built from the same sources by ONE Cargo feature (pure code
# layout drift shifts unrelated functions); a production change in P591
# observed other scenarios unchanged within 0.03%; 0.05% is the repo's
# established noise band NOISE_BAND_BP=5 in docs/perf/p613/p613_slot_tools.py;
# and 0.05% is tiny vs the growmix gap being targeted. Strict zero growth
# would treat unrelated code-layout drift as a regression.
NO_GROWTH_TOLERANCE_BP = 5
# FLUSH_N = 8 slots per overflow-flush event (at most 8 slots per event).
SLOTS_PER_EVENT = 8
MIX_SYMBOL = "flush_class_mix"
BASE_CALLER = "free_magazine_full"
BASE_CALLEE = "flush_class_internal"
SCOPE = "per_thread_per_run_window"
EMUL_ENV = "P611_FLUSH_MIX_EMUL_ALLOW_NOT_DATA"


class Invalid(Exception):
    """Any fail-closed deviation => VERDICT: INVALID."""


# ---------------------------------------------------------------------------
# Strict JSON helpers (duplicate-key rejection, no NaN/Infinity)
# ---------------------------------------------------------------------------

def _no_dupes(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Invalid("duplicate JSON key %r" % k)
        out[k] = v
    return out


def _no_const(tok):
    raise Invalid("non-finite JSON constant %r" % tok)


def load_strict_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise Invalid("cannot read %s: %s" % (os.path.basename(path), e))
    try:
        return json.loads(text, object_pairs_hook=_no_dupes,
                          parse_constant=_no_const)
    except Invalid:
        raise
    except ValueError as e:
        raise Invalid("malformed JSON in %s: %s"
                      % (os.path.basename(path), e))


# ---------------------------------------------------------------------------
# Input validation helpers
# ---------------------------------------------------------------------------

def _hex40(s, what):
    if (not isinstance(s, str) or len(s) != 40
            or any(c not in "0123456789abcdef" for c in s)):
        raise Invalid("%s must be 40 lowercase hex chars" % what)
    return s


def _hex64(s, what):
    if (not isinstance(s, str) or len(s) != 64
            or any(c not in "0123456789abcdef" for c in s)):
        raise Invalid("%s must be 64 lowercase hex chars" % what)
    return s


def _clean_str(s, what):
    if not isinstance(s, str) or not s.strip():
        raise Invalid("%s must be a non-empty string" % what)
    if "\n" in s or "\r" in s or '"' in s or "'" in s:
        raise Invalid("%s must not contain newlines or quotes" % what)
    return s


def _valid_seed(v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise Invalid("seed must be a non-negative integer")
    return v


def _valid_scale(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Invalid("scale must be a number")
    if not math.isfinite(v) or v <= 0 or v > 2:
        raise Invalid("scale must be finite, > 0 and <= 2")
    return v


def re_digits(s):
    return isinstance(s, str) and s != "" and all(c in "0123456789"
                                                  for c in s)


def validate_identity(obj):
    """Exact key set and exact constant values; raises Invalid."""
    if not isinstance(obj, dict):
        raise Invalid("identity must be a JSON object")
    want = {
        "source_commit": None, "source_tree": None, "rustc": None,
        "base_features": BASE_FEATURES, "c1_features": C1_FEATURES,
        "base_binary_sha256": None, "c1_binary_sha256": None,
        "counter_features": COUNTER_FEATURES, "counter_binary_sha256": None,
        "valgrind": None, "seed": None, "scale": None,
        "scenarios": list(SCENARIOS),
    }
    if set(obj.keys()) != set(want.keys()):
        raise Invalid(
            "identity key set mismatch: got %s" % sorted(obj.keys()))
    for k, v in want.items():
        if v is not None and obj[k] != v:
            raise Invalid("identity %s must be %r, got %r" % (k, v, obj[k]))
    _hex40(obj["source_commit"], "source_commit")
    _hex40(obj["source_tree"], "source_tree")
    _clean_str(obj["rustc"], "rustc")
    _clean_str(obj["valgrind"], "valgrind")
    _hex64(obj["base_binary_sha256"], "base_binary_sha256")
    _hex64(obj["c1_binary_sha256"], "c1_binary_sha256")
    _hex64(obj["counter_binary_sha256"], "counter_binary_sha256")
    if len({obj["base_binary_sha256"], obj["c1_binary_sha256"],
            obj["counter_binary_sha256"]}) != 3:
        raise Invalid("base, c1 and counter binary sha256 must be distinct")
    _valid_seed(obj["seed"])
    _valid_scale(obj["scale"])
    return obj


# ---------------------------------------------------------------------------
# identity subcommand
# ---------------------------------------------------------------------------

def cmd_identity(a):
    commit = _hex40(a.commit, "--commit")
    tree = _hex40(a.tree, "--tree")
    rustc = _clean_str(a.rustc, "--rustc")
    valgr = _clean_str(a.valgrind, "--valgrind")
    base_sha = _hex64(a.base_sha, "--base-sha")
    c1_sha = _hex64(a.c1_sha, "--c1-sha")
    counter_sha = _hex64(a.counter_sha, "--counter-sha")
    if not re_digits(a.seed):
        raise Invalid("--seed must be a non-negative decimal integer")
    seed = int(a.seed)
    try:
        scale = float(a.scale)
    except ValueError:
        raise Invalid("--scale must be a number")
    _valid_seed(seed)
    _valid_scale(scale)
    obj = {
        "source_commit": commit,
        "source_tree": tree,
        "rustc": rustc,
        "base_features": BASE_FEATURES,
        "c1_features": C1_FEATURES,
        "base_binary_sha256": base_sha,
        "c1_binary_sha256": c1_sha,
        "counter_features": COUNTER_FEATURES,
        "counter_binary_sha256": counter_sha,
        "valgrind": valgr,
        "seed": seed,
        "scale": scale,
        "scenarios": list(SCENARIOS),
    }
    validate_identity(obj)
    text = json.dumps(obj, indent=2, allow_nan=False, sort_keys=True) + "\n"
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("identity written: %s" % a.out)
    return 0


# ---------------------------------------------------------------------------
# judge subcommand
# ---------------------------------------------------------------------------

def _int_field(rec, key, minimum, what):
    v = rec.get(key)
    if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
        raise Invalid("%s: %s must be an integer >= %d"
                      % (what, key, minimum))
    return v


def profile_not_data(path, text):
    for ln in text.splitlines():
        if ln.startswith("desc:") and "NOT DATA" in ln:
            return True
    return False


def load_profile(dirpath, scenario, build, allow):
    for name in ("callgrind_%s_%s.out" % (scenario, build),
                 "callgrind_%s_%s.out.gz" % (scenario, build)):
        p = os.path.join(dirpath, name)
        if os.path.isfile(p):
            try:
                prof = p426.parse_callgrind(p)
            except p426.Fail as e:
                raise Invalid("%s: parse failure: %s" % (name, e))
            synthetic = prof.creator == p426.SYNTHETIC_CREATOR
            with open(p, "r", encoding="utf-8", errors="strict") as f:
                text = f.read()
            marked = profile_not_data(p, text)
            if (synthetic or marked) and not allow:
                raise Invalid(
                    "%s: synthetic fixture markers present (reserved "
                    "creator and/or desc NOT DATA) but no explicit "
                    "allow flag/env was set; real measurement data must "
                    "never carry them" % name)
            total = prof.total_ir
            if total is None or total <= 0:
                raise Invalid("%s: collected total Ir must be > 0" % name)
            if prof.total_self_ir != total:
                raise Invalid(
                    "%s: total_ir != total_self_ir (%d vs %d)"
                    % (name, total, prof.total_self_ir))
            lo = 10 ** 3 if allow else 10 ** 5
            if total < lo or total > 10 ** 12:
                raise Invalid(
                    "%s: total Ir %d outside the sane magnitude bound "
                    "[%d, 10^12]" % (name, total, lo))
            return prof
    raise Invalid("missing profile callgrind_%s_%s.out[.gz]"
                  % (scenario, build))


def sum_calls(prof, callee_sub, caller_sub=None):
    total = 0
    found = False
    for caller, callee, calls, _incl, _w, explicit in prof.records:
        if not explicit:
            continue
        if callee_sub is not None and callee_sub not in callee[1]:
            continue
        if caller_sub is not None:
            if caller is None or caller_sub not in caller[1]:
                continue
        found = True
        total += calls
    return found, total


def run_judge(dirpath, allow):
    """Returns (verdict_string, exit_code, report_text)."""
    lines = []

    def out(s=""):
        lines.append(s)

    def fail(reason):
        msg = "VERDICT: INVALID %s" % reason
        lines.append(msg)
        return ("INVALID", 1, "\n".join(lines) + "\n")

    ident_path = os.path.join(dirpath, "build_identity.json")
    if not os.path.isfile(ident_path):
        return fail("missing build_identity.json")
    try:
        ident = validate_identity(load_strict_json(ident_path))
    except Invalid as e:
        return fail("build_identity.json: %s" % e)

    env_allow = os.environ.get(EMUL_ENV) == "1"
    allow = allow or env_allow

    rows = []
    for scenario in SCENARIOS:
        recs = {}
        profs = {}
        try:
            for build in BUILDS + ("counter",):
                rp = os.path.join(dirpath,
                                  "judge_%s_%s.json" % (scenario, build))
                if not os.path.isfile(rp):
                    return fail("missing judge_%s_%s.json"
                                % (scenario, build))
                rec = load_strict_json(rp)
                if not isinstance(rec, dict):
                    return fail("judge_%s_%s.json is not a JSON object"
                                % (scenario, build))
                if "not_data" in rec and not allow:
                    return fail(
                        "judge_%s_%s.json carries the not_data marker but "
                        "no allow flag/env was set" % (scenario, build))
                if rec.get("scenario") != scenario:
                    return fail("judge_%s_%s.json: scenario mismatch"
                                % (scenario, build))
                if rec.get("arm") != "sefer":
                    return fail("judge_%s_%s.json: arm must be 'sefer'"
                                % (scenario, build))
                if rec.get("seed") != ident["seed"]:
                    return fail("judge_%s_%s.json: seed != identity seed"
                                % (scenario, build))
                if rec.get("scale") != ident["scale"]:
                    return fail("judge_%s_%s.json: scale != identity scale"
                                % (scenario, build))
                _int_field(rec, "ops", 1, "judge_%s_%s" % (scenario, build))
                _int_field(rec, "checksum", 0,
                           "judge_%s_%s" % (scenario, build))
                recs[build] = rec
                if build != "counter":
                    profs[build] = load_profile(dirpath, scenario, build,
                                                allow)
            if len({(r["ops"], r["checksum"]) for r in recs.values()}) != 1:
                return fail(
                    "scenario %s: ops or checksum differ between builds "
                    "(deterministic workload identity broken)" % scenario)
            for build in BUILDS:
                if "p611_flush_mix" in recs[build]:
                    return fail("scenario %s: %s record contains root key "
                                "p611_flush_mix (only the bench-internals "
                                "counter build emits it)" % (scenario, build))
            mix = recs["counter"].get("p611_flush_mix")
            if not isinstance(mix, dict):
                return fail("scenario %s: counter record missing the "
                            "p611_flush_mix object" % scenario)
            if set(mix.keys()) != {"feature_enabled", "partition_events",
                                   "hash_double_miss", "scope"}:
                return fail("scenario %s: p611_flush_mix key set mismatch"
                            % scenario)
            if mix["feature_enabled"] is not True:
                return fail("scenario %s: feature_enabled must be exactly "
                            "boolean true" % scenario)
            if mix["scope"] != SCOPE:
                return fail("scenario %s: p611_flush_mix scope must be %r"
                            % (scenario, SCOPE))
            ev = mix["partition_events"]
            hdm = mix["hash_double_miss"]
            for nm, v in (("partition_events", ev),
                          ("hash_double_miss", hdm)):
                if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                    return fail("scenario %s: %s must be a non-negative "
                                "integer" % (scenario, nm))
            if ev == 0 and scenario == "growmix":
                return fail("scenario %s: partition_events == 0; the "
                            "partition path must have executed" % scenario)
            if hdm > ev * SLOTS_PER_EVENT:
                return fail(
                    "scenario %s: hash_double_miss %d > partition_events "
                    "%d * %d slots" % (scenario, hdm, ev, SLOTS_PER_EVENT))
            # Counter/profile activation oracle (C1 build).
            found, calls_mix = sum_calls(profs["c1"], MIX_SYMBOL)
            if scenario == "growmix" and (not found or calls_mix <= 0):
                return fail(
                    "scenario %s: no explicit calls= record to a "
                    "%s* symbol in the C1 profile (path must have executed)"
                    % (scenario, MIX_SYMBOL))
            if abs(calls_mix - ev) * 100 > EVENT_TOLERANCE_PCT * max(ev, 1):
                return fail(
                    "scenario %s: C1 profile %s calls sum %d is not within "
                    "the tolerance of partition_events %d"
                    % (scenario, MIX_SYMBOL, calls_mix, ev))
            # growmix independent expected event count (BASE build).
            if scenario == "growmix":
                found, calls_base = sum_calls(profs["base"], BASE_CALLEE,
                                              caller_sub=BASE_CALLER)
                # The callee is `#[inline]`: absent means inlined, which the
                # report states; a present but different count is INVALID.
                base_seen = calls_base if found else None
                if found and abs(calls_base - ev) * 100 \
                        > EVENT_TOLERANCE_PCT * ev:
                    return fail(
                        "growmix: base overflow count %d is not within the "
                        "tolerance of partition_events %d" % (calls_base, ev))
        except Invalid as e:
            return fail(str(e))
        base_ir = profs["base"].total_ir
        c1_ir = profs["c1"].total_ir
        rows.append((scenario, base_ir, c1_ir, calls_mix, hdm))
    crit = {}
    for scenario, base_ir, c1_ir, ev, _hdm in rows:
        if scenario == "growmix":
            num = base_ir - c1_ir
            ok = num >= MIN_SAVING_IR_PER_EVENT * ev
            crit[scenario] = ("saving_per_event", num, ev, ok)
        else:
            num = c1_ir - base_ir
            ok = num * 10000 <= base_ir * NO_GROWTH_TOLERANCE_BP
            bp = (num * 10000.0 / base_ir) if base_ir else 0.0
            crit[scenario] = ("growth_bp", num, bp, ok)

    out("P611 C1 flush-mix pre-check judge (task #559)")
    out("identity: commit %s tree %s" % (ident["source_commit"][:12],
                                         ident["source_tree"][:12]))
    out("identity: base features %r" % ident["base_features"])
    out("identity: c1   features %r" % ident["c1_features"])
    out("identity: counter features %r (activation only, no Ir taken)"
        % ident["counter_features"])
    out("growmix base overflow calls: %s" % (
        "not observable (callee inlined)" if base_seen is None
        else base_seen))
    out("identity: rustc %r valgrind %r seed %d scale %r"
        % (ident["rustc"], ident["valgrind"], ident["seed"],
           ident["scale"]))
    out("")
    out("NOTE: all Ir numbers below are Callgrind instruction counts of "
        "the WHOLE measured process (profile header total), not time.")
    out("")
    w = max(len(s) for s in SCENARIOS)
    hdr = ("%%-%ds %%12s %%12s %%10s %%10s %%8s %%20s %%8s %%s" % w) % (
        "scenario", "base_ir", "c1_ir", "delta", "events", "hdm",
        "metric", "value", "criterion")
    out(hdr)
    nog = []
    for scenario, base_ir, c1_ir, ev, hdm in rows:
        name, num, den, ok = crit[scenario]
        delta = c1_ir - base_ir
        if name == "saving_per_event":
            metric = "saving_ir/event"
            shown = "%d/%d = %.3f" % (num, den, num / den)
        else:
            metric = "growth_bp"
            shown = "%.3f bp (tol %d)" % (den, NO_GROWTH_TOLERANCE_BP)
        out(("%%-%ds %%12d %%12d %%10d %%10d %%8d %%20s %%8s %%s" % w) % (
            scenario, base_ir, c1_ir, delta, ev, hdm, metric, shown,
            "pass" if ok else "FAIL"))
        if not ok:
            nog.append((scenario, name, num, den))
    if nog:
        parts = []
        for scenario, name, num, den in nog:
            if name == "saving_per_event":
                parts.append(
                    "%s saving %d Ir over %d events = %.3f Ir/event < "
                    "frozen %d Ir/event"
                    % (scenario, num, den, num / den,
                       MIN_SAVING_IR_PER_EVENT))
            else:
                parts.append(
                    "%s growth %d Ir = %.3f bp > frozen tolerance %d bp"
                    % (scenario, num, den, NO_GROWTH_TOLERANCE_BP))
        msg = "VERDICT: NO-GO " + "; ".join(parts)
        lines.append("")
        lines.append(msg)
        return ("NO-GO", 0, "\n".join(lines) + "\n")
    lines.append("")
    lines.append("VERDICT: PASS")
    return ("PASS", 0, "\n".join(lines) + "\n")


def cmd_judge(a):
    allow = a.allow_not_data or os.environ.get(EMUL_ENV) == "1"
    verdict, code, report = run_judge(a.dir, allow)
    sys.stdout.write(report)
    return code


# ---------------------------------------------------------------------------
# --selftest: synthetic fixtures in temp dirs only (all marked NOT DATA)
# ---------------------------------------------------------------------------

SYN_CREATOR = p426.SYNTHETIC_CREATOR


def synth_profile(base_ir, c1_ir=False, mix_incl=4000000,
                  base_overflow=None):
    """Raw Callgrind text the frozen p426 parser accepts. self-Ir sums
    exactly to TOTAL. base growmix may carry an explicit
    free_magazine_full -> flush_class_internal calls record."""
    calls = 1000
    lines = [
        "version: 1",
        "creator: %s" % SYN_CREATOR,
        "pid: 4242",
        "cmd: synthetic-fixture",
        "desc: NOT DATA - synthetic fixture (never real measurement data)",
        "positions: line",
        "events: Ir",
    ]
    total = c1_ir if c1_ir else base_ir
    body = []
    if not c1_ir and base_overflow:
        body.append("fn=%s" % BASE_CALLER)
        body.append("10 100")
        body.append("cfn=%s_internal" % BASE_CALLEE)
        body.append("calls=%d 11" % base_overflow)
        body.append("20 5000000")
    elif c1_ir:
        body.append("fn=%s" % BASE_CALLER)
        body.append("10 100")
        body.append("cfn=alloc_core_small_%s" % MIX_SYMBOL)
        body.append("calls=%d 11" % calls)
        body.append("20 %d" % mix_incl)
    else:
        body.append("fn=%s" % BASE_CALLER)
        body.append("10 100")
    body.append("fn=judge_main_other")
    body.append("30 %d" % (total - 100))
    lines.extend(body)
    lines.append("summary: %d" % total)
    return "\n".join(lines) + "\n"


def synth_record(scenario, c1):
    rec = {
        "scenario": scenario,
        "arm": "sefer",
        "seed": 1,
        "scale": 0.125,
        "ops": 100000,
        "checksum": 448000,
        "not_data": True,
    }
    if c1:
        rec["p611_flush_mix"] = {
            "feature_enabled": True,
            "partition_events": 1000,
            "hash_double_miss": 7,
            "scope": SCOPE,
        }
    return rec


def synth_identity(commit=None, c1_sha=None):
    return {
        "source_commit": commit or ("a" * 40),
        "source_tree": "b" * 40,
        "rustc": "rustc 1.90.0 (fixture)",
        "base_features": BASE_FEATURES,
        "c1_features": C1_FEATURES,
        "base_binary_sha256": "c" * 64,
        "c1_binary_sha256": c1_sha or "d" * 64,
        "counter_features": COUNTER_FEATURES,
        "counter_binary_sha256": "e" * 64,
        "valgrind": "valgrind-3.22.0 (fixture)",
        "seed": 1,
        "scale": 0.125,
        "scenarios": list(SCENARIOS),
    }


def write_fixture(root, base_growmix_ir, c1_growmix_ir,
                  base_other_ir=1000000, c1_other_ir=1000000,
                  base_overflow=1000, ident=None, tweak=None):
    """One fixture dir: identity + 9 judge records + 6 profiles."""
    os.makedirs(root)
    ipath = os.path.join(root, "build_identity.json")
    obj = ident if ident is not None else synth_identity()
    with open(ipath, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, allow_nan=False) + "\n")
    for scenario in SCENARIOS:
        for build in BUILDS + ("counter",):
            rec = synth_record(scenario, build == "counter")
            if tweak:
                rec = tweak(rec, scenario, build)
                if rec is None:
                    continue
            with open(os.path.join(root,
                                   "judge_%s_%s.json" % (scenario, build)),
                      "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec, allow_nan=False) + "\n")
            if build == "counter":
                continue
            if scenario == "growmix":
                text = synth_profile(
                    base_growmix_ir,
                    c1_ir=(c1_growmix_ir if build == "c1" else False),
                    base_overflow=base_overflow)
            else:
                text = synth_profile(
                    base_other_ir,
                    c1_ir=(c1_other_ir if build == "c1" else False))
            with open(os.path.join(root, "callgrind_%s_%s.out"
                                   % (scenario, build)),
                      "w", encoding="utf-8", newline="\n") as f:
                f.write(text)


def check(name, cond, counter):
    counter[0] += 1
    if not cond:
        raise AssertionError("selftest check failed: %s" % name)


def expect(root, allow, verdict):
    v, _code, _rep = run_judge(root, allow)
    return v == verdict


def re_word_trigger(text, word):
    return re.search(r"^  %s:" % word, text, re.M) is None


def workflow_contract(counter, root_repo):
    """Static contract of .github/workflows/p611-flush-mix-precheck.yml."""
    path = os.path.join(root_repo, ".github", "workflows",
                        "p611-flush-mix-precheck.yml")
    with open(path, "r", encoding="utf-8", newline="\n") as f:
        text = f.read()
    check("trigger workflow_dispatch present", "workflow_dispatch:" in text,
          counter)
    check("no pull_request trigger", "pull_request" not in text, counter)
    check("no push trigger", re_word_trigger(text, "push"), counter)
    check("no schedule trigger", re_word_trigger(text, "schedule"), counter)
    check("name p611-flush-mix-precheck-manual",
          "name: p611-flush-mix-precheck-manual" in text, counter)
    check("permissions contents read",
          "permissions:" in text and "contents: read" in text, counter)
    check("base features exact", 'cargo build --release --example '
          'g1_wild_judge --features "%s"' % BASE_FEATURES in text, counter)
    check("c1 features exact", 'cargo build --release --example '
          'g1_wild_judge --features "%s"' % C1_FEATURES in text, counter)
    check("counter features exact", 'cargo build --release --example '
          'g1_wild_judge --features "%s"' % COUNTER_FEATURES in text, counter)
    check("binaries recorded by sha256sum",
          "g1_wild_judge_base" in text and "g1_wild_judge_c1" in text
          and "bin.sha256" in text, counter)
    check("scenarios include growmix wild phase",
          "scenarios=(growmix wild phase)" in text, counter)
    clean_i = text.find("Require clean checkout")
    mkdir_i = text.find('mkdir -p "$OUT')
    check("clean-check step present", clean_i != -1, counter)
    check("clean-check precedes any output-dir creation",
          clean_i != -1 and mkdir_i != -1 and clean_i < mkdir_i, counter)
    check("output dir under target/",
          "/target/p611-flush-mix-precheck" in text, counter)
    check("no WJ_/G1_ env exports",
          not re.search(r"^\s*(export\s+)?(WJ_|G1_)\w+=", text, re.M),
          counter)
    return 15


def _identity_validates(seed_str, scale_str, out_path):
    """Run the identity subcommand's full validation; True iff accepted."""
    ns = argparse.Namespace(
        out=out_path, commit="a" * 40, tree="b" * 40, rustc="rustc 1",
        base_sha="c" * 64, c1_sha="d" * 64, counter_sha="e" * 64,
        valgrind="valgrind-3.22",
        seed=seed_str, scale=scale_str)
    try:
        cmd_identity(ns)
        return True
    except Invalid:
        return False


def selftest():
    import shutil
    import tempfile
    counter = [0]
    root = tempfile.mkdtemp(prefix="p611_selftest_")
    try:
        # identity validation: seed/scale bounds (seed 5 accepted, seed
        # -1 / non-digit / scale > 2 rejected). cmd_identity's stdout is
        # silenced; it only prints the "identity written" line.
        d = os.path.join(root, "ident_ok")
        os.makedirs(d)
        unused = os.path.join(d, "unused.json")
        saved_stdout = sys.stdout
        sys.stdout = open(os.devnull, "w")
        try:
            check("identity accepts seed 5",
                  _identity_validates("5", "0.125", unused), counter)
            for bad_seed in ("-1", "1x", ""):
                check("identity rejects seed %r" % bad_seed,
                      not _identity_validates(bad_seed, "0.125", unused),
                      counter)
            check("identity rejects scale 3 (> 2)",
                  not _identity_validates("5", "3", unused), counter)
        finally:
            sys.stdout.close()
            sys.stdout = saved_stdout
        # (1) PASS fixture reachable.
        d = os.path.join(root, "pass")
        write_fixture(d, base_growmix_ir=10000000, c1_growmix_ir=9950000,
                      base_other_ir=1000000, c1_other_ir=1000000)
        check("PASS fixture", expect(d, True, "PASS"), counter)
        # (2) NO-GO low saving; exact boundary 20 => PASS; 20*events-1 NO-GO.
        d = os.path.join(root, "low")
        write_fixture(d, base_growmix_ir=1000000, c1_growmix_ir=981000,
                      base_other_ir=1000000, c1_other_ir=1000000)
        check("NO-GO saving 19 Ir/event", expect(d, True, "NO-GO"), counter)
        d = os.path.join(root, "exact20")
        write_fixture(d, base_growmix_ir=1000000, c1_growmix_ir=980000,
                      base_other_ir=1000000, c1_other_ir=1000000)
        check("boundary saving == 20 Ir/event passes",
              expect(d, True, "PASS"), counter)
        d = os.path.join(root, "under20")
        write_fixture(d, base_growmix_ir=1000000, c1_growmix_ir=980001,
                      base_other_ir=1000000, c1_other_ir=1000000)
        check("saving 20*events-1 (19.999 Ir/event) => NO-GO",
              expect(d, True, "NO-GO"), counter)
        # (3) wild growth: >5 bp NO-GO; exactly 5 bp PASS; 5bp+1 NO-GO.
        d = os.path.join(root, "grow_big")
        write_fixture(d, base_growmix_ir=10000000, c1_growmix_ir=9950000,
                      base_other_ir=1000000, c1_other_ir=1000600)
        check("wild growth 6 bp => NO-GO", expect(d, True, "NO-GO"), counter)
        d = os.path.join(root, "grow_exact")
        write_fixture(d, base_growmix_ir=10000000, c1_growmix_ir=9950000,
                      base_other_ir=1000000, c1_other_ir=1000500)
        check("wild growth exactly 5 bp => PASS",
              expect(d, True, "PASS"), counter)
        d = os.path.join(root, "grow_plus1")
        write_fixture(d, base_growmix_ir=10000000, c1_growmix_ir=9950000,
                      base_other_ir=1000000, c1_other_ir=1000501)
        check("wild growth 5 bp + 1 Ir => NO-GO",
              expect(d, True, "NO-GO"), counter)
        # (4) INVALID cases.
        d = os.path.join(root, "inv_creator")
        write_fixture(d, 10000000, 9950000)
        check("synthetic creator without allow flag => INVALID",
              expect(d, False, "INVALID"), counter)
        d = os.path.join(root, "inv_notdata")
        write_fixture(d, 10000000, 9950000)
        check("not_data record without flag => INVALID",
              expect(d, False, "INVALID"), counter)
        d = os.path.join(root, "inv_missing")
        write_fixture(d, 10000000, 9950000)
        os.remove(os.path.join(d, "judge_wild_c1.json"))
        check("missing judge file => INVALID",
              expect(d, True, "INVALID"), counter)
        d = os.path.join(root, "inv_malformed")
        write_fixture(d, 10000000, 9950000)
        with open(os.path.join(d, "callgrind_growmix_base.out"), "a",
                  encoding="utf-8", newline="\n") as f:
            f.write("calls=garbage\n")
        check("malformed profile => INVALID",
              expect(d, True, "INVALID"), counter)

        def t_base_feat(rec, scenario, build):
            if build == "base":
                rec["p611_flush_mix"] = {
                    "feature_enabled": True, "partition_events": 1000,
                    "hash_double_miss": 7, "scope": SCOPE}
            return rec
        d = os.path.join(root, "inv_base_feat")
        write_fixture(d, 10000000, 9950000, tweak=t_base_feat)
        check("base record carrying p611_flush_mix => INVALID",
              expect(d, True, "INVALID"), counter)

        def t_no_mix(rec, scenario, build):
            if build == "counter":
                rec.pop("p611_flush_mix")
            return rec
        d = os.path.join(root, "inv_no_mix")
        write_fixture(d, 10000000, 9950000, tweak=t_no_mix)
        check("c1 record missing p611_flush_mix => INVALID",
              expect(d, True, "INVALID"), counter)

        def t_counter(rec, scenario, build):
            if build == "counter" and "p611_flush_mix" in rec:
                rec["p611_flush_mix"]["partition_events"] = 980
            return rec
        d = os.path.join(root, "inv_counter")
        write_fixture(d, 10000000, 9950000, tweak=t_counter)
        check("partition_events off the profile calls by 2 % => INVALID",
              expect(d, True, "INVALID"), counter)

        def t_zero(rec, scenario, build):
            if build == "counter" and "p611_flush_mix" in rec:
                rec["p611_flush_mix"]["partition_events"] = 0
            return rec
        d = os.path.join(root, "inv_zero")
        write_fixture(d, 10000000, 9950000, tweak=t_zero)
        check("partition_events == 0 => INVALID",
              expect(d, True, "INVALID"), counter)
        d = os.path.join(root, "inv_basecount")
        write_fixture(d, base_growmix_ir=10000000, c1_growmix_ir=9950000,
                      base_overflow=980)
        check("growmix base expected count mismatch => INVALID",
              expect(d, True, "INVALID"), counter)
        d = os.path.join(root, "base_inlined")
        write_fixture(d, base_growmix_ir=10000000, c1_growmix_ir=9950000,
                      base_overflow=None)
        check("inlined base callee is reported, not INVALID",
              run_judge(d, True)[0] == "PASS"
              and "callee inlined" in run_judge(d, True)[2], counter)
        d = os.path.join(root, "inv_ident_feat")
        ident = synth_identity()
        ident["base_features"] = BASE_FEATURES + " extra"
        write_fixture(d, 10000000, 9950000, ident=ident)
        check("identity feature mismatch => INVALID",
              expect(d, True, "INVALID"), counter)
        d = os.path.join(root, "inv_same_sha")
        ident = synth_identity(c1_sha="c" * 64)
        write_fixture(d, 10000000, 9950000, ident=ident)
        check("identical sha256 => INVALID",
              expect(d, True, "INVALID"), counter)

        def t_ops(rec, scenario, build):
            if build == "c1":
                rec["ops"] = 100001
            return rec
        d = os.path.join(root, "inv_ops")
        write_fixture(d, 10000000, 9950000, tweak=t_ops)
        check("base/c1 ops mismatch => INVALID",
              expect(d, True, "INVALID"), counter)

        def t_cksum(rec, scenario, build):
            if build == "c1":
                rec["checksum"] = 448001
            return rec
        d = os.path.join(root, "inv_cksum")
        write_fixture(d, 10000000, 9950000, tweak=t_cksum)
        check("base/c1 checksum mismatch => INVALID",
              expect(d, True, "INVALID"), counter)
        d = os.path.join(root, "inv_dupkey")
        write_fixture(d, 10000000, 9950000)
        p = os.path.join(d, "judge_growmix_base.json")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write('{"scenario":"growmix","arm":"sefer","seed":1,'
                    '"scale":0.125,"ops":100000,"checksum":448000,'
                    '"not_data":true,"not_data":true}\n')
        check("duplicate JSON key => INVALID",
              expect(d, True, "INVALID"), counter)

        def t_hdm(rec, scenario, build):
            if build == "counter" and "p611_flush_mix" in rec:
                rec["p611_flush_mix"]["hash_double_miss"] = 8001
            return rec
        d = os.path.join(root, "inv_hdm")
        write_fixture(d, 10000000, 9950000, tweak=t_hdm)
        check("hash_double_miss > events*8 => INVALID",
              expect(d, True, "INVALID"), counter)
        # (5) non-vacuity: each outcome actually produced above.
        d = os.path.join(root, "pass")
        got = run_judge(d, True)[0]
        check("PASS outcome produced on plausible data", got == "PASS",
              counter)
        got = run_judge(os.path.join(root, "low"), True)[0]
        check("NO-GO outcome produced on plausible data", got == "NO-GO",
              counter)
        got = run_judge(os.path.join(root, "inv_counter"), True)[0]
        check("INVALID outcome produced on plausible data", got == "INVALID",
              counter)
        # (6) workflow static contract.
        repo = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
        n_checks = workflow_contract(counter, repo)  # counts via check()
        print("p611_flush_mix_tools selftest: %d checks OK" % counter[0])
        print("p611_flush_mix_tools selftest OK")
        return 0
    finally:
        if os.environ.get("P611_EMUL_KEEP") != "1":
            shutil.rmtree(root, ignore_errors=True)


def main(argv):
    if "--selftest" in argv:
        return selftest()
    ap = argparse.ArgumentParser(
        description="P611 C1 flush-mix pre-check tools (task #559)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ident = sub.add_parser("identity")
    ident.add_argument("--out", required=True)
    ident.add_argument("--commit", required=True)
    ident.add_argument("--tree", required=True)
    ident.add_argument("--rustc", required=True)
    ident.add_argument("--base-sha", required=True)
    ident.add_argument("--c1-sha", required=True)
    ident.add_argument("--counter-sha", required=True)
    ident.add_argument("--valgrind", required=True)
    ident.add_argument("--seed", required=True)
    ident.add_argument("--scale", required=True)
    ident.set_defaults(func=cmd_identity)
    jud = sub.add_parser("judge")
    jud.add_argument("--dir", required=True)
    jud.add_argument("--allow-not-data", action="store_true")
    jud.set_defaults(func=cmd_judge)
    a = ap.parse_args(argv)
    try:
        return a.func(a)
    except Invalid as e:
        print("VERDICT: INVALID %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
