#!/usr/bin/env python3
"""P583 strict standard-library journal reducer and synthetic CLI selftest."""
import argparse, json, math, re, statistics, subprocess, sys, tempfile
from pathlib import Path
SCENARIOS=("grow64","grow1k","growmix","regrow","large","wild","phase")
COMPS=("mi","sys")
ARMS={"mi":("sefer","mi","mi","sefer"),"sys":("sefer","sys","sys","sefer")}
MIB=1024*1024
FORBIDDEN_ROOT_KEYS=set("free_window_ns free_order_fold flush_ablation free_interval_counters window_split order_id_digest replay_ns p428_free_only p428_free_only_ns p428_window p428_oracle p428_diagnostic_only p429_diag p429_activation p429_windows p448_no_flush p448_oracle p448_diagnostic_only p496_route p496_diagnostic_only p455_phase_accounting p455_touch_diag p455_diagnostic_only p422_idle_release idle_protocol idle_diag idle_treatment idle_attempted_counter_delta idle_tagged_events idle_confirmed idle_failed_unknown idle_events_dense_phase idle_confirmed_dense_phase idle_events_single_op_window idle_confirmed_single_op_window idle_events_after_checkpoint3 idle_confirmed_after_checkpoint3 idle_large_events idle_mapping_lengths idle_release_usable idle_release_usable_whole_run_total idle_release_usable_single_op_window idle_release_usable_single_op_window_total fifo_admission_events lazy_decay_events trim_events unspecified_events adaptive_slot_caveat interval_zero_conflicts_delta tail_phase_minflt tail_census tail_rollup tail_host_thp phase_deltas carve_first_diag carve_first_counters carve_first_attempts carve_first_issues carve_first_blocks_before_first_discovery carve_first_rescue_fallbacks carve_first_rollbacks carve_first_config_conflicts realloc_diag realloc_calls realloc_inplace realloc_move_bytes realloc_move_dest_small realloc_move_dest_large_realloc_move realloc_move_dest_large_alloc realloc_move_origin_realloc_move realloc_move_origin_alloc realloc_advice_attempts realloc_advice_applicable realloc_wall_ns realloc_counter_scope realloc_instrumentation p435_diag p435_diagnostic_only diagnostic route_outcome free_only_ns flush_run sampling_detail counter_oracle slow_path_diag slow_find_segment_calls slow_cursor_hits slow_cursor_misses slow_cursor_hit_alloc_completed slow_cursor_hit_refill_completed slow_cursor_hit_followed_by_discovery slow_cursor_miss_then_discovery_scalar slow_cursor_miss_then_discovery_magazine slow_cursor_miss_short_refill slow_cursor_miss_scalar_error_propagated slow_no_cursor_then_discovery_scalar slow_no_cursor_then_discovery_magazine lane_second_chance tier1_hits tier1_misses canonical_calls canonical_memo_misses canonical_own_cache_misses hash_find_fallback hash_find_bank_probe bank_find_calls bank_find_hits bank_chance refill_events discovery_scans flush_canonical_calls flush_memo_misses flush_own_cache_misses flush_bank_probe_calls flush_bank_probe_hits flush_hash_find_bank_probe flush_hash_find_fallback canonical_bank_diag_scope refill_discovery_scope p222_seg_reserved_delta p222_seg_released_delta p222_reuse_delta p222_pool_after_partial_shrink p222_post_shrink_rss_kib p222_pool_req p222_pool_res p222_adaptive_ceiling_req p222_adaptive_ceiling_resolved p222_seg_reserved p222_seg_released fresh_advice_telemetry auto_telemetry segmodel thp_config carve_first_counter_scope carve_first_instrumentation p381_large_cache_hits_pre p381_large_cache_hits_delta sefer_large_cache_used_pre sefer_large_cache_used_post sefer_large_cache_used_delta small_payload_decommit_wrapper_attempts_delta wall_ns prof run_seg_reserved_delta run_seg_released_delta large_cache_config thp_advised_bytes_delta".split())
# Root keys of a clean production record: the 29 keys of the P470 run plus the always-on compact_prefix object (P504). Never denylisted.
CLEAN_ROOT_KEYS=set("scenario arm seed scale ops ns_per_op ns_per_op_raw peak_rss end_rss checksum smaps_errors sampling_ns pool_req pool_res thp_req thp_res thp_hinted thp_req_applies anon_huge_peak anon_huge_end realloc_counters slow_path_counters binary_mode carve_first_requested carve_first_resolved carve_first_readback_scope user_ms kernel_ms faults compact_prefix".split())
class Invalid(Exception): pass
class Parser(argparse.ArgumentParser):
 def error(self,msg): self.print_usage(sys.stderr); self.exit(64,f"{self.prog}: error: {msg}\n")
