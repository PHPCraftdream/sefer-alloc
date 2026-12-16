#!/usr/bin/env python3
"""Run P600 workflow shell blocks against a synthetic, cargo-free judge."""
from __future__ import annotations
import json, os, stat, subprocess, sys

repo, scratch, bash = map(os.path.abspath, sys.argv[1:4])
slot = os.path.join(repo, "docs/perf/p600/p600_slot.yml")
lines = open(slot, encoding="utf-8").read().splitlines()
SCENARIOS = ("large_dense", "large", "wild", "phase")
LABELS = ("sefer", "sefer_control", "sefer_thp2", "sefer_prefault", "sefer_stack_a", "sefer_stack_b", "sefer_stack_c", "mi")
STEPS = ("Source identity and host", "Emit ABBA journals", "Clean launches", "Diag launches", "Normalize collect", "Reducer selftest", "Reduce clean-only timing")
os.makedirs(scratch, exist_ok=True)
sys.path[:0] = [os.path.join(repo,"docs/perf/p426"), os.path.join(repo,"docs/perf/p427"), os.path.join(repo,"docs/perf/p600")]
import p600_slot_tools as tools

def block(name):
    for i,line in enumerate(lines):
        if line.strip().startswith("- name: "+name):
            j=i+1
            while lines[j].strip()!="run: |": j+=1
            indent=len(lines[j+1])-len(lines[j+1].lstrip()); body=[]; k=j+1
            while k<len(lines) and (not lines[k].strip() or len(lines[k])-len(lines[k].lstrip())>=indent):
                body.append(lines[k][indent:] if lines[k].strip() else ""); k+=1
            return "\n".join(body)
    raise AssertionError("missing workflow step: "+name)

# Build valid synthetic judge records; no real binary, cargo, or repository identity commands.
def record(scenario,label,seed,diag):
    arm="sefer" if label=="sefer_control" else label
    r={"scenario":scenario,"arm":arm,"seed":int(seed),"scale":1,"ops":1000,"checksum":f"ck{int(seed)-100}","ns_per_op":1000.0+(int(seed)-100),"peak_rss":200000000+int(seed)}
    if label in tools.THP_LABELS:
        req=tools.expected_thp(label)
        r["thp_config"]={"requested":dict(req),"resolved":dict(req),"process":dict(req),"config_conflicts_delta":0,"tuple_conflicts_delta":0,"advised_bytes_delta":0 if scenario=="phase" else (1 if label in tools.THP_LABELS else 0),"charged_bytes_delta":0}
    if label in tools.STACK_LABELS:
        cfg={"prefault_fresh_large":True,"prefer_used_large_prefix":label=="sefer_stack_c"}
        r["p600_stack"]={"requested":dict(cfg),"publication":dict(cfg),"resolved":dict(cfg)}
    if not diag: return r
    hits=3 if label=="sefer_stack_c" else 0
    r.update(p381_large_cache_hits_delta=hits,sefer_large_cache_used_post=10 if label in {"sefer","sefer_control",*tools.STACK_LABELS} else None,thp_advised_bytes_delta=0 if scenario=="phase" else (1 if label in tools.THP_LABELS else 0))
    if label in {"sefer","sefer_control",*tools.STACK_LABELS}:
        raw=(2<<30) if label in {"sefer_stack_b","sefer_stack_c"} else None
        r["large_cache_config"]={"raw_requested_budget_bytes":raw,"raw_requested_headroom_bytes":raw,"expected_decay_rate_bp":None,"expected_decay_interval_ms":None,"fixed_reuse_factor":None,"saved_budget_bytes":raw,"effective_budget_bytes":raw,"resolved_headroom_bytes":raw or 0,"resolved_decay_rate_bp":None,"resolved_decay_interval_ms":None,"resolved_reuse_factor":None,"slots":{"active_extension":None,"total":None},"cached_used_bytes":None,"config_conflicts_delta":0}
    if label in tools.STACK_LABELS:
        r["p600_stack"].update(p381_large_cache_hits_delta=hits,sefer_large_cache_used_post=10,p481_deltas=[7,7,0,hits,1 if hits else 0,0])
    if scenario in {"large_dense","large"}:
        pf=label in {"sefer_prefault",*tools.STACK_LABELS}; px=label=="sefer_stack_c"
        if label=="mi": act={"applicable":False,"requested":None,"publication":None,"resolved":None,"independent_p381_large_cache_hits_delta":None,"config_conflicts_delta":None,"counters":None,"supported_kernel":None}
        else:
            cfg={"prefault_fresh_large":pf,"prefer_used_large_prefix":px}; c={k:0 for k in tools.P429_COUNTER_KEYS}
            if pf: c.update(prefault_eligible_calls=7,prefault_kernel_accepted=7)
            if px: c.update(prefix_hits=3,prefix_deviations=1)
            act={"applicable":True,"requested":dict(cfg),"publication":dict(cfg),"resolved":dict(cfg),"independent_p381_large_cache_hits_delta":3 if px else 0,"config_conflicts_delta":0,"counters":c,"supported_kernel":True}
        r["p429_activation"]=act
        r["p429_windows"]={"alloc":{"ns":100,"count":10,"bytes":4096},"write":{"ns":200,"count":5,"bytes":5} if scenario=="large_dense" else {"ns":0,"count":0,"bytes":0},"free":{"ns":50,"count":10,"bytes":4096}}
    return r

