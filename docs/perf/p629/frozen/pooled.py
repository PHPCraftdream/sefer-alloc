# descriptive only: pooled over the AMD hosts, 12 link orders each
import json,math,statistics as st,pathlib
S=('wild','growmix','phase','regrow','grow64','grow1k','large'); D={}
for d in sorted(pathlib.Path('timec').iterdir()):
    if 'AMD' not in (d/'class.txt').read_text(): continue
    x={}
    for l in (d/'raw.jsonl').read_text().splitlines():
        r=json.loads(l); x.setdefault((r['rec']['scenario'],r['v'],r['layout']),[]).append(r['rec']['ns_per_op'])
    for s in S:
        for a in('hdr','bank','bank1k'):
            D.setdefault((s,a),[]).extend(math.log(st.median(x[s,a,k])/st.median(x[s,'base',k])) for k in range(1,13))
for s in S: print('%-8s'%s,' | '.join('%s %.4f [%.4f; %.4f]'%(a,math.exp(m),math.exp(m-h),math.exp(m+h)) for a in('hdr','bank','bank1k') for m,h in [(st.mean(D[s,a]),2.001*st.stdev(D[s,a])/math.sqrt(len(D[s,a])))]))
