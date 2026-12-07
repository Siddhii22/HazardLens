from pathlib import Path
import pandas as pd, numpy as np, joblib, json
from train import F,L,features
ROOT=Path(__file__).parent

def load():
 d=pd.read_csv(ROOT/'data/risk.csv'); e=pd.read_csv(ROOT/'data/events.csv'); p=joblib.load(ROOT/'models/flood.joblib'); q=joblib.load(ROOT/'models/landslide.joblib'); m=json.loads((ROOT/'data/metrics.json').read_text()); l=d[L].copy(); l[L[-2:]]=l[L[-2:]].astype(str); d['terrain']=q.predict_proba(l)[:,1]; return d,e,p,m

def simulate(d,e,p,m,state,date,extra):
 a=e[e.date==date].copy(); a=a.merge(d[['cell_id','state','estimated_cell_population','terrain','exposure_norm','pop_density_clean']],on='cell_id',validate='one_to_one'); a=a[a.state.isin(['Assam','Meghalaya']) if state=='Both states' else a.state.eq(state)].copy(); a['baseline']=p.predict_proba(features(a)[F])[:,1]; a['recorded']=a.rain_1d_mm; cols=['rain_1d_mm','rain_3d_mm','rain_7d_mm']; a[cols]=a[cols]+extra; a['score']=p.predict_proba(features(a)[F])[:,1]; a['flag']=a.score>=m['threshold']; a['before']=a.baseline>=m['threshold']; a['new']=a.flag & ~a.before; a['priority']=.35*a.score+.35*a.terrain+.30*a.exposure_norm; return a
