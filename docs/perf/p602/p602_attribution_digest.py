#!/usr/bin/env python3
"""P602 attribution digest: attribute the residual large_dense sefer-vs-mimalloc
gap from the EXISTING P601 archives (no new measurements, no CI runs).

Runs as `python -B -I -X utf8 docs/perf/p602/p602_attribution_digest.py [mode]`
from the repo root. Reads ONLY the four scenario archives plus manifest.json in
`docs/perf/p601/results/` (first run) and `docs/perf/p601/results_run2/`
(replicate), entirely in memory (tarfile, never unpacked to disk); it never
runs cargo, a judge, or git writes, and never touches `docs/perf/p601/**`.
The two runs are verified and computed SEPARATELY and are NEVER pooled: every
table row, ratio and share belongs to exactly one (run, scenario, arm).

Modes:
  default     verify both manifests + archives (sha256), write the summary
              CSV `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION_summary.csv`
              and write/refresh the GENERATED sections of the report
              `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION.md` in place
  --check     regenerate and byte-compare the CSV and every GENERATED
              section between markers; exit 0/1
  --selftest  negative tests: corrupted cell, NaN cell, missing (rep, arm)
              record, sha256 mismatch, one-line mutation discipline,
              determinism

Every printed ratio/share is built with an explicit numerator and denominator
inline (e.g. `ratio = median_faults(arm) / median_faults(mi) = X / Y`) and is
assert-verified finite; NaN/Infinity anywhere, a missing diag
(scenario, arm, rep) record (expected: exactly 5 reps x 8 arms per scenario
per run), a missing archive/manifest field, or a sha256 mismatch is a hard
error (fail closed)."""
from __future__ import annotations
import csv,hashlib,io,json,math,pathlib,re,statistics,sys,tarfile
HERE=pathlib.Path(__file__).resolve().parent
PERF=HERE.parent                      # docs/perf
ROOT=HERE.parents[1]                  # repo root
CSV_PATH=PERF/'P602_DENSE_RESIDUAL_GAP_ATTRIBUTION_summary.csv'
REPORT=PERF/'P602_DENSE_RESIDUAL_GAP_ATTRIBUTION.md'
MARK='<!-- GENERATED:P602-DIGEST:%s %s -->'
SECTION_ORDER=('identity','q1','q2','q3','ranges')
SCEN_ORDER=('large_dense','large','wild','phase')
ARMS=('sefer','sefer_control','sefer_thp2','sefer_cache2g','sefer_thp2_cache2g',
      'sefer_thp2_cache2g_prefix','sefer_stack_b','mi')
DIAG_REPS=5; CLEAN_REPS=20
DIAG_FIELDS=('faults','kernel_ms','user_ms','p381_large_cache_hits_delta',
             'seg_reserved','seg_released','peak_rss','anon_huge_peak')
RATIO_FIELDS=('faults','kernel_ms','user_ms','peak_rss')
Q2_ARMS=('sefer_thp2','sefer_cache2g','sefer_thp2_cache2g',
         'sefer_thp2_cache2g_prefix','sefer_stack_b')
CSV_HEADER=(['run','slot_commit','scenario','arm']
            +[f'{f}_{s}' for f in DIAG_FIELDS for s in ('med','min','max')]
            +[f'{f}_ratio_vs_mi' for f in RATIO_FIELDS]
            +[f'{f}_ratio_vs_sefer' for f in RATIO_FIELDS]
            +['kernel_share_vs_mi','user_share_vs_mi',
              'clean_ns_per_op_ratio_vs_mi'])
RUNS={
 'first':dict(key='first',title='first run',
              results=PERF/'p601'/'results',
              manifest=PERF/'p601'/'results'/'manifest.json',
              run_id='49927553310',
              slot_commit='282e3548a51ab8a5bad74477743bdf15a14c1248'),
 'replicate':dict(key='replicate',title='replicate',
              results=PERF/'p601'/'results_run2',
              manifest=PERF/'p601'/'results_run2'/'manifest.json',
              run_id='49977963216',
              slot_commit='1e743d182cf9fc8e9cad8ebec6ed4ea7771d4a9c'),
}
def relpath(p): return p.resolve().relative_to(ROOT).as_posix()
def mbegin(s): return MARK%(s,'BEGIN')
def mend(s): return MARK%(s,'END')
def fail(s): raise ValueError(s)
def need(cond,msg):
    if not cond: fail(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def fin(x,tag):
    need(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x),
         f'{tag}: value must be finite, got {x!r}')
    return x
def fmt(x): return f'{x:.6f}'
def qnum(x):
    return str(int(x)) if float(x)==int(x) else fmt(x)
def no_dup(pairs):
    d={}
    for k,v in pairs:
        if k in d: fail('duplicate JSON key '+k)
        d[k]=v
    return d
def parse_jsonl(blob,tag):
    return [json.loads(l,object_pairs_hook=no_dup,
                       parse_constant=lambda c:fail(f'{tag}: JSON constant {c}'))
            for l in blob.decode('utf-8').splitlines() if l.strip()]
