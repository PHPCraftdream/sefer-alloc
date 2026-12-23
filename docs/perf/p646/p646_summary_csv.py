"""Usage: p646_summary_csv.py GENERATED.md OUT.csv : the digest's tables as one CSV (no number is typed by hand)."""
import csv
import pathlib
import re
import sys

text = pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')
commit = re.search(r'^Series commit (\w{40})', text, re.M).group(1)
rows, run, cpu, scen = [], None, None, None
for line in text.splitlines():
    m = re.match(r'## run (\d+), (.+)', line)
    if m:
        run, cpu = m.groups()
    m = re.match(r'### (\w+) \(', line)
    if m:
        scen = m.group(1)
    m = re.match(r'\| (\w+) \| ([\d.]+)(?: \[([\d.]+); ([\d.]+)\])? \| ([\d.]+) \| (\d+) \| (\d+) \| ([\d.]+) \|', line)
    if m and run:
        rows.append([commit, 'Linux', run, cpu.strip(), scen, 12] + [g or '' for g in m.groups()])
assert len(rows) == 6 * 4 * 8, len(rows)
with open(sys.argv[2], 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow('commit os run cpu scenario rounds arm time_over_mi ci_low ci_high peak_over_mi faults kernel_ms huge_share'.split())
    w.writerows(rows)
print('rows', len(rows))
