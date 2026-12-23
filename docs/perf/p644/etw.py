#!/usr/bin/env python3
"""P644 S0: does ETW on this runner give CPU samples, fault and VirtualAlloc
events; sampled profile of g1_wild_judge.

  etw.py check   <outdir>
  etw.py faults  <outdir> <g1_vfree_probe-exe>
  etw.py profile <outdir> <production-exe> <production-fast-exe>
"""
import collections
import csv
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

import lines

MIN_SPIN_SAMPLES = 1000
LAUNCHES = 5
SCENARIOS = ("growmix", "wild", "regrow", "grow64")
KERNEL_BASE = 0xFFFF_0000_0000_0000
SPIN = "import time\nt = time.monotonic()\nwhile time.monotonic() - t < 5:\n    pass\n"
FAULTS = ("for _ in range(20):\n    b = bytearray(16 << 20)\n"
          "    b[::4096] = b'x' * 4096\n    del b\n")
# `, image.ext!` starts the function column; names before and after may hold commas.
IMAGE = re.compile(r",\s+([^,!<>]+\.(?:exe|dll|sys|node|EXE|DLL|SYS)|Unknown|\"Unknown\")!")


def tool(name):
    found = shutil.which(name)
    if found:
        return found
    for root in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if root:
            hits = glob.glob(os.path.join(root, "Windows Kits", "*",
                                          "Windows Performance Toolkit", name + ".exe"))
            if hits:
                return hits[0]
    return None


def run(args, log, env=None, timeout=900):
    r = subprocess.run(args, capture_output=True, text=True, errors="replace",
                       env=env, timeout=timeout)
    log.append({"args": [os.path.basename(args[0]), *args[1:]], "code": r.returncode,
                "stdout": r.stdout[-4000:], "stderr": r.stderr[-4000:]})
    return r


def trace(xperf, flags, out, work, log, env=None):
    """Runs `work()` under an ETW kernel session; returns (etl path, result)."""
    kernel, etl = out + ".kernel.etl", out + ".etl"
    start = run([xperf, "-on", flags, "-BufferSize", "1024",
                 "-MinBuffers", "64", "-MaxBuffers", "512", "-f", kernel], log, env)
    if start.returncode != 0:
        raise RuntimeError(f"xperf -on {flags} failed: {start.stderr or start.stdout}")
    try:
        result = work()
    finally:
        stop = run([xperf, "-d", etl], log, env)
    if stop.returncode != 0:
        raise RuntimeError(f"xperf -d failed: {stop.stderr or stop.stdout}")
    if os.path.exists(kernel):
        os.remove(kernel)
    return etl, result


def dump(xperf, etl, log, env=None, symbols=False):
    text = etl[:-4] + ".dump.txt"
    args = [xperf, "-i", etl, "-o", text]
    if symbols:
        args.append("-symbols")
    r = run([*args, "-a", "dumper"], log, env, timeout=1800)
    if r.returncode != 0:
        raise RuntimeError(f"xperf dumper failed: {r.stderr or r.stdout}")
    return text


def events(lines, pid):
    """Event-name counts of the dumper lines that belong to `pid`."""
    total, own, header = collections.Counter(), collections.Counter(), False
    mark = re.compile(rf"\(\s*{pid}\)")
    for line in lines:
        line = line.strip()
        if line in ("BeginHeader", "EndHeader"):
            header = line == "BeginHeader"
            continue
        if header or "," not in line:
            continue
        name = line.split(",", 1)[0]
        total[name] += 1
        if mark.search(line):
            own[name] += 1
    return total, own


