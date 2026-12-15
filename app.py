from pathlib import Path

import base64, html

import streamlit as st

import pandas as pd

import plotly.express as px

import plotly.graph_objects as go

from engine import load,simulate

from community import portal
from locations import grid_label, grid_name

ROOT=Path(__file__).parent

st.set_page_config(page_title='HazardLens | Monsoon preparedness',page_icon='🌧️',layout='wide')

@st.cache_resource

def resources(): return load()

d,e,p,m=resources()

art=base64.b64encode((ROOT/'assets/monsoon.svg').read_bytes()).decode()

st.markdown('''<style>

@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;700;800&display=swap');

.stApp{background:#f5f6f0;color:#183a34} .block-container{max-width:1320px;padding:2rem 3rem 4rem} h1,h2,h3{font-family:Manrope,sans-serif!important;color:#173b32!important;letter-spacing:-.045em} p,label,button{font-family:DM Sans,sans-serif!important} [data-testid=stHeader]{background:#f5f6f0} [data-testid=stMetric]{background:#fff;border-bottom:3px solid #a6b9a4;padding:18px;border-radius:8px} [data-testid=stMetricValue]{color:#173b32} .hero{position:relative;overflow:hidden;border-radius:18px;min-height:430px;display:flex;align-items:center;background-size:cover;background-position:center;isolation:isolate;margin:10px 0 24px}.hero:before{content:'';position:absolute;inset:0;background:linear-gradient(90deg,#102e2ce8 0%,#102e2c88 52%,transparent);z-index:-1}.hero .copy{padding:48px;max-width:670px;color:white}.hero h1{color:#fff!important;font-size:clamp(38px,5vw,72px);line-height:1.02;margin:16px 0}.hero p{font-size:19px;line-height:1.6;color:#e2eee6}.eyebrow{font-size:12px;letter-spacing:.19em;font-weight:700;text-transform:uppercase}.rain{position:absolute;inset:-80px 0 0;pointer-events:none;z-index:-1;background-image:repeating-linear-gradient(108deg,transparent 0 36px,#e5f5ff40 37px,transparent 39px 67px);background-size:180px 140px;animation:rain .65s linear infinite;mask-image:linear-gradient(90deg,transparent,#000)}@keyframes rain{to{background-position:-40px 140px}}.story{padding:22px 0;border-top:1px solid #cbd5c8}.story b{font-size:21px;color:#214b3d}.small{font-size:13px;color:#536c60}.scene{position:relative;overflow:hidden;height:180px;border-radius:12px;background-size:cover;background-position:center 65%;isolation:isolate}.scene span{position:absolute;bottom:15px;left:18px;color:white;background:#173b32cc;padding:8px 12px;border-radius:6px;font-weight:700} @media(prefers-reduced-motion:reduce){.rain{animation:none}} @media(max-width:650px){.block-container{padding:1rem}.hero .copy{padding:24px}}

[data-testid="stRadio"] label p,[data-testid="stWidgetLabel"] p,[data-testid="stMetricLabel"] p,[data-testid="stMetricDelta"] {color:#173b32!important;opacity:1!important} [data-testid="stRadio"] label {color:#173b32!important} .stApp{background:linear-gradient(145deg,#e0eee7,#f5f8f3 55%,#dcebe9)} [data-testid="stHeader"]{background:#e0eee7} [data-testid="stMetric"]{min-height:120px} [data-testid="stMetricLabel"]{white-space:normal} .stButton button{font-weight:700} .stButton button[kind="primary"] p{color:white!important} .scene{height:260px}

.stApp{background:linear-gradient(135deg,#0b211e,#173c34 65%,#102a29);color:#e7f4ef} [data-testid=stHeader]{background:#0b211e} h1,h2,h3,.story b{color:#e7f4ef!important} .small{color:#c4ded5} [data-testid=stMetric]{background:#173b34;border-color:#65b9a2} [data-testid=stMetricValue],[data-testid="stRadio"] label p,[data-testid="stWidgetLabel"] p,[data-testid="stMetricLabel"] p,[data-testid="stMetricDelta"],[data-testid="stRadio"] label{color:#e7f4ef!important} .story{border-color:#41675e}

</style>''',unsafe_allow_html=True)

if 'page' not in st.session_state: st.session_state.page='Home'

def go_page(x): st.session_state.page=x

brand,nav=st.columns([1,3]); brand.markdown('### HAZARDLENS / NE'); cols=nav.columns(6)

for col,name in zip(cols,['Home','Rainfall simulator','Explore terrain','Citizen portal','Officer portal','The science']):

 col.button(name,key='nav_'+name,on_click=go_page,args=(name,),use_container_width=True,type='primary' if st.session_state.page==name else 'secondary')

