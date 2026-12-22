# digest of stage 0c; the rules are quoted in the workflow of the measured commit
import json,sys,math,statistics as st,pathlib
S=('wild','growmix','phase','regrow','grow64','grow1k','large'); A=('hdr','bank','bank1k'); H={}
def ci(L):
    m=st.mean(L); h=2.200985*st.stdev(L)/math.sqrt(len(L)); return m,math.exp(m),math.exp(m-h),math.exp(m+h)
for d in sorted(pathlib.Path(sys.argv[1]).glob('p567c-time-*')):
    cpu=(d/'class.txt').read_text().strip(); x={}
    for l in (d/'raw.jsonl').read_text().splitlines():
        r=json.loads(l); x.setdefault((r['rec']['scenario'],r['v'],r['layout']),[]).append(r['rec']['ns_per_op'])
    assert sum(map(len,x.values()))==2100 and all(len(v)==5 for v in x.values()),d
    q=lambda s,a,b:ci([math.log(st.median(x[s,a,k])/st.median(x[s,b,k])) for k in range(1,13)])
    print('=====',d.name,cpu)
    for s in S:
        print('%-8s'%s,' | '.join('%s/%s %.4f [%.4f; %.4f]'%((a,b)+q(s,a,b)[1:]) for a,b in [(a,'base') for a in A]+[('bank1k','bank')]),'|| /mi',' '.join('%s %.4f'%(a,q(s,a,'mi')[1]) for a in ('base',)+A))
    if 'AMD' in cpu: H[d.name]={(s,a,b):q(s,a,b) for s in S for a,b in [(a,'base') for a in A]+[('bank1k','bank')]}
print('AMD hosts',len(H))
if len(H)<2: sys.exit('NO DECISION')
ok={a:all(h[s,a,'base'][3]<1.0 if s in('wild','growmix') else h[s,a,'base'][3]<=1.02 for h in H.values() for s in S) for a in('bank','bank1k')}
prefer=ok['bank1k'] and (not ok['bank'] or any(all(h[s,'bank1k','bank'][3]<0.98 for h in H.values()) for s in('wild','growmix')))
arm='bank1k' if prefer else 'bank' if ok['bank'] else None
print('qualify',ok,'-> chosen',arm)
for a in('bank','bank1k'): print(a,'kept share of the hdr gain',{s:round(st.mean(h[s,a,'base'][0] for h in H.values())/st.mean(h[s,'hdr','base'][0] for h in H.values()),3) for s in('wild','growmix')})