def kv_text(blob,tag,required):
    out={}
    for chunk in blob.decode('utf-8').replace(';','\n').split('\n'):
        chunk=chunk.strip()
        if not chunk: continue
        if '=' not in chunk: fail(f'{tag}: malformed key=value fragment {chunk!r}')
        k,v=chunk.split('=',1); out[k.strip()]=v.strip()
    for k in required:
        if k not in out or not out[k]: fail(f'{tag}: missing {k}')
    return out

def verify_run(cfg,manifest_override=None,member_override=None):
    """Verify one run's manifest + four archives (bytes/sha256, exact member
    set, per-member hashes, host identity, selftest PASS) IN MEMORY, parse
    diag/clean jsonl and fail closed on the (scenario, arm, rep) grids.
    manifest_override: doctored manifest dict for the selftest sha negative.
    member_override: SELFTEST-ONLY injection path; maps scenario ->
    {member_name: bytes}; for a scenario present in it, the named members are
    taken from those bytes instead of tar extraction and the archive-level
    bytes/sha256-vs-manifest check (and the per-member integrity check for the
    injected members) is SKIPPED for that scenario; every other check — grids,
    quantization, host identity, field presence — runs unchanged."""
    m=(manifest_override if manifest_override is not None
       else json.loads(cfg['manifest'].read_text(encoding='utf-8')))
    need(m.get('run')==cfg['run_id'],f'{cfg["key"]}: manifest run id mismatch')
    need(m.get('slot_commit')==cfg['slot_commit'],f'{cfg["key"]}: manifest slot_commit mismatch')
    need(set(m.get('scenarios',{}))==set(SCEN_ORDER),f'{cfg["key"]}: manifest scenario set differs')
    need(m.get('clean_repeats')==CLEAN_REPS,f'{cfg["key"]}: manifest clean_repeats differs')
    need(m.get('diag_repeats')==DIAG_REPS,f'{cfg["key"]}: manifest diag_repeats differs')
    for f in ('cargo_lock_sha256','digest_sha256','slot_parent_commit'):
        need(isinstance(m.get(f),str) and m[f],f'{cfg["key"]}: manifest field {f} missing')
    data={}
    for s in SCEN_ORDER:
        path=cfg['results']/f'p601-{s}.tar.gz'
        meta=m['scenarios'][s]
        ovr=member_override.get(s) if member_override else None
        blob=path.read_bytes()
        if ovr is None:
            need(len(blob)==meta['archive_bytes'] and sha(blob)==meta['archive_sha256'],
                 f'{cfg["key"]}:{s}: archive bytes/sha256 mismatch vs manifest')
        with tarfile.open(path,'r:gz') as tf:
            info=tf.getmembers()
            need(all(x.isfile() and not x.issym() and not x.islnk() for x in info),
                 f'{cfg["key"]}:{s}: non-regular member')
            names=[x.name for x in info]
            for member in names:
                if member.startswith(('/','\\')) or '\\' in member or \
                   any(p in ('','..','.') for p in member.split('/')):
                    fail(f'{cfg["key"]}:{s}: unsafe member path {member!r}')
            need(len(names)==len(set(names))==meta['member_count']
                 and set(names)==set(meta['members']),
                 f'{cfg["key"]}:{s}: exact member list mismatch vs manifest')
            got={}
            for i in info:
                if ovr is not None and i.name in ovr:
                    got[i.name]=ovr[i.name]; continue
                b=tf.extractfile(i).read(); desc=meta['members'][i.name]
                if len(b)!=i.size or len(b)!=desc['bytes'] or sha(b)!=desc['sha256']:
                    fail(f'{cfg["key"]}:{s}:{i.name}: member integrity mismatch vs manifest')
                got[i.name]=b
        for name in ('clean.jsonl','diag.jsonl','host.txt','selftest.txt',
                     'source_identity.txt'):
            if name not in got: fail(f'{cfg["key"]}:{s}: archive missing {name}')
        need('PASS' in got['selftest.txt'].decode('utf-8'),
             f'{cfg["key"]}:{s}: archived selftest.txt does not report PASS')
        if got['host.txt'].decode('utf-8').strip()!=meta['host']:
            fail(f'{cfg["key"]}:{s}: host.txt differs from manifest host')
        if sha(got['host.txt'])!=meta['host_file_sha256']:
            fail(f'{cfg["key"]}:{s}: host_file_sha256 mismatch')
        sid=kv_text(got['source_identity.txt'],f'{cfg["key"]}:{s}:source_identity',
                    ('slot_commit','tree','cargo_lock_sha256'))
        need(sid['slot_commit']==m['slot_commit'],
             f'{cfg["key"]}:{s}: source slot_commit differs from manifest')
        need(sid['cargo_lock_sha256']==m['cargo_lock_sha256'],
             f'{cfg["key"]}:{s}: source cargo_lock_sha256 differs from manifest')
        diag_rows=parse_jsonl(got['diag.jsonl'],f'{cfg["key"]}:{s}:diag')
        clean_rows=parse_jsonl(got['clean.jsonl'],f'{cfg["key"]}:{s}:clean')
        def grid(rows,kind,reps,tag):
            seen={}
            for r in rows:
                need(r.get('scenario')==s,f'{tag}: record scenario mismatch')
                a=r.get('slot_arm'); rep=r.get('rep')
                need(a in ARMS,f'{tag}: unknown arm {a!r}')
                need(isinstance(rep,int) and 1<=rep<=reps,f'{tag}: bad rep {rep!r}')
                key=(a,rep)
                need(key not in seen,f'{tag}: duplicate record {key}')
                seen[key]=r
            expected={(a,rep) for a in ARMS for rep in range(1,reps+1)}
            missing=sorted(expected-set(seen))
            need(not missing,f'{tag}: missing {kind} records (scenario,arm,rep): {missing[:8]}'
                 + (f' ... ({len(missing)} total)' if len(missing)>8 else ''))
            need(len(seen)==reps*len(ARMS),
                 f'{tag}: {kind} grid must be exactly {reps} reps x {len(ARMS)} arms')
            return seen
        data[s]=dict(
            host=kv_text(got['host.txt'],f'{cfg["key"]}:{s}:host',('host','cpu','kernel')),
            diag=grid(diag_rows,'diag',DIAG_REPS,f'{cfg["key"]}:{s}:diag'),
            clean=grid(clean_rows,'clean',CLEAN_REPS,f'{cfg["key"]}:{s}:clean'))
    # Every diag record must carry every requested field at top level.
    for s in SCEN_ORDER:
        for (a,rep),r in data[s]['diag'].items():
            for f in DIAG_FIELDS+('end_rss','anon_huge_end','thp_advised_bytes_delta',
                                  'tier1_hits','tier1_misses','ops','ns_per_op'):
                need(f in r,f'{cfg["key"]}:{s} {a} rep{rep}: diag field {f} missing')
            fin(r['ns_per_op'],f'{cfg["key"]}:{s} {a} rep{rep} ns_per_op')
    # 10 ms quantization check over every user_ms/kernel_ms in BOTH jsonl kinds.
    for s in SCEN_ORDER:
        for kind in ('diag','clean'):
            for key,r in data[s][kind].items():
                for f in ('user_ms','kernel_ms'):
                    need(isinstance(r[f],int) and r[f]>=0 and r[f]%10==0,
                         f'{cfg["key"]}:{s} {key} {kind}: {f}={r[f]!r} not a non-negative multiple of 10')
    return m,data

