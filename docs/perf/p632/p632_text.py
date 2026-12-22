#!/usr/bin/env python3
"""Text of the P632 report; every number is computed from the unpacked data."""
import statistics as st

CLASS = {'6975P-C': 'Xeon 6975P-C', '8573C': 'Xeon 8573C', '8370C': 'Xeon 8370C',
         '7763': 'EPYC 7763', '9V74': 'EPYC 9V74', '9V45': 'EPYC 9V45', 'pool': 'all five'}
TRIGGER_POINTS = 5.0


def table(head, rows):
    return '\n'.join(['| %s |' % ' | '.join(head), '|' + '---|' * len(head)]
                     + ['| %s |' % ' | '.join(r) for r in rows])


def share(slow, total):
    return '%d/%d (%.1f %%)' % (slow, total, 100 * slow / total)


def stage1(data, one):
    pooled, pads = one
    tool = data['stage1']['tool']
    rows, states = [], {}
    for cls, builds in pooled.items():
        fa, pr = builds['fa'], builds['pr']
        rate_f, rate_p = tool.fraction(fa), tool.fraction(pr)
        state = ('NOT REPRODUCED' if rate_f < 0.015 else
                 'REPRODUCED' if rate_f >= 0.03 and rate_f >= 3 * rate_p else 'INCONCLUSIVE')
        states[cls] = state
        rows.append([CLASS[cls], share(sum(r['slow'] for r in fa), len(fa)),
                     share(sum(r['slow'] for r in pr), len(pr)), str(pads[cls]['fa']), state])
    assert [c for c, s in states.items() if s != 'NOT REPRODUCED'] == ['9V45'], states
    assert states['9V45'] == 'INCONCLUSIVE'
    turin = pooled['9V45']
    assert tool.fraction(turin['pr']) > tool.fraction(turin['fa'])
    return '''## 2. Stage 1: the mode was not reproduced

Run 51146091392 (fork `<fork>`), commit `%s`, tag `archive/p632-slow-mode-stage1`, %d jobs. **Every build had a probe compiled into the judge** (it recorded addresses and could pad the heap), and a python parent started the launches. Part A, address randomisation on:

%s

- On four of the five CPU classes the answer is NOT REPRODUCED. On EPYC 9V45 it is INCONCLUSIVE: `production-fast` had slow launches, but `production` had a larger share, so the mode of `production-fast` was not shown there either.
- With no reproduced class, no knockout of stage 1 has a verdict for the mechanism.
''' % (data['stage1']['identity']['commit.txt'][0][:9], len(data['stage1']['jobs']),
       table(['CPU class', '`production-fast` slow / launches', '`production` slow / launches',
              'confirmed stack offsets', 'verdict'], rows))