# Python helper is the fake judge. It derives output from the actual call's args/env.
helper=os.path.join(scratch,"fake_judge.py")
helper_code='''import json,os,sys\nsys.path[:0]=[os.path.join(os.environ["P600_REPO"],"docs/perf/p426"),os.path.join(os.environ["P600_REPO"],"docs/perf/p427"),os.path.join(os.environ["P600_REPO"],"docs/perf/p600")]\nimport p600_slot_tools as t\nmode,scenario,arm,seed,scale=sys.argv[1:6]; label=os.environ.get("WJ_P600_LABEL")\nif mode not in {"clean","diag"}: raise SystemExit("invalid mode: "+mode)\nif not label: raise SystemExit("label missing")\nif os.environ.get("WJ_SPLIT") is not None or os.environ.get("WJ_PROF") is not None: raise SystemExit("profiler env leaked")\nwith open(os.path.join(os.environ["OUT"],"invocations.log"),"a",encoding="utf-8") as f: f.write(f"vj-{mode} {scenario} {label} {arm} {seed} {scale}\\n")\ndiag=mode=="diag"\n# Records are emitted by this fake judge, not prewritten/overlaid by the emulator.\n'''
# Provide record implementation as a serialized source module so fake judge calls it with its actual parameters.
helper_code += 'from p600_fake_records import record\nprint("RESULT fake_judge=true")\nprint(json.dumps(record(scenario,label,int(seed),diag),separators=(",",":")))\n'
open(helper,"w",encoding="utf-8").write(helper_code)
record_module=os.path.join(scratch,"p600_fake_records.py")
# This module is generated from the same fixture function's source-free data model by embedding it below.
# The implementation is kept literal in scratch and runs only for fake invocations.
record_source='''import os\nimport p600_slot_tools as tools\ndef record(scenario,label,seed,diag):\n arm="sefer" if label=="sefer_control" else label\n r={"scenario":scenario,"arm":arm,"seed":seed,"scale":1,"ops":1000,"checksum":f"ck{seed-100}","ns_per_op":1000.0+(seed-100),"peak_rss":200000000+seed}\n if label in tools.THP_LABELS:\n  q=tools.expected_thp(label); r["thp_config"]={"requested":dict(q),"resolved":dict(q),"process":dict(q),"config_conflicts_delta":0,"tuple_conflicts_delta":0,"advised_bytes_delta":0 if scenario=="phase" else (1 if label in tools.THP_LABELS else 0),"charged_bytes_delta":0}\n if label in tools.STACK_LABELS:\n  q={"prefault_fresh_large":True,"prefer_used_large_prefix":label=="sefer_stack_c"}; r["p600_stack"]={"requested":dict(q),"publication":dict(q),"resolved":dict(q)}\n if not diag: return r\n hits=3 if label=="sefer_stack_c" else 0\n r.update(p381_large_cache_hits_delta=hits,sefer_large_cache_used_post=10 if label in {"sefer","sefer_control",*tools.STACK_LABELS} else None,thp_advised_bytes_delta=0 if scenario=="phase" else (1 if label in tools.THP_LABELS else 0))\n if label in {"sefer","sefer_control",*tools.STACK_LABELS}:\n  raw=(2<<30) if label in {"sefer_stack_b","sefer_stack_c"} else None; r["large_cache_config"]={"raw_requested_budget_bytes":raw,"raw_requested_headroom_bytes":raw,"expected_decay_rate_bp":None,"expected_decay_interval_ms":None,"fixed_reuse_factor":None,"saved_budget_bytes":raw,"effective_budget_bytes":raw,"resolved_headroom_bytes":raw or 0,"resolved_decay_rate_bp":None,"resolved_decay_interval_ms":None,"resolved_reuse_factor":None,"slots":{"active_extension":None,"total":None},"cached_used_bytes":None,"config_conflicts_delta":0}\n if label in tools.STACK_LABELS:\n  r["p600_stack"].update(p381_large_cache_hits_delta=hits,sefer_large_cache_used_post=10,p481_deltas=[7,7,0,hits,1 if hits else 0,0])\n if scenario in {"large_dense","large"}:\n  pf=label in {"sefer_prefault",*tools.STACK_LABELS}; px=label=="sefer_stack_c"\n  if label=="mi": a={"applicable":False,"requested":None,"publication":None,"resolved":None,"independent_p381_large_cache_hits_delta":None,"config_conflicts_delta":None,"counters":None,"supported_kernel":None}\n  else:\n   q={"prefault_fresh_large":pf,"prefer_used_large_prefix":px}; c={k:0 for k in tools.P429_COUNTER_KEYS}\n   if pf: c.update(prefault_eligible_calls=7,prefault_kernel_accepted=7)\n   if px: c.update(prefix_hits=3,prefix_deviations=1)\n   a={"applicable":True,"requested":dict(q),"publication":dict(q),"resolved":dict(q),"independent_p381_large_cache_hits_delta":3 if px else 0,"config_conflicts_delta":0,"counters":c,"supported_kernel":True}\n  r["p429_activation"]=a; r["p429_windows"]={"alloc":{"ns":100,"count":10,"bytes":4096},"write":{"ns":200,"count":5,"bytes":5} if scenario=="large_dense" else {"ns":0,"count":0,"bytes":0},"free":{"ns":50,"count":10,"bytes":4096}}\n return r\n'''
open(record_module,"w",encoding="utf-8").write(record_source)
# Direct executable shim delegates based on argv[0], to the helper with actual invocation args.
for name,mode in (("vj-clean","clean"),("vj-diag","diag")):
    path=os.path.join(scratch,name)
    open(path,"w",encoding="utf-8",newline="\n").write(f'#!/usr/bin/env bash\nexec python3 "{helper.replace(chr(92), "/")}" {mode} "$@"\n')
    os.chmod(path,os.stat(path).st_mode|stat.S_IEXEC)
