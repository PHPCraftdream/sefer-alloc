# digest of stage 2; rules 1-3 are quoted in the workflow of commit 934baabbd
import json,sys,math,statistics as st,pathlib
S=('wild','growmix','phase','regrow','grow64','grow1k','large'); ORDER=('k','w3','w2','c2','d','dw','dc','dcw'); H={}; R={}; CPU={}
T=2.201
def ci(L):
    n=len(L); t=T if n==12 else 1.96+2.4/(n-1); m=st.mean(L); h=t*st.stdev(L)/math.sqrt(n); return math.exp(m),math.exp(m-h),math.exp(m+h)
for d in sorted(pathlib.Path(sys.argv[1]).glob('p571b-time-*')):
    x={}
    for l in (d/'raw.jsonl').read_text().splitlines():
        r=json.loads(l); q=r['rec']; x.setdefault((q['scenario'],r['v'],r['layout']),[]).append((q['ns_per_op'],q['peak_rss'],q['checksum'],q['ops']))
    assert sum(map(len,x.values()))==2520 and all(len(v)==3 for v in x.values()),d
    for s in S: assert len({t[2:] for (a,_,_),v in x.items() if a==s for t in v})==1,(d,s)
    CPU[d.name]=(d/'class.txt').read_text().strip()
    H[d.name]={q:math.log(st.median(t[0] for t in v)) for q,v in x.items()}
    R[d.name]={(s,a):st.median(t[1] for k in range(1,13) for t in x[s,a,k]) for s in S for a in ORDER}
def ratio(hs,s,a,b): return ci([H[h][s,a,k]-H[h][s,b,k] for h in hs for k in range(1,13)])
f=lambda t:'%.4f [%.4f; %.4f]'%t
AMD=[h for h in H if 'AMD' in CPU[h]]; C={}
for h in AMD: C.setdefault(CPU[h],[]).append(h)
print({c:len(v) for c,v in C.items()})
if not any('9V74' in c for c in C) or not any('9V45' in c for c in C): sys.exit('NO DECISION: classes')
bad=[s for s in S if not .99<=ratio(AMD,s,'ctl','k')[0]<=1.01]
for s in S: print('%-8s ctl/k %s'%(s,f(ratio(AMD,s,'ctl','k'))))
if bad: sys.exit('NO DECISION: noisy '+str(bad))
print('--- X/k pooled')
for a in ORDER[1:]: print('%-4s'%a,' | '.join('%s %s'%(s,f(ratio(AMD,s,a,'k'))) for s in S),'| rss max %.4f'%max(R[h][s,a]/R[h][s,'k'] for h in AMD for s in S))
print('--- X/mi by class, cells above 1.10 marked *')
V={}
for a in ORDER:
    V[a]=0
    for c,hs in sorted(C.items()):
        o=[]
        for s in S:
            r=ratio(hs,s,a,'mi'); v=r[2]>1.10; V[a]+=v; o.append('%s %.3f/%.3f%s'%(s,r[0],r[2],'*' if v else ''))
        print('%-4s %-34s'%(a,c),' '.join(o))
def adm(a):
    why=[s for s in S if ratio(AMD,s,a,'k')[2]>1.015]+['%s@%s'%(s,h) for h in AMD for s in S if ratio([h],s,a,'k')[1]>1.01]+['rss %s@%s'%(s,h) for h in AMD for s in S if R[h][s,a]/R[h][s,'k']>1.02]
    return why
G=lambda a:math.exp(st.mean(math.log(ratio(AMD,s,a,'k')[0]) for s in S[:5])) if a!='k' else 1.0
cur='k'
for a in ORDER:
    w=adm(a) if a!='k' else []
    note=''
    if a!='k' and not w and (V[a]<V[cur] or (V[a]<=V[cur] and G(cur)-G(a)>=.01)): note='-> current choice'; cur=a
    print('%-4s V=%d G=%.4f %s %s'%(a,V[a],G(a),'admissible' if not w else 'NOT admissible '+str(w),note))
print('CHOICE:',cur)
