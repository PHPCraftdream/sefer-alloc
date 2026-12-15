#!/usr/bin/env python3
"""Verify and reproduce the archived P583 reduction using the stdlib only."""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tarfile, tempfile
WINPATH=re.compile(rb'(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')
ROOT=pathlib.Path(__file__).resolve().parents[3]
ARCH=ROOT/'docs/perf/p583/results/p583-49570536264.tar.gz'
MAN=ROOT/'docs/perf/p583/results/manifest.sha256.json'
TOOLS=ROOT/'docs/perf/p583/p583_slot_tools.py'
REPORT=ROOT/'docs/perf/P583_STANDING_VS_SYSTEM_RESULTS.md'
CSV=ROOT/'docs/perf/P583_STANDING_VS_SYSTEM_RESULTS_summary.csv'
REQUIRED={'journal.jsonl','order.txt','passport.txt','host.txt','kernel.txt','lscpu.txt','thp.txt','libc.txt','mimalloc-version.txt','rustc.txt','cargo.txt','commit.txt','tree.txt','status.txt','binary.sha256','cargo-lock.sha256','reduced/result.json','reduced/sefer-vs-mi.csv','reduced/sefer-vs-mi.md','reduced/sefer-vs-sys.csv','reduced/sefer-vs-sys.md'}

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def safe_members(tf):
 names=set()
 for m in tf.getmembers():
  p=pathlib.PurePosixPath(m.name)
  if p.is_absolute() or '..' in p.parts or '\\' in m.name or not (m.isfile() or m.isdir()): raise ValueError('unsafe archive member: '+m.name)
  if m.name in names: raise ValueError('duplicate archive member: '+m.name)
  names.add(m.name)
 return names
def verify_archive(path=ARCH, manifest=MAN):
 if not path.is_file(): raise ValueError('missing archive')
 mf=json.loads(manifest.read_text(encoding='utf-8'))
 if digest(path)!=mf.get('_archive_sha256'): raise ValueError('archive sha256 mismatch')
 with tarfile.open(path,'r:gz') as tf:
  names=safe_members(tf)
  if not REQUIRED.issubset(names): raise ValueError('missing archive member: '+','.join(sorted(REQUIRED-names)))
  for name,expected in mf.items():
   if name.startswith('_'): continue
   f=tf.extractfile(name)
   if f is None or hashlib.sha256(f.read()).hexdigest()!=expected: raise ValueError('member checksum mismatch: '+name)
  if len([n for n in names if n.startswith('raw-') and n.endswith('.json')])!=392: raise ValueError('raw member count mismatch')
  if any('stderr' in n or pathlib.PurePosixPath(n).name=='g1_wild_judge' for n in names): raise ValueError('forbidden archive member')
  for n in names:
   if tf.getmember(n).isfile():
    b=tf.extractfile(n).read()
    if WINPATH.search(b) or b'/home/runner/work/' in b: raise ValueError('machine path in archive member '+n)
 return names
def reduce_archive():
 verify_archive()
 with tempfile.TemporaryDirectory() as td:
  d=pathlib.Path(td)
  with tarfile.open(ARCH,'r:gz') as tf:
   for m in tf.getmembers():
    dest=(d/m.name).resolve()
    if d.resolve() not in dest.parents and dest!=d.resolve(): raise ValueError('unsafe extraction')
    if m.isfile():
     dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(tf.extractfile(m).read())
  rec=d/'records';rec.mkdir()
  for p in d.iterdir():
   if p.name.startswith('raw-') or p.name in ('journal.jsonl','order.txt','rustc.txt','cargo.txt'): shutil.copyfile(p,rec/p.name)
  out=d/'out'
  cmd=[sys.executable,'-B','-I',str(TOOLS),'reduce','--records',str(rec),'--passport',str(d/'passport.txt'),'--commit',str(d/'commit.txt'),'--tree',str(d/'tree.txt'),'--binary',str(d/'binary.sha256'),'--out-dir',str(out)]
  p=subprocess.run(cmd,text=True,capture_output=True)
  if p.returncode: raise ValueError('official reducer failed rc=%d: %s'%(p.returncode,p.stderr))
  expected=json.loads((d/'reduced/result.json').read_text())
  actual=json.loads((out/'result.json').read_text())
  if expected!=actual: raise ValueError('result.json semantic mismatch')
  for n in ('sefer-vs-mi.csv','sefer-vs-mi.md','sefer-vs-sys.csv','sefer-vs-sys.md'):
   if lf((d/'reduced'/n).read_bytes())!=lf((out/n).read_bytes()): raise ValueError('reduced output mismatch '+n)
  return actual

