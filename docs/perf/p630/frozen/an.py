# digest of run p571; the rules are quoted in the workflow of the measured commit
import json,sys,math,statistics as st,pathlib
S=('wild','growmix','phase','regrow','grow64','grow1k','large'); H={}; CPU={}; RSS={}
T=[0,12.706,4.303,3.182,2.776,2.571,2.447,2.365,2.306,2.262,2.228,2.201]
def ci(L):
    n=len(L); t=T[n-1] if n<=12 else 1.96+2.4/(n-1)
    m=st.mean(L); h=t*st.stdev(L)/math.sqrt(n); return math.exp(m),math.exp(m-h),math.exp(m+h)
for d in sorted(pathlib.Path(sys.argv[1]).glob('p571-time-*')):
    x={}
    for l in (d/'raw.jsonl').read_text().splitlines():
        r=json.loads(l); q=r['rec']; x.setdefault((q['scenario'],r['v'],r['layout']),[]).append((q['ns_per_op'],q['peak_rss'],q['checksum'],q['ops']))
    assert sum(map(len,x.values()))==2016 and all(len(v)==3 for v in x.values()),d
    for s in S: assert len({t[2:] for (a,_,_),v in x.items() if a==s for t in v})==1,(d,s,'checksum')
    CPU[d.name]=(d/'class.txt').read_text().strip()
    H[d.name]={(s,a,k):math.log(st.median(t[0] for t in v)) for (s,a,k),v in x.items()}
    RSS[d.name]={(s,a):st.median(t[1] for k in range(1,13) for t in x[s,a,k]) for s in S for a in('m','d')}
def host(h,s,a,b): return ci([H[h][s,a,k]-H[h][s,b,k] for k in range(1,13)])
def pool(s,a,b): return ci([H[h][s,a,k]-H[h][s,b,k] for h in H for k in range(1,13)])
f=lambda t:'%.4f [%.4f; %.4f]'%t
P=(('ctl','base'),('k','base'),('m','base'),('m','k'),('w','m'),('c','m'),('d','m'),('base','mi'),('m','mi'),('w','mi'),('c','mi'),('d','mi'))
for h in H:
    print('=====',h,CPU[h])
    for s in S: print('%-8s'%s,' | '.join('%s/%s %s'%(a,b,f(host(h,s,a,b))) for a,b in P))
print('===== pooled',len(H),'hosts')
for s in S: print('%-8s'%s,' | '.join('%s/%s %s'%(a,b,f(pool(s,a,b))) for a,b in P))
cls=lambda c:[h for h in H if c in CPU[h]]
if not cls('9V74') or not cls('9V45'): sys.exit('NO DECISION: needs a 9V74 and a 9V45 host; have %s'%sorted(CPU.values()))
bad=[s for s in S if not .99<=pool(s,'ctl','base')[0]<=1.01]; print('scenarios unusable as guard:',bad)
def guard(a,b,targets):
    g=[s for s in S if s not in targets]; fail=[s for s in g if pool(s,a,b)[2]>1.015 or any(host(h,s,a,b)[1]>1.01 for h in H)]
    return ('undecided '+str([s for s in g if s in bad])) if any(s in bad for s in g) else ('ok' if not fail else 'FAIL '+str(fail))
q={}
for a in 'km':
    t=all(host(h,s,a,'base')[2]<1 for h in H for s in('wild','growmix')); g=guard(a,'base',('wild','growmix')); q[a]=t and g=='ok'
    print('lane',a,'target',t,'guard',g,'QUALIFIES' if q[a] else 'does not qualify')
sc=lambda a:math.exp(st.mean(math.log(pool(s,a,'base')[0]) for s in S[:5]))
print('chosen lane:',min((a for a in 'km' if q[a]),key=sc,default=None),{a:round(sc(a),4) for a in 'km'})
z=cls('9V74')+cls('7763'); v=lambda h,s,a:host(h,s,a,'m')
def out(n,cont,dead,g): print('lever',n,'guard',g,'->','DEAD' if dead else 'CONTINUE' if cont and g=='ok' else 'OPEN')
out('w',all(v(h,'phase','w')[0]<=.97 and v(h,'phase','w')[2]<1 and v(h,'wild','w')[2]<1 for h in z),any(v(h,'phase','w')[0]>.985 for h in z),guard('w','m',('wild','phase')))
out('c',all(v(h,'regrow','c')[0]<=.94 for h in cls('9V45')) and all(v(h,'regrow','c')[0]<=.97 for h in cls('9V74')),any(v(h,'regrow','c')[0]>.97 for h in cls('9V45')),guard('c','m',('regrow',)))
rs=max(RSS[h][s,'d']/RSS[h][s,'m'] for h in H for s in S)
out('d',all(v(h,s,'d')[0]<=.97 for h in H for s in('phase','wild')) and rs<=1.02,any(v(h,'phase','d')[0]>.98 and v(h,'wild','d')[0]>.98 for h in H),guard('d','m',('wild','phase')))
print('d: max peak RSS ratio d/m %.4f'%rs)