def stage2(data, two):
    classes, job_states = two
    tool = data['stage2']['tool']
    rows, factor_rows = [], []
    for cls, (cells, pads, values) in classes.items():
        f, fs, p = (cells[('A', 'S', a)] for a in ('f', 'fs', 'p'))
        state = tool.verdicts(cells, pads)[0]
        assert state == 'REPRODUCED', (cls, state)
        rows.append([CLASS[cls], share(*f), share(*fs), share(*p),
                     '%.1f' % (100 * (tool.rate_of(f) - tool.rate_of(p))),
                     tool.fs_state(f, fs, p, pads.get('f', set()), pads.get('fs', set()))
                     .replace('fs ', '', 1)])
        assert not pads.get('f') and not pads.get('fs')
    jobs = [s for states in job_states.values() for s in states]
    other = [s for s in jobs if s != 'REPRODUCED']
    assert other == ['INCONCLUSIVE'] and job_states['9V74'].count('INCONCLUSIVE') == 1

    cells = classes['pool'][0]
    f, p = cells[('A', 'S', 'f')], cells[('A', 'S', 'p')]
    factors = list(tool.FACTORS) + [('S', 'f', 'no other load before (part A0)')]
    for cond, arm, name in factors:
        part = 'A0' if name.startswith('no other') else 'A'
        x = cells[(part, cond, arm)]
        verdict = tool.factor_state(x, f, p)
        per = []
        for cls, (c, _, _) in classes.items():
            if cls != 'pool':
                per.append('%s: %s' % (cls, tool.factor_state(
                    c[(part, cond, arm)], c[('A', 'S', 'f')], c[('A', 'S', 'p')])))
        factor_rows.append([name, share(*x), verdict, '; '.join(
            '%s %s' % (c.split(': ')[0], c.split(': ')[1].lower()) for c in per)])
        if arm == 'fp':
            assert verdict == 'SWITCHES THE MODE OFF', (name, verdict)
        else:
            assert verdict == 'no effect', (name, verdict)

    values = classes['pool'][2]
    size = []
    for cls, (_, _, groups) in classes.items():
        if cls == 'pool':
            continue
        cellrow = [CLASS[cls]]
        for arm in ('f', 'fs', 'p'):
            group = groups[('A', 'S', arm)]
            median = st.median(r['ns'] for r in group)
            slow = [r['ns'] for r in group if r['slow']]
            cellrow += ['%.2f' % median,
                        '%.2f' % (st.median(slow) / median) if slow else '-']
        size.append(cellrow)
    assert values
    pool = {a: cells[('A', 'S', a)] for a in ('f', 'fs', 'p')}
    pct = {a: 100 * tool.rate_of(v) for a, v in pool.items()}
    text = '''## 3. Stage 2: unmodified binaries reproduce it

Run 51163041887 (fork `<fork>`), commit `%s`, tag `archive/p632-slow-mode-stage2`, %d jobs, 12 link orders per build. `f` = `production-fast`, `fs` = `f` with lever `s` of P631 (no grouped links for a contiguous flush run), `p` = `production`. A launch is slow above %.2f x the median of its job, part, condition and build. Baseline: launched as P631 launched (`env -i` with `PATH` and `HOME`).

%s

**Reproduced on all five CPU classes** (class by class, jobs pooled). Of %d single jobs %d is INCONCLUSIVE (on EPYC 9V74); a single job is only indicative.

How slow a slow launch is (median ns per operation of all launches; median of the slow ones over it):

%s

## 4. One factor at a time

Pooled over the five classes. The rules: a factor switches the mode off if its arm is far below `f` and no higher than `production`; it has no effect at two thirds of `f` or more. A class with few launches often only reaches "partial or unclear".

%s

- The environment block, the python launcher and the absence of earlier load have **no effect**.
- **Probe code compiled into the judge switches the mode off**, with or without its variables. This explains why stage 1 did not see it.
- **No stack offset is slow repeatedly**: part B (256 offsets without randomisation, `f` and `fs`) confirmed no offset in any job, so the knockout part did not run.

## 5. `fs`

`fs` had %s slow launches against %s of `production` and %s of `f`, pooled: a difference to `production` of %.1f percentage points (shares of launches). By the frozen rule the pool answer is that `fs` removes the mode; on EPYC 9V45 and Xeon 6975P-C alone the rule only answers that it reduces it. In words: `fs` brings the share down to about the level of `production`.

## 6. What is established and what is not

- Established: the mode exists in unmodified `production-fast` binaries on five CPU classes, and depends on what is compiled into the binary.
- **The mechanism is not established.** Inference, not proof: it depends on code or data placement. **It can come back with any edit**, with `fs` in place as well.
- **Trigger to reopen:** in the next series the share of slow launches of `production-fast` exceeds that of `production` by more than %.0f percentage points.
- **The data of this report already meets that number**: %s of `f` against %s of `production` is %.1f percentage points (slow as defined above). The trigger therefore means "the mode is still there at the level measured here", not a rise above it.
''' % (data['stage2']['identity']['commit.txt'][0][:9], len(data['stage2']['jobs']),
       tool.THRESHOLD,
       table(['CPU class', '`f`', '`fs`', '`p`', '`f` - `p`, points', 'rule on `fs`'], rows),
       len(jobs), len(other),
       table(['CPU class', '`f` ns', 'slow', '`fs` ns', 'slow', '`p` ns', 'slow'], size),
       table(['Factor', 'slow / launches', 'pool', 'by class'], factor_rows),
       share(*pool['fs']), share(*pool['p']), share(*pool['f']), pct['fs'] - pct['p'],
       TRIGGER_POINTS, share(*pool['f']), share(*pool['p']), pct['f'] - pct['p'])
    assert pct['f'] - pct['p'] > TRIGGER_POINTS
    return text


def render(data, one, two):
    rustc = sorted(set(data['stage1']['identity']['rustc.txt']
                       + data['stage2']['identity']['rustc.txt']))
    assert len(rustc) == 1
    head = '''# P632: the rare slow mode of `production-fast` (measurement-only)

Task #580. `bench`: no runtime code, default or feature of the shipped crates changed. No speedup is claimed for shipped code and nothing here is a G1 verdict. Written by `docs/perf/p632/p632_report.py`; data and commands in `docs/perf/p632/README.md`, all counts in `docs/perf/P632_PRODUCTION_FAST_SLOW_MODE_RESULTS_summary.csv`.

## 1. What was looked for

- In P627 and P630 some launches of `production-fast` in scenario `phase` were much slower than the rest, with the same work.
- Entry point: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`; single thread, scenario `phase` only, GitHub-hosted Linux x86_64, %s; base: main `c4ef09314`.
''' % rustc[0].splitlines()[0]
    tail = '''## 7. Not covered

Other scenarios, multi-threaded loads, Windows, macOS, ARM, hosts other than GitHub-hosted runners, hardware counters.
'''
    return '\n'.join([head, stage1(data, one), stage2(data, two), tail])