def generated(doc):
 rows=doc['results']; lines=['<!-- P583-GENERATED-START -->']; csv=['scenario,comparator,paired_gm,ci95_low,ci95_high,time_verdict,sefer_rss_median_bytes,comparator_rss_median_bytes,rss_ratio,signed_delta_mib,memory_verdict']
 for comp,label in (('mi','Sefer / mi'),('sys','Sefer / System')):
  lines+=['### '+label,'','| Scenario | Point GM [corrected 95% CI] | Time verdict | Sefer / comparator median peak RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |','|---|---:|---|---:|---:|---:|---|']
  for r in rows:
   s=r[comp+'_ns_per_op'];m=r[comp+'_rss'];sa=m['sefer_median_doubled_bytes']/m['sefer_denominator'];ca=m['comparator_median_doubled_bytes']/m['comparator_denominator'];delta=m['delta_bytes']/1048576;tv='PARITY' if r[comp+'_time_parity'] else 'SLOWER';mv='BREACH' if m['breach'] else 'NO BREACH'
   lines.append('| %s | %.4f [%.4f, %.4f] | %s | %.0f / %.0f | %.3f | %+.1f | %s |'%(r['scenario'],s['paired_geomean'],s['ci95_low'],s['ci95_high'],tv,sa,ca,m['ratio'],delta,mv))
   csv.append('%s,%s,%.12g,%.12g,%.12g,%s,%.0f,%.0f,%.12g,%.12g,%s'%(r['scenario'],comp,s['paired_geomean'],s['ci95_low'],s['ci95_high'],tv,sa,ca,m['ratio'],delta,mv))
  lines.append('')
 lines+=['<!-- P583-GENERATED-END -->'];return '\n'.join(lines)+'\n','\n'.join(csv)+'\n'
START='<!-- P583-GENERATED-START -->';END='<!-- P583-GENERATED-END -->'
def lf(b): return b.replace(b'\r\n',b'\n')
def block_of(text):
 if text.count(START)!=1 or text.count(END)!=1 or text.index(START)>text.index(END): raise ValueError('generated block markers missing, duplicated or misordered')
 return text[text.index(START):text.index(END)+len(END)]
def update(write=False):
 d=reduce_archive();block,csv=generated(d);text=REPORT.read_text(encoding='utf-8')
 new=text.replace(block_of(text),block.rstrip(),1) if START in text else text.rstrip()+'\n\n'+block
 if write:
  REPORT.write_bytes(new.encode('utf-8'));CSV.write_bytes(csv.encode('utf-8'))
 return block,csv

def selftest():
 with tempfile.TemporaryDirectory() as td:
  d=pathlib.Path(td);good=d/'good.tar.gz';shutil.copyfile(ARCH,good);verify_archive(good,MAN)
  bad=d/'bad.tar.gz';bad.write_bytes(good.read_bytes()+b'x')
  try: verify_archive(bad,MAN); raise AssertionError('corruption accepted')
  except (ValueError,tarfile.TarError): pass
  # Re-hash mutated fixtures so the member and missing-member checks reach validation.
  original=json.loads(MAN.read_text(encoding='utf-8'))
  with tarfile.open(ARCH,'r:gz') as source:
   items=[(m.name,source.extractfile(m).read()) for m in source.getmembers() if m.isfile()]
  def fixture_tar(path, omit=None, corrupt=None):
   with tarfile.open(path,'w:gz') as t:
    for name,data in items:
     if name==omit: continue
     if name==corrupt: data=data+b'corrupt'
     info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;t.addfile(info,__import__('io').BytesIO(data))
  for case,omit,corrupt in (("member",None,'order.txt'),("missing",'order.txt',None)):
   q=d/(case+'.tar.gz');fixture_tar(q,omit,corrupt);mm=dict(original);mm['_archive_sha256']=digest(q);mf=d/(case+'.json');mf.write_text(json.dumps(mm))
   try: verify_archive(q,mf);raise AssertionError(case+' archive accepted')
   except ValueError as e:
    expected='checksum mismatch' if case=='member' else 'missing archive member'
    if expected not in str(e):raise
  # Unsafe paths are rejected before extraction regardless of their checksums.
  unsafe=d/'unsafe.tar.gz'
  with tarfile.open(unsafe,'w:gz') as t:
   info=tarfile.TarInfo('../escape');info.size=1;t.addfile(info,__import__('io').BytesIO(b'x'))
  try:
   with tarfile.open(unsafe) as t:safe_members(t)
   raise AssertionError('unsafe path accepted')
  except ValueError: pass
 for bad in ('x',START+END+START+END,END+START):
  try: block_of(bad); raise AssertionError('bad markers accepted')
  except ValueError: pass
 if block_of('a'+START+'m'+END+'b')!=START+'m'+END: raise AssertionError('block extraction')
 if lf(b'a\r\nb\n')!=b'a\nb\n': raise AssertionError('newline normalisation')
 print('P583 digest selftest OK');return 0

def main():
 p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--print',action='store_true');g.add_argument('--check-report');g.add_argument('--selftest',action='store_true');g.add_argument('--write',action='store_true');a=p.parse_args()
 try:
  if a.selftest:return selftest()
  block,csv=update(write=a.write)
  if a.check_report:
   target=pathlib.Path(a.check_report).read_bytes().decode('utf-8').replace('\r\n','\n')
   if block_of(target)!=block.rstrip(): raise ValueError('generated report block mismatch')
   if lf(CSV.read_bytes())!=csv.encode('utf-8'): raise ValueError('summary CSV mismatch')
   print('P583 generated report check OK')
  elif a.print: print(block,end='')
  elif a.write: print('P583 report and CSV generated')
  return 0
 except Exception as e: print('P583 digest: '+str(e),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