def med_min_max(recs,field,tag):
    vals=[fin(r[field],f'{tag}.{field}') for r in recs]
    need(len(vals)==DIAG_REPS,f'{tag}: expected {DIAG_REPS} values')
    return (fin(statistics.median(vals),f'{tag}.{field}.med'),
            fin(min(vals),f'{tag}.{field}.min'),
            fin(max(vals),f'{tag}.{field}.max'))

def compute_run(cfg,m,data):
    """All per-run tables for one run (never pooled with the other run)."""
    title=cfg['title']
    med={}   # (scenario, arm, field) -> (med,min,max)
    for s in SCEN_ORDER:
        for a in ARMS:
            for f in DIAG_FIELDS:
                med[(s,a,f)]=med_min_max(
                    [data[s]['diag'][a,r] for r in range(1,DIAG_REPS+1)],
                    f,f'{title}:{s}:{a}')
    ratio={}; shares={}; shares_den={}; clean_med={}
    for s in (SCEN_ORDER[0],):
        den=fin((med[(s,'mi','user_ms')][0]+med[(s,'mi','kernel_ms')][0]),
                f'{title}:{s}: mi total ms')
        for a in ARMS:
            if a=='mi': continue
            for f in RATIO_FIELDS:
                num=med[(s,a,f)][0]; dmi=med[(s,'mi',f)][0]; dsef=med[(s,'sefer',f)][0]
                ratio[(s,a,f,'mi')]=fin(num/dmi,f'{title}:{s}:{a}:{f}/mi')
                ratio[(s,a,f,'sefer')]=fin(num/dsef,f'{title}:{s}:{a}:{f}/sefer')
            tot=fin(med[(s,a,'user_ms')][0]+med[(s,a,'kernel_ms')][0],f'{title}:{s}:{a}: total ms')
            d=fin(tot-den,f'{title}:{s}:{a}: total-ms delta denominator')
            ks=fin((med[(s,a,'kernel_ms')][0]-med[(s,'mi','kernel_ms')][0])/d,
                   f'{title}:{s}:{a}: kernel share')
            us=fin((med[(s,a,'user_ms')][0]-med[(s,'mi','user_ms')][0])/d,
                   f'{title}:{s}:{a}: user share')
            fin(ks+us,f'{title}:{s}:{a}: share sum')
            need(abs(ks+us-1.0)<1e-9,f'{title}:{s}:{a}: kernel+user shares must sum to 1')
            shares[(s,a)]=(ks,us,ks+us)
            shares_den[(s,a)]=d
    clean_ratio={}
    for s in SCEN_ORDER:
        for a in ARMS:
            if a=='mi': continue
            num=fin(statistics.median([data[s]['clean'][a,r]['ns_per_op']
                                       for r in range(1,CLEAN_REPS+1)]),
                    f'{title}:{s}:{a}: clean median ns_per_op')
            den=fin(statistics.median([data[s]['clean']['mi',r]['ns_per_op']
                                       for r in range(1,CLEAN_REPS+1)]),
                    f'{title}:{s}: mi clean median ns_per_op')
            clean_ratio[(s,a)]=fin(num/den,f'{title}:{s}:{a}: clean ns_per_op ratio')
            clean_med[(s,a)]=num
        clean_med[(s,'mi')]=den
    return dict(title=title,cfg=cfg,manifest=m,data=data,med=med,
                ratio=ratio,shares=shares,shares_den=shares_den,
                clean_ratio=clean_ratio,clean_med=clean_med)