page=st.session_state.page



def hero():

 st.markdown(f'<div class="hero" style="background-image:url(data:image/svg+xml;base64,{art})"><div class="rain"></div><div class="copy"><div class="eyebrow">Assam & Meghalaya · Monsoon preparedness</div><h1>When the rain rises,<br>who is at risk?</h1><p>Explore how a wetter day could change flood screening across vulnerable communities, and identify where preparedness teams should look first.</p></div></div>',unsafe_allow_html=True)

def mapfig(a,layer):

 a=a.copy(); a['location']=[grid_label(r) for r in a.itertuples()]; geo={'type':'FeatureCollection','features':[{'type':'Feature','id':r.cell_id,'properties':{},'geometry':{'type':'Polygon','coordinates':[[[r.longitude-.05,r.latitude-.05],[r.longitude+.05,r.latitude-.05],[r.longitude+.05,r.latitude+.05],[r.longitude-.05,r.latitude+.05],[r.longitude-.05,r.latitude-.05]]]}} for r in a.itertuples()]}

 if layer=='Flood screening':

  a['status']=a.apply(lambda r:'Newly flagged' if r.new else ('Flagged' if r.flag else ('No longer flagged' if r.before else 'Below threshold')),axis=1); fig=px.choropleth_map(a,geojson=geo,locations='cell_id',color='status',color_discrete_map={'Newly flagged':'#a52c29','Flagged':'#e28b43','Below threshold':'#719e85','No longer flagged':'#438bb1'},hover_name='location',hover_data={'state':True,'rain_1d_mm':':.1f','estimated_cell_population':':,.0f','cell_id':False},labels={'state':'Research zone (approx.)','rain_1d_mm':'Daily rainfall (mm)','estimated_cell_population':'Estimated residents'},opacity=.76,map_style='open-street-map',center={'lat':a.latitude.mean(),'lon':a.longitude.mean()},zoom=(9 if len(a)==1 else 6),height=530)

 else:

  col={'Terrain susceptibility':'terrain','Population':'estimated_cell_population','Rainfall':'rain_1d_mm'}[layer]; fig=px.choropleth_map(a,geojson=geo,locations='cell_id',color=col,color_continuous_scale='YlOrRd' if layer!='Rainfall' else 'Blues',hover_name='location',hover_data={'state':True,'cell_id':False},labels={'state':'Research zone (approx.)','rain_1d_mm':'Daily rainfall (mm)','estimated_cell_population':'Estimated residents'},opacity=.76,map_style='open-street-map',center={'lat':a.latitude.mean(),'lon':a.longitude.mean()},zoom=(9 if len(a)==1 else 6),height=530)

 fig.update_layout(margin=dict(l=0,r=0,t=0,b=0),legend=dict(orientation='h',y=-.02),legend_title_text='',coloraxis_colorbar_title=layer); return fig

if page=='Home':

 hero(); st.button('Start a rainfall simulation →',type='primary',on_click=go_page,args=('Rainfall simulator',)); st.markdown('## Rain does not affect every place equally.')

 a,b,c=st.columns(3)

 for col,num,title,body in [(a,'01','Water meets terrain','Low-lying river corridors and steep hills face different hazards. Rainfall alone cannot explain which areas are vulnerable.'),(b,'02','People are part of the picture','A hazard in a populated area can create greater preparedness needs than the same hazard in an uninhabited area.'),(c,'03','Prioritize before responding','Compare rainfall scenarios, locate model-flagged areas and estimate the population living within them.')]:

  col.markdown(f'<div class="story"><div class="eyebrow">{num}</div><b>{title}</b><p>{body}</p></div>',unsafe_allow_html=True)

 st.markdown('## Why Assam and Meghalaya?')

 ca,cb=st.columns(2)

 ca.markdown('### Assam · River floodplains'); ca.write('The Brahmaputra valley contains extensive low-lying floodplains. Monsoon rainfall and river conditions can threaten settlements and transport links.')

 cb.markdown('### Meghalaya · Steep hills'); cb.write('The Meghalaya plateau has steep slopes and intense monsoon rainfall. Terrain and drainage make landslide susceptibility a distinct planning concern.')

 st.markdown('### Explore the actual study footprint')

 footprint=simulate(d,e,p,m,'Both states','2022-06-16',0); st.plotly_chart(mapfig(footprint,'Terrain susceptibility'),use_container_width=True)

 st.markdown('### How we turn a landscape into a prediction')

 step=st.select_slider('Walk through our method',options=['1. Divide the map','2. Collect local data','3. Predict hazards','4. Consider people'])

 if step.startswith('1'): st.write('We divide the study footprint into 0.1° × 0.1° squares, approximately 10–11 km across. Each coloured square on the map represents one study area.')

 elif step.startswith('2'): st.write('For each square we combine rainfall, elevation, slope, soil, river distance and population data.')

 elif step.startswith('3'): st.write('XGBoost screens next-day flood events; Random Forest estimates terrain susceptibility.')

 else: st.write('We combine hazard scores with population exposure to help prioritize further assessment.')

 st.markdown('### From rainfall to a preparedness decision'); st.write('Choose a recorded weather day → add rainfall → run the trained flood model → inspect the map and population exposure.'); st.caption('Historical research simulator • 2021–2023 study data • not a live emergency forecast.')

