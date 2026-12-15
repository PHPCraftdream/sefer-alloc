#!/usr/bin/env python3
"""P429 archive verifier and deterministic report/CSV generator; stdlib only."""
from __future__ import annotations
import argparse,csv,hashlib,io,json,math,pathlib,subprocess,sys,tarfile,tempfile,statistics
HERE=pathlib.Path(__file__).resolve().parent; ROOT=HERE.parent; RESULTS=HERE/'results'; MANIFEST=RESULTS/'manifest.json'
BEGIN='<!-- BEGIN P429 GENERATED: do not edit -->'; END='<!-- END P429 GENERATED -->'
SCENARIOS=('large_dense','large'); LABELS=('sefer','sefer_off_control','sefer_prefault','sefer_prefer_prefix','mi','sys'); LEVERS=('sefer_prefault','sefer_prefer_prefix')
def fail(s): raise ValueError(s)
def sha(b): return hashlib.sha256(b).hexdigest()
def exact_memory_block(on_median2,off_median2):
 return 10*on_median2>11*off_median2 and on_median2-off_median2>2*64*1048576
def median2_int(values):
 v=sorted(values); n=len(v)
 return v[n//2]*2 if n%2 else v[n//2-1]+v[n//2]
def median_display(m2): return m2/2

def sole_json_line(stdout,filename):
 lines=[x for x in stdout.splitlines() if x.strip().startswith('{')]
 if len(lines)!=1: fail(f'{filename}: stdout must contain exactly one JSON object line, found {len(lines)}')
 return json.loads(lines[0],object_pairs_hook=no_duplicates),lines[0]

def validate_order(raw,phase,reps):
 text=raw.decode('utf-8'); lines=text.splitlines()
 if len(lines)!=reps: fail(f'{phase}: order line count')
 for rep,line in enumerate(lines,1):
  parts=line.split()
  if len(parts)!=7 or int(parts[0])!=rep: fail(f'{phase}: malformed order rep {rep}')
  wanted=[LABELS[(rep-1+k)%6] for k in range(6)]
  if parts[1:]!=wanted: fail(f'{phase}: rotation mismatch rep {rep}')

def verify(manifest_path=MANIFEST,archive_dir=RESULTS):
 m=json.loads(pathlib.Path(manifest_path).read_text(encoding='utf-8'))
 if set(m.get('source_file_records',{}))!={f'p429-{s}' for s in SCENARIOS}: fail('manifest scenarios differ')
 if set(m.get('archives',{}))!={f'p429-{s}.tar.gz' for s in SCENARIOS}: fail('archive set differs')
 files={}
 for s in SCENARIOS:
  key=f'p429-{s}'; name=key+'.tar.gz'; declared={x['name']:x for x in m['source_file_records'][key]}
  if len(declared)!=302: fail(f'{key}: expected 302 source members')
  path=pathlib.Path(archive_dir)/name; blob=path.read_bytes(); meta=m['archives'][name]
  if len(blob)!=meta['bytes'] or sha(blob)!=meta['sha256']: fail(f'{name}: archive checksum/size mismatch')
  got={}
  with tarfile.open(path,'r:gz') as tf:
   info=tf.getmembers()
   if any(not x.isfile() or x.issym() or x.islnk() for x in info): fail(f'{name}: non-regular member')
   names=[x.name for x in info]
   for member in names:
    if member.startswith(('/','\\')) or '\\' in member or any(p in ('','..','.') for p in member.split('/')): fail(f'{name}: unsafe member path')
   if len(names)!=len(set(names)) or set(names)!=set(declared) or set(names)!=set(meta['members']): fail(f'{name}: exact member list mismatch')
   for i in info:
    if i.name.startswith(('/','\\')) or '\\' in i.name or any(p in ('','..','.') for p in i.name.split('/')): fail(f'{name}: unsafe member path')
    b=tf.extractfile(i).read(); desc=declared[i.name]
    if len(b)!=i.size or len(b)!=desc['bytes'] or sha(b)!=desc['sha256']: fail(f'{name}:{i.name}: integrity mismatch')
    got[i.name]=b
  if set(got)!={x for x in got if x.endswith(('.json','.stdout')) or x in ('clean_order.txt','diag_order.txt')}: fail('unexpected archive content')
  validate_order(got['clean_order.txt'],'clean',20); validate_order(got['diag_order.txt'],'diag',5)
  # Verify every JSON record against stdout's unique JSON line; stdout diagnostics before JSON are preserved, not used as data.
  expected_records={(phase,label,rep) for phase,n in (('clean',20),('diag',5)) for label in LABELS for rep in range(1,n+1)}
  found=set()
  for fn,b in got.items():
   if not fn.endswith('.json'): continue
   import re
   mat=re.fullmatch(r'(clean|diag)_'+re.escape(s)+r'_(.+)_rep([0-9]+)\.json',fn)
   if not mat: fail(f'{fn}: filename does not match slot identity schema')
   phase,label,rep=mat.group(1),mat.group(2),int(mat.group(3)); record=json.loads(b,object_pairs_hook=no_duplicates)
   key=(phase,label,rep)
   if key not in expected_records or key in found: fail(f'{fn}: unexpected/duplicate identity')
   found.add(key)
   stdout=got[fn[:-5]+'.stdout'].decode('utf-8'); raw_record,json_line=sole_json_line(stdout,fn)
   normalized=dict(record); result_lines=normalized.pop('result_lines',None); normalized.pop('rep',None); normalized.pop('slot_arm',None)
   if raw_record!=normalized or result_lines!=[x for x in stdout.splitlines()[:stdout.splitlines().index(json_line)] if x.strip()]: fail(f'{fn}: differs from sole stdout JSON object or preserved RESULT lines')
   if record.get('scenario')!=s or record.get('rep')!=rep or record.get('slot_arm')!=label: fail(f'{fn}: embedded identity mismatch')
   if not isinstance(record.get('ns_per_op'),(int,float)) or record['ns_per_op']<=0: fail(f'{fn}: ns_per_op invalid')
   if not isinstance(record.get('peak_rss'),int) or isinstance(record['peak_rss'],bool) or record['peak_rss']<0: fail(f'{fn}: peak_rss invalid')
   if not isinstance(record.get('faults'),int) or isinstance(record['faults'],bool) or record['faults']<0: fail(f'{fn}: faults invalid')
   if phase=='diag' and (set(record.get('p429_windows',{}))!={'alloc','write','free'} or set(record.get('p429_activation',{}))!={'applicable','requested','publication','resolved','independent_p381_large_cache_hits_delta','config_conflicts_delta','counters','supported_kernel'}): fail(f'{fn}: P429 diagnostic schema missing')
  if found!=expected_records: fail(f'{key}: record count/identity incomplete {len(found)}')
  # Corresponding JSON and stdout file cardinality, including two journals.
  if len([n for n in got if n.endswith('.json')])!=150 or len([n for n in got if n.endswith('.stdout')])!=150: fail(f'{key}: JSON/stdout file count')
  files[s]=got
 return m,files

def no_duplicates(pairs):
 d={}
 for k,v in pairs:
  if k in d: raise ValueError('duplicate JSON key '+k)
  d[k]=v
 return d

def record(files,phase,label,rep): return json.loads(files[f'{phase}_{record_scenario}_{label}_rep{rep}.json'],object_pairs_hook=no_duplicates)

def reducer_outputs(files,s):
 # Reconstruct loader inputs exclusively inside a private scratch directory; stdout is UTF-8 text with LF newlines.
 d=pathlib.Path(tempfile.mkdtemp(prefix='p429-digest-'))
 for n,b in files.items(): (d/n).write_bytes(b)
 out={}
 for command in ('reduce','oracle'):
  p=subprocess.run([sys.executable,'-B','-I',str(HERE/'p429_slot_tools.py'),command,s,str(d)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  if p.returncode: fail(f'p429_slot_tools {command} {s} rc={p.returncode}: {p.stderr.decode("utf8","replace")}')
  out[command]=(p.stdout,p.returncode)
 return d,out

def paired(a,b,tag):
 from p427_slot_tools import paired_stats
 if len(a)!=len(b) or not a: fail('paired series cardinality')
 if any(not isinstance(x,(int,float)) or x<=0 for x in a+b): fail('log-ratio requires positive observations: '+tag)
 from p427_slot_tools import paired_stats,tcrit_975
 import p427_slot_tools as p427
 n=len(a); old_reps,old_df=p427.REPS,p427.DF
 try:
  p427.REPS=n; p427.DF=n-1; st=paired_stats(a,b,tag)
 finally: p427.REPS,p427.DF=old_reps,old_df
 return {'n':n,'df':n-1,'tcrit':tcrit_975(n-1),'geomean':st['geomean'],'lo':st['ci_lo'],'hi':st['ci_hi'],'median':st['median']}

def fmt(x): return f'{x:.9f}' if isinstance(x,(int,float)) else str(x)
def calc():
 m,allfiles=verify(); sys.path.insert(0,str(HERE)); sys.path.insert(0,str(ROOT/'p426')); sys.path.insert(0,str(ROOT/'p427'))
 import p429_slot_tools as tools
 outputs={}; csvrows=[]; report=[]
 for s in SCENARIOS:
  files=allfiles[s]; global record_scenario; record_scenario=s
  d,cmds=reducer_outputs(files,s); outputs[s]=cmds
  # Capture the exact reducer summary supplied by the pre-existing clean reduction.
  clean=json.loads(cmds['reduce'][0]); oracle=json.loads(cmds['oracle'][0])
  # Strict reducer API re-loads archived records; this is the authoritative P429 contract/summary.
  summary=tools.reduce_clean(str(d),s); diag=tools.reduce_diag(str(d),s)
  report.append((s,summary,diag))
  refs=('sefer','mi','sys')
  # Clean full-round paired ratios: all six arms against each named reference, n=20.
  for arm in LABELS:
   for ref in refs:
    vals=[json.loads(files[f'clean_{s}_{arm}_rep{i}.json'])['ns_per_op'] for i in range(1,21)]
    base=[json.loads(files[f'clean_{s}_{ref}_rep{i}.json'])['ns_per_op'] for i in range(1,21)]
    st=paired(vals,base,f'{s}:clean {arm}/{ref}')
    csvrows.append([s,'clean_full_round_ns_per_op',arm,ref,st['n'],st['df'],st['tcrit'],st['geomean'],st['lo'],st['hi'],st['median']])
  # Diagnostic phase comparisons only when both per-rep values are strictly positive; large/write remains N/A.
  for arm in LABELS:
   for phase in ('alloc','write','free'):
    for ref in refs:
     av=[]; bv=[]
     for i in range(1,6):
      av.append(json.loads(files[f'diag_{s}_{arm}_rep{i}.json'])['p429_windows'][phase]['ns'])
      bv.append(json.loads(files[f'diag_{s}_{ref}_rep{i}.json'])['p429_windows'][phase]['ns'])
     if not all(x>0 for x in av+bv): st={'n':0,'df':'N/A','tcrit':'N/A','geomean':'N/A','lo':'N/A','hi':'N/A','median':'N/A'}
     else: st=paired(av,bv,f'{s}:diag {phase} {arm}/{ref}')
     csvrows.append([s,'diag_'+phase+'_ns',arm,ref,st['n'],st['df'],st['tcrit'],st['geomean'],st['lo'],st['hi'],st['median']])
  for phase,n in (('clean',20),('diag',5)):
   for arm in LABELS:
    counts=[json.loads(files[f'{phase}_{s}_{arm}_rep{i}.json'])['faults'] for i in range(1,n+1)]
    csvrows.append([s,phase+'_root_faults_whole_process',arm,'N/A',n,n-1,'N/A','N/A','N/A','N/A',statistics.median(counts)])
   for arm in LEVERS:
    av=[json.loads(files[f'{phase}_{s}_{arm}_rep{i}.json'])['faults'] for i in range(1,n+1)]
    for ref in refs:
     bv=[json.loads(files[f'{phase}_{s}_{ref}_rep{i}.json'])['faults'] for i in range(1,n+1)]
     st=paired(av,bv,f'{s}:{phase} root faults {arm}/{ref}') if all(x>0 for x in av+bv) else {'n':0,'df':'N/A','tcrit':'N/A','geomean':'N/A','lo':'N/A','hi':'N/A','median':'N/A'}
     csvrows.append([s,phase+'_root_faults_log_ratio',arm,ref,st['n'],st['df'],st['tcrit'],st['geomean'],st['lo'],st['hi'],st['median']])
  # RSS exact medians and gate; descriptive paired ratios for all references, threshold only ON/sefer.
  for lever in LEVERS:
   on_values=[json.loads(files[f'clean_{s}_{lever}_rep{i}.json'])['peak_rss'] for i in range(1,21)]
   for ref in refs:
    ref_values=[json.loads(files[f'clean_{s}_{ref}_rep{i}.json'])['peak_rss'] for i in range(1,21)]
    st=paired(on_values,ref_values,f'{s}:clean peak RSS {lever}/{ref}')
    csvrows.append([s,'clean_peak_rss_bytes_log_ratio',lever,ref,st['n'],st['df'],st['tcrit'],st['geomean'],st['lo'],st['hi'],st['median']])
   on2=median2_int(on_values); off_values=[json.loads(files[f'clean_{s}_sefer_rep{i}.json'])['peak_rss'] for i in range(1,21)]; off2=median2_int(off_values)
   delta2=on2-off2; blocked=exact_memory_block(on2,off2)
   csvrows.append([s,'peak_rss_exact_gate_ON_vs_sefer',lever,'sefer',20,19,'N/A',blocked,on2,off2,delta2])
  # diagnostic phase distributions + window operation counts/bytes and activation sums
  for phase in ('alloc','write','free'):
   for arm in LABELS:
    recs=[json.loads(files[f'diag_{s}_{arm}_rep{i}.json']) for i in range(1,6)]
    ns=[x['p429_windows'][phase]['ns'] for x in recs]; counts=[x['p429_windows'][phase]['count'] for x in recs]; bytevals=[x['p429_windows'][phase]['bytes'] for x in recs]
    csvrows.append([s,'diag_window_'+phase+'_median_ns_count_bytes',arm,'N/A',5,4,'N/A',statistics.median(ns),statistics.median(counts),statistics.median(bytevals),'N/A'])
  activation={lab:[] for lab in LABELS}
  for lab in LABELS:
   for i in range(1,6): activation[lab].append(json.loads(files[f'diag_{s}_{lab}_rep{i}.json'])['p429_activation'])
  for lab,records in activation.items():
   if lab in ('mi','sys'): continue
   for counter in ('prefault_eligible_calls','prefault_kernel_accepted','prefault_refusals','prefix_hits','prefix_deviations'):
    csvrows.append([s,'diag_activation_counter_sum_'+counter,lab,'N/A',5,4,'N/A',sum(x['counters'][counter] for x in records),'N/A','N/A','N/A'])
   hits=[x['independent_p381_large_cache_hits_delta'] for x in records]
   csvrows.append([s,'diag_independent_P381_hits_sum',lab,'N/A',5,4,'N/A',sum(hits),'N/A','N/A','N/A'])
   statuses=','.join(sorted(set(str(x['supported_kernel']) for x in records)))
   csvrows.append([s,'diag_supported_kernel_status',lab,'N/A',5,4,'N/A',statuses,'N/A','N/A','N/A'])
  # Remove scratch only after all strict reducer calls.
  import shutil; shutil.rmtree(d)
 # Render generated block from exact source-derived calculations and reducer byte stdout.
 lines=['<!-- BEGIN P429 GENERATED: do not edit -->','## Generated measurement results','', '### Clean full-round paired log-ratio Student-t 95% CIs (n=20, df=19)','', '| Scenario | Numerator arm | Denominator arm | Geomean ratio | CI95 | Median ratio | n | df | tcrit |','|---|---|---|---:|---:|---:|---:|---:|---:|']
 for row in csvrows:
  if row[1]=='clean_full_round_ns_per_op': lines.append(f'| {row[0]} | {row[2]} | {row[3]} | {fmt(row[7])} | [{fmt(row[8])}, {fmt(row[9])}] | {fmt(row[10])} | {row[4]} | {row[5]} | {fmt(row[6])} |')
 lines += ['', '### Diagnostic window paired log-ratio Student-t 95% CIs; instrumented, not official clean timing (n=5, df=4)','', '| Scenario | Phase ns | Numerator arm | Denominator arm | Geomean ratio | CI95 | n | df | tcrit |','|---|---|---|---|---:|---:|---:|---:|---:|']
 for row in csvrows:
  if row[1].startswith('diag_') and row[1].endswith('_ns'):
   lines.append(f'| {row[0]} | {row[1][5:-3]} | {row[2]} | {row[3]} | {fmt(row[7])} | [{fmt(row[8])}, {fmt(row[9])}] | {row[4]} | {row[5]} | {fmt(row[6])} |')
 lines += ['', '### Root faults and peak RSS / activation','', 'See generated CSV for all arms and exact denominators. `faults` means root whole-process cumulative faults, not a phase count; paired log-ratios are included only where all values are positive. Peak RSS ON-vs-sefer gate uses exact integer-byte medians (median2 is the sum of the two middle observations): 10*ON_median2 > 11*OFF_median2 AND ON_median2-OFF_median2 > 2*64*1048576. ON-vs-mi/sys RSS ratios are descriptive only; no threshold applies. Prefix slots scanned: NO FIELD.','', '| Scenario | ON numerator | Denominator | RSS geomean | CI95 | Median | n | df | tcrit |','|---|---|---|---:|---:|---:|---:|---:|---:|']
 for row in csvrows:
  if row[1]=='clean_peak_rss_bytes_log_ratio': lines.append(f'| {row[0]} | {row[2]} | {row[3]} | {fmt(row[7])} | [{fmt(row[8])}, {fmt(row[9])}] | {fmt(row[10])} | {row[4]} | {row[5]} | {fmt(row[6])} |')
 lines += ['', '| Scenario | ON arm | OFF denominator | ON median bytes | OFF median bytes | Ratio strict test (10*ON_median2 > 11*OFF_median2) | Delta strict test (ON_median2-OFF_median2 > 2*64*1048576) | Gate blocks |']
 for row in csvrows:
  if row[1]=='peak_rss_exact_gate_ON_vs_sefer':
   on2,off2,diff2=row[8],row[9],row[10]
   lines.append(f'| {row[0]} | {row[2]} | sefer | {fmt(on2/2)} | {fmt(off2/2)} | {10*on2 > 11*off2} | {diff2 > 2*64*1048576} | {row[7]} |')
 lines += ['', '### Root faults paired log-ratios (numerator lever / named denominator; descriptive only)','', '| Scenario | Metric scope | Numerator | Denominator | Geomean ratio | CI95 | Median ratio | n | df | tcrit |','|---|---|---|---|---:|---:|---:|---:|---:|---:|']
 for row in csvrows:
  if row[1].endswith('_root_faults_log_ratio'): lines.append(f'| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {fmt(row[7])} | [{fmt(row[8])}, {fmt(row[9])}] | {fmt(row[10])} | {row[4]} | {row[5]} | {fmt(row[6])} |')
 lines += ['', 'Root-fault medians by scenario, phase and arm; these are whole-process root counts, not phase counts:','', '| Scenario | Phase | Arm | n | Median root faults |','|---|---|---|---:|---:|']
 for row in csvrows:
  if row[1].endswith('_root_faults_whole_process'): lines.append(f'| {row[0]} | {row[1].split("_")[0]} | {row[2]} | {row[4]} | {fmt(row[10])} |')
 lines += ['', '### Diagnostic window medians (instrumented ns, count, bytes)','', '| Scenario | Window | Arm | n | Median ns | Median count | Median bytes |','|---|---|---|---:|---:|---:|---:|']
 for row in csvrows:
  if row[1].startswith('diag_window_'): lines.append(f'| {row[0]} | {row[1].replace("diag_window_", "").replace("_median_ns_count_bytes", "")} | {row[2]} | {row[4]} | {fmt(row[7])} | {fmt(row[8])} | {fmt(row[9])} |')
 lines += ['', '### Diagnostic activation counters and kernel support (per arm, summed across five repetitions)','', '| Scenario | Metric | Arm | n | Value |','|---|---|---|---:|---:|']
 for row in csvrows:
  if row[1].startswith('diag_activation_counter_sum_') or row[1] in ('diag_independent_P381_hits_sum','diag_supported_kernel_status'): lines.append(f'| {row[0]} | {row[1]} | {row[2]} | {row[4]} | {fmt(row[7])} |')
 for s,summary,diag in report:
  lines += ['',f'#### {s}: OFF-control and preregistered decisions','',f'OFF-control/OFF CI: [{summary["off_control"]["ci_lo"]:.9f}, {summary["off_control"]["ci_hi"]:.9f}], valid={summary["off_control"]["valid"]}; usable_for_decision={summary["usable_for_decision"]}; activation_go={summary["activation_go"]}.']
 lines += ['', '### Existing P429 reducer stdout (UTF-8 text with LF-normalized newlines; commands and return codes)','']
 for s,cmds in outputs.items():
  for cmd,(stdout,rc) in cmds.items():
   lines += [f'#### `python -B -I docs/perf/p429/p429_slot_tools.py {cmd} {s} <private-tempdir>` - rc={rc}', '```json',stdout.decode('utf-8').replace('\r\n','\n'), '```','']
 lines += ['<!-- END P429 GENERATED -->']; block='\n'.join(lines)+'\n'
 buf=io.StringIO(newline=''); w=csv.writer(buf,lineterminator='\n'); w.writerow(['scenario','metric','numerator_arm','denominator_arm','n','df','tcrit_975','geomean_ratio_or_value','ci95_lo_or_aux','ci95_hi_or_aux','median_ratio_or_value']); w.writerows(csvrows)
 return block,buf.getvalue()

def report_paths(): return ROOT/'P429_LARGE_DENSE_LEVERS_RESULTS.md',ROOT/'P429_LARGE_DENSE_LEVERS_RESULTS_summary.csv'
def report_span(text):
 if text.count(BEGIN)!=1 or text.count(END)!=1: fail('report generated markers must each appear exactly once')
 i=text.index(BEGIN); j=text.index(END)
 if j<i: fail('report generated markers out of order')
 return i,j+len(END)
def update():
 block,csvtext=calc(); rpt,csvp=report_paths(); text=rpt.read_bytes().decode('utf-8'); i,end=report_span(text)
 if text[end:].strip(): fail('report has non-whitespace content after END marker')
 rpt.write_bytes((text[:i]+block).encode('utf-8')); csvp.write_bytes(csvtext.encode('utf-8'))
def check(path):
 block,csvtext=calc(); text=pathlib.Path(path).read_bytes().decode('utf-8'); i,end=report_span(text); actual=text[i:end]+text[end:end+1]
 if actual!=block: fail('report generated block mismatch')
 if text!=text[:i]+block: fail('report trailing bytes after END marker must be exactly one newline')
 if report_paths()[1].read_bytes()!=csvtext.encode('utf-8'): fail('CSV mismatch')
def selftest():
 mib=1048576
 def gate(on2,off2): return exact_memory_block(on2,off2)
 assert gate(2*600*mib,2*512*mib) is True; print('PASS exact 600 MiB / 512 MiB blocks')
 assert gate(2*1100*mib,2*1000*mib) is False; print('PASS exact 1.10 ratio with a 100 MiB delta does not block')
 assert gate(2*1100*mib+1,2*1000*mib) is True; print('PASS ratio a half-byte above 1.10 with a 100 MiB delta blocks')
 assert gate(2*(512*mib+64*mib),2*512*mib) is False; print('PASS exact 64 MiB delta does not block')
 assert gate(2*(512*mib+64*mib)+2,2*512*mib) is True; print('PASS +1 byte beyond both limits blocks')
 try: no_duplicates([('x',1),('x',2)])
 except ValueError: print('PASS duplicate JSON keys rejected')
 else: fail('duplicate-key test failed')
 m,files=verify(); assert all(len(files[s])==302 for s in SCENARIOS); print('PASS current valid archives verify')
 # Verify injected manifest/archive cases through the production verify() path.
 with tempfile.TemporaryDirectory(prefix='p429-selftest-') as td:
  td=pathlib.Path(td); src=RESULTS/'p429-large_dense.tar.gz'
  with tarfile.open(src,'r:gz') as original: entries=[(x.name,original.extractfile(x).read()) for x in original.getmembers()]
  key='p429-large_dense'; archive_name=key+'.tar.gz'
  def write_archive(items):
   archive=td/archive_name
   with tarfile.open(archive,'w:gz') as tf:
    for name,data in items:
     ti=tarfile.TarInfo(name); ti.size=len(data); tf.addfile(ti,io.BytesIO(data))
   return archive
  def inject(label,items,refresh_archive,inner_expected):
   archive=write_archive(items); mm=json.loads(json.dumps(m))
   if refresh_archive: mm['archives'][archive_name]={'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),'members':[x[0] for x in items]}
   mp=td/'manifest.json'; mp.write_text(json.dumps(mm),encoding='utf-8')
   try: verify(mp,td)
   except (ValueError,KeyError,tarfile.TarError) as exc:
    if inner_expected not in str(exc): fail(f'verify() rejected {label} for wrong reason: {exc}')
    print(f'PASS verify() rejects {label}: {exc}')
   else: fail('verify() accepted '+label)
  corrupt=[(n,(b'corrupt' if i==0 else d)) for i,(n,d) in enumerate(entries)]
  inject('corrupt archive hash',corrupt,False,'archive checksum/size mismatch')
  inject('corrupt member hash',corrupt,True,'integrity mismatch')
  inject('omitted member',entries[:-1],True,'exact member list mismatch')
  inject('unsafe member',entries[:-1]+[('../unsafe',entries[-1][1])],True,'unsafe member path')
 a=calc(); b=calc(); assert a==b; print('PASS calc() deterministic block and CSV')
 assert a[0].count('<!-- BEGIN P429 GENERATED: do not edit -->')==1 and a[0].count('<!-- END P429 GENERATED -->')==1; print('PASS generated block markers unique')
 for bad in ('','RESULT only\n','{"a":1}\n{"b":2}\n'):
  try: sole_json_line(bad,'x.stdout')
  except ValueError: pass
  else: fail('sole_json_line accepted '+repr(bad))
 assert sole_json_line('RESULT 1\n{"a":1}\n','x.stdout')[0]=={'a':1}
 print('PASS stdout parser used by verify() rejects zero and multiple JSON object lines and accepts exactly one')


def main():
 ap=argparse.ArgumentParser(); g=ap.add_mutually_exclusive_group(); g.add_argument('--print',action='store_true'); g.add_argument('--check-report'); ap.add_argument('--write',action='store_true'); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
 if a.print: print(calc()[0],end='')
 elif a.check_report: check(a.check_report); print('report and CSV match')
 elif a.selftest: selftest()
 elif a.write or not (a.print or a.check_report or a.selftest): update()
if __name__=='__main__':
 try: main()
 except Exception as e: print(f'ERROR: {e}',file=sys.stderr); raise SystemExit(1)
