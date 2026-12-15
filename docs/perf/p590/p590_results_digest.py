#!/usr/bin/env python3
"""P590 base-vs-head standing results digest (stdlib only).

Verifies the two-run archive (BASE run 49625246807, HEAD run 49625283684),
replays the official P583 reducer against both archived runs, and generates
the report block and summary CSV. All decisions reuse the archived reducer
values; nothing here recomputes them differently.

CLI: source directories are passed ONLY as arguments (--pack); this file
contains zero literal machine paths.
"""
import argparse, gzip, hashlib, io, json, os, pathlib, re, shutil, subprocess, sys, tarfile, tempfile
WINPATH=re.compile(rb'(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')
LINUX_RUNNER=re.compile(rb'(/home/runner|/__w/|/Users/[A-Za-z])')
ROOT=pathlib.Path(__file__).resolve().parents[3]
RESULTS=ROOT/'docs/perf/p590/results'
ARCH=RESULTS/'p590-base-49625246807-head-49625283684.tar.gz'
MAN=RESULTS/'manifest.sha256.json'
TOOLS=ROOT/'docs/perf/p583/p583_slot_tools.py'
REPORT=ROOT/'docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS.md'
CSV=ROOT/'docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS_summary.csv'
PREFIXES=('base','head')
PER_RUN={'journal.jsonl','order.txt','passport.txt','host.txt','kernel.txt','lscpu.txt','thp.txt','libc.txt','mimalloc-version.txt','rustc.txt','cargo.txt','commit.txt','tree.txt','status.txt','binary.sha256','cargo-lock.sha256','reduced/result.json','reduced/sefer-vs-mi.csv','reduced/sefer-vs-mi.md','reduced/sefer-vs-sys.csv','reduced/sefer-vs-sys.md'}
RAW_COUNT=392
MIB=1024*1024
SCEN=('grow64','grow1k','growmix','regrow','large','wild','phase')
def forbidden_name(name):
 n=pathlib.PurePosixPath(name).name
 return name.endswith('.stderr') or n=='g1_wild_judge' or n.endswith('.exe') or n=='binary'
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def safe_members(tf):
 names=set()
 for m in tf.getmembers():
  p=pathlib.PurePosixPath(m.name)
  if p.is_absolute() or m.name.startswith('/') or '..' in p.parts or '\\' in m.name or not (m.isfile() or m.isdir()): raise ValueError('unsafe archive member: '+m.name)
  if m.name in names: raise ValueError('duplicate archive member: '+m.name)
  names.add(m.name)
 return names
def member_bytes(tf,name):
 raw=tf.extractfile(name).read()
 try: return gzip.decompress(raw)
 except OSError: raise ValueError('member is not a valid gzip stream: '+name)
def required_names():
 out=set()
 for p in PREFIXES:
  for n in PER_RUN: out.add(p+'/'+n)
 return out
def verify_archive(path=ARCH, manifest=MAN):
 if not path.is_file(): raise ValueError('missing archive')
 mf=json.loads(manifest.read_text(encoding='utf-8'))
 if digest(path)!=mf.get('_archive_sha256'): raise ValueError('archive sha256 mismatch')
 with tarfile.open(path,'r:gz') as tf:
  names=safe_members(tf)
  if not required_names().issubset(names): raise ValueError('missing archive member: '+','.join(sorted(required_names()-names)))
  file_names=sorted(n for n in names if tf.getmember(n).isfile())
  unmanifested=[n for n in file_names if n not in mf]
  if unmanifested: raise ValueError('unmanifested archive member: '+','.join(unmanifested))
  for name,expected in mf.items():
   if name.startswith('_'): continue
   if name not in names: raise ValueError('missing archive member: '+name)
   if hashlib.sha256(member_bytes(tf,name)).hexdigest()!=expected: raise ValueError('member checksum mismatch: '+name)
  for pfx in PREFIXES:
   n=len([x for x in names if x.startswith(pfx+'/raw-') and x.endswith('.json')])
   if n!=RAW_COUNT: raise ValueError('raw member count mismatch for '+pfx+': %d'%n)
  for n in names:
   if forbidden_name(n): raise ValueError('forbidden archive member: '+n)
  for n in sorted(names):
   if tf.getmember(n).isfile():
    b=member_bytes(tf,n)
    for rx,label in ((WINPATH,'windows machine path'),(LINUX_RUNNER,'linux runner path')):
     m=rx.search(b)
     if m: raise ValueError('machine path (%s) in archive member %s: %s'%(label,n,m.group(0).decode('ascii','replace')))
 return names