elif page=='Rainfall simulator':

 st.markdown('# What if it rains more?'); st.write('Choose a region and a recorded day. Add extra rain to that day and see how the model changes its screening of the following day.')

 left,right=st.columns([1,2]);

 with left:

  state=st.selectbox('Research region (approx.)',['Both states','Assam','Meghalaya']); dates={'1 Feb 2022 · dry-season reference':'2022-02-01','16 Jun 2022 · monsoon reference':'2022-06-16','19 Jun 2023 · monsoon reference':'2023-06-19'}; day=st.selectbox('Recorded weather day',list(dates)); extra=st.slider('Extra rainfall on that day (mm)',0,100,50,5); st.caption('Added to each area’s recorded daily rainfall and its 3-day and 7-day totals. Region groups follow the notebook’s approximate geographic split.'); run=st.button('Run impact simulation',type='primary',use_container_width=True)

 with right:

  st.markdown(f'<div class="scene" style="background-image:url(data:image/svg+xml;base64,{art})"><div class="rain" style="opacity:{.25+extra/135}"></div><span>+{extra} mm · rainfall scenario</span></div>',unsafe_allow_html=True)

  st.caption('Illustrated monsoon landscape; rain intensity follows the selected input.')

 if run or 'scenario_v4' not in st.session_state:

  with st.spinner('Evaluating rainfall across the selected study areas…'):

   st.session_state.scenario_v4=(state,dates[day],extra,simulate(d,e,p,m,state,dates[day],extra))

  st.session_state.runs_v4=st.session_state.get('runs_v4',0)+1

 applied_state,applied_day,applied_extra,a=st.session_state.scenario_v4

 if (state,dates[day],extra)!=(applied_state,applied_day,applied_extra): st.info('Inputs changed. Press Run impact simulation to update the results.')

 st.markdown(f'**Scenario {st.session_state.runs_v4} · {applied_state} · {applied_day} · +{applied_extra} mm**'); st.markdown('## What changes under this scenario?'); x,y,z,w=st.columns(4); x.metric('Mean daily rainfall',f'{a.rain_1d_mm.mean():.1f} mm',f'+{applied_extra} mm'); y.metric('Flood-screened areas',int(a.flag.sum()),f'{int(a.flag.sum()-a.before.sum()):+d} vs recorded',delta_color='off'); z.metric('Newly flagged areas',int(a.new.sum())); w.metric('Residents in flagged areas',f'{a.loc[a.flag,"estimated_cell_population"].sum():,.0f}'); st.caption('Population is a dataset-derived estimate of residents, not predicted casualties or inundated households.')

 layer=st.selectbox('Choose what the map shows',['Flood screening','Rainfall','Terrain susceptibility','Population']); st.plotly_chart(mapfig(a,layer),use_container_width=True)

 left,right=st.columns([1,1]);

 with left:

  st.markdown('### Recorded vs simulated'); fig=go.Figure(); fig.add_bar(name='Recorded',x=['Screened areas'],y=[int(a.before.sum())],marker_color='#a5b7a8'); fig.add_bar(name='Scenario',x=['Screened areas'],y=[int(a.flag.sum())],marker_color='#d17d48'); fig.update_layout(barmode='group',height=250,margin=dict(t=10,b=10),legend=dict(orientation='h')); st.plotly_chart(fig,use_container_width=True)

 with right:

  st.markdown('### What this means'); change=int(a.flag.sum()-a.before.sum()); st.write(f'The model screens {int(a.flag.sum())} of {len(a)} studied areas under this scenario. {int(a.new.sum())} are newly flagged. The total is {abs(change)} {"higher" if change>0 else "lower" if change<0 else "different"} than the recorded scenario.' if change else f'The total screened count stays at {int(a.flag.sum())}, with {int(a.new.sum())} newly flagged areas.'); st.write('Use the map to identify locations for further field assessment. A lower model score is not proof of safety.')
  if change < 0 and applied_extra > 0:
   st.caption('Why fewer flags? This trained XGBoost model has nonlinear feature interactions and no monotonic rainfall constraint. More rain can lower some scores; the original model output is shown unchanged.')
  st.caption(f'{int((a.before & ~a.flag).sum())} previously flagged areas are now below the threshold.')

 st.markdown('### Inspect an individual study area')

 choices=a.sort_values('priority',ascending=False).reset_index(drop=True)

 idx=st.selectbox('Select an area to inspect',range(len(choices)),format_func=lambda i:grid_label(choices.iloc[i]))

 r=choices.iloc[idx]; c1,c2,c3=st.columns(3); c1.metric('Recorded rain',f'{r.recorded:.1f} mm'); c2.metric('Scenario rain',f'{r.rain_1d_mm:.1f} mm'); c3.metric('Estimated residents',f'{r.estimated_cell_population:,.0f}')

 st.write(f"Flood screening score: {r.baseline:.3f} → {r.score:.3f}. Terrain slope: {r.slope:.1f}°. River distance: {r.distance_to_river_km:.1f} km.")

 st.plotly_chart(mapfig(a[a.cell_id==r.cell_id],'Flood screening'),use_container_width=True)

 st.markdown('### Where to look first'); region_options=['All selected areas'] + sorted(a.state.unique().tolist()); priority_region=st.selectbox('Show priority locations by research zone',region_options); ranked=a[a.flag]; ranked=ranked if priority_region=='All selected areas' else ranked[ranked.state==priority_region]; top=ranked.sort_values('priority',ascending=False).head(5)
 st.caption('Ranked by combined flood score, terrain susceptibility and exposure; town names are nearby references. Research zones use the original approximate latitude/elevation rule.')

 if top.empty: st.write('No areas cross the screening threshold in this scenario.')

 for r in top.itertuples():

  with st.expander(f'{grid_label(r)} · ~{r.estimated_cell_population:,.0f} residents'):

   st.write(f'Daily rainfall: {r.rain_1d_mm:.1f} mm · distance to river: {r.distance_to_river_km:.1f} km · slope: {r.slope:.1f}°'); st.write('Preparedness consideration: verify local drainage, river conditions and access routes with field teams.'); st.link_button('Locate on map',f'https://www.openstreetmap.org/?mlat={r.latitude}&mlon={r.longitude}#map=11/{r.latitude}/{r.longitude}')

 st.download_button('Download scenario results',a[['state','latitude','longitude','recorded','rain_1d_mm','baseline','score','flag','new','estimated_cell_population']].to_csv(index=False),'hazardlens-scenario.csv','text/csv')

