import sqlite3, hashlib, secrets, os, io
from pathlib import Path
from datetime import datetime, timezone
import streamlit as st
import pandas as pd
from PIL import Image
import plotly.express as px
from incident import analyze, hotspots, enrich
DB=Path(os.environ.get('HAZARDLENS_DB',str(Path(__file__).parent/'community.sqlite3')))
def connect():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
 c.executescript('CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt TEXT, hash TEXT); CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, owner TEXT, created TEXT, state TEXT, lat REAL, lon REAL, kind TEXT, description TEXT, photo BLOB, status TEXT DEFAULT "Pending", note TEXT DEFAULT "");'); return c

def digest(p,s): return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),200000).hex()
def register(n,p):
 s=secrets.token_hex(16)
 try:
  with connect() as c: c.execute('INSERT INTO users VALUES(?,?,?)',(n,s,digest(p,s)))
  return True
 except sqlite3.IntegrityError: return False

def login(n,p):
 with connect() as c: r=c.execute('SELECT * FROM users WHERE name=?',(n,)).fetchone()
 return bool(r and secrets.compare_digest(r['hash'],digest(p,r['salt'])))

def photo_bytes(upload):
 if not upload:return None
 if upload.size>8*1024*1024: raise ValueError('Photo must be under 8 MB.')
 im=Image.open(upload); im.thumbnail((1200,1200)); out=io.BytesIO(); im.convert('RGB').save(out,format='JPEG',quality=85); return out.getvalue()

@st.cache_resource
def vision():
 from transformers import pipeline
 return pipeline('zero-shot-image-classification',model='openai/clip-vit-base-patch32',device=-1)

def assess(photo):
 return vision()(Image.open(io.BytesIO(photo)),candidate_labels=['a flooded road or settlement','a landslide with soil and rock debris','an ordinary scene without visible disaster damage'])