def need(ok,msg):
 if not ok: raise Invalid(msg)
def object_pairs(pairs):
 d={}
 for k,v in pairs:
  if k in d: raise Invalid(f"duplicate JSON key: {k}")
  d[k]=v
 return d
def load(s):
 def bad_constant(x): raise ValueError(f"non-finite JSON constant: {x}")
 try:return json.loads(s,object_pairs_hook=object_pairs,parse_constant=bad_constant)
 except (json.JSONDecodeError,UnicodeError,ValueError) as e: raise Invalid(f"invalid JSON: {e}")
def clean(v):
 if isinstance(v,dict):
  for k,x in v.items(): clean(x)
 elif isinstance(v,list):
  for x in v: clean(x)
 elif isinstance(v,float): need(math.isfinite(v),"non-finite JSON number")
 elif isinstance(v,str): need(not re.search(r"P(?:428|429|435|448|470|496)|diagnostic|free_only_ns|route_outcome",v,re.I),"diagnostic marker string")
def positive(v): return type(v) in (int,float) and math.isfinite(v) and v>0
def validate(r,scenario,arm,rd,comp,pos):
 need(type(r) is dict,"record must be object"); need(not(set(r)&FORBIDDEN_ROOT_KEYS),"forbidden diagnostic root key");clean(r)
 need(r.get("scenario")==scenario and r.get("arm")==arm,"arm/scenario order mismatch")
 need(type(r.get("round")) is int and r["round"]==rd and r.get("block")==comp and type(r.get("position")) is int and r["position"]==pos,"journal order mismatch")
 need(type(r.get("seed")) is int and r["seed"]==1,"seed mismatch"); need(type(r.get("scale")) in (int,float) and not isinstance(r["scale"],bool) and r["scale"]==1,"scale mismatch")
 need(type(r.get("ops")) is int and r["ops"]>0,"invalid ops")
 for k in ("ns_per_op","ns_per_op_raw"):need(positive(r.get(k)),f"invalid {k}")
 need(type(r.get("peak_rss")) is int and r["peak_rss"]>0,"peak_rss must be positive integer")
 need(type(r.get("smaps_errors")) is int and r["smaps_errors"]==0,"smaps_errors must be zero")
 need(type(r.get("checksum")) is int,"checksum must be integer")
 return r
