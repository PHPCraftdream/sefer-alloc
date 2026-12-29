"""T723 tables: median per host of 60 rounds, and instructions per pair.\nusage: derive.py DIR (the unpacked raw-r52478175580.tar.gz)"""
import json,glob,statistics as S,csv,os,math,sys
root=sys.argv[1]
print("IR per pair (N=40000 minus N=20000)")
d={}
for f,c,a,n,ir in csv.reader(open(glob.glob(root+"/t723-ir/*.csv")[0])): d[f,c,int(a),int(n)]=int(ir.replace(",",""))
for (f,c,a,n) in d:
    if n==40000: 
        v=(d[f,c,a,40000]-d[f,c,a,20000])/20000
        print("  %-16s %-18s align %-5d %.1f"%(f,c,a,v))
for f in("production","production-fast"):
    for osn in("ubuntu","windows"):
        acc={}
        for p in sorted(glob.glob(root+"/t723-%s*/time-%s.jsonl"%(osn,f))):
            by={}
            for l in open(p):
                r=json.loads(l); by.setdefault(r["case"],[]).append((r["base"],r["again"],r["aligned"]))
            for c,v in by.items():
                m=[S.median(x[i] for x in v) for i in range(3)]; acc.setdefault(c,[]).append(m)
        print(f,osn)
        for c,ms in acc.items():
            print("  %-18s base ns %s  again/base %s  aligned/base %s"%(c," ".join("%.2f"%m[0] for m in ms)," ".join("%.3f"%(m[1]/m[0]) for m in ms)," ".join("%.3f"%(m[2]/m[0]) for m in ms)))