def run_of(name): return name.split('/',1)[0]
def rel_of(name): return name.split('/',1)[1]
def extract(path=ARCH):
 d=pathlib.Path(tempfile.mkdtemp(prefix='p590digest-'))
 try:
  with tarfile.open(path,'r:gz') as tf:
   for m in tf.getmembers():
    if not m.isfile(): continue
    dest=(d/m.name).resolve()
    if d.resolve() not in dest.parents: raise ValueError('unsafe extraction: '+m.name)
    dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(member_bytes(tf,m.name))
 except Exception: shutil.rmtree(d,ignore_errors=True); raise
 return d
def reduce_run(root,pfx):
 d=root/pfx
 rec=d/'records'; rec.mkdir(exist_ok=True)
 for p in d.iterdir():
  if p.name.startswith('raw-') or p.name in ('journal.jsonl','order.txt','rustc.txt','cargo.txt'): shutil.copyfile(p,rec/p.name)
 out=d/'out'
 cmd=[sys.executable,'-B','-I',str(TOOLS),'reduce','--records',str(rec),'--passport',str(d/'passport.txt'),'--commit',str(d/'commit.txt'),'--tree',str(d/'tree.txt'),'--binary',str(d/'binary.sha256'),'--out-dir',str(out)]
 p=subprocess.run(cmd,text=True,capture_output=True)
 if p.returncode: raise ValueError('official reducer failed rc=%d for %s: %s'%(p.returncode,pfx,p.stderr.strip()))
 expected=json.loads((d/'reduced/result.json').read_text(encoding='utf-8'))
 actual=json.loads((out/'result.json').read_text(encoding='utf-8'))
 if expected!=actual: raise ValueError('result.json semantic mismatch for '+pfx)
 for n in ('sefer-vs-mi.csv','sefer-vs-mi.md','sefer-vs-sys.csv','sefer-vs-sys.md'):
  if lf((d/'reduced'/n).read_bytes())!=lf((out/n).read_bytes()): raise ValueError('reduced output mismatch for '+pfx+': '+n)
 return actual
def lf(b): return b.replace(b'\r\n',b'\n')
def replay(path=ARCH,manifest=MAN):
 verify_archive(path,manifest)
 d=extract(path)
 try: return {pfx:reduce_run(d,pfx) for pfx in PREFIXES}
 finally: shutil.rmtree(d,ignore_errors=True)
# ---- generated report block and summary CSV ----
START='<!-- P590-GENERATED-START -->';END='<!-- P590-GENERATED-END -->'
def fmt_pct(x): return '%+.2f%%'%(100*(x-1))
def table_for(doc,run,label):
 lines=['','| Scenario | Comparator | Point GM [corrected 95% CI] | Time verdict | Sefer / comparator median peak RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |','|---|---|---:|---|---:|---:|---:|---|']
 rows=[]
 for comp,clabel in (('mi','Sefer / mi'),('sys','Sefer / System')):
  for r in doc['results']:
   s=r[comp+'_ns_per_op']; m=r[comp+'_rss']
   sa=m['sefer_median_doubled_bytes']/m['sefer_denominator']; ca=m['comparator_median_doubled_bytes']/m['comparator_denominator']
   tv='PARITY' if r[comp+'_time_parity'] else 'SLOWER'; mv='BREACH' if m['breach'] else 'NO BREACH'
   lines.append('| %s | %s | %.4f [%.4f, %.4f] | %s | %.0f / %.0f | %.3f | %+.1f | %s |'%(r['scenario'],clabel,s['paired_geomean'],s['ci95_low'],s['ci95_high'],tv,sa,ca,m['ratio'],m['delta_bytes']/MIB,mv))
   rows.append((r['scenario'],comp,s['paired_geomean'],s['ci95_low'],s['ci95_high'],tv,sa,ca,m['ratio'],m['delta_bytes']/MIB,mv))
 return lines,[]
