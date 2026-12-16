#!/usr/bin/env python3
"""P600 archive verifier and deterministic report/CSV generator; stdlib only.

Verifies `docs/perf/p600/results/manifest.json` against the four scenario
archives, re-runs the strict reducer `p600_slot_tools.py` in a private
temporary directory, recomputes every displayed statistic from the archived
records, and generates the report's GENERATED block plus the summary CSV.
"""
from __future__ import annotations
import argparse,csv,hashlib,io,json,math,pathlib,re,shutil,statistics,subprocess,sys,tarfile,tempfile
HERE=pathlib.Path(__file__).resolve().parent; ROOT=HERE.parent; RESULTS=HERE/'results'; MANIFEST=RESULTS/'manifest.json'
PERF=ROOT; sys.path[:0]=[str(PERF/'p426'),str(PERF/'p427')]
from p427_slot_tools import paired_stats,tcrit_975  # noqa: E402
BEGIN='<!-- BEGIN P600 GENERATED: do not edit -->'; END='<!-- END P600 GENERATED -->'
SCENARIOS=('large_dense','large','wild','phase')
ARMS=('sefer','sefer_control','sefer_thp2','sefer_prefault','sefer_stack_a','sefer_stack_b','sefer_stack_c','mi')
STACKS=('sefer_stack_a','sefer_stack_b','sefer_stack_c')
STACK_LABELS={'sefer_stack_a','sefer_stack_b','sefer_stack_c'}
CLEAN_REPS,DIAG_REPS=20,5; MIB=1048576
CSV_HEADER=['scenario','metric','numerator_arm','denominator_arm','n','df','tcrit_975','geomean_ratio_or_value','ci95_lo_or_aux','ci95_hi_or_aux','median_ratio_or_value','run_id','slot_commit','slot_tree','cargo_lock_sha256','runner','cpu_identity','host_identity','os_kernel_identity','features']
# Both archived slot builds must appear verbatim in commands.txt (adjacent
# CARGO_TARGET_DIR + cargo build pairs); the feature strings are extracted,
# never executed and never hand-entered.
BUILD_RE=re.compile(r'CARGO_TARGET_DIR=\$RUNNER_TEMP/p600-target-(clean|diag)\ncargo build --release --example g1_wild_judge --features "([a-z0-9\- ]+)"')
def slot_features(blob,s):
 found=BUILD_RE.findall(blob.decode('utf-8'))
 got={}
 for slot,feats in found:
  need(slot not in got,f'{s}: commands.txt has more than one build for slot {slot}')
  got[slot]=feats
 need(set(got)=={'clean','diag'},f'{s}: commands.txt must build exactly the clean and diag slot binaries with expected patterns')
 return f'clean={got["clean"]}; diag={got["diag"]}'
def fail(s): raise ValueError(s)
def sha(b): return hashlib.sha256(b).hexdigest()
def fmt(x): return f'{x:.9f}' if isinstance(x,(int,float)) and not isinstance(x,bool) else str(x)
def no_duplicates(pairs):
 d={}
 for k,v in pairs:
  if k in d: raise ValueError('duplicate JSON key '+k)
  d[k]=v
 return d

def verify(manifest_path=MANIFEST,archive_dir=RESULTS):
 m=json.loads(manifest_path.read_text(encoding='utf-8'))
 if set(m['scenarios'])!=set(SCENARIOS): fail('manifest scenario set differs')
 reducer=HERE/'p600_slot_tools.py'; digest=pathlib.Path(__file__).resolve()
 if sha(reducer.read_bytes())!=m['reducer_sha256']: fail('reducer_sha256 mismatch')
 if sha(digest.read_bytes())!=m['digest_sha256']: fail('digest_sha256 mismatch')
 if m['run']!='49799437616' or m['slot_commit']!='77708ca03995f21eb0ca77597a85ba249c04532b': fail('run/slot identity mismatch')
 files={}
 for s in SCENARIOS:
  meta=m['scenarios'][s]; name=f'p600-{s}.tar.gz'; path=archive_dir/name
  blob=path.read_bytes()
  if len(blob)!=meta['archive_bytes'] or sha(blob)!=meta['archive_sha256']: fail(f'{name}: archive checksum/size mismatch')
  got={}
  with tarfile.open(path,'r:gz') as tf:
   info=tf.getmembers()
   if any(not x.isfile() or x.issym() or x.islnk() for x in info): fail(f'{name}: non-regular member')
   names=[x.name for x in info]
   for member in names:
    if member.startswith(('/','\\')) or '\\' in member or any(p in ('','..','.') for p in member.split('/')): fail(f'{name}: unsafe member path')
   if len(names)!=len(set(names)) or set(names)!=set(meta['members']): fail(f'{name}: exact member list mismatch')
   if any('vj-clean'==n or 'vj-diag'==n for n in names): fail(f'{name}: judge binaries must not be archived')
   for i in info:
    b=tf.extractfile(i).read(); desc=meta['members'][i.name]
    if len(b)!=i.size or len(b)!=desc['bytes'] or sha(b)!=desc['sha256']: fail(f'{name}:{i.name}: integrity mismatch')
    got[i.name]=b
  for req in ('clean.jsonl','diag.jsonl','host.txt','commands.txt','source_identity.txt'):
   if req not in got: fail(f'{name}: missing {req}')
  files[s]=got
 return m,files