def portal(d,officer=False):
 role='officer' if officer else 'citizen'; key='auth_'+role
 st.title('Incident review desk' if officer else 'Community reporting')
 st.caption('Prototype reporting network • not connected to emergency services')
 if not st.session_state.get(key):
  with st.form('login_'+role):
   n=st.text_input('Username'); p=st.text_input('Password',type='password'); action=st.radio('Action',['Sign in'] if officer else ['Sign in','Create account'],horizontal=True); submit=st.form_submit_button('Continue')
  if submit:
   if officer:
    secret=os.environ.get('HAZARDLENS_OFFICER_PASSWORD','')
    ok=bool(secret and n=='officer' and secrets.compare_digest(p,secret))
   elif action=='Create account': ok=bool(n.strip() and len(p)>=8 and register(n.strip(),p))
   else: ok=login(n.strip(),p)
   if ok: st.session_state[key]=n.strip(); st.rerun()
   else: st.error('Unable to sign in or register. Check credentials; new passwords need 8 characters.')
  if officer: st.caption('Demo administrator sets HAZARDLENS_OFFICER_PASSWORD before launching the app.')
  return
 user=st.session_state[key]
 if st.button('Sign out',key='out_'+role): del st.session_state[key]; st.rerun()
 if not officer:
  st.subheader('Tell us what is happening')
  state=st.selectbox('State',['Assam','Meghalaya']); areas=d[d.state==state].reset_index(drop=True)
  i=st.selectbox('Nearest study area',range(len(areas)),format_func=lambda i:f'{areas.iloc[i].latitude:.1f}°N, {areas.iloc[i].longitude:.1f}°E'); r=areas.iloc[i]
  st.plotly_chart(px.scatter_map(pd.DataFrame([r]),lat='latitude',lon='longitude',zoom=9,map_style='open-street-map',height=260),use_container_width=True)
  with st.form('report'):
   kind=st.selectbox('What did you observe?',['Flood','Landslide','Other']); desc=st.text_area('Describe the incident',max_chars=1500); upload=st.file_uploader('Photo evidence (optional)',type=['jpg','jpeg','png']); send=st.form_submit_button('Submit for review',type='primary')
  if send:
   if not desc.strip(): st.error('Please describe what you observed.')
   else:
    try:
     photo=photo_bytes(upload)
     with connect() as c: cur=c.execute('INSERT INTO reports(owner,created,state,lat,lon,kind,description,photo) VALUES(?,?,?,?,?,?,?,?)',(user,datetime.now(timezone.utc).isoformat(),state,float(r.latitude),float(r.longitude),kind,desc.strip(),photo)); rid=cur.lastrowid
     st.success(f'Report #{rid} submitted for review.')
    except Exception as ex: st.error(f'Could not submit report: {ex}')
  st.subheader('My reports')
  with connect() as c: rows=c.execute('SELECT id,created,state,kind,status,note FROM reports WHERE owner=? ORDER BY id DESC',(user,)).fetchall()
  for r in rows: st.write(f"#{r['id']} · {r['kind']} · {r['state']} — **{r['status']}**"); st.caption(r['note'])
 else:
  with connect() as c: rows=[dict(r) for r in c.execute('SELECT * FROM reports ORDER BY id DESC')]
  a,b,c=st.columns(3); a.metric('Reports',len(rows)); b.metric('Pending',sum(r['status']=='Pending' for r in rows)); c.metric('Reviewed',sum(r['status']!='Pending' for r in rows))
  if not rows: st.info('No reports yet. Submit one through the citizen portal.'); return
  df=enrich(pd.DataFrame(rows),d)
  st.markdown('### Command centre')
  active=hotspots(df[df.status.isin(['Pending','Needs field verification','Reviewed — plausible'])]); clustered=active[active.cluster>=0]
  x,y,z=st.columns(3); x.metric('Potential hotspots',clustered.cluster.nunique()); y.metric('Reports in hotspots',len(clustered)); z.metric('Assistance signals',int((df.review_priority=='Review promptly').sum()))
  st.caption('Hotspots group two or more active reports within 15 km using DBSCAN. Reports are not independent confirmation.')
  if not clustered.empty:
   clustered=clustered.copy(); clustered['hotspot']=clustered.cluster.map(lambda n:f'Hotspot {n+1}')
   st.plotly_chart(px.scatter_map(clustered,lat='lat',lon='lon',color='hotspot',hover_name='kind',zoom=6,map_style='open-street-map'),use_container_width=True)
  st.markdown('### Review queue')
  queue=df.assign(urgent=df.review_priority.eq('Review promptly')).sort_values(['urgent','risk_score_weighted'],ascending=False)
  st.dataframe(queue[['id','state','kind','status','review_priority','risk_score_weighted']],hide_index=True,use_container_width=True)
  export=queue[['id','created','state','lat','lon','kind','status','review_priority','risk_score_weighted','estimated_cell_population']]
  st.download_button('Download incident brief (CSV)',export.to_csv(index=False),'incident-brief.csv','text/csv')
  st.plotly_chart(px.scatter_map(df,lat='lat',lon='lon',color='status',hover_name='kind',zoom=6,map_style='open-street-map'),use_container_width=True)
  selected=st.selectbox('Review report',queue.id.tolist()); r=next(r for r in rows if r['id']==selected)
  st.write(r['kind'],r['state'],r['created']); st.text(r['description']); insight=analyze(r['description']); st.markdown('#### Text screening'); st.write('Suggested incident:',insight['type']); st.write('Reported signals:',insight['signals']); st.write('Review suggestion:',insight['priority']); st.caption('Keyword-based NLP screening; officer interpretation required.'); st.caption('Location is citizen-selected study area, not verified GPS.')
  match=d[(d.latitude==r['lat'])&(d.longitude==r['lon'])];
  if not match.empty: st.metric('Estimated residents in study area',f"{match.iloc[0].estimated_cell_population:,.0f}")
  if r['photo']:
   st.image(r['photo'],width=420)
   if st.button('AI image screening (optional)'):
    try:
     with st.spinner('Running image classifier…'): result=assess(r['photo'])
     for item in result: st.write(item['label'],f"{item['score']:.1%}")
     st.caption('Zero-shot image similarity, not authenticity or calibrated confidence.')
    except Exception: st.info('Image model unavailable. Install optional CV dependencies in a supported Python environment; manual review remains available.')
  status=st.selectbox('Review decision',['Pending','Needs field verification','Reviewed — plausible','Dismissed'],index=['Pending','Needs field verification','Reviewed — plausible','Dismissed'].index(r['status'])); note=st.text_area('Review note',value=r['note'],key=f'note{selected}')
  if st.button('Save review',type='primary'):
   with connect() as c: c.execute('UPDATE reports SET status=?,note=? WHERE id=?',(status,note,selected))
   st.rerun()
