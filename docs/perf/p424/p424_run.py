#!/usr/bin/env python3
"""#390: paired rotation of the clean judge binaries built with WJ_THP=1 and WJ_THP=4 (+ mimalloc arm) inside WSL2.
Writes raw.jsonl (one judge record per run, plus rep/label) and failures.txt; prints one progress line per cell."""
import json, os, subprocess, sys, time

HOME = os.path.expanduser('~')
BIN = {1: f'{HOME}/m390/judge_thp1', 4: f'{HOME}/m390/judge_thp4'}
OUT = f'{HOME}/m390/out'
os.makedirs(OUT, exist_ok=True)

# (scenario, reps)
PLAN = [('grow64', 40), ('growmix', 40), ('regrow', 40), ('wild', 40), ('phase', 40),
        ('vecgrow', 20), ('large', 20), ('large_dense', 20)]
ARMS = [('t1', BIN[1], 'sefer_pool', 1), ('t4', BIN[4], 'sefer_pool', 4), ('mi', BIN[1], 'mi', 1)]
only = sys.argv[1:]  # optional scenario filter
smoke = os.environ.get('M390_SMOKE') == '1'

raw = open(f'{OUT}/raw.jsonl', 'a' if not smoke else 'w')
fail = open(f'{OUT}/failures.txt', 'a')
t0 = time.time()
for si, (scenario, reps) in enumerate(PLAN):
    if only and scenario not in only:
        continue
    for rep in range(1, (1 if smoke else reps) + 1):
        for k in range(3):
            label, binary, arm, thp = ARMS[(rep + si + k) % 3]
            t = time.time()
            try:
                p = subprocess.run([binary, scenario, arm, '1', '1'], capture_output=True, text=True, timeout=600)
            except subprocess.TimeoutExpired:
                fail.write(f'timeout rep={rep} scenario={scenario} label={label}\n'); fail.flush(); continue
            dt = time.time() - t
            lines = [l for l in p.stdout.splitlines() if l.startswith('{')]
            if p.returncode != 0 or len(lines) != 1:
                fail.write(f'bad run rc={p.returncode} json_lines={len(lines)} rep={rep} scenario={scenario} label={label} err={p.stderr[:300]!r}\n'); fail.flush(); continue
            rec = json.loads(lines[0])
            if rec.get('scenario') != scenario or rec.get('arm') != arm:
                fail.write(f'label mismatch rep={rep} scenario={scenario} label={label}\n'); fail.flush(); continue
            rec['rep'] = rep
            rec['label'] = label
            rec['wall_s'] = round(dt, 3)
            raw.write(json.dumps(rec) + '\n'); raw.flush()
        print(f'{scenario} rep={rep} elapsed={time.time() - t0:.0f}s', flush=True)
print('DONE', flush=True)