def median(xs):
 x=sorted(xs);n=len(x);return (x[n//2],1) if n%2 else (x[n//2-1]+x[n//2],2)
def memory(a,b):
 an,ad=median(a);bn,bd=median(b); ratio=10*an*bd>11*bn*ad; delta=an*bd-bn*ad>64*MIB*ad*bd
 return {"sefer_median_doubled_bytes":an,"sefer_denominator":ad,"comparator_median_doubled_bytes":bn,"comparator_denominator":bd,"ratio":an*bd/(bn*ad),"delta_bytes":(an*bd-bn*ad)/(ad*bd),"breach":ratio and delta}
def stats(a,b):
 ratios=[(sum(a[i])/len(a[i]))/(sum(b[i])/len(b[i])) for i in range(7)];logs=list(map(math.log,ratios));m=statistics.mean(logs);h=2.447*statistics.stdev(logs)/math.sqrt(7)
 return {"paired_ratios":ratios,"paired_geomean":math.exp(m),"ci95_low":math.exp(m-h),"ci95_high":math.exp(m+h),"median_paired_ratio":statistics.median(ratios)}
def provenance(args):
 p=Path(args.passport).read_text(encoding="utf-8")
 values={}; required=("tree_clean","seed","scale","features","rustc","cargo","lscpu","kernel","thp","libc","mimalloc")
 for line in p.splitlines():
  need("=" in line and line.count("=")>=1,"malformed passport line")
  k,v=line.split("=",1);need(k not in values,f"duplicate passport key: {k}");values[k]=v
 need(tuple(values)==required and all(values[k].strip() and "\\n" not in values[k] and "\\r" not in values[k] for k in required),"incomplete/extra/empty passport values")
 status=Path(args.passport).with_name("status.txt")
 need(status.is_file() and status.read_text(encoding="utf-8")=="","dirty/missing status evidence")
 need(values["tree_clean"]=="true" and values["seed"]=="1" and values["scale"]=="1" and values["features"]=="production","passport protocol mismatch")
 need(re.search(r"[0-9]+\.[0-9]+",values["mimalloc"]),"missing mimalloc version")
 root=Path(args.records)
 for name in ("rustc.txt","cargo.txt"):
  need((root/name).is_file() and (root/name).stat().st_size>0,f"missing/empty {name}")
 c=Path(args.commit).read_text(encoding="ascii").strip();t=Path(args.tree).read_text(encoding="ascii").strip();b=Path(args.binary).read_text(encoding="ascii")
 need(re.fullmatch("[0-9a-f]{40}",c) and re.fullmatch("[0-9a-f]{40}",t),"invalid commit/tree")
 m=re.fullmatch(r"([0-9a-f]{64})  (\S+)\n?",b);need(m,"invalid binary sha256 format");return c,t,m.group(1)
def reduce(args):
 commit,tree,bhash=provenance(args);d=Path(args.records)
 lines=(d/"journal.jsonl").read_text().splitlines();order=(d/"order.txt").read_text().splitlines()
 need(len(lines)==len(order)==392,"expected 392 records and order rows")
 rows=[]
 for i,s in enumerate(lines):
  fields=order[i].split("\t")
  scenario=SCENARIOS[i//56];rd=(i%56)//8;block_index=(i%8)//4;comp=(('mi','sys') if rd%2==0 else ('sys','mi'))[block_index];pos=(i%4)+1;arm=ARMS[comp][pos-1]
  need(fields==[comp,str(rd),str(pos),arm],f"expected block order at {scenario} round {rd}: {comp} position {pos} {arm}")
  r=load(s)
  need(type(r) is dict,"journal record must be object")
  need(len(fields)==4 and [r.get("block"),str(r.get("round")),str(r.get("position")),r.get("arm")] == fields,"order.txt mismatch")
  rawpath=d/f"raw-{scenario}-r{rd}-{comp}-{pos}.json"
  try: rawtext=rawpath.read_text(encoding="utf-8")
  except OSError as e: raise Invalid(f"missing raw stdout {rawpath.name}: {e}")
  need(rawtext.endswith("\n") and rawtext.count("\n")==1, f"raw stdout must be exactly one JSON line: {rawpath.name}")
  raw=load(rawtext)
  need(type(raw) is dict and r==dict(raw,round=rd,block=comp,position=pos),f"journal/raw mismatch at record {i+1}")
  rows.append(r)
 result=[];i=0
 for scenario in SCENARIOS:
  sr=[]
  for rd in range(7):
   comps=("mi","sys") if rd%2==0 else ("sys","mi")
   for comp in comps:
    block=[]
    for pos,arm in enumerate(ARMS[comp],1):
     r=validate(rows[i],scenario,arm,rd,comp,pos);i+=1;block.append(r);sr.append(r)
    need(len({x["ops"] for x in block})==1 and len({x["checksum"] for x in block})==1,"ops/checksum disagreement")
  need(len({x["ops"] for x in sr})==len({x["checksum"] for x in sr})==1,"scenario ops/checksum disagreement")
  out={"scenario":scenario}
  for comp in COMPS:
   a=[x for x in sr if x["arm"]=="sefer" and x["block"]==comp];b=[x for x in sr if x["arm"]==comp];need(len(a)==len(b)==14,"arm cardinality")
   for metric in ("ns_per_op","ns_per_op_raw"):
    ar=[[x[metric] for x in a if x["round"]==rd] for rd in range(7)];br=[[x[metric] for x in b if x["round"]==rd] for rd in range(7)]
    st=stats(ar,br);st.update(sefer_min=min(x[metric] for x in a),comparator_min=min(x[metric] for x in b),headline_min_ratio=min(x[metric] for x in a)/min(x[metric] for x in b));out[comp+"_"+metric]=st
   out[comp+"_rss"]=memory([x["peak_rss"] for x in a],[x["peak_rss"] for x in b]);out[comp+"_time_parity"]=out[comp+"_ns_per_op"]["ci95_high"]<=1.10
  result.append(out)
 need(i==392,"trailing data")
 doc={"protocol":"P583","commit":commit,"tree":tree,"binary_sha256":bhash,"runs":392,"results":result};od=Path(args.out_dir);od.mkdir(parents=True,exist_ok=True);(od/"result.json").write_text(json.dumps(doc,allow_nan=False,indent=2)+"\n")
 for comp in COMPS:
  md=[f"# P583 Sefer vs {comp}","","Historical `ns_per_op_raw` values are reported only for P288 compatibility; all decisions use corrected `ns_per_op`.","","| Scenario | corrected min ratio | corrected paired GM [95% CI] | raw min ratio (P288 only) | raw paired GM [95% CI] (P288 only) | RSS ratio | RSS delta bytes | RSS delta MiB | corrected parity | RSS breach |","|---|---:|---:|---:|---:|---:|---:|---:|---|---|"];csv=["scenario,corrected_min_ratio,corrected_paired_gm,corrected_ci95_low,corrected_ci95_high,raw_min_ratio_p288,raw_paired_gm_p288,raw_ci95_low_p288,raw_ci95_high_p288,rss_ratio,rss_delta_bytes,rss_delta_mib,corrected_time_parity,rss_breach"]
  for x in result:
   s=x[comp+"_ns_per_op"];raw=x[comp+"_ns_per_op_raw"];m=x[comp+"_rss"];delta_mib=m["delta_bytes"]/MIB
   csv.append(",".join(map(str,(x["scenario"],s["headline_min_ratio"],s["paired_geomean"],s["ci95_low"],s["ci95_high"],raw["headline_min_ratio"],raw["paired_geomean"],raw["ci95_low"],raw["ci95_high"],m["ratio"],m["delta_bytes"],delta_mib,x[comp+"_time_parity"],m["breach"]))))
   md.append(f"| {x['scenario']} | {s['headline_min_ratio']:.6f} | {s['paired_geomean']:.6f} [{s['ci95_low']:.6f}, {s['ci95_high']:.6f}] | {raw['headline_min_ratio']:.6f} | {raw['paired_geomean']:.6f} [{raw['ci95_low']:.6f}, {raw['ci95_high']:.6f}] | {m['ratio']:.6f} | {m['delta_bytes']:.1f} | {delta_mib:.3f} | {x[comp+'_time_parity']} | {m['breach']} |")
  (od/f"sefer-vs-{comp}.md").write_text("\n".join(md)+"\n");(od/f"sefer-vs-{comp}.csv").write_text("\n".join(csv)+"\n")
 print(json.dumps(doc,allow_nan=False,separators=(",",":")));return 0
def fixture(root):
 d=root/"records";d.mkdir();(root/"status.txt").write_text("");(root/"passport").write_text("tree_clean=true\nseed=1\nscale=1\nfeatures=production\nrustc=rustc 1\ncargo=cargo 1\nlscpu=CPU model\nkernel=Linux test\nthp=[madvise]\nlibc=glibc 2.35\nmimalloc=2.1.2\n");(root/"commit.txt").write_text("a"*40);(root/"tree.txt").write_text("b"*40);(root/"binary.sha256").write_text("c"*64+"  binary.sha256\n");(d/"rustc.txt").write_text("rustc stable\n");(d/"cargo.txt").write_text("cargo 1\n")
 rows=[];order=[]
 for sc in SCENARIOS:
  for rd in range(7):
   for comp in (("mi","sys") if rd%2==0 else ("sys","mi")):
    for pos,arm in enumerate(ARMS[comp],1):
     if arm=="sefer": val=10+rd
     elif arm=="mi": val=(5 if rd<3 else 20) if sc in ("grow64","regrow","wild") else (10+rd)/1.05
     else: val=(5 if rd<3 else 20) if sc in ("grow64","regrow","wild") else (10+rd)/1.05
     if comp=="sys" and arm in ("mi","sys") and sc not in ("grow64","regrow","wild"): val*=2
     if comp=="sys" and arm=="sefer": val*=2
     r={"scenario":sc,"arm":arm,"round":rd,"block":comp,"position":pos,"seed":1,"scale":1,"ops":1000,"ns_per_op":val,"ns_per_op_raw":val+.1,"peak_rss":100*MIB+(arm!="sefer"),"smaps_errors":0,"checksum":7,"realloc_counters":{"realloc_calls":None},"slow_path_counters":{"slow_cursor_hits":None},"carve_first_requested":None,"carve_first_resolved":None,"carve_first_readback_scope":"not_applicable_binary_or_arm","end_rss":214949888,"sampling_ns":4133547,"pool_req":1024,"pool_res":0,"thp_req":None,"thp_res":None,"thp_hinted":0,"thp_req_applies":False,"anon_huge_peak":1220542464,"anon_huge_end":201326592,"binary_mode":"feature_off","user_ms":370,"kernel_ms":140,"faults":36230,"compact_prefix":{"binary_mode":"compact-off","feature_enabled":False,"effective_compact":False,"payload_start_bytes":270336,"expected_payload_start_bytes":270336,"state_byte_region_bytes":262144,"thp":{"after_segments":None,"hinted_small_segments":None,"applies":False}}};rows.append(r);order.append(f"{comp}\t{rd}\t{pos}\t{arm}\n");raw={k:v for k,v in r.items() if k not in ("round","block","position")};(d/f"raw-{sc}-r{rd}-{comp}-{pos}.json").write_text(json.dumps(raw,separators=(",",":"))+"\n")
 (d/"journal.jsonl").write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in rows));(d/"order.txt").write_text("".join(order));return d

def selftest():
 need(not(FORBIDDEN_ROOT_KEYS&CLEAN_ROOT_KEYS),"denylist overlaps the clean record key set")
 with tempfile.TemporaryDirectory() as td:
  slot=Path(__file__).with_name("p583_slot.yml").read_text(encoding="utf-8")
  mandatory=("tree_clean","seed","scale","features","rustc","cargo","lscpu","kernel","thp","libc","mimalloc")
  for key in mandatory: need(re.search(r"echo [^\n]*\b"+key+r"=",slot) is not None, f"slot passport omits {key}=")
  for artifact in ("journal.jsonl","order.txt","raw-","status.txt","rustc.txt","cargo.txt","commit.txt","tree.txt","binary.sha256"):
   need(artifact in slot and artifact in Path(__file__).read_text(encoding="utf-8"),f"slot/reducer artifact mismatch: {artifact}")
  need("workflow_dispatch:" in slot and re.search(r"inputs:\s*\n\s+runner:\s*\n(?:[^\n]*\n)*?\s+default: ubuntu-latest",slot) is not None and "runs-on: ${{ inputs.runner }}" in slot and "--features production" in slot and slot.count("cargo build --release --example g1_wild_judge --features production")==1,"slot runner/build protocol")
  need(re.search(r"status=\$\(git status --porcelain\).*?test -z \"\$status\".*?commit=\$\(git rev-parse HEAD\).*?tree=\$\(git rev-parse 'HEAD\^\{tree\}'\).*?mkdir -p target/p583.*?: > target/p583/status.txt",slot,re.S) is not None and "mktemp" not in slot and "status_file" not in slot,"status must be captured and validated before output creation")
  sequence=("status.txt","commit.txt","tree.txt","rustc.txt","cargo.txt","lscpu.txt","kernel.txt","thp.txt","libc.txt","mimalloc-version.txt","binary.sha256","passport.txt","journal.jsonl","order.txt","raw-${scenario}-r${round}-${comparator}-${index}.json","p583_slot_tools.py")
  offsets=[slot.find(x) for x in sequence];need(all(i>=0 for i in offsets) and offsets==sorted(offsets),"slot artifact path/order sequence")
  need('status.txt' in slot and ': > target/p583/status.txt' in slot and 'commit.txt' in slot and 'tree.txt' in slot and 'binary.sha256' in slot and 'journal.jsonl' in slot and 'order.txt' in slot and 'raw-${scenario}-r${round}-${comparator}-${index}.json' in slot,"slot artifact path/order contract")
  need('"--commit",str(root/"commit.txt")' in Path(__file__).read_text(encoding="utf-8") and '"--tree",str(root/"tree.txt")' in Path(__file__).read_text(encoding="utf-8") and '"--binary",str(root/"binary.sha256")' in Path(__file__).read_text(encoding="utf-8"),"selftest provenance artifact paths")
  need("WJ_" in slot and "G1_" in slot,"slot environment guard missing")
  root=Path(td);d=fixture(root);need((root/"status.txt").is_file() and (root/"status.txt").read_text(encoding="utf-8")=="","selftest empty status representation");out=root/"out";base=[sys.executable,"-B","-I",str(Path(__file__).resolve()),"reduce","--records",str(d),"--passport",str(root/"passport"),"--commit",str(root/"commit.txt"),"--tree",str(root/"tree.txt"),"--binary",str(root/"binary.sha256"),"--out-dir",str(out)]
  def invoke(cmd,rc):
   p=subprocess.run(cmd,text=True,capture_output=True)
   need(p.returncode==rc,f"{cmd[cmd.index('reduce')+1] if 'reduce' in cmd else 'usage'} expected {rc}, got {p.returncode}: {p.stderr}")
   return p
  good=invoke(base,0);o=json.loads(good.stdout);x=o["results"][0];need(good.stdout.count("\n")==1 and len(o["results"])==7,"positive JSON CLI")
  mi=x["mi_ns_per_op"];rawrows=[json.loads((d/f"raw-grow64-r{rd}-mi-{pos}.json").read_text()) for rd in range(7) for pos in (1,2,3,4)]
  sefer=[z["ns_per_op"] for z in rawrows if z["arm"]=="sefer"];mim=[z["ns_per_op"] for z in rawrows if z["arm"]=="mi"];ratio_medians=statistics.median(sefer)/statistics.median(mim);need(set(rawrows[0])==CLEAN_ROOT_KEYS,"fixture keys differ from the clean record key set")
  expected_pairs=[(10+rd)/((5 if rd<3 else 20)) for rd in range(7)]
  need(mi["paired_ratios"]==expected_pairs and abs(mi["paired_geomean"]-math.exp(statistics.mean(math.log(z) for z in expected_pairs)))<1e-12,"expected mi paired ratios and GM")
  sysstats=x["sys_ns_per_op"]; expected_sys=[2*(10+rd)/(5 if rd<3 else 20) for rd in range(7)]
  need(sysstats["paired_ratios"]==expected_sys and abs(sysstats["paired_geomean"]-math.exp(statistics.mean(math.log(z) for z in expected_sys)))<1e-12,"expected sys paired ratios and GM")
  wrong_sys=[(10+rd)/(5 if rd<3 else 20) for rd in range(7)]
  need(sysstats["paired_ratios"]!=wrong_sys and abs(sysstats["paired_geomean"]-math.exp(statistics.mean(math.log(z) for z in wrong_sys)))>1e-12,"sys result must differ when mi-block Sefer values are reused")
  need(any(x["sys_time_parity"] for x in o["results"]) and any(not x["sys_time_parity"] for x in o["results"]) and any(x["mi_time_parity"] for x in o["results"]) and any(not x["mi_time_parity"] for x in o["results"]),"fixture must exercise parity true/false for mi and sys: sys="+str([x["sys_time_parity"] for x in o["results"]])+" mi="+str([x["mi_time_parity"] for x in o["results"]]))
  need(mi["median_paired_ratio"]==statistics.median(expected_pairs) and mi["median_paired_ratio"]!=ratio_medians,"median paired ratios differs from ratio of 14 raw arm medians")
  need(x["mi_time_parity"] is False and x["sys_time_parity"] is False and x["mi_rss"]["breach"] is False and x["sys_rss"]["breach"] is False,"expected positive fixture decisions")
  need(all((out/f"sefer-vs-{c}.{ext}").is_file() for c in COMPS for ext in ("md","csv")),"separate CSV/MD")
  need(not memory([1100*MIB,1100*MIB],[1000*MIB])["breach"],"exact 1.10 despite >64MiB");need(memory([1100*MIB,1100*MIB+1],[1000*MIB])["breach"],"half-byte ratio over");need(not memory([164*MIB,164*MIB],[100*MIB,100*MIB])["breach"],"exact 64MiB");need(memory([164*MIB,164*MIB+1],[100*MIB,100*MIB])["breach"],"half-byte delta over")
  original=(d/"journal.jsonl").read_text();cases=[("truncate",lambda a:a.pop(),"392"),("arm",lambda a:a[0].update(arm="mi"),"order.txt mismatch"),("zero",lambda a:a[0].update(ops=0),"invalid ops"),("null RSS",lambda a:a[0].update(peak_rss=None),"peak_rss"),("diagnostic",lambda a:a[0].update(phase_deltas=0),"forbidden diagnostic root key"),("ops",lambda a:a[0].update(ops=2),"ops/checksum"),("checksum",lambda a:a[0].update(checksum=2),"ops/checksum"),("NaN",lambda a:a[0].update(ns_per_op=float("nan")),"non-finite"),("Infinity",lambda a:a[0].update(ns_per_op=float("inf")),"" )]
  # Swap complete, adjacent ABBA comparator blocks in one round, including their order rows and raw files.
  lines=original.splitlines(); orders=(d/"order.txt").read_text().splitlines(); block0=lines[0:4]; block1=lines[4:8]; order0=orders[0:4]; order1=orders[4:8]
  (d/"journal.jsonl").write_text("\n".join(block1+block0+lines[8:])+"\n");(d/"order.txt").write_text("\n".join(order1+order0+orders[8:])+"\n")
  # Rewrite raw stdout files from the swapped journal records so all three artifacts move together.
  swapped=block1+block0+lines[8:]
  for line in swapped:
   row=json.loads(line); path=d/f"raw-{row['scenario']}-r{row['round']}-{row['block']}-{row['position']}.json"
   path.write_text(json.dumps({k:v for k,v in row.items() if k not in ("round","block","position")},separators=(",",":"))+"\n")
  p=subprocess.run(base,text=True,capture_output=True);need(p.returncode==2 and "expected block order at grow64 round 0: mi position 1 sefer" in p.stderr,"whole ABBA block swap expected-block-order CLI: "+p.stderr)
  # Restore raw files from the original journal along with the order rows.
  for line in lines:
   row=json.loads(line); path=d/f"raw-{row['scenario']}-r{row['round']}-{row['block']}-{row['position']}.json"
   path.write_text(json.dumps({k:v for k,v in row.items() if k not in ("round","block","position")},separators=(",",":"))+"\n")
  (d/"journal.jsonl").write_text(original);(d/"order.txt").write_text("\n".join(f"{r['block']}\t{r['round']}\t{r['position']}\t{r['arm']}" for r in map(json.loads,original.splitlines()))+"\n")
  for forbidden in sorted(FORBIDDEN_ROOT_KEYS):
   a=[json.loads(line) for line in original.splitlines()];a[0][forbidden]=0;(d/"journal.jsonl").write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in a)); rawname=f"raw-{a[0]['scenario']}-r{a[0]['round']}-{a[0]['block']}-{a[0]['position']}.json";(d/rawname).write_text(json.dumps({k:v for k,v in a[0].items() if k not in ("round","block","position")},separators=(",",":"))+"\n");p=subprocess.run(base,text=True,capture_output=True);need(p.returncode==2 and "forbidden diagnostic root key" in p.stderr,"forbidden root key CLI: "+forbidden)
  (d/"journal.jsonl").write_text(original)
  for name,mut,msg in cases:
   if name in ("NaN","Infinity"):
    badline=original.splitlines()[0];key='"ns_per_op":';start=badline.index(key)+len(key);end=badline.index(',',start);badline=badline[:start]+("NaN" if name=="NaN" else "Infinity")+badline[end:];(d/"journal.jsonl").write_text(badline+"\n"+"\n".join(original.splitlines()[1:])+"\n")
   else:
    a=[json.loads(s) for s in original.splitlines()];mut(a);(d/"journal.jsonl").write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in a));target=a[0];rawname=f"raw-{target['scenario']}-r{target['round']}-{target['block']}-{target['position']}.json";(d/rawname).write_text(json.dumps({k:v for k,v in target.items() if k not in ("round","block","position")},separators=(",",":"))+"\n")
   p=subprocess.run(base,text=True,capture_output=True)
   need(p.returncode==2,f"negative CLI {name} returned {p.returncode}: {p.stderr}")
   if name in ("NaN","Infinity"): need("invalid JSON" in p.stderr,name)
   else: need(msg in p.stderr,name)
  (d/"journal.jsonl").write_text(original)
  for malformed in ("[]", "17"):
   (d/"journal.jsonl").write_text(malformed+"\n"+"\n".join(original.splitlines()[1:])+"\n")
   p=subprocess.run(base,text=True,capture_output=True);need(p.returncode==2 and "journal record must be object" in p.stderr,"malformed journal top-level CLI")
  (d/"journal.jsonl").write_text(original)
  rawname="raw-grow64-r0-mi-1.json";rawtext=(d/rawname).read_text();(d/rawname).write_text("[]\n")
  p=subprocess.run(base,text=True,capture_output=True);need(p.returncode==2 and "journal/raw mismatch" in p.stderr,"malformed raw top-level CLI")
  (d/rawname).write_text(rawtext)
  a=original.splitlines();a[0]=a[0].replace('"seed":1','"seed":1,"seed":1',1);(d/"journal.jsonl").write_text("\n".join(a)+"\n")
  p=subprocess.run(base,text=True,capture_output=True);need(p.returncode==2 and "duplicate JSON key" in p.stderr,"duplicate JSON CLI")
  (d/"journal.jsonl").write_text(original);(root/"status.txt").write_text(" M dirty\n")
  p=subprocess.run(base,text=True,capture_output=True);need(p.returncode==2 and "status evidence" in p.stderr,"dirty tree CLI")

  p=subprocess.run([sys.executable,"-B","-I",str(Path(__file__).resolve())],capture_output=True,text=True);need(p.returncode==64,"usage rc")
 print("P583 selftest OK");return 0
def main():
 p=Parser(prog="p583_slot_tools.py");p.add_argument("--selftest",action="store_true");subs=p.add_subparsers(dest="cmd");r=subs.add_parser("reduce");r.add_argument("--records",required=True);r.add_argument("--passport",required=True);r.add_argument("--commit",required=True);r.add_argument("--tree",required=True);r.add_argument("--binary",required=True);r.add_argument("--out-dir",required=True);a=p.parse_args()
 if not a.selftest and a.cmd is None: p.error("a command is required")
 try:
  if a.selftest:return selftest()
  need(a.cmd=="reduce","choose reduce or --selftest");return reduce(a)
 except (Invalid,OSError,ValueError,OverflowError) as e:print(f"invalid: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