# Fake git exposes synthetic source identity while allowing the real workflow step to run.
gitshim=os.path.join(scratch,"git")
open(gitshim,"w",encoding="utf-8",newline="\n").write('#!/usr/bin/env bash\ncase "$*" in "rev-parse HEAD") echo synthetic-commit ;; "rev-parse HEAD^{tree}") echo synthetic-tree ;; *) echo "unexpected fake git args: $*" >&2; exit 2 ;; esac\n')
for name,content in (("rustc","echo rustc synthetic-version"),("cargo","echo cargo synthetic-version")):
    path=os.path.join(scratch,name)
    open(path,"w",encoding="utf-8",newline="\n").write('#!/usr/bin/env bash\n'+content+'\n')
# Fake python3 shim resolves P600 helper imports and is used by workflow collect/selftest/reduce.
real=sys.executable.replace("\\","/")
pyshim=os.path.join(scratch,"python3")
open(pyshim,"w",encoding="utf-8",newline="\n").write(f'#!/usr/bin/env bash\nexec "{real}" "$@"\n')
for name in ("git","rustc","cargo","python3"):
    subprocess.run([bash,"-c",f"chmod +x '{scratch.replace(chr(92), '/')}/{name}'"],check=True)

base=dict(os.environ,PATH=scratch.replace("\\","/")+":"+os.environ.get("PATH",""),WJ_SPLIT="1",WJ_PROF="1",BASE_SEED="100",P600_REPO=repo.replace("\\","/"),P600_FAKE_JUDGE=helper.replace("\\","/"))
def run(name,env):
    p=os.path.join(scratch,"workflow-step.sh")
    open(p,"w",encoding="utf-8",newline="\n").write(block(name)+"\n")
    return subprocess.run([bash,p.replace("\\","/")],cwd=repo,env=env,text=True,capture_output=True)