def parse_sample(line):
    """(pid process name, pc, image, function, count) of a SampledProfile line."""
    line = line.strip()
    if not line.startswith("SampledProfile,"):
        return None
    head = [c.strip() for c in line.split(",", 6)]
    if len(head) < 7 or not head[4].startswith("0x"):
        return None
    rest, count, _kind = head[6].rsplit(",", 2)
    matches = list(IMAGE.finditer(", " + rest))
    if not matches:
        return head[2], int(head[4], 16), "?", rest.strip(), int(count)
    last = matches[-1]
    return (head[2], int(head[4], 16), last.group(1).strip('"'),
            (", " + rest)[last.end():].strip().strip('"'), int(count))


def child(code, log):
    p = subprocess.Popen([sys.executable, "-I", "-c", code])
    p.wait(timeout=300)
    log.append({"child_pid": p.pid, "code": p.returncode})
    return p.pid


def check(out):
    result = {"xperf": tool("xperf"), "wpr": tool("wpr"), "samples_ok": False,
              "min_spin_samples": MIN_SPIN_SAMPLES}
    log = []
    xperf = result["xperf"]

    def step(name, fn):
        try:
            fn()
        except Exception as e:  # each step must not hide the others
            result[name + "_error"] = f"{type(e).__name__}: {e}"

    def pmc():
        r = run([xperf, "-pmcsources"], log)
        with open(os.path.join(out, "pmcsources.txt"), "w", encoding="utf-8") as f:
            f.write(f"exit code {r.returncode}\n{r.stdout}\n{r.stderr}")

    def spin():
        etl, pid = trace(xperf, "PROC_THREAD+LOADER+PROFILE", os.path.join(out, "spin"),
                         lambda: child(SPIN, log), log)
        text = dump(xperf, etl, log)
        with open(text, encoding="utf-8", errors="replace") as f:
            total, own = events(f, pid)
        result["spin_events_all"] = dict(total)
        result["spin_events"] = dict(own)
        result["spin_samples"] = own.get("SampledProfile", 0)
        result["samples_ok"] = result["spin_samples"] >= MIN_SPIN_SAMPLES
        os.remove(etl)
        os.remove(text)

    def faults():
        etl, pid = trace(xperf, "PROC_THREAD+LOADER+VIRT_ALLOC+ALL_FAULTS",
                         os.path.join(out, "faults"), lambda: child(FAULTS, log), log)
        text = dump(xperf, etl, log)
        with open(text, encoding="utf-8", errors="replace") as f:
            total, own = events(f, pid)
        result["fault_trace_events_all"] = dict(total)
        result["fault_trace_events_child"] = dict(own)
        os.remove(etl)
        os.remove(text)

    if xperf:
        step("pmcsources", pmc)
        step("spin", spin)
        step("faults", faults)
    result["commands"] = log
    with open(os.path.join(out, "etw_check.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({k: v for k, v in result.items() if k != "commands"}, indent=1))
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as f:
            f.write(f"samples_ok={str(result['samples_ok']).lower()}\n")


HEX = re.compile(r"\b0x[0-9a-fA-F]+\b")
PID = re.compile(r"\(\s*(\d+)\)")


def range_events(lines, regions):
    """Per region (pid, base, size): event names of that process whose line
    holds an address inside the region. Returns (counters, sample lines)."""
    counts = [collections.Counter() for _ in regions]
    by_pid = collections.defaultdict(list)
    for i, (pid, base, size) in enumerate(regions):
        by_pid[pid].append((i, base, size))
    samples, header = [], False
    for line in lines:
        line = line.strip()
        if line in ("BeginHeader", "EndHeader"):
            header = line == "BeginHeader"
            continue
        if header:
            if "Fault" in line.split(",", 1)[0]:
                samples.append("header: " + line)
            continue
        owner = PID.search(line)
        if not owner or int(owner.group(1)) not in by_pid:
            continue
        addresses = [int(h, 16) for h in HEX.findall(line)]
        for i, base, size in by_pid[int(owner.group(1))]:
            if any(base <= a < base + size for a in addresses):
                name = line.split(",", 1)[0]
                counts[i][name] += 1
                if "Fault" in name and counts[i][name] <= 3:
                    samples.append(line)
    return counts, samples


def faults(out, probe):
    xperf = tool("xperf")
    if not xperf:
        raise SystemExit("xperf not found")
    log, runs = [], []

    def work():
        for rep in range(3):
            for mode in ("plain", "va2_4k", "va2_64k"):
                r = subprocess.run([os.path.abspath(probe), "va2_64k_touch", mode],
                                   capture_output=True, text=True, timeout=300)
                if r.returncode != 0:
                    raise RuntimeError(f"probe exit code {r.returncode}: {r.stderr[-500:]}")
                runs.append({"rep": rep, **json.loads(r.stdout)})

    etl, _ = trace(xperf, "PROC_THREAD+LOADER+VIRT_ALLOC+ALL_FAULTS",
                   os.path.join(out, "touch"), work, log)
    text = dump(xperf, etl, log)
    ok = [r for r in runs if r["ok"]]
    with open(text, encoding="utf-8", errors="replace") as f:
        counts, samples = range_events(f, [(r["pid"], r["base"], r["size"]) for r in ok])
    os.remove(etl)
    os.remove(text)
    for r, c in zip(ok, counts):
        r["events_in_range"] = dict(c)
    with open(os.path.join(out, "fault_counts.json"), "w", encoding="utf-8") as f:
        json.dump(runs, f, indent=1)
    with open(os.path.join(out, "fault_sample_lines.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(samples) + "\n")
    print(json.dumps(runs, indent=1))


def image_base(line, image_of_interest):
    """(pid, load base) of an image-load line of the judge (as p220)."""
    line = line.strip()
    if not line.startswith(("I-Start", "I-DCStart", "I-DCEnd")):
        return None
    if "\\" + image_of_interest not in line.lower():
        return None
    c = [x.strip() for x in line.split(",")]
    owner = PID.search(c[2]) if len(c) > 3 else None
    if not owner or not c[3].startswith("0x"):
        return None
    return int(owner.group(1)), int(c[3], 16)


def reduce_dump(lines, image_of_interest="g1_wild_judge.exe"):
    """Counters of (mode, image, function), (pc, image, function) and, for the
    judge image's own samples, (rva, function)."""
    functions, pcs = collections.Counter(), collections.Counter()
    bases, own = {}, collections.Counter()
    for line in lines:
        loaded = image_base(line, image_of_interest)
        if loaded:
            bases.setdefault(*loaded)
            continue
        s = parse_sample(line)
        if not s or not s[0].lower().startswith(image_of_interest):
            continue
        _, pc, image, function, count = s
        mode = "kernel" if pc >= KERNEL_BASE else "user"
        functions[(mode, image, function)] += count
        pcs[(f"{pc:#x}", image, function)] += count
        owner = PID.search(s[0])
        if owner and image.lower() == image_of_interest:
            own[(int(owner.group(1)), pc, function)] += count
    rvas = collections.Counter()
    for (pid, pc, function), count in own.items():
        if pid in bases:
            rvas[(pc - bases[pid], function)] += count
    return functions, pcs, rvas


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def profile(out, exe_prod, exe_fast):
    xperf = tool("xperf")
    cache = os.path.join(out, "symcache")
    exes = {"production": os.path.abspath(exe_prod), "production-fast": os.path.abspath(exe_fast)}
    arms = (("prod", "production", "sefer_default"),
            ("fast", "production-fast", "sefer_default"),
            ("mi", "production", "mi"))
    judge_env = {k: v for k, v in os.environ.items() if not k.startswith(("WJ_", "G1_"))}
    totals, functions_rows, pc_rows, launches_rows, log, failures = [], [], [], [], [], []
    line_rows, line_notes = [], []
    symbolizer = lines.find_symbolizer()
    for scenario in SCENARIOS:
        for arm, build, judge_arm in arms:
            exe = exes[build]
            env = dict(os.environ)
            env["_NT_SYMBOL_PATH"] = (os.path.dirname(exe) + ";srv*" + os.path.join(out, "symbols")
                                      + "*https://msdl.microsoft.com/download/symbols")
            env["_NT_SYMCACHE_PATH"] = cache

            def work():
                for n in range(LAUNCHES):
                    t = time.monotonic()
                    r = subprocess.run([exe, scenario, judge_arm, "1", "1"],
                                       capture_output=True, text=True, env=judge_env, timeout=600)
                    launches_rows.append({"scenario": scenario, "arm": arm, "launch": n,
                                          "code": r.returncode, "wall_s": time.monotonic() - t,
                                          "stdout": r.stdout.strip()})
                    if r.returncode != 0:
                        raise RuntimeError(f"judge exit code {r.returncode}: {r.stderr[-500:]}")

            try:
                etl, _ = trace(xperf, "PROC_THREAD+LOADER+PROFILE",
                               os.path.join(out, f"{scenario}.{arm}"), work, log, env)
                text = dump(xperf, etl, log, env, symbols=True)
                with open(text, encoding="utf-8", errors="replace") as f:
                    functions, pcs, rvas = reduce_dump(f)
                os.remove(etl)
                os.remove(text)
                if not functions:
                    raise RuntimeError("no judge samples in the dump")
            except Exception as e:  # one cell must not hide the others
                failures.append({"scenario": scenario, "arm": arm, "error": str(e)})
                continue
            if scenario in ("wild", "growmix"):
                try:
                    if not symbolizer or not rvas:
                        raise RuntimeError("no llvm-symbolizer" if not symbolizer
                                           else "no image-load base in the dump")
                    rows, unresolved = lines.attribute(symbolizer, exe, rvas)
                    line_rows += [(scenario, arm, *row) for row in rows]
                    line_notes.append({"scenario": scenario, "arm": arm,
                                       "samples": sum(rvas.values()), "no_line": unresolved})
                except Exception as e:  # lines are extra; keep the functions
                    line_notes.append({"scenario": scenario, "arm": arm, "error": str(e)})
            user = sum(n for (m, _, _), n in functions.items() if m == "user")
            totals.append((scenario, arm, LAUNCHES, user, sum(functions.values()) - user))
            functions_rows += [(scenario, arm, *k, n) for k, n in functions.most_common()]
            pc_rows += [(scenario, arm, *k, n) for k, n in pcs.most_common()]
    write_csv(os.path.join(out, "profile_totals.csv"),
              ("scenario", "arm", "launches", "samples_user", "samples_kernel"), totals)
    write_csv(os.path.join(out, "profile_functions.csv"),
              ("scenario", "arm", "mode", "image", "function", "samples"), functions_rows)
    write_csv(os.path.join(out, "profile_pcs.csv"),
              ("scenario", "arm", "pc", "image", "function", "samples"), pc_rows)
    write_csv(os.path.join(out, "profile_lines.csv"),
              ("scenario", "arm", "function", "inlined_function", "file", "line", "samples"),
              line_rows)
    with open(os.path.join(out, "profile_runs.json"), "w", encoding="utf-8") as f:
        json.dump({"symbolizer": symbolizer, "lines": line_notes,
                   "launches": launches_rows, "failures": failures, "commands": log}, f, indent=1)
    for name in ("symbols", "symcache"):
        shutil.rmtree(os.path.join(out, name), ignore_errors=True)
    if failures:
        print(json.dumps(failures, indent=1))
        raise SystemExit(f"{len(failures)} profile cells failed")


def main():
    mode, out = sys.argv[1], os.path.abspath(sys.argv[2])
    os.makedirs(out, exist_ok=True)
    if mode == "check":
        check(out)
    elif mode == "faults":
        faults(out, sys.argv[3])
    elif mode == "profile":
        profile(out, sys.argv[3], sys.argv[4])
    else:
        raise SystemExit("check | faults | profile")


if __name__ == "__main__":
    main()
