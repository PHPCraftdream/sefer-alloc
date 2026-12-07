import json, math, sys, collections
rows = collections.defaultdict(dict)
for l in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(l)
    rows[(r["scenario"], r["rep"])][r["arm"]] = r
T = {5: 2.776, 8: 2.365, 10: 2.262, 16: 2.131}
print(f"{'scenario':8s} {'sefer ns/op':>12s} {'mi ns/op':>10s} {'sefer/mi gm [95% CI]':>28s} {'n':>3s}")
for sc in ("grow64", "growmix", "regrow", "wild", "phase"):
    lr, s, m = [], [], []
    for (scn, rep), d in sorted(rows.items()):
        if scn != sc or "sefer" not in d or "mi" not in d:
            continue
        lr.append(math.log(d["sefer"]["ns_per_op"] / d["mi"]["ns_per_op"]))
        s.append(d["sefer"]["ns_per_op"]); m.append(d["mi"]["ns_per_op"])
    n = len(lr)
    mean = sum(lr) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in lr) / (n - 1))
    h = T.get(n - 1, 2.0) * sd / math.sqrt(n)
    print(f"{sc:8s} {sorted(s)[n//2]:12.2f} {sorted(m)[n//2]:10.2f} {math.exp(mean):.3f} [{math.exp(mean-h):.3f}; {math.exp(mean+h):.3f}] {n:>3d}")
