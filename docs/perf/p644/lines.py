"""P644 S0: source file and line of judge samples (llvm-symbolizer, PDB)."""
import collections
import json
import os
import shutil
import subprocess


def find_symbolizer():
    found = shutil.which("llvm-symbolizer")
    if found:
        return found
    default = os.path.join(os.environ.get("ProgramFiles", ""), "LLVM", "bin", "llvm-symbolizer.exe")
    return default if os.path.exists(default) else None


def short_path(path):
    """Repository or registry relative form, without machine directories."""
    p = path.replace("\\", "/")
    for marker in ("/sefer-alloc/sefer-alloc/", "/registry/src/", "/library/"):
        if marker in p:
            tail = p.split(marker, 1)[1]
            return tail.split("/", 1)[1] if marker == "/registry/src/" else tail
    return p.rsplit("/", 1)[-1]


def rows_from(answers, samples):
    """(function, inlined function, file, line, samples) rows from one JSON
    answer per address; also the number of samples without a line."""
    table, unresolved = collections.Counter(), 0
    for answer, ((_, function), count) in zip(answers, samples):
        frames = answer.get("Symbol") or [{}]
        leaf = frames[0]
        if not leaf.get("Line"):
            unresolved += count
        table[(function, leaf.get("FunctionName") or "?",
               short_path(leaf.get("FileName") or "?"), leaf.get("Line", 0))] += count
    return [(*key, n) for key, n in table.most_common()], unresolved


def attribute(symbolizer, exe, rvas):
    samples = list(rvas.items())
    r = subprocess.run([symbolizer, f"--obj={exe}", "--inlines", "--relative-address",
                        "--output-style=JSON"],
                       input="".join(f"{rva:#x}\n" for (rva, _), _ in samples),
                       capture_output=True, text=True, errors="replace", timeout=900)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    answers = [json.loads(line) for line in r.stdout.splitlines() if line.startswith("{")]
    if len(answers) != len(samples):
        raise RuntimeError(f"{len(answers)} answers for {len(samples)} addresses")
    rows, unresolved = rows_from(answers, samples)
    if unresolved == sum(rvas.values()):
        raise RuntimeError("no address has a line: PDB not read")
    return rows, unresolved