for scenario in SCENARIOS:
    out=os.path.join(scratch,scenario); os.makedirs(out,exist_ok=True)
    # Copy fake executables into each OUT, matching the workflow's built-binary paths.
    for name in ("vj-clean","vj-diag","python3"):
        dst=os.path.join(out,name); open(dst,"wb").write(open(os.path.join(scratch,name),"rb").read()); os.chmod(dst,os.stat(dst).st_mode|stat.S_IEXEC)
    env=dict(base,OUT=out.replace("\\","/"),SCENARIO=scenario)
    for name in ("git","rustc","cargo"):
        dst=os.path.join(out,name); open(dst,"wb").write(open(os.path.join(scratch,name),"rb").read()); os.chmod(dst,os.stat(dst).st_mode|stat.S_IEXEC)
    r=run(STEPS[0],env); assert r.returncode==0,(scenario,STEPS[0],r.stdout,r.stderr)
    assert "synthetic-commit" in open(os.path.join(out,"source_identity.txt"),encoding="utf-8").read()
    assert "synthetic-host" not in open(os.path.join(out,"host.txt"),encoding="utf-8").read()
    for name in STEPS[1:]:
        r=run(name,env); print(f"{scenario}: {name}: rc={r.returncode}")
        assert r.returncode==0,(scenario,name,r.stdout[-500:],r.stderr[-1000:])
    for series,reps in (("clean",20),("diag",5)):
        lines_j=open(os.path.join(out,series+"_order.txt"),encoding="utf-8").read().splitlines()
        journal=[]
        for rep,line in enumerate(lines_j,1):
            shift=(rep-1)//2; order=list(LABELS[shift:]+LABELS[:shift]); order=order if rep%2 else list(reversed(order))
            fields=line.split(); assert fields==[str(rep),*order],(scenario,series,rep,fields)
            journal.extend(order)
        inv=[x.split() for x in open(os.path.join(out,"invocations.log"),encoding="utf-8") if x.startswith("vj-"+series)]
        assert [x[2] for x in inv]==journal,(scenario,series,"actual invocation order")
        rows=tools.load_jsonl(os.path.join(out,series+".jsonl"))
        assert len(rows)==reps*8,(scenario,series,len(rows))
        assert len([x for x in os.listdir(out) if x.startswith(series+"_") and x.endswith(".stdout")])==reps*8
        for row in rows:
            assert row["host"]==open(os.path.join(out,"host.txt"),encoding="utf-8").read().strip()
            assert row["rep"]>=1 and row["slot_arm"] in LABELS
            assert row["arm"]==("sefer" if row["slot_arm"]=="sefer_control" else row["slot_arm"])
    assert "slot_commit=synthetic-commit" in open(os.path.join(out,"source_identity.txt"),encoding="utf-8").read()
    # Negative control proves fake judge rejects inherited profiler flags absent env -u.
    probe=dict(env,WJ_P600_LABEL="sefer")
    p=subprocess.run([bash,"-c",f'"{out.replace(chr(92), "/")}/vj-clean" large_dense sefer 101 1'],env=probe,text=True,capture_output=True)
    assert p.returncode!=0 and "profiler env leaked" in p.stderr,(scenario,p.returncode,p.stderr)
print("P600 shell emulation: PASS; actual fake-judge records, ABBA invocation order, 160 clean/40 diag per scenario, collect identities, reducer and profiler-env negative control")
