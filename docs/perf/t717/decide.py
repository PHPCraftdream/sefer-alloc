"""Pooled decision over pairs of P651 series (rule of T717_PREREG.md).

usage: decide.py P651_DIR TARGETS SERIES_DIR[,SERIES_DIR] ...
TARGETS is a comma list of scenario:os whose gain must survive, or "-". Every
group is judged over the valid jobs of all its series. Prints one line per
scenario and the outcome.
"""
import sys
from pathlib import Path

G1 = ("grow64", "grow1k", "growmix", "regrow", "large", "wild", "phase")
MIN_JOBS, CLASS_JOBS = 8, 3
G1_POINT, G1_UPPER, OTHER_UPPER, CLASS_POINT = 1.015, 1.03, 1.05, 1.05


def judge(scenario, target, ci, n, classes, breach):
    """(word, reasons); ci = (point, low, high) of head/base over n valid jobs,
    classes = {processor: (point, jobs)}."""
    bad = ["memory breach"] if breach else []
    bad += [f"{c} {point:.4f} over {CLASS_POINT}" for c, (point, jobs) in sorted(classes.items())
            if jobs >= CLASS_JOBS and point > CLASS_POINT]
    if n < MIN_JOBS:
        return ("BROKEN", bad) if bad else ("TOO FEW", [f"{n} valid jobs of {MIN_JOBS}"])
    point, _low, high = ci
    if scenario in G1:
        if point > G1_POINT:
            bad.append(f"point {point:.4f} over {G1_POINT}")
        if high > G1_UPPER:
            bad.append(f"upper {high:.4f} over {G1_UPPER}")
    elif high > OTHER_UPPER:
        bad.append(f"upper {high:.4f} over {OTHER_UPPER}")
    if target and high >= 1:
        bad.append(f"gain lost: upper {high:.4f}")
    return ("BROKEN" if bad else "HOLDS"), bad


def outcome(words):
    if "BROKEN" in words:
        return "KEEP SEPARATE"
    return "KEEP SEPARATE (too few valid jobs)" if "TOO FEW" in words else "MERGE RECOMMENDED"


def group(report, B, dirs, targets):
    packages = [report.load_package(B, d) for d in dirs]
    specs = [p["spec"] for p in packages]
    same = ("os", "base_sha", "head_sha", "base_features", "head_features", "scenarios")
    assert all(s[k] == specs[0][k] for s in specs for k in same), f"{dirs}: series differ"
    runs = [j["run"] for p in packages for j in p["jobs"]]
    assert sum(len({j["run"] for j in p["jobs"]}) for p in packages) == len(set(runs)), "run used twice"
    jobs = [j for p in packages for j in p["jobs"]]
    words = []
    print(f"## {' + '.join(Path(d).name for d in dirs)}: {specs[0]['os']}, {len(jobs)} jobs, "
          f"{specs[0]['base_features']} -> {specs[0]['head_features']}")
    for s in specs[0]["scenarios"]:
        ci, n = report.pooled(B, jobs, s, "head/base")
        classes = {}
        for c in {j["cls"] for j in jobs}:
            one, k = report.pooled(B, [j for j in jobs if j["cls"] == c], s, "head/base")
            if k:
                classes[c] = (one[0], k)
        word, why = judge(s, f"{s}:{specs[0]['os']}" in targets, ci, n, classes,
                          any(j["direct"][s]["breach"] for j in jobs))
        words.append(word)
        text = f"{ci[0]:.4f} [{ci[1]:.4f}; {ci[2]:.4f}]" if n > 1 else "-"
        print(f"{s:<20} {text:<26} n={n:<3} {word}" + (": " + "; ".join(why) if why else ""))
    return words


def main(argv):
    sys.dont_write_bytecode = True
    sys.path.insert(0, argv[0])
    import p651_report
    import p651_tools
    targets = set() if argv[1] == "-" else set(argv[1].split(","))
    words = [w for a in argv[2:] for w in group(p651_report, p651_tools, a.split(","), targets)]
    print(f"outcome: {outcome(words)}")


if __name__ == "__main__":
    main(sys.argv[1:])