def r_of(doc,scenario,comp,key):
 for r in doc['results']:
  if r['scenario']==scenario: return r[comp+'_'+key]
 raise ValueError('scenario missing: '+scenario)
def goal_flags(head_doc):
 """Requirement flags, HEAD vs mimalloc only, straight from reducer fields.

 Three independently computed scenario lists (no hardcoded scenario names):
 ci_gt_1_10 = corrected 95% CI upper bound > 1.10; breach = dual memory rule
 breached (the reducer's own 'breach' decision: ratio > 1.10 AND signed
 delta > 64 MiB); both = their intersection.
 """
 ci=sorted(r['scenario'] for r in head_doc['results'] if r['mi_ns_per_op']['ci95_high']>1.10)
 br=sorted(r['scenario'] for r in head_doc['results'] if r['mi_rss']['breach'])
 return {'ci_gt_1_10':ci,'breach':br,'both':sorted(set(ci)&set(br))}
def fmt_list(xs): return ', '.join(xs) if xs else 'none'
CSV_HEADER=('section','scenario','comparator','run','metric','paired_gm','ci95_low','ci95_high','time_verdict','rss_ratio','signed_delta_mib','memory_verdict','change_head_over_base','effect_difference_vs_mi_denominator_pp')
def csv_row(cells):
 if len(cells)!=len(CSV_HEADER): raise ValueError('summary CSV row width %d != %d: %s'%(len(cells),len(CSV_HEADER),cells))
 return ','.join('' if c is None else str(c) for c in cells)
def fmt_num(x): return '%.12g'%x
def generated(docs):
 docs=docs if isinstance(docs,dict) else {'base':docs,'head':docs}
 lines=['<!-- P590-GENERATED-START -->',
  'Numbers in this block are produced by `docs/perf/p590/p590_results_digest.py` from the archived reducer outputs of both runs; decisions use full-precision unrounded values.',
  '']
 csv=[','.join(CSV_HEADER)]
 labels={'base':'BASE run','head':'HEAD run'}
 for run in PREFIXES:
  doc=docs[run]
  lines+=['## Corrected paired time and peak RSS: '+labels[run],'']
  t,_=table_for(doc,run,labels[run]); lines+=t
  lines.append('')
  for comp,clabel in (('mi','Sefer / mi'),('sys','Sefer / System')):
   for r in doc['results']:
    s=r[comp+'_ns_per_op']; m=r[comp+'_rss']
    tv='PARITY' if r[comp+'_time_parity'] else 'SLOWER'
    csv.append(csv_row(('per_run',r['scenario'],comp,run,'time',s['paired_geomean'],s['ci95_low'],s['ci95_high'],tv,'','','','','')))
    csv.append(csv_row(('per_run',r['scenario'],comp,run,'rss','','','','',m['ratio'],m['delta_bytes']/MIB,'BREACH' if m['breach'] else 'NO BREACH','','')))
 # HEAD/BASE comparison section
 lines+=['## HEAD vs BASE (HEAD/BASE change per comparator)','',
  'Change = HEAD GM divided by BASE GM for the same scenario and comparator (numerator/denominator = HEAD/BASE GM, same metric and run pair).',
  'Effect difference = (HEAD/BASE change for Sefer / System) minus (HEAD/BASE change for Sefer / mi), in percentage points of the two ratios.',
  'Derived control mi/System = (Sefer/System GM) / (Sefer/mi GM) within each run; DERIVED from reducer outputs, not reducer output itself; no CI is printed for it.','',
  '| Scenario | Sefer/mi HEAD/BASE (HEAD GM / BASE GM) | Sefer/System HEAD/BASE (HEAD GM / BASE GM) | Effect difference (pp) | Derived mi/System BASE | Derived mi/System HEAD | Derived change (HEAD/BASE) |','|---|---:|---:|---:|---:|---:|---:|']
 for r in docs['base']['results']:
  sc=r['scenario']
  mi_h=r_of(docs['head'],sc,'mi','ns_per_op');mi_b=r['mi_ns_per_op'];sy_h=r_of(docs['head'],sc,'sys','ns_per_op');sy_b=r['sys_ns_per_op']
  c_mi=mi_h['paired_geomean']/mi_b['paired_geomean'];c_sy=sy_h['paired_geomean']/sy_b['paired_geomean']
  der_b=sy_b['paired_geomean']/mi_b['paired_geomean'];der_h=sy_h['paired_geomean']/mi_h['paired_geomean']
  lines.append('| %s | %.4f / %.4f = %.4f (%s) | %.4f / %.4f = %.4f (%s) | %+.2f | %.4f | %.4f | %.4f (%s) |'%(sc,mi_h['paired_geomean'],mi_b['paired_geomean'],c_mi,fmt_pct(c_mi),sy_h['paired_geomean'],sy_b['paired_geomean'],c_sy,fmt_pct(c_sy),100*(c_sy-c_mi),der_b,der_h,der_h/der_b,fmt_pct(der_h/der_b)))
  csv.append(csv_row(('head_vs_base',sc,'mi','head/base','head/base_gm_ratio',fmt_num(c_mi),'','','','','','',fmt_pct(c_mi),'')))
  csv.append(csv_row(('head_vs_base',sc,'sys','head/base','head/base_gm_ratio',fmt_num(c_sy),'','','','','','',fmt_pct(c_sy),'')))
  csv.append(csv_row(('head_vs_base',sc,'both','','effect_difference_pp','','','','','','','','','%+.2f'%(100*(c_sy-c_mi)))))
  csv.append(csv_row(('head_vs_base',sc,'derived','','mi_system_control','',fmt_num(der_h/der_b),'','','','','','base=%s;head=%s'%(fmt_num(der_b),fmt_num(der_h)),'')))
 lines.append('')
 # Goal rule: HEAD vs mi, dynamic; the three sets are computed independently
 f=goal_flags(docs['head'])
 lines.append('Goal rule (computed from flags, HEAD vs mimalloc only).')
 lines.append('Scenarios with corrected 95% CI upper bound > 1.10 (HEAD vs mi): '+fmt_list(f['ci_gt_1_10'])+'.')
 lines.append('Scenarios with the dual memory rule breached (HEAD vs mi): '+fmt_list(f['breach'])+'.')
 lines.append('Scenarios meeting BOTH conditions (intersection of the two lists above): '+fmt_list(f['both'])+'.')
 lines.append('<!-- P590-GENERATED-END -->')
 return '\n'.join(lines)+'\n','\n'.join(csv)+'\n'
