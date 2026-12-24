"""Does news coverage say anything the stats model misses? Last winter, coverage counted up to each commitment. It does, a little (0.37 to 0.43 on 173 players), but build.py leaves it out: it rated famous players 99 and quiet ones 50."""
import json,numpy as np,csv,sys; sys.path.insert(0,'pipeline')
from history import *; from reader import Reader; from scipy.stats import spearmanr,rankdata
teams=json.load(open('data/teams.json',encoding='utf-8'));tid={t['name']:i for i,t in teams.items()}
ps=[{'id':r['athlete_id'],'name':f"{r['first_name']} {r['last_name']}",'team':r['team'],'t':tid.get(r['team']),'g':GROUP.get(r['position'])} for r in csv.DictReader(open('data/raw/rosters_2025.csv',encoding='utf-8'))]
R=Reader(ps,teams);P={p['id']:p for p in ps};T={i:(g,p,t) for i,g,p,t in json.load(open('data/raw/rating_test.json'))}
rows=[]
for i,hs in json.load(open('data/raw/old_rumors.json',encoding='utf-8')).items():
    if i not in T: continue
    when=None;src=[]
    for at,t,s in hs:
        rs=[r for r in R.read(t,P[i]['team']) if r['p']['id']==i]
        if any(k=='commit' for r in rs for _,k in r['schools']): when=at;break
        if rs: src.append((s,t))
    if when: rows.append((T[i][0],T[i][1],T[i][2],np.log1p(voices(src)),program(teams,P[i]['t'],2025)))
p,t,b,o=[np.array([r[k] for r in rows]) for k in (1,2,3,4)]
z=lambda v:(v-v.mean())/v.std()
print(len(rows),'model',spearmanr(p,t)[0].round(3),'buzz',spearmanr(b,t)[0].round(3),'both',[(w,spearmanr(z(p)+w*z(b),t)[0].round(3)) for w in(.1,.2,.3,.5,.8)],'buzz vs model',spearmanr(b,p)[0].round(2))
A=np.column_stack([z(p),z(b),z(o),np.ones(len(p))]);c,res,_,_=np.linalg.lstsq(A,z(t),rcond=None);e=z(t)-A@c;se=np.sqrt(np.diag(np.linalg.inv(A.T@A))*e.var());print('coef model,buzz,origin',c.round(2),'t',(c/se).round(1))
