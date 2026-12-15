import re
import pandas as pd
from sklearn.cluster import DBSCAN
import numpy as np

def analyze(text):
 t=text.casefold()
 groups={'Flood':r'\bflood\w*|waterlog\w*|water entered|overflow|बाढ़|पानी भर','Landslide':r'landslide|mudslide|slope collapse|rockfall|भूस्खलन','Road access':r'road|bridge|blocked|सड़क','Housing':r'house|home|building|घर','Assistance':r'trapped|stranded|rescue|need help|injur|फंसे|मदद'}
 hits=[k for k,v in groups.items() if re.search(v,t)]
 return {'type':', '.join(k for k in hits if k in ['Flood','Landslide']) or 'Unclear','signals':', '.join(k for k in hits if k not in ['Flood','Landslide']) or 'None detected','priority':'Review promptly' if 'Assistance' in hits else 'Standard review'}

def hotspots(df):
 a=df[df.status!='Dismissed'].copy()
 if a.empty:return a.assign(cluster=pd.Series(dtype=int))
 a['cluster']=DBSCAN(eps=15/6371.0088,min_samples=2,metric='haversine').fit_predict(np.radians(a[['lat','lon']].astype(float)))
 return a

def enrich(df,d):
 # Report state is a citizen selection, while dataset state is a heuristic.
 cols=['latitude','longitude','estimated_cell_population','risk_score_weighted','terrain']
 a=df.merge(d[cols],left_on=['lat','lon'],right_on=['latitude','longitude'],how='left',validate='many_to_one')
 a['review_priority']=[analyze(t)['priority'] for t in a.description]
 return a