# ---------------- GENERATED section rendering ----------------

def identity_section(res):
    b=['### Run and slot identity (each run verified separately from its own archives; NEVER pooled)','',
       '- First run: GitHub Actions run `49927553310`, slot commit `282e3548a51ab8a5bad74477743bdf15a14c1248` '
       '(archives `docs/perf/p601/results/`).',
       '- Replicate: GitHub Actions run `49977963216`, slot commit `1e743d182cf9fc8e9cad8ebec6ed4ea7771d4a9c` '
       '(archives `docs/perf/p601/results_run2/`).']
    for r in res:
        kv=r['data']['large_dense']['host']
        b.append(f'- {r["title"]} manifest: slot_parent_commit `{r["manifest"]["slot_parent_commit"]}`, '
                 f'cargo_lock sha256 `{r["manifest"]["cargo_lock_sha256"]}`, '
                 f'large_dense host.txt cpu `{kv["cpu"]}` (printed verbatim from each run\'s large_dense '
                 'host.txt; the digest asserts host.txt equals the manifest host field fail-closed).')
    b+=['- Digest self-hash policy: this report\'s own sha256 is intentionally OMITTED '
        '(the file is not committed at any slot commit, so no hash of it can be verified); '
        'each P601 manifest\'s `digest_sha256` field is recorded but not re-verified here.',
        '- All numbers below come only from the two P601 archive packages; diagnostic '
        'records are whole-process counters (including judge init/teardown), n=5 per (arm, scenario, run); '
        'runs are never pooled.']
    return b

