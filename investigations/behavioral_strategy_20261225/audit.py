# Python 3, pandas, numpy, scipy. Run from repository root.
import argparse,gzip,json,collections,hashlib
from pathlib import Path
import numpy as np,pandas as pd
parser = argparse.ArgumentParser(description="Reproduce the 2026-12-25 exploratory behavioral audit from pinned public repository data.")
parser.add_argument("--output", type=Path, required=True, help="directory for generated CSVs")
args = parser.parse_args()
D = args.output.resolve()
D.mkdir(parents=True, exist_ok=True)
INPUT_SHA256 = json.loads((Path(__file__).resolve().parent / "inputs.json").read_text())
for rel, expected in INPUT_SHA256["files"].items():
    if hashlib.sha256(Path(rel).read_bytes()).hexdigest() != expected:
        raise ValueError(f"source digest mismatch: {rel}")
def read(folder,name,key):
 p=Path(folder)/'derived'/name
 f=json.load(open(p.parent/('EM_FREEZE.json' if folder.startswith('economic') else 'ED_FREEZE.json')))
 assert hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256_'+key]
 return [json.loads(l) for l in gzip.open(p)] if 'jsonl' in name else json.load(gzip.open(p) if name.endswith('.gz') else open(p))
a=read('economic_mechanics','em_table.jsonl.gz','table')
b=read('economic_mechanics','em_price.jsonl.gz','price')
ed=read('exit_destination','ed_table.json.gz','table')
sel=read('exit_destination','selection.json','selection')
S={(e['mint'],e['wallet']):e for e in sel['events'] if e['sampled']}
events=[];sales=[]
for w in ed['wallets']:
 for e in w['events']:
  m=e['mint'];v=w['wallet'];s=S[m,v]
  z=sorted([x for x in e['reads'] if not x['err'] and x['venue'] and x['dtok'].get(m,0)<0],key=lambda x:(x['slot'],x['idx']))
  for x in z:sales.append(dict(mint=m,exit=v,ts=x['bt'],slot=x['slot'],sig=x['sig'],tokens=-x['dtok'][m],sol_delta=x['dsol']))
  events.append(dict(mint=m,exit=v,group=s['em_cluster'],sniper=s['snipers'][0],funders=' '.join(s['funders']),amount=s['tokens'],receipt=s['receipt']['bt'],transfer=s['receipt']['sig'],alert=s['t'],split=s['split'],sale=z[0]['bt'],slot=z[0]['slot'],first=z[0]['sig'],qty=-z[0]['dtok'][m],left=e['held_end']))
d=pd.DataFrame(events);d['wait']=d.sale-d.receipt;d['dt']=d.sale-d.alert
d.to_csv(D/'lots.csv',index=False);pd.DataFrame(sales).to_csv(D/'sales.csv',index=False)
R=[]
for r,p in zip(a,b):
 m=r['mint'];assert m==p['mint']
 z=d[d.mint==m];t=r['t'];ss=r['snipers'];y=p['series']
 outs=[x for s in ss for x in s['exits_full'] if x['bt']<=t-1]
 R.append(dict(mint=m,utc=r['utc'],alert=t,split=r['split'],creator=r['creator']['wallet'],cluster=r['cluster'],group=z.group.iloc[0] if len(z) else None,n=len(z),snipers=' '.join(sorted(s['wallet'] for s in ss)),funders=' '.join(sorted(set(s.get('last_funder') or '?' for s in ss))),cost=sum((s.get('ticket') or 0) for s in ss),stock=sum(s['tok_bought'] for s in ss),seen=z.amount.sum(),first=z.dt.min(),median=z.dt.median(),pre=len(set(v for x in outs for v in x['recipients'])),peak=max([v for h,v in y],default=None),last=max([h for h,v in y],default=None),age=t-r['t_create']))
f=pd.DataFrame(R).sort_values('alert');f.to_csv(D/'launches.csv',index=False)
import subprocess
reg_bytes = subprocess.check_output(['git','show', INPUT_SHA256["registry_commit"] + ':investigations/group_registry_20261216/results/registry.json'])
if hashlib.sha256(reg_bytes).hexdigest() != INPUT_SHA256["registry_sha256"]:
    raise ValueError("registry digest mismatch")