elif page=='Explore terrain':

 st.markdown('# The landscape behind the risk'); st.write('Landslide susceptibility is assessed from terrain and other fixed area characteristics. It does not change with the daily rainfall simulator.'); state=st.selectbox('Research region (approx.)',['Both states','Assam','Meghalaya']); a=simulate(d,e,p,m,state,'2022-06-16',0); layer=st.selectbox('Explore map layer',['Terrain susceptibility','Population','Rainfall']); st.plotly_chart(mapfig(a,layer),use_container_width=True); st.markdown('### Why terrain matters'); st.write('Steep slopes, soil, drainage and proximity to roads or rivers help distinguish areas with different susceptibility. The map shows the study’s sampled areas, not a continuous forecast for every location.')

elif page=='Citizen portal':

 portal(d)

elif page=='Officer portal':

 portal(d,officer=True)

else:

 st.markdown('# Behind the science'); st.write('The research combines historical rainfall, terrain, land cover and population information to assess flood and landslide hazards across Assam and Meghalaya.'); a,b,c=st.columns(3); a.metric('Historical records','522,522'); b.metric('Study areas',len(d)); c.metric('Study years','2021–23'); st.markdown('### Two hazards, two modelling approaches'); st.write('XGBoost screens next-day flood events using weather and geographic features. Random Forest estimates static landslide susceptibility. Population is used to contextualize preparedness priorities.'); st.markdown('### Flood model evaluation'); a,b,c=st.columns(3); a.metric('ROC-AUC',f'{m["roc_auc"]:.3f}'); b.metric('Recall',f'{m["recall"]:.1%}'); c.metric('Precision',f'{m["precision"]:.2%}'); st.write('These are the recreated application model’s chronological holdout results. The model detects many observed events but also produces many false alarms.'); st.markdown('### How the simulator works'); st.write('The application uses three complete historical reference days. Extra daily rainfall is added to the corresponding cumulative totals, derived features are recomputed, and the trained model is evaluated for every selected area. Population estimates are summed only for flagged areas. The terrain model is fixed.'); st.caption('Research-zone labels follow the notebook’s approximate latitude/elevation split, not official administrative boundaries. Town names are nearby references; map boundaries are study squares.')