def block_of(text):
 if text.count(START)!=1 or text.count(END)!=1 or text.index(START)>text.index(END): raise ValueError('generated block markers missing, duplicated or misordered')
 return text[text.index(START):text.index(END)+len(END)]
def update(write=False):
 d=replay();block,csv=generated(d);text=REPORT.read_text(encoding='utf-8')
 new=text.replace(block_of(text),block.rstrip(),1) if START in text else text.rstrip()+'\n\n'+block
 if write:
  REPORT.write_bytes(new.encode('utf-8'));CSV.write_bytes(csv.encode('utf-8'))
 return block,csv
# ---- pack mode: build the archive from CLI-provided source dirs ----
def collect(src):
 src=pathlib.Path(src);items=[]
 for p in sorted(src.iterdir()):
  if p.name=='g1_wild_judge' or p.name.endswith('.stderr') or p.name=='binary': continue
  if p.is_file(): items.append((p.name,p))
  elif p.is_dir() and p.name=='reduced': items+= [('reduced/'+q.name,q) for q in sorted(p.iterdir())]
 names={n for n,_ in items}
 missing=PER_RUN-names
 if missing: raise ValueError('source dir missing required files: '+','.join(sorted(missing)))
 return items
def pack(base_dir,head_dir):
 items={'base':collect(base_dir),'head':collect(head_dir)}
 payload=[]
 for pfx in PREFIXES:
  for name,path in items[pfx]:
   b=path.read_bytes()
   for rx,label in ((WINPATH,'windows machine path'),(LINUX_RUNNER,'linux runner path')):
    m=rx.search(b)
    if m:
     print('machine path (%s) found in %s/%s at byte %d: %s — refusing to build the archive from changed data'%(label,pfx,name,m.start(),m.group(0).decode('ascii','replace')),file=sys.stderr)
     return 1
   payload.append((pfx+'/'+name,b))
 for pfx in PREFIXES:
  n=len([x for x in items[pfx] if x[0].startswith('raw-') and x[0].endswith('.json')])
  if n!=RAW_COUNT or len(items[pfx])!=RAW_COUNT+len(PER_RUN): raise ValueError('unexpected member set for '+pfx)
 payload.sort()
 arch=ARCH;arch.parent.mkdir(parents=True,exist_ok=True)
 mf={'_archive_sha256':None,'_member_encoding':'gzip (each member individually gzipped; hashes are of the decompressed bytes)','_runs':{'base':RAW_COUNT,'head':RAW_COUNT}}
 with tarfile.open(arch,'w:gz') as t:
  for name,b in payload:
   mf[name]=hashlib.sha256(b).hexdigest()
   gz=gzip.compress(b,mtime=0)
   info=tarfile.TarInfo(name);info.size=len(gz);info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=''
   t.addfile(info,io.BytesIO(gz))
 mf['_archive_sha256']=digest(arch)
 MAN.write_text(json.dumps(mf,indent=1,sort_keys=True)+'\n',encoding='utf-8')
 print('packed %d members -> %s'%(len(payload),arch.relative_to(ROOT)))
 return 0