reg=json.loads(reg_bytes)
W=set(d.exit)|set(f.creator.dropna())|set(' '.join(f.funders).split())|set(' '.join(f.snipers).split())
pd.DataFrame([dict(name=g['group_id'],members=len(g['members']),overlap=' '.join(sorted(set(g['members'])&W))) for g in reg['groups']]).to_csv(D/'registry.csv',index=False)
series=collections.defaultdict(list)
for l in gzip.open('post_detection_edge/data/series.txt.gz','rt'):
 m,h,v,_=l.split()
 if float(h)<=3650:series[m].append((float(h),float(v)))
P={p['mint']:p for p in b}
V=pd.DataFrame(sales)
idx={x['sig']:x['idx'] for w in ed['wallets'] for e in w['events'] for x in e['reads']}
V['idx']=V.sig.map(idx)
V=V.sort_values(['slot','idx'])
assert V.sig.is_unique
Z=[]
for r in f.query('n>0').itertuples():
 m=r.mint;v=V[V.mint==m];y=sorted(series[m]);p=P[m]['p0']
 ts=v.ts.values-r.alert;qty=v.tokens.values;w=v.exit.values
 t2=next((h for h,z in y if z>=2 and h<=300),np.nan)
 z=dict(mint=m,group=r.group,split=r.split,utc=r.utc,first=ts[0],stock_coverage=r.seen/r.stock,peak300=r.peak,x2=t2,sold_before_x2=sum(qty[ts<t2-1])/r.stock if t2>0 else None,sold30=sum(qty[ts<=30])/r.stock,first_qty=qty[0],first_sig=v.sig.iloc[0],n_sales=len(v),peak3600=max([z for h,z in y if h<=3600],default=None),last_read=max([h for h,z in y],default=None))
 if len(v)>=2 and qty[0]==qty[1]:
  z.update(second_sig=v.sig.iloc[1],second=ts[1],different=w[0]!=w[1])
  for lag in (1,2,5):
   j=next((j for j in range(2,len(v)) if ts[j]>ts[1]+lag and w[j]!=w[1]),None)
   if j is not None:
    z['match'+str(lag)]=int(qty[j]==qty[0]);z['delay'+str(lag)]=ts[j]-ts[1]
    if lag==2:z.update(next_sig=v.sig.iloc[j],next_qty=qty[j],other_sniper=S[m,w[j]]['snipers']!=S[m,w[1]]['snipers'])
  for lag in (2,5):
   start=max(0,ts[1])+lag
   pts=[(h,q) for h,q in y if h>=start]
   if not pts or pts[0][0]>start+10 or not p:continue
   h0,q0=pts[0];z['entry'+str(lag)]=h0
   end=next((i for i,(h,q) in enumerate(pts) if h>=h0+60+lag),None)
   if end is None or max(np.diff([h for h,q in pts[:end+1]]))>12:continue
   q1=pts[end][1];z['gross'+str(lag)]=q1/q0-1
   for k in (1,.5):
    x=.99;K=k*67.4*206900000;R=(K*p*q0)**.5;T=K/R*x/(R+x);R1=(K*p*q1)**.5
    z['net'+str(lag)+'k'+str(k)]=R1*T*.99/(K/R1+T*.99)-1-.010
 Z.append(z)
U=pd.DataFrame(Z);U.to_csv(D/'tests.csv',index=False)
U.groupby('group').agg(launches=('mint','size'),x2=('x2','count'),prices=('peak300','count'),first_median=('first','median'),pairs=('second','count'),tested=('match2','count'),hits=('match2','sum'),net=('net2k1','mean'),trades=('net2k1','count')).to_csv(D/'groups.csv')
Q=[]
for r in f.query('n>0').itertuples():
 m=r.mint;v=V[V.mint==m];l=d[d.mint==m].sort_values('amount',ascending=False);top=l.iloc[0];t2=U.loc[U.mint==m,'x2'].iloc[0]
 pre=l[l.receipt<=r.alert-1]
 hit=v[v.ts<r.alert+t2-1]
 Q.append(dict(mint=m,group=r.group,split=r.split,utc=r.utc,visible=len(pre),largest=top['exit'],weight=top.amount/r.stock,first_wallet=v.exit.iloc[0],lead=l[l.exit!=top['exit']].sale.min()-top.sale,eligible=len(pre)>=2 and pre.amount.sum()/r.stock>=.99 and l.sale.min()>r.alert and top.amount>l.amount.iloc[1],cost=r.cost,x2=t2,delta_before=hit.sol_delta.sum() if t2>0 else None,ratio=hit.sol_delta.sum()/r.cost if t2>0 else None,peak=r.peak))
