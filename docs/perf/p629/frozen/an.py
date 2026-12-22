# digest of the stage-0 probe; rule text is frozen in the workflow of commit f73d07fe5
import json,sys,math,statistics as st,pathlib
S=('wild','phase','growmix','regrow','grow64'); verdict=[]
for d in sorted(pathlib.Path(sys.argv[1]).glob('p567-time-*')):
    cpu=(d/'class.txt').read_text().strip(); x={}
    for l in (d/'raw.jsonl').read_text().splitlines():
        r=json.loads(l); x.setdefault((r['rec']['scenario'],r['v'],r['layout']),[]).append(r['rec']['ns_per_op'])
    assert sum(map(len,x.values()))==1080 and all(len(v)==6 for v in x.values()),d
    print('=====',d.name,cpu); ok=True
    for s in S:
        o=[]
        for a,b in (('hdr','base'),('base','mi'),('hdr','mi')):
            L=[math.log(st.median(x[s,a,k])/st.median(x[s,b,k])) for k in range(1,13)]
            m=st.mean(L); h=2.200985*st.stdev(L)/math.sqrt(12); o.append((math.exp(m),math.exp(m-h),math.exp(m+h)))
        p,_,u=o[0]; good=(p<=0.96 and u<1.0) if s=='wild' else u<=1.02; ok&=good
        print('%-8s'%s,' | '.join('%s %.4f [%.4f; %.4f]'%((n,)+t) for n,t in zip(('hdr/base','base/mi','hdr/mi'),o)),'ok' if good else 'FAILS RULE')
    if 'AMD' in cpu: verdict.append(ok)
print('AMD hosts',len(verdict),'->','NO DECISION' if len(verdict)<2 else 'CONTINUE' if all(verdict) else 'STOP')