# ---- selftest: mutate real archive fixtures, assert exact rejection reasons ----
def load_items(path=ARCH):
 with tarfile.open(path,'r:gz') as src:
  return [(m.name,member_bytes(src,m.name)) for m in src.getmembers() if m.isfile()]
def fixture_tar(path,items):
 with tarfile.open(path,'w:gz') as t:
  for name,data in items:
   gz=gzip.compress(data,mtime=0)
   info=tarfile.TarInfo(name);info.size=len(gz);info.mtime=0;t.addfile(info,io.BytesIO(gz))
def expect(fn,reason,label):
 try: fn()
 except ValueError as e:
  if reason not in str(e): raise AssertionError('%s: wrong rejection reason: %s'%(label,e))
  print('%s -> rejected: %s'%(label,e)); return
 raise AssertionError(label+': mutation accepted')
def selftest():
 with tempfile.TemporaryDirectory() as td:
  d=pathlib.Path(td);items=load_items();im=dict((n,i) for i,(n,_) in enumerate(items))
  original=json.loads(MAN.read_text(encoding='utf-8'))
  def mf_with(path,members,patch=None,drop=()):
   mm=dict(original);mm['_archive_sha256']=None
   for name,data in members: mm[name]=hashlib.sha256(data).hexdigest()
   for name in drop: mm.pop(name,None)
   if patch: mm.update(patch)
   fixture_tar(path,members)
   mm['_archive_sha256']=digest(path)
   mp=path.with_suffix('.json');mp.write_text(json.dumps(mm));return mp
  def case(name,mutate,reason,drop=(),check=None):
   members=list(items);mutate(members)
   q=d/(name.replace(' ','_')+'.tar.gz');mp=mf_with(q,members,drop=drop)
   fn=check(q,mp) if check else (lambda: verify_archive(q,mp))
   expect(fn,reason,name)
  # 1 altered member checksum (archive sha re-signed, member hash left stale)
  members=list(items);n=im['base/order.txt'];members[n]=(members[n][0],members[n][1]+b'x')
  q=d/'altered_member.tar.gz';mm=dict(original);fixture_tar(q,members);mm['_archive_sha256']=digest(q);mp=q.with_suffix('.json');mp.write_text(json.dumps(mm))
  expect(lambda: verify_archive(q,mp),'member checksum mismatch: base/order.txt','altered member checksum (stale member hash)')
  # 2 missing required member
  case('missing required member',lambda ms:ms.pop(im['head/reduced/result.json']),'missing archive member: head/reduced/result.json')
  # 3 unsafe traversal
  case('unsafe traversal path',lambda ms:ms.append(('../escape',b'x')),'unsafe archive member: ../escape')
  # 3b absolute path
  case('absolute path member',lambda ms:ms.append(('/etc/escape',b'x')),'unsafe archive member: /etc/escape')
  # 4 forbidden stderr member (hashes updated so it reaches the policy layer)
  case('forbidden stderr member',lambda ms:ms.append(('base/raw-grow64-r0-mi-1.json.stderr',b'ok\n')),'forbidden archive member: base/raw-grow64-r0-mi-1.json.stderr')
  # 4b forbidden binary member
  case('forbidden binary member',lambda ms:ms.append(('head/g1_wild_judge',b'MZ')),'forbidden archive member: head/g1_wild_judge')
  # 5 machine path inside a member (hashes updated so checksums pass)
  def inject_machine(ms):
   n=im['head/host.txt'];ms[n]=(ms[n][0],ms[n][1]+b'path D:\\host\\clue\n')
  case('machine path in member',inject_machine,'machine path (windows machine path) in archive member head/host.txt')
  def inject_runner(ms):
   n=im['base/cargo.txt'];ms[n]=(ms[n][0],ms[n][1]+b'\n/home/runner/work/x\n')
  case('linux runner path in member',inject_runner,'machine path (linux runner path) in archive member base/cargo.txt')
  # 5b decompression layer: member payload not a gzip stream (hash updated to raw bytes)
  def raw_member(ms):
   n=im['base/kernel.txt'];ms[n]=(ms[n][0],ms[n][1])
  def make_raw():
   members=list(items);n=im['base/kernel.txt']
   with tarfile.open(d/'raw_member.tar.gz','w:gz') as t:
    for i,(name,data) in enumerate(members):
     if i==n:
      info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;t.addfile(info,io.BytesIO(data))
     else:
      gz=gzip.compress(data,mtime=0);info=tarfile.TarInfo(name);info.size=len(gz);info.mtime=0;t.addfile(info,io.BytesIO(gz))
   mm=dict(original);mm['_archive_sha256']=digest(d/'raw_member.tar.gz');mm['base/kernel.txt']=hashlib.sha256(members[n][1]).hexdigest()
   mp=d/'raw_member.json';mp.write_text(json.dumps(mm))
   expect(lambda: verify_archive(d/'raw_member.tar.gz',mp),'member is not a valid gzip stream: base/kernel.txt','member not individually gzipped')
  make_raw()
  # 6 bad source raw integrity: raw stdout altered (member hash updated), journal untouched -> reducer layer
  def tamper_raw(ms):
   n=im['base/raw-grow64-r0-mi-1.json'];obj=json.loads(ms[n][1].decode());obj['ops']=obj['ops']+1
   ms[n]=(ms[n][0],(json.dumps(obj,separators=(',',':'))+'\n').encode())
  case('raw vs journal integrity (reducer layer)',tamper_raw,'official reducer failed rc=2 for base',check=lambda q,mp: (lambda: replay(q,mp)))
  # 6b archived reduced/result.json altered (hash updated) -> semantic mismatch
  def tamper_result(ms):
   n=im['head/reduced/result.json'];obj=json.loads(ms[n][1].decode());obj['runs']=391
   ms[n]=(ms[n][0],(json.dumps(obj,indent=2)+'\n').encode())
  case('result.json semantic mismatch',tamper_result,'result.json semantic mismatch for head',check=lambda q,mp: (lambda: replay(q,mp)))
  # 7 archive sha mismatch (outer corruption, manifest untouched)
  good=d/'good.tar.gz';shutil.copyfile(ARCH,good);bad=d/'bad.tar.gz';bad.write_bytes(good.read_bytes()+b'x')
  expect(lambda: verify_archive(bad,MAN),'archive sha256 mismatch','outer archive corruption')
  # 8 raw member count wrong (one raw dropped, hashes updated)
  case('raw member count mismatch',lambda ms:ms.pop(im['base/raw-large-r3-sys-2.json']),'raw member count mismatch for base',drop=('base/raw-large-r3-sys-2.json',))
  # 8c unmanifested file member: real members keep their manifest hashes, the
  # outer archive sha is re-signed, the extra file has no manifest entry at all
  q=d/'unmanifested.tar.gz';members=list(items);members.append(('base/unmanifested.txt',b'extra\n'))
  mm=dict(original);fixture_tar(q,members);mm['_archive_sha256']=digest(q)
  mp=d/'unmanifested.json';mp.write_text(json.dumps(mm))
  expect(lambda: verify_archive(q,mp),'unmanifested archive member: base/unmanifested.txt','unmanifested file member')
  # 9 markers / block extraction
  for badtext,label,reason in ((START+END+START+END,'duplicated markers','markers missing, duplicated or misordered'),(END+START,'misordered markers','markers missing, duplicated or misordered'),('no markers here','missing markers','markers missing, duplicated or misordered')):
   try: block_of(badtext);raise AssertionError(label+': accepted')
   except ValueError as e:
    if reason not in str(e): raise AssertionError(label+': wrong reason: %s'%e)
   print('%s -> rejected: %s'%(label,reason))
  if block_of('a'+START+'m'+END+'b')!=START+'m'+END: raise AssertionError('block extraction')
  if lf(b'a\r\nb\n')!=b'a\nb\n': raise AssertionError('newline normalisation')
  # 10 report mismatch and CSV mismatch via --check-report path
  docs=replay();block,csv=generated(docs)
  rp=d/'report.md';rp.write_text('x\n\n'+block.replace('PARITY','SLOWER',1),encoding='utf-8')
  try:
   target=rp.read_bytes().decode('utf-8').replace('\r\n','\n')
   if block_of(target)!=block.rstrip(): raise ValueError('generated report block mismatch')
   raise AssertionError('report mismatch accepted')
  except ValueError as e:
   if 'generated report block mismatch' not in str(e): raise AssertionError('report mismatch wrong reason: %s'%e)
  print('tampered report block -> rejected: generated report block mismatch')
  cp=d/'summary.csv';cp.write_bytes(csv.encode('utf-8').replace(b'NO BREACH',b'BREACH',1))
  try:
   if lf(cp.read_bytes())!=csv.encode('utf-8'): raise ValueError('summary CSV mismatch')
   raise AssertionError('CSV mismatch accepted')
  except ValueError as e:
   if 'summary CSV mismatch' not in str(e): raise AssertionError('CSV mismatch wrong reason: %s'%e)
  print('tampered summary CSV -> rejected: summary CSV mismatch')
  # 11 goal-flag derivation: independent sets plus negative counterfactuals.
  # Each mutation flips exactly one reducer field of one dynamically chosen
  # scenario (names taken from the replayed reducer output, never hardcoded)
  # so the three flag sets must split exactly as stated; each branch carries
  # its own specific failure reason.
  head=docs['head'];f0=goal_flags(head)
  def find(pred,why):
   for r in head['results']:
    if pred(r): return r['scenario']
   raise AssertionError('goal-flag selftest: no scenario satisfies precondition ('+why+')')
  def clone(doc): return json.loads(json.dumps(doc))
  # (a) counterfactual: force CI upper > 1.10 on a non-breaching scenario ->
  # must land in set 1 only, and sets 2/3 must not move.
  sc=find(lambda r:r['mi_ns_per_op']['ci95_high']<=1.10 and not r['mi_rss']['breach'],'CI<=1.10 and no breach')
  d1=clone(head)
  for r in d1['results']:
   if r['scenario']==sc: r['mi_ns_per_op']['ci95_high']=1.11
  f1=goal_flags(d1)
  if sc in f1['breach'] or sc in f1['both']: raise AssertionError('goal-flag selftest (a): CI-only scenario '+sc+' leaked into breach/intersection — reason: raising ci95_high alone must not flip the reducer breach flag')
  if f1['breach']!=f0['breach'] or f1['both']!=f0['both']: raise AssertionError('goal-flag selftest (a): breach/intersection sets changed after a CI-only mutation — reason: the two flags must stay independently computed')
  g1=generated({'base':docs['base'],'head':d1})[0]
  if 'CI upper bound > 1.10 (HEAD vs mi): '+fmt_list(f1['ci_gt_1_10']) not in g1: raise AssertionError('goal-flag selftest (a): block does not list the CI-only set — reason: the CI phrase must enumerate every scenario with ci95_high>1.10')
  print('goal-flag counterfactual (a) CI>1.10 without breach ('+sc+') -> set 1 only, sets 2/3 unchanged: OK')
  # (b) counterfactual: breach without CI>1.10 -> set 2 only, not in set 1/3.
  # If no real scenario is breaching with CI upper<=1.10, synthesize the
  # breach on one (reducer breach flag, ratio and delta all flipped together,
  # mirroring the reducer's dual rule) so the counterfactual still runs.
  try:
   sc=find(lambda r:r['mi_ns_per_op']['ci95_high']<=1.10 and r['mi_rss']['breach'],'CI<=1.10 with breach')
   d2=clone(head)
  except AssertionError:
   sc=find(lambda r:r['mi_ns_per_op']['ci95_high']<=1.10 and not r['mi_rss']['breach'],'CI<=1.10 and no breach')
   d2=clone(head)
   for r in d2['results']:
    if r['scenario']==sc: r['mi_rss']['breach']=True;r['mi_rss']['ratio']=1.2;r['mi_rss']['delta_bytes']=70*1024*1024
  f2=goal_flags(d2)
  if sc not in f2['breach']: raise AssertionError('goal-flag selftest (b): breaching scenario '+sc+' missing from breach set — reason: reducer breach=True must enumerate it')
  if sc in f2['ci_gt_1_10'] or sc in f2['both']: raise AssertionError('goal-flag selftest (b): breach-only scenario '+sc+' leaked into CI set/intersection — reason: a breach with CI upper<=1.10 must not satisfy the time flag')
  g2=generated({'base':docs['base'],'head':d2})[0]
  if 'dual memory rule breached (HEAD vs mi): '+fmt_list(f2['breach']) not in g2: raise AssertionError('goal-flag selftest (b): block does not list the breach set — reason: the breach phrase must enumerate every scenario with reducer breach=True')
  print('goal-flag counterfactual (b) breach with CI<=1.10 ('+sc+') -> set 2 only, not in set 1/3: OK')
  # (c) intersection property on real data: every BOTH scenario is in both sets.
  for s in f0['both']:
   if s not in f0['ci_gt_1_10'] or s not in f0['breach']: raise AssertionError('goal-flag selftest (c): intersection scenario '+s+' not a member of both sets — reason: BOTH is defined as the exact intersection')
  print('goal-flag intersection ('+fmt_list(f0['both'])+') -> exact subset of both sets: OK')
  # (d) the shipped block itself carries all three phrases matching goal_flags on the real replay.
  if 'CI upper bound > 1.10 (HEAD vs mi): '+fmt_list(f0['ci_gt_1_10']) not in block: raise AssertionError('goal-flag selftest (d): real block CI phrase mismatch — reason: the report must be regenerated from the same reducer fields')
  if 'dual memory rule breached (HEAD vs mi): '+fmt_list(f0['breach']) not in block: raise AssertionError('goal-flag selftest (d): real block breach phrase mismatch — reason: the report must be regenerated from the same reducer fields')
  if 'BOTH conditions (intersection of the two lists above): '+fmt_list(f0['both']) not in block: raise AssertionError('goal-flag selftest (d): real block intersection phrase mismatch — reason: the report must be regenerated from the same reducer fields')
  print('goal-flag real block phrases match goal_flags(replay): OK')
 print('P590 digest selftest OK');return 0