def q1_section(res):
    b=['### Q1: diagnostic-record medians/min/max over the 5 diag reps, per (run, scenario, arm)','',
       '| Run | Scenario | Arm | faults med | min | max | kernel_ms med | min | max | user_ms med | min | max | '
       'p381_cache_hits med | min | max | seg_reserved med | min | max | seg_released med | min | max | '
       'peak_rss med | min | max | anon_huge_peak med | min | max | non_huge_resident_pages_est |',
       '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in res:
        for s in SCEN_ORDER:
            for a in ARMS:
                g=lambda f: r['med'][(s,a,f)]
                est=int((g('peak_rss')[0]-g('anon_huge_peak')[0])//4096)
                b.append(f'| {r["title"]} | {s} | {a} '
                         f'| {g("faults")[0]} | {g("faults")[1]} | {g("faults")[2]} '
                         f'| {g("kernel_ms")[0]} | {g("kernel_ms")[1]} | {g("kernel_ms")[2]} '
                         f'| {g("user_ms")[0]} | {g("user_ms")[1]} | {g("user_ms")[2]} '
                         f'| {g("p381_large_cache_hits_delta")[0]} | {g("p381_large_cache_hits_delta")[1]} '
                         f'| {g("p381_large_cache_hits_delta")[2]} '
                         f'| {g("seg_reserved")[0]} | {g("seg_reserved")[1]} | {g("seg_reserved")[2]} '
                         f'| {g("seg_released")[0]} | {g("seg_released")[1]} | {g("seg_released")[2]} '
                         f'| {g("peak_rss")[0]} | {g("peak_rss")[1]} | {g("peak_rss")[2]} '
                         f'| {g("anon_huge_peak")[0]} | {g("anon_huge_peak")[1]} | {g("anon_huge_peak")[2]} '
                         f'| {est} |')
    b+=['',
        '`non_huge_resident_pages_est` = (peak_rss_med − anon_huge_peak_med) / 4096 bytes/page: a DESCRIPTIVE '
        'association of whole-process counters, n=5, NOT a causal claim, hosts not paired.',
        '- Format/consistency check (fail-closed): every `user_ms`/`kernel_ms` value in every diag and clean '
        'record of both runs is a non-negative integer multiple of 10 — the expected CPU-time tick granularity '
        'of the `/proc/self/stat` process CPU-time counter. This is a format check, not a measurement finding.']
    return b

def q2_section(res):
    b=['### Q2: large_dense median ratios (diagnostic records, n=5 medians; NO confidence intervals are '
       'formed anywhere in this table — five diagnostic reps are not an interval sample)','',
       '| Run | Arm | faults / mi | numerator / denominator | faults / sefer | numerator / denominator | '
       'kernel_ms / mi | num / den | kernel_ms / sefer | num / den | '
       'user_ms / mi | num / den | user_ms / sefer | num / den | '
       'peak_rss / mi | num / den | peak_rss / sefer | num / den | '
       'est non-huge resident pages / med faults |',
       '|---|---|---:|---|---:|---|---:|---|---:|---|---:|---|---:|---:|---|---:|---|---:|---|']
    for r in res:
        s='large_dense'
        for a in Q2_ARMS:
            def cell(f,ref):
                num=r['med'][(s,a,f)][0]
                den=r['med'][(s,ref,f)][0]
                return (fmt(r['ratio'][(s,a,f,ref)]),f'{num} / {den}')
            cells=[]
            for f in RATIO_FIELDS:
                for ref in ('mi','sefer'):
                    cells+=cell(f,ref)
            est=int((r['med'][(s,a,'peak_rss')][0]-r['med'][(s,a,'anon_huge_peak')][0])//4096)
            mf=r['med'][(s,a,'faults')][0]
            cells.append(f'{est} / {mf} = {fmt(est/mf)}')
            b.append(f'| {r["title"]} | {a} | '+' | '.join(cells)+' |')
    b+=['','All ratios are median(arm) / median(reference) with numerator and denominator printed inline; '
        'n=5 diagnostic medians per cell; no intervals, no pooling across runs.',
        'The `est non-huge resident pages / med faults` column is a DESCRIPTIVE association of whole-process '
        'counters (est non-huge resident pages = (peak_rss_med − anon_huge_peak_med) / 4096, denominator '
        'median faults inline), n=5, NOT a causal claim, hosts not paired.']
    return b

def q3_section(res):
    b=['### Q3: large_dense whole-process kernel/user decomposition vs mi, per run (diagnostic medians, n=5)','',
       'For each sefer-family arm: kernel share = (med_kernel(arm) − med_kernel(mi)) / '
       '((med_user(arm) + med_kernel(arm)) − (med_user(mi) + med_kernel(mi))); user share analogous; '
       'the two shares are asserted to sum to 1. mi is the reference (shares undefined by construction). '
       'The `clean ns_per_op ratio` column is a DIFFERENT SCALE (clean-run medians, n=20) shown for '
       'direction only and must not be combined with the ms shares.','',
       '| Run | Arm | kernel share | user share | sum | clean ns_per_op ratio arm/mi (n=20, direction only) |',
       '|---|---|---:|---:|---:|---:|']
    for r in res:
        s='large_dense'
        for a in ARMS:
            if a=='mi':
                b.append(f'| {r["title"]} | {a} | reference | reference | — | 1.000000 (denominator) |')
                continue
            ks,us,tot=r['shares'][(s,a)]
            den=r['shares_den'][(s,a)]
            kd=r['med'][(s,a,'kernel_ms')][0]-r['med'][(s,'mi','kernel_ms')][0]
            ud=r['med'][(s,a,'user_ms')][0]-r['med'][(s,'mi','user_ms')][0]
            cm=r['clean_med'][(s,a)]; cmi=r['clean_med'][(s,'mi')]
            b.append(f'| {r["title"]} | {a} | ratio = {fmt(ks)} '
                     f'(kernel delta ms / total delta ms = {qnum(kd)} / {qnum(den)}) '
                     f'| ratio = {fmt(us)} '
                     f'(user delta ms / total delta ms = {qnum(ud)} / {qnum(den)}) '
                     f'| {fmt(tot)} (asserted = 1) '
                     f'| ratio = {fmt(r["clean_ratio"][(s,a)])} '
                     f'= {qnum(cm)} / {qnum(cmi)} '
                     f'(clean median ns_per_op({a}) / clean median ns_per_op(mi), n=20) |')
    b+=['',
        'WARNING: `user_ms`/`kernel_ms` are WHOLE-PROCESS counters (process CPU time from `/proc/self/stat` '
        'clock ticks), including judge init/teardown and all non-allocator process work; the shares above are '
        'NOT shares of clean-run time and no per-operation attribution is implied. The `clean ns_per_op ratio` '
        'column is the only timing scale in this report and is shown separately; the two scales are never mixed.',
        'Format/consistency check (both runs, all diag and clean records, fail-closed in the digest): every '
        'user_ms/kernel_ms value is a non-negative multiple of 10, the expected CPU-time tick granularity of '
        'the `/proc/self/stat` process CPU-time counter — a format check, not a measurement finding.']
    return b

def ranges_section(res):
    b=['### Ranges: min–max of the q3 kernel/user shares and the q2 faults/mi ratio over arm groups '
       '(large_dense, per run, n=5 medians; runs NEVER pooled)','',
       'Definitions (q1/q3 medians): kernel share = (med_kernel(arm)−med_kernel(mi)) / '
       '((med_user(arm)+med_kernel(arm))−(med_user(mi)+med_kernel(mi))); user share analogous; '
       'faults/mi ratio = med faults(arm) / med faults(mi). Each range is the min–max over the named arm '
       'group WITHIN one run.','']
    groups=[('five lever arms ('+', '.join(f'`{a}`' for a in Q2_ARMS)+')',Q2_ARMS),
            ('base arms `sefer`+`sefer_control`',('sefer','sefer_control'))]
    for r in res:
        s='large_dense'
        b.append(f'- {r["title"]}:')
        def bnd(arms,kind):
            rows=[]
            for a in arms:
                den=r['shares_den'][(s,a)]
                if kind=='ks':
                    num=r['med'][(s,a,'kernel_ms')][0]-r['med'][(s,'mi','kernel_ms')][0]
                    lbl=f'kernel delta ms / total delta ms = {qnum(num)} / {qnum(den)}'
                elif kind=='us':
                    num=r['med'][(s,a,'user_ms')][0]-r['med'][(s,'mi','user_ms')][0]
                    lbl=f'user delta ms / total delta ms = {qnum(num)} / {qnum(den)}'
                else:
                    num=r['med'][(s,a,'faults')][0]
                    den=r['med'][(s,'mi','faults')][0]
                    lbl=f'median faults({a}) / median faults(mi) = {qnum(num)} / {qnum(den)}'
                rows.append((num/den,a,lbl))
            lo=min(rows,key=lambda t:(t[0],t[1])); hi=max(rows,key=lambda t:(t[0],t[1]))
            return lo,hi
        def share_line(kind):
            lo,hi=bnd(arms,kind)
            word='kernel' if kind=='ks' else 'user'
            return (f'{word} share {fmt(lo[0])} ({lo[2]}, arm `{lo[1]}`)'
                    f'–{fmt(hi[0])} ({hi[2]}, arm `{hi[1]}`)')
        for name,arms in groups:
            ksl,ksh=bnd(arms,'ks'); usl,ush=bnd(arms,'us'); frl,frh=bnd(arms,'fr')
            b.append(f'  - {name}: {share_line("ks")}; {share_line("us")}; '
                     f'faults/mi ratio {fmt(frl[0])} ({frl[2]})'
                     f'–{fmt(frh[0])} ({frh[2]}) (q1 medians).')
        all_sefer=('sefer','sefer_control')+Q2_ARMS
        usl_all,ush_all=bnd(all_sefer,'us')
        b.append(f'  - all seven sefer-family arms: '
                 f'user share {fmt(usl_all[0])} ({usl_all[2]}, arm `{usl_all[1]}`)'
                 f'–{fmt(ush_all[0])} ({ush_all[2]}, arm `{ush_all[1]}`).')
    b+=['','Ranges are descriptive min–max over arm groups within a single run; no interval statistics, '
        'no cross-run pooling, no causal claim.']
    return b

def csv_text(res):
    buf=io.StringIO(newline=''); w=csv.writer(buf,lineterminator='\n')
    w.writerow(CSV_HEADER)
    for r in res:
        s_ld='large_dense'
        for s in SCEN_ORDER:
            for a in ARMS:
                row=[r['cfg']['run_id'],r['cfg']['slot_commit'],s,a]
                row+= [v for f in DIAG_FIELDS for v in r['med'][(s,a,f)]]
                if s==s_ld:
                    row+=[fmt(r['ratio'][(s,a,f,'mi')]) for f in RATIO_FIELDS] \
                        +[fmt(r['ratio'][(s,a,f,'sefer')]) for f in RATIO_FIELDS] \
                        if a!='mi' else (['1.000000']*4+[fmt(r['med'][(s,'mi',f)][0]
                                                             /r['med'][(s,'sefer',f)][0])
                                                         for f in RATIO_FIELDS])
                    if a=='mi':
                        row+=['reference','reference','1.000000']
                    else:
                        ks,us,tot=r['shares'][(s,a)]
                        row+=[fmt(ks),fmt(us),fmt(r['clean_ratio'][(s,a)])]
                else:
                    row+=['']*11
                w.writerow(row)
    return buf.getvalue()

def sections(res):
    return {'identity':identity_section(res),'q1':q1_section(res),
            'q2':q2_section(res),'q3':q3_section(res),'ranges':ranges_section(res)}

def calc():
    res=[compute_run(RUNS[k],*verify_run(RUNS[k])) for k in ('first','replicate')]
    return res,sections(res),csv_text(res)

def render(sec):
    out=[]
    for name in SECTION_ORDER:
        out+=[mbegin(name)]+sec[name]+[mend(name),'']
    return '\n'.join(out)

def refresh_report(sec):
    need(REPORT.exists(),f'report missing: {relpath(REPORT)} — create the prose skeleton with '
         f'empty GENERATED marker blocks first')
    md=REPORT.read_bytes().decode('utf-8')
    for name in SECTION_ORDER:
        block=mbegin(name)+'\n'+'\n'.join(sec[name])+'\n'+mend(name)
        a=md.find(mbegin(name)); b=md.find(mend(name))
        need(a>=0 and b>a,f'report missing or misordered GENERATED markers for section {name}')
        md=md[:a]+block+md[b+len(mend(name)):]
    REPORT.write_bytes(md.encode('utf-8'))

def extract(md,name):
    a=md.find(mbegin(name)); b=md.find(mend(name))
    if a<0 or b<0 or b<a: return None
    return md[a+len(mbegin(name)):b]

def check_mode():
    res,sec,csvt=calc()
    need(CSV_PATH.exists() and REPORT.exists(),
         'targets missing; run the digest default mode first to write them')
    need(CSV_PATH.read_bytes()==csvt.encode('utf-8'),
         'on-disk CSV does not match regenerated digest')
    md=REPORT.read_bytes().decode('utf-8')
    for name in SECTION_ORDER:
        got=extract(md,name)
        need(got is not None,'report missing GENERATED section '+name)
        need(got=='\n'+'\n'.join(sec[name])+'\n',
             f'report GENERATED section {name} does not byte-match regenerated content')
    print('archives verified against manifests (both runs; archive + member sha256s)')
    print('on-disk CSV regenerated byte-for-byte: MATCH')
    print('report GENERATED sections byte-match regenerated content: MATCH '
          + ', '.join(SECTION_ORDER))

# ---------------- selftest ----------------

def selftest():
    res,sec,csvt=calc()
    print('PASS both runs verify against their manifests (archive + member hashes + identity + grids)')
    # (0) CSV ratio columns must equal fmt(med(arm)/med(ref)) recomputed from the
    # med columns of the same CSV (header/data desync must redden here).
    s_ld='large_dense'
    rdr=csv.reader(io.StringIO(csvt)); hdr=next(rdr)
    idx={name:i for i,name in enumerate(hdr)}
    meds={}
    data_rows=list(rdr)
    need(len(data_rows)==2*len(SCEN_ORDER)*len(ARMS),'CSV row count')
    for row in data_rows:
        meds[(row[idx['run']],row[idx['slot_commit']],row[idx['scenario']],row[idx['arm']])]=row
    n_checked=0
    for row in data_rows:
        if row[idx['scenario']]!=s_ld: continue
        arm=row[idx['arm']]
        for f in RATIO_FIELDS:
            armv=row[idx[f'{f}_med']]
            for ref in ('mi','sefer'):
                cell=row[idx[f'{f}_ratio_vs_{ref}']]
                if arm=='mi' and ref=='mi':
                    need(cell=='1.000000',f'CSV mi-vs-mi cell for {f} must be 1.000000, got {cell}')
                    continue
                refv=meds[(row[idx['run']],row[idx['slot_commit']],s_ld,ref)][idx[f'{f}_med']]
                need(cell==fmt(float(armv)/float(refv)),
                     f'CSV ratio column {f}_ratio_vs_{ref} ({arm}) {cell} != '
                     f'fmt({armv}/{refv}) recomputed from med columns')
                n_checked+=1
    need(n_checked==2*8*4*2-2*4,f'CSV ratio cells checked: {n_checked}')
    print(f'PASS CSV ratio cells recomputed from med columns ({n_checked} cells match header order)')
    # (a) corrupt one diag cell -> the (med,min,max) tuple changes.
    r0=res[0]; s='large_dense'; a='sefer'
    recs=[r0['data'][s]['diag'][a,rep] for rep in range(1,DIAG_REPS+1)]
    base=med_min_max(recs,'faults',f'st:{s}:{a}')
    mut=[dict(x) for x in recs]
    mut[0]['faults']=base[2]+1
    m2=med_min_max(mut,'faults',f'st:{s}:{a} mutated')
    need(m2!=base,'corrupted cell must change the (med,min,max) tuple')
    need(m2[2]>base[2],'corrupted cell must raise the max')
    print(f'PASS corrupt one diag cell ({s} {a} rep1 faults +1): max {base[2]} -> {m2[2]}')
    # (b) inject NaN -> hard error from the strict parser (production parse_jsonl).
    nan_line=json.dumps({'scenario':s,'slot_arm':a,'rep':1,'faults':1})[:-1]+', "user_ms": NaN}'
    try: parse_jsonl(nan_line.encode('utf-8'),'st:nan')
    except ValueError: pass
    else: fail('NaN cell must be a hard error')
    print('PASS injected NaN in a diag line: hard error (ValueError) from parse_jsonl, no output')
    # (c) drop one (scenario, arm, rep) diag record -> the REAL verify_run fails
    # closed on the grid, via the selftest-only member_override injection path.
    with tarfile.open(RUNS['first']['results']/f'p601-{s}.tar.gz','r:gz') as tf:
        blob=tf.extractfile('diag.jsonl').read()
    lines=[l for l in blob.decode('utf-8').splitlines() if l.strip()]
    keep=[l for l in lines
          if not (json.loads(l).get('slot_arm')==a and json.loads(l).get('rep')==3)]
    need(len(keep)==len(lines)-1,'exactly one diag record must be dropped')
    new_bytes=('\n'.join(keep)+'\n').encode('utf-8')
    real_manifest=json.loads(RUNS['first']['manifest'].read_text(encoding='utf-8'))
    doctored=json.loads(json.dumps(real_manifest))
    doctored['scenarios'][s]['members']['diag.jsonl']['bytes']=len(new_bytes)
    doctored['scenarios'][s]['members']['diag.jsonl']['sha256']=sha(new_bytes)
    try:
        verify_run(RUNS['first'],manifest_override=doctored,
                   member_override={s:{'diag.jsonl':new_bytes}})
    except ValueError as e:
        need('missing diag records' in str(e),f'unexpected error: {e}')
        need(f"('{a}', 3)" in str(e) or f'({a}, 3)' in str(e),
             f'error must name the dropped record ({a},3): {e}')
    else:
        fail('dropped diag record must fail verify_run closed')
    print(f'PASS dropped one diag record ({s} {a} rep3): real verify_run fails closed on ({a}, 3)')
    # (d) sha256 mismatch negative: doctored manifest archive_sha256 must fail.
    doctored['scenarios'][s]['archive_sha256']='0'*64
    try: verify_run(RUNS['first'],manifest_override=doctored)
    except ValueError as e: need('archive bytes/sha256 mismatch' in str(e),f'unexpected error: {e}')
    else: fail('doctored archive_sha256 must fail verification')
    print('PASS doctored manifest archive_sha256: verification fails closed')
    # (e) one-line mutation discipline on the REAL pipeline: mutate one diag
    # faults value, recompute with compute_run + sections, exactly one Q1 line
    # differs and it is the mutated arm's line.
    q1_rows=[l for l in sec['q1'] if l.startswith(f'| {r0["title"]} | {s} | ')]
    need(len(q1_rows)==len(ARMS),'Q1 row count per (run, scenario)')
    diag2=dict(r0['data'][s]['diag'])
    target=max(range(1,DIAG_REPS+1),
               key=lambda rep:r0['data'][s]['diag'][a,rep]['faults'])
    row=dict(diag2[a,target]); row['faults']=row['faults']*1.05
    need(math.isfinite(row['faults']),'mutated faults must stay finite')
    diag2[(a,target)]=row
    data_mut=dict(r0['data']); data_mut[s]=dict(r0['data'][s]); data_mut[s]['diag']=diag2
    rmut=compute_run(RUNS['first'],r0['manifest'],data_mut)
    sec_mut=sections([rmut,res[1]])
    mut_rows=[l for l in sec_mut['q1'] if l.startswith(f'| {r0["title"]} | {s} | ')]
    diff=[(x,y) for x,y in zip(q1_rows,mut_rows) if x!=y]
    need(len(diff)==1,f'mutation must change exactly one line, changed {len(diff)}: {diff}')
    need(mut_rows[ARMS.index(a)]==diff[0][1],'the changed line must be the mutated arm')
    print(f'PASS mutation discipline: one corrupted diag faults value changed exactly 1 line of the {s} Q1 rows')
    # (f) determinism: two calc() calls byte-identical.
    res2,sec2,csvt2=calc()
    need(csvt==csvt2,'calc() CSV must be deterministic')
    need(json.dumps(sec,sort_keys=True)==json.dumps(sec2,sort_keys=True),
         'calc() sections must be deterministic')
    print('PASS calc() deterministic (CSV + sections byte-identical across two runs)')
    # (g) marker format.
    need(mbegin('q1')!=mend('q1') and mbegin('q1').startswith('<!-- GENERATED:P602-DIGEST:'),
         'marker format')
    need(all(mbegin(n)!=mend(n) for n in SECTION_ORDER),'marker format (all sections)')
    print('PASS GENERATED marker format (one named marker set per section)')
    # (h) ranges: recompute kernel/user shares and faults/mi ratios per arm
    # INDEPENDENTLY from the q1 med tuples, take min/max per (run, group),
    # and assert the fmt() values and the owning arm names appear in the
    # rendered GENERATED `ranges` text.
    rtxt='\n'.join(sec['ranges']); s='large_dense'; n_rng=0
    for r in res:
        for arms,kinds in ((Q2_ARMS,('ks','us','fr')),
                           (('sefer','sefer_control'),('ks','us','fr')),
                           (('sefer','sefer_control')+Q2_ARMS,('us',))):
            vals={k:[] for k in kinds}
            for a in arms:
                den=r['shares_den'][(s,a)]
                kd=r['med'][(s,a,'kernel_ms')][0]-r['med'][(s,'mi','kernel_ms')][0]
                ud=r['med'][(s,a,'user_ms')][0]-r['med'][(s,'mi','user_ms')][0]
                fm=r['med'][(s,a,'faults')][0]/r['med'][(s,'mi','faults')][0]
                for k,v in (('ks',kd/den),('us',ud/den),('fr',fm)):
                    if k in vals: vals[k].append((v,a))
            for k,pairs in vals.items():
                vmin=fmt(min(p[0] for p in pairs)); vmax=fmt(max(p[0] for p in pairs))
                amin=min(pairs,key=lambda t:(t[0],t[1]))[1]
                amax=max(pairs,key=lambda t:(t[0],t[1]))[1]
                need(vmin in rtxt and vmax in rtxt,
                     f'selftest ranges: recomputed {k} min/max {vmin}/{vmax} '
                     f'({r["title"]}) not found in the rendered ranges text')
                need(amin in rtxt and amax in rtxt,
                     f'selftest ranges: owning arms {amin}/{amax} for {k} '
                     f'({r["title"]}) not found in the rendered ranges text')
                n_rng+=1
    print(f'PASS ranges boundaries equal min/max recomputed from q1 medians '
          f'({n_rng} (run, group, metric) ranges match with owning arms)')
    print(f'P602 attribution digest selftest: PASS')


def main():
    args=sys.argv[1:]
    if (args and args[0] not in ('default','--check','--selftest')) or len(args)>1:
        print('usage: p602_attribution_digest.py [default|--check|--selftest]',file=sys.stderr)
        raise SystemExit(2)
    mode=args[0] if args else 'default'
    try:
        if mode=='--selftest': selftest()
        elif mode=='--check': check_mode()
        else:
            res,sec,csvt=calc()
            CSV_PATH.write_bytes(csvt.encode('utf-8'))
            refresh_report(sec)
            print(f'wrote {relpath(CSV_PATH)}')
            print('refreshed GENERATED sections of '+relpath(REPORT)+': '+', '.join(SECTION_ORDER))
    except (ValueError,KeyError,OSError,tarfile.TarError) as e:
        print(f'ERROR: {e}',file=sys.stderr); raise SystemExit(1)
if __name__=='__main__': main()
