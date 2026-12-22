from concurrent.futures import ProcessPoolExecutor
src=open('../p565/sim/agg.py').read().split("for s in sys.argv")[0]
F=('lane_second','lane_bank','lane_miss','refill_magazine_miss','drain_freelist_batch')
def one(a):
    ns={}; exec(src,ns); s,v=a; ev,agg,cc=ns['load']('sim/%s-%s.out.gz'%(s,v)); I={e:i for i,e in enumerate(ev)}
    dr=[sum(x[I[e]] for n,x in agg.items() if 'drain_freelist' in n) for e in('D1mr','Ir')]
    return s,v,' '.join('%s %.2f'%(e,sum(x[I[e]] for x in agg.values())/1e6) for e in('Ir','D1mr','D1mw','Bcm')),{k:sum(c for n,c in cc.items() if k in n) for k in F},'drain D1mr/Ir',dr
if __name__=='__main__':
    with ProcessPoolExecutor(4) as p:
        for r in p.map(one,[(s,v) for s in('wild','growmix','phase','regrow','grow64') for v in('base','k','m','w','c','d')]): print(*r)