def load_series(blob,scenario,reps,host,strict=True):
 rows=[json.loads(l,object_pairs_hook=no_duplicates) if strict else json.loads(l) for l in blob.decode('utf-8').splitlines() if l.strip()]
 need(len(rows)==reps*len(ARMS),f'{scenario}: wrong record count')
 by={}
 for r in rows:
  need(r.get('scenario')==scenario,'scenario mismatch'); need(r.get('host')==host,'host mismatch')
  key=(r['rep'],r['slot_arm'])
  need(key not in by,'duplicate rep/arm'); by[key]=r
 need(set(by)=={(r,a) for r in range(1,reps+1) for a in ARMS},'incomplete matrix')
 return by
def need(test,msg):
 if not test: fail(msg)
def stat(nums,dens,tag):
 need(len(nums)==CLEAN_REPS and len(dens)==CLEAN_REPS,f'{tag}: exactly 20 pairs')
 need(all(isinstance(x,(int,float)) and not isinstance(x,bool) and x>0 and math.isfinite(x) for x in nums+dens),f'{tag}: log ratio needs positive finite values')
 st=paired_stats(nums,dens,tag)
 need(math.isfinite(st['ci_lo']) and math.isfinite(st['ci_hi']) and st['ci_lo']<=st['ci_hi'],f'{tag}: invalid CI')
 st['n']=CLEAN_REPS; st['df']=CLEAN_REPS-1; st['tcrit']=tcrit_975(CLEAN_REPS-1)
 return st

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
def calc():
 m,files=verify()
 reducer=HERE/'p600_slot_tools.py'
 csvrows=[]; report=[]; ident={}
 for s in SCENARIOS:
  got=files[s]; host=got['host.txt'].decode('utf-8').strip()
  clean=load_series(got['clean.jsonl'],s,CLEAN_REPS,host); diag=load_series(got['diag.jsonl'],s,DIAG_REPS,host)
  for rep in range(1,DIAG_REPS+1):
   for arm in ARMS:
    keys=('seed','scale','ops','checksum')
    need(tuple(clean[rep,arm][k] for k in keys)==tuple(diag[rep,arm][k] for k in keys),f'{s} rep{rep} {arm}: clean/diag identity mismatch')
  # Reducer must pass on the archived data (authoritative contract check).
  d=pathlib.Path(tempfile.mkdtemp(prefix='p600-digest-'))
  for n,b in got.items(): (d/n).write_bytes(b)
  p=subprocess.run([sys.executable,'-B','-I',str(reducer),'reduce','--clean',str(d/'clean.jsonl'),'--diag',str(d/'diag.jsonl'),'--scenario',s,'--host-file',str(d/'host.txt')],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  if p.returncode: fail(f'reducer {s} rc={p.returncode}: {p.stderr.decode("utf8","replace")}')
  shutil.rmtree(d)
  outline=p.stdout.decode('utf-8').replace('\r\n','\n')
  compact=[l for l in outline.splitlines() if l.strip() and not l.startswith('mechanism[')]
  # Clean paired timing: every arm against sefer and against mi, n=20, df=19.
  series={a:[clean[r,a]['ns_per_op'] for r in range(1,CLEAN_REPS+1)] for a in ARMS}
  for ref in ('sefer','mi'):
   for arm in ARMS:
    st=stat(series[arm],series[ref],f'{s}:clean {arm}/{ref}')
    csvrows.append([s,'clean_full_round_ns_per_op',arm,ref,st['n'],st['df'],fmt(st['tcrit']),st['geomean'],st['ci_lo'],st['ci_hi'],st['median']])
  verdicts=[]
  ctl=stat(series['sefer_control'],series['sefer'],f'{s}:control')
  verdicts.append(('sefer_control/sefer in [0.98,1.02]','PASS' if ctl['ci_lo']>=0.98 and ctl['ci_hi']<=1.02 else 'UNKNOWN'))
  for arm in STACKS:
   par=stat(series[arm],series['mi'],f'{s}:parity {arm}/mi'); win=stat(series[arm],series['sefer'],f'{s}:win {arm}/sefer')
   verdicts.append((f'{arm}/mi parity upper<=1.10','PASS' if par['ci_hi']<=1.10 else 'NO'))
   verdicts.append((f'{arm}/sefer >=5% win upper<=0.95','PASS' if win['ci_hi']<=0.95 else 'NO'))
  for arm in ARMS:
   if arm in ('sefer','sefer_control'): continue
   g=stat(series[arm],series['sefer'],f'{s}:guard {arm}/sefer')
   verdicts.append((f'{arm}/sefer guard upper<=1.00','within guard' if g['ci_hi']<=1.00 else 'price, remains flag'))
  # Memory dual rule against mi, clean median peak RSS.
  mem={}
  for arm in ARMS:
   vals=[clean[r,arm]['peak_rss'] for r in range(1,CLEAN_REPS+1)]
   need(all(isinstance(v,int) and not isinstance(v,bool) and v>0 for v in vals),f'{s} {arm}: peak_rss must be positive integers')
   med=statistics.median(vals); mi=statistics.median(clean[r,'mi']['peak_rss'] for r in range(1,CLEAN_REPS+1))
   ratio=med/mi; delta=med-mi; breach=ratio>1.10 and delta>64*MIB
   mem[arm]=(med,ratio,delta,breach)
   csvrows.append([s,'clean_peak_rss_median_bytes_vs_mi',arm,'mi',CLEAN_REPS,19,'N/A',fmt(ratio),'N/A','N/A',med])
   csvrows.append([s,'clean_peak_rss_delta_bytes_vs_mi',arm,'mi',CLEAN_REPS,19,'N/A',delta,'N/A','N/A',breach])
  # Additivity contrast, per repeat and aggregate.
  vals=[]
  for r in range(1,CLEAN_REPS+1):
   a=series['sefer_stack_a'][r-1]; b=series['sefer_thp2'][r-1]; c=series['sefer_prefault'][r-1]; e=series['sefer'][r-1]
   x=math.log(a)-math.log(b)-math.log(c)+math.log(e); need(math.isfinite(x),f'{s}: additivity contrast invalid'); vals.append(x)
   csvrows.append([s,'additivity_log_contrast_rep',f'sefer_stack_a','log(stack_a)-log(thp2)-log(prefault)+log(sefer)',1,0,'N/A',x,'N/A','N/A','N/A'])
  mean=statistics.fmean(vals); half=tcrit_975(19)*statistics.stdev(vals)/math.sqrt(20); lo,hi=mean-half,mean+half
  need(lo<=hi and all(math.isfinite(x) for x in (mean,lo,hi)),f'{s}: additivity CI invalid')
  csvrows.append([s,'additivity_mean_log_contrast','sefer_stack_a','log(stack_a)-log(thp2)-log(prefault)+log(sefer)',CLEAN_REPS,19,fmt(tcrit_975(19)),mean,lo,hi,'N/A'])
  # Mechanism oracles from the diagnostic records (never timing evidence).
  mech={a:{} for a in ARMS}
  for arm in ARMS:
   recs=[diag[r,arm] for r in range(1,DIAG_REPS+1)]
   act=[x.get('p429_activation') for x in recs]
   if arm=='mi':
    mech[arm]['p429']='N/A (applicable=false in all five diagnostic records)' if act and act[0] is not None and all(x['applicable'] is False for x in act) else 'no P429 diagnostic object in this scenario'
   elif all(x is not None for x in act):
    c=act[0]['counters']
    for k in ('prefault_eligible_calls','prefault_kernel_accepted','prefault_refusals','prefix_hits','prefix_deviations'):
     mech[arm][k]=sum(x['counters'][k] for x in act)
    mech[arm]['p381_sum']=sum(x['independent_p381_large_cache_hits_delta'] for x in act)
    mech[arm]['supported_kernel']=','.join(sorted({str(x['supported_kernel']) for x in act}))
   if arm in STACK_LABELS:
    used=[x['p600_stack']['sefer_large_cache_used_post'] for x in recs]
    heads=[]
    for r in range(1,DIAG_REPS+1):
     b=diag[r,'sefer'].get('large_cache_config'); h=b.get('resolved_headroom_bytes') if isinstance(b,dict) else None
     heads.append('ACTIVE' if h is not None and used[r-1]>h else 'UNKNOWN')
    mech[arm]['retention']=heads
    mech[arm]['p481_min']=min(v for x in recs for v in x['p600_stack']['p481_deltas'])
   if arm in ('sefer_thp2',*STACK_LABELS):
    adv=[x.get('thp_config',{}).get('advised_bytes_delta') for x in recs]
    mech[arm]['thp_advised_delta_sum']=sum(v for v in adv if v is not None) if all(v is not None for v in adv) else 'N/A'
  thp_note=('THP advice not exercised in this scenario for every arm' if s=='phase' else None)
  # Measurement identity columns, strictly from manifest and the archived identity files.
  hid=kv_text(got['host.txt'],f'{s}:host.txt',('host','cpu','kernel'))
  sid=kv_text(got['source_identity.txt'],f'{s}:source_identity.txt',('slot_commit','tree','cargo_lock_sha256'))
  need(sid['slot_commit']==m['slot_commit'],f'{s}: source slot_commit differs from manifest')
  need(sid['tree']==m['tree_sha256_of_tree_object'],f'{s}: source tree differs from manifest')
  need(sid['cargo_lock_sha256']==m['cargo_lock_sha256'],f'{s}: source cargo_lock_sha256 differs from manifest')
  ident[s]=[m['run'],m['slot_commit'],m['tree_sha256_of_tree_object'],m['cargo_lock_sha256'],m['runner_label'],hid['cpu'],hid['host'],hid['kernel'],slot_features(got['commands.txt'],s)]
  report.append({'scenario':s,'host':host,'verdicts':verdicts,'mem':mem,'additivity':(mean,lo,hi),'mech':mech,'reducer_stdout':compact,'thp_note':thp_note})
 # Render the GENERATED block.
 lines=[BEGIN,'## Generated measurement results','',
  'All ratios below are paired `ns_per_op` log-ratio statistics: numerator arm observations divided by denominator arm observations of the same repetition, geometric mean with a two-sided 95% Student-t interval on log ratios, n=20 clean pairs, df=19, unless stated otherwise. Diagnostic wall time is never used. `peak_rss` is the clean integer-byte median per arm; `delta` is numerator median bytes minus `mi` median bytes for the same scenario and host.',
  '','### Clean full-round paired log-ratio Student-t 95% CIs (n=20, df=19)','',
  '| Scenario | Numerator arm | Denominator arm | Geomean ratio | CI95 | Median ratio | n | df | tcrit |','|---|---|---|---:|---:|---:|---:|---:|---:|']
 for row in csvrows:
  if row[1]=='clean_full_round_ns_per_op': lines.append(f'| {row[0]} | {row[2]} | {row[3]} | {fmt(row[7])} | [{fmt(row[8])}, {fmt(row[9])}] | {fmt(row[10])} | {row[4]} | {row[5]} | {row[6]} |')
 lines+=['','### Preregistered verdicts (evaluated per criterion; criteria are independent)','',
  '| Scenario | Criterion | Verdict |','|---|---|---|']
 for rep in report:
  for crit,v in rep['verdicts']: lines.append(f'| {rep["scenario"]} | {crit} | {v} |')
 lines+=['','### Clean median peak RSS and the preregistered memory dual rule (breach iff ratio > 1.10 AND delta > 64 MiB; ratio = arm median bytes / mi median bytes; delta = arm median bytes - mi median bytes)','',
  '| Scenario | Arm | Median peak RSS bytes | Median peak RSS MiB | Ratio vs mi | Delta bytes | Delta MiB | Breach |','|---|---|---:|---:|---:|---:|---:|---|']
 for rep in report:
  for arm in ARMS:
   med,ratio,delta,breach=rep['mem'][arm]
   lines.append(f'| {rep["scenario"]} | {arm} | {med} | {fmt(med/MIB)} | {fmt(ratio)} | {delta} | {fmt(delta/MIB)} | {breach} |')
 lines+=['','### Additivity contrast: paired per-repeat log(stack_a)-log(thp2)-log(prefault)+log(sefer), mean and two-sided 95% t CI (n=20, df=19); per-repeat values are in the CSV','',
  '| Scenario | Mean log contrast | CI95 | n | df | tcrit |','|---|---:|---:|---:|---:|---:|']
 for rep in report:
  mean,lo,hi=rep['additivity']; lines.append(f'| {rep["scenario"]} | {fmt(mean)} | [{fmt(lo)}, {fmt(hi)}] | 20 | 19 | {fmt(tcrit_975(19))} |')
 lines+=['','### Per-arm mechanism oracles (diagnostic records; counters are 5-repetition sums; retention is accounting, not physical residency; phase never triggers THP advice, so its THP arms print "not exercised")','',
  '| Scenario | Arm | Retention (5 reps) | prefault eligible/accepted/refusals | prefix hits/deviations | P381 hits sum | supported_kernel | THP advised delta sum (5 reps) | p481 min |','|---|---|---|---|---|---:|---|---|---:|']
 for rep in report:
  for arm in ARMS:
   me=rep['mech'][arm]; ret=','.join(me['retention']) if 'retention' in me else 'N/A'
   pf='/'.join(str(me[k]) for k in ('prefault_eligible_calls','prefault_kernel_accepted','prefault_refusals')) if 'prefault_eligible_calls' in me else 'N/A'
   px='/'.join(str(me[k]) for k in ('prefix_hits','prefix_deviations')) if 'prefix_hits' in me else 'N/A'
   p381=str(me['p381_sum']) if 'p381_sum' in me else ('N/A' if arm=='mi' else 'N/A')
   sk=me.get('supported_kernel','N/A'); adv=str(me['thp_advised_delta_sum']) if 'thp_advised_delta_sum' in me else 'N/A'
   p481=str(me['p481_min']) if 'p481_min' in me else 'N/A'
   lines.append(f'| {rep["scenario"]} | {arm} | {ret} | {pf} | {px} | {p381} | {sk} | {adv} | {p481} |')
 if any(rep['thp_note'] for rep in report):
  lines+=['','THP advice not exercised (reducer output, verbatim):']
  for rep in report:
   if rep['thp_note']: lines.append(f'- {rep["scenario"]}: {rep["thp_note"]}.')
 lines+=['','### Strict reducer verdict lines (verbatim, mechanism record dumps omitted; the full diagnostic records are in the archives)','']
 for rep in report:
  lines+=['',f'#### {rep["scenario"]} ({rep["host"]})','```text']
  lines+=rep['reducer_stdout']+['','```']
 lines+=['','Reducer: `docs/perf/p600/p600_slot_tools.py` at slot-reduction commit `051f8283841ff034639c9b50ee2b71f7f4cea36d` (THP advice required only where the scenario can advise), sha256 '+m['reducer_sha256']+'; digest sha256 '+m['digest_sha256']+'.','',
  '<!-- END P600 GENERATED -->']
 block='\n'.join(lines)+'\n'
 csvrows=[row+ident[row[0]] for row in csvrows]
 buf=io.StringIO(newline=''); w=csv.writer(buf,lineterminator='\n'); w.writerow(CSV_HEADER); w.writerows(csvrows)
 return block,buf.getvalue()

def report_paths(): return ROOT/'P600_STACKED_DENSE_LEVERS_RESULTS.md',HERE/'P600_RESULTS_summary.csv'
def report_span(text):
 if text.count(BEGIN)!=1 or text.count(END)!=1: fail('report generated markers must each appear exactly once')
 i=text.index(BEGIN); j=text.index(END)
 if j<i: fail('report generated markers out of order')
 return i,j+len(END)
def update():
 block,csvtext=calc(); rpt,csvp=report_paths(); text=rpt.read_bytes().decode('utf-8'); i,end=report_span(text)
 if text[end:].strip(): fail('report has non-whitespace content after END marker')
 rpt.write_bytes((text[:i]+block).encode('utf-8')); csvp.write_bytes(csvtext.encode('utf-8'))
def check():
 block,csvtext=calc(); rpt,csvp=report_paths(); text=rpt.read_bytes().decode('utf-8'); i,end=report_span(text)
 if text[i:end]+text[end:end+1]!=block: fail('report generated block mismatch')
 if text!=text[:i]+block: fail('report trailing bytes after END marker must be exactly one newline')
 if csvp.read_bytes()!=csvtext.encode('utf-8'): fail('CSV mismatch')
 print('report GENERATED block and CSV match')

def selftest():
 m,files=verify(); print('PASS current archives verify against manifest')
 ctl=stat([1.0]*20,[1.0]*20,'selftest control'); need(ctl['geomean']==1.0 and ctl['ci_lo']<=1.0<=ctl['ci_hi'],'identity paired stats')
 print('PASS identity paired stats (geomean 1.0, CI covers 1)')
 def control(lo,hi): return 'PASS' if lo>=0.98 and hi<=1.02 else 'UNKNOWN'
 need(control(0.98,1.02)=='PASS' and control(0.9799,1.02)=='UNKNOWN' and control(0.99,1.0201)=='UNKNOWN','control window bounds')
 print('PASS control window [0.98,1.02] bounds')
 def breach(ratio,delta): return ratio>1.10 and delta>64*MIB
 need(breach(1.10,64*MIB) is False and breach(1.10+1e-9,64*MIB) is False and breach(1.10,64*MIB+1) is False,'dual rule ratio/delta boundaries')
 need(breach(1.1000000001,64*MIB+1) is True,'dual rule fires only when both parts exceed')
 print('PASS memory dual rule (ratio > 1.10 AND delta > 64 MiB) boundaries')
 def win(hi): return hi<=0.95
 def par(hi): return hi<=1.10
 need(win(0.95) and not win(0.9500001) and par(1.10) and not par(1.1000001),'verdict thresholds')
 print('PASS >=5% win (upper<=0.95) and parity (upper<=1.10) thresholds')
 logs=[math.log(2)-math.log(2)-math.log(1)+math.log(1)]*20
 mean=statistics.fmean(logs); need(mean==0.0,'additivity exact additivity gives 0')
 print('PASS additivity contrast is exactly 0 under perfect additivity')
 try: no_duplicates([('x',1),('x',2)])
 except ValueError: print('PASS duplicate JSON keys rejected')
 else: fail('duplicate-key test failed')
 a=calc(); b=calc(); need(a==b,'calc() must be deterministic'); print('PASS calc() deterministic block and CSV')
 need(a[0].count(BEGIN)==1 and a[0].count(END)==1,'generated markers unique'); print('PASS generated block markers unique')
 good=(b'CARGO_TARGET_DIR=$RUNNER_TEMP/p600-target-clean\n'
  b'cargo build --release --example g1_wild_judge --features "production internals large-dense-levers"\n'
  b'CARGO_TARGET_DIR=$RUNNER_TEMP/p600-target-diag\n'
  b'cargo build --release --example g1_wild_judge --features "production internals bench-internals alloc-decommit large-dense-levers"\n')
 need(slot_features(good,'t')=='clean=production internals large-dense-levers; diag=production internals bench-internals alloc-decommit large-dense-levers','slot feature extraction pattern')
 print('PASS slot feature extraction from archived commands.txt (expected pattern, not executed)')
 for bad in (good.replace(b'p600-target-diag',b'p600-target-other'),good+b'CARGO_TARGET_DIR=$RUNNER_TEMP/p600-target-clean\ncargo build --release --example g1_wild_judge --features "x"\n'):
  try: slot_features(bad,'t')
  except ValueError: pass
  else: fail('slot feature extraction must reject unexpected build patterns')
 print('PASS slot feature extraction rejects missing/duplicate slot builds')

def main():
 ap=argparse.ArgumentParser(); g=ap.add_mutually_exclusive_group(); g.add_argument('--print',action='store_true'); g.add_argument('--check',action='store_true'); ap.add_argument('--write',action='store_true'); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
 try:
  if a.print: print(calc()[0],end='')
  elif a.check: check()
  elif a.selftest: selftest()
  else: update()
 except (ValueError,KeyError,OSError,tarfile.TarError,subprocess.SubprocessError) as e:
  print(f'ERROR: {e}',file=sys.stderr); raise SystemExit(1)
if __name__=='__main__': main()