q=pd.DataFrame(Q);q.to_csv(D/'priority.csv',index=False)
L=[]
for r in a:
 m=r['mint'];p=P[m]['p0'];t=r['t'];ss=r['snipers'];stock=sum(s['tok_bought'] for s in ss)
 rec=collections.Counter()
 for s in ss:
  for x in s['exits_full']:
   if x['bt']<=t-1:rec.update(x['recipients'])
 if stock<=0:continue
 top,amount=rec.most_common(1)[0] if rec else ('',0)
 signal=len(rec)>=2 and .99<=sum(rec.values())/stock<=1.01 and amount>stock/2
 l=d[d.mint==m];known=signal and set(l.exit)==set(rec)
 z=dict(mint=m,utc=r['utc'],split=r['split'],leader=top,signal=signal,share=amount/stock,n=len(rec),covered=known,first=(l.sale.min()-t if known else None),lead=(l[l.exit!=top].sale.min()-l[l.exit==top].sale.min() if known else None),peak=f.loc[f.mint==m,'peak'].iloc[0])
 y=sorted(series[m])
 for lag in (2,5):
  pts=[(h,q0) for h,q0 in y if h>=lag]
  if not pts or pts[0][0]>lag+10 or not p:continue
  h0,q0=pts[0];z['entry'+str(lag)]=h0
  end=next((i for i,(h,q1) in enumerate(pts) if h>=h0+60+lag),None)
  if end is None or max(np.diff([h for h,q1 in pts[:end+1]]))>12:continue
  q1=pts[end][1];z['gross'+str(lag)]=q1/q0-1
  for k in (1,.5):
   K=k*67.4*206900000;R=(K*p*q0)**.5;T=K/R*.99/(R+.99);R1=(K*p*q1)**.5
   z['net'+str(lag)+'k'+str(k)]=R1*T*.99/(K/R1+T*.99)-1-.010
 L.append(z)
pd.DataFrame(L).to_csv(D/'signal.csv',index=False)
X=pd.DataFrame(L)
rng=np.random.default_rng(20261225)
for (split,signal),g in X.groupby(['split','signal']):
 h=g.groupby(g.utc.str[:10]).net2k1.agg(['sum','count']).values
 boot=h[rng.integers(len(h),size=(10000,len(h)))].sum(axis=1)
 print(split,signal,len(g),len(h),g.peak.count(),(g.peak>=2).sum(),g.net2k1.count(),g.net2k1.mean(),np.quantile(boot[:,0]/boot[:,1],[.025,.975]))
print(X[X.leader.str.startswith('GrZG7t')].net2k1.mean())
B=[]
for e in ed['branches']:
 if len(e['path'])<2:continue
 r=e['path'][1];s=S.get((e['mint'],e['wallet']))
 if s:B.append(dict(mint=e['mint'],wallet=e['wallet'],to=r['wallet'],sol=r.get('sol'),ts=r.get('bt'),sig=r.get('sig'),same_funder=r['wallet'] in s['funders'],after_sale=e['after_sale'],pooled=e['pooled']))
pd.DataFrame(B).to_csv(D/'sweeps.csv',index=False)
links=[]
for r in a:
 for s in r['snipers']:
  for x in s['exits_full'] or [{}]:
   links.append(dict(mint=r['mint'],wallet=s['wallet'],funder=s.get('last_funder'),funding=s.get('last_sig'),funded=s.get('last_amount'),fund_ts=s.get('last_bt'),buy=' '.join(s['sigs']),ticket=s.get('ticket'),tokens=s['tok_bought'],move=x.get('sig'),ts=x.get('bt'),recipients=json.dumps(x.get('recipients')),alert=r['t']))
pd.DataFrame(links).to_csv(D/'links.csv',index=False)