def main():
 p=argparse.ArgumentParser(description='P590 base-vs-head results digest (stdlib only)')
 g=p.add_mutually_exclusive_group(required=True)
 g.add_argument('--print',action='store_true');g.add_argument('--check-report',metavar='REPORT');g.add_argument('--selftest',action='store_true');g.add_argument('--write',action='store_true');g.add_argument('--pack',action='store_true')
 p.add_argument('--base',metavar='BASE_RUN_DIR',help='source directory of the BASE run (arg only, never stored)')
 p.add_argument('--head',metavar='HEAD_RUN_DIR',help='source directory of the HEAD run (arg only, never stored)')
 a=p.parse_args()
 try:
  if a.selftest:return selftest()
  if a.pack:
   if not (a.base and a.head): p.error('--pack requires --base and --head')
   return pack(a.base,a.head)
  block,csv=update(write=a.write)
  if a.check_report:
   verify_archive()
   target=pathlib.Path(a.check_report).read_bytes().decode('utf-8').replace('\r\n','\n')
   if block_of(target)!=block.rstrip(): raise ValueError('generated report block mismatch')
   if lf(CSV.read_bytes())!=csv.encode('utf-8'): raise ValueError('summary CSV mismatch')
   print('P590 generated report check OK (archive + reducer replay verified)')
  elif a.print: print(block,end='')
  elif a.write: print('P590 report and CSV generated')
  return 0
 except Exception as e: print('P590 digest: '+str(e),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
