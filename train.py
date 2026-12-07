import pandas as pd, numpy as np, joblib, json, sys
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler,OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score,average_precision_score,precision_recall_curve,confusion_matrix,precision_score,recall_score
from xgboost import XGBClassifier
from pathlib import Path
ROOT=Path(__file__).parent
F='rain_1d_mm rain_3d_mm rain_7d_mm rain_ratio_1d_3d rain_intensity_acc elevation slope aspect TWI SPI distance_to_river_km distance_to_road_km elevation_twi_ratio dist_river_slope ndvi population_density_2020 month day_of_year is_monsoon soil_type land_cover_class'.split()
L='elevation slope aspect TWI SPI distance_to_river_km distance_to_road_km ndvi rain_7d_mm soil_type land_cover_class'.split()
def features(d):
 d=d.copy(); t=pd.to_datetime(d.date,format="mixed",dayfirst=False); d['month']=t.dt.month; d['day_of_year']=t.dt.dayofyear; d['is_monsoon']=d.month.isin([5,6,7,8,9]).astype(int); d['rain_ratio_1d_3d']=np.where(d.rain_3d_mm>0,d.rain_1d_mm/(d.rain_3d_mm+1e-5),0); d['rain_intensity_acc']=d.rain_3d_mm-d.rain_1d_mm; d['elevation_twi_ratio']=d.elevation/(d.TWI+1e-5); d['dist_river_slope']=d.distance_to_river_km*(d.slope+1e-5); return d

def prep(cols):
 return ColumnTransformer([('num',make_pipeline(SimpleImputer(strategy='median'),StandardScaler()),cols[:-2]),('cat',make_pipeline(SimpleImputer(strategy='most_frequent'),OneHotEncoder(handle_unknown='ignore',sparse_output=False)),cols[-2:])])
def main(path):
 d=pd.read_csv(path); d['date']=pd.to_datetime(d.date,format='%d-%m-%Y'); d=features(d); lookup=d[['cell_id','date','flood_label']].rename(columns={'date':'target_date','flood_label':'target'}); d['target_date']=d.date+pd.Timedelta(days=1); a=d.merge(lookup,on=['cell_id','target_date']); tr=a.target_date<'2022-07-01'; va=(a.date>='2022-07-01')&(a.target_date<'2023-01-01'); te=a.date>='2023-01-01'; p=make_pipeline(prep(F),XGBClassifier(scale_pos_weight=272.7780074568463,max_depth=6,learning_rate=.13385568621072955,n_estimators=72,subsample=.7168578594140873,colsample_bytree=.7465447373174767,min_child_weight=5.104629857953324,gamma=3.925879806965068,reg_lambda=.034587052147518116,random_state=42,n_jobs=4)); p.fit(a.loc[tr,F],a.loc[tr,'target']); v=p.predict_proba(a.loc[va,F])[:,1]; _,r,t=precision_recall_curve(a.loc[va,'target'],v); threshold=float(t[np.where(r[:-1]>=.75)[0][-1]]); y=a.loc[te,'target']; s=p.predict_proba(a.loc[te,F])[:,1]; pred=s>=threshold; metrics=dict(roc_auc=roc_auc_score(y,s),pr_auc=average_precision_score(y,s),precision=precision_score(y,pred,zero_division=0),recall=recall_score(y,pred),threshold=threshold,confusion=confusion_matrix(y,pred).tolist()); joblib.dump(p,ROOT/'models/flood.joblib'); c=pd.read_csv(ROOT/'data/risk.csv'); c[L[-2:]]=c[L[-2:]].astype(str); q=make_pipeline(prep(L),RandomForestClassifier(n_estimators=150,max_depth=10,random_state=42)); q.fit(c[L],c.landslide_static); joblib.dump(q,ROOT/'models/landslide.joblib'); d.sort_values('date').groupby('cell_id').tail(1).to_csv(ROOT/'data/scenarios.csv',index=False); (ROOT/'data/metrics.json').write_text(json.dumps(metrics,indent=2)); print(metrics)
if __name__=='__main__': main(sys.argv[1])
