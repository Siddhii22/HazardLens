import sqlite3, hashlib, secrets, os, io
from pathlib import Path
from datetime import datetime, timezone
import streamlit as st
import pandas as pd
from PIL import Image
import plotly.express as px
from incident import analyze, hotspots, enrich
from locations import available_towns, nearby_grids, grid_label, grid_name

DB = Path(os.environ.get('HAZARDLENS_DB', str(Path(__file__).parent/'community.sqlite3')))
STATUSES = ['Pending', 'Needs field verification', 'Reviewed — plausible', 'Dismissed']


def connect():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    c.executescript('CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt TEXT, hash TEXT); CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, owner TEXT, created TEXT, state TEXT, lat REAL, lon REAL, kind TEXT, description TEXT, photo BLOB, status TEXT DEFAULT "Pending", note TEXT DEFAULT "", locality TEXT DEFAULT "", cell_id TEXT DEFAULT "");')
    # Upgrade old databases in place without deleting existing reports.
    with c:
        c.execute('BEGIN IMMEDIATE')
        columns = {r['name'] for r in c.execute('PRAGMA table_info(reports)')}
        for name in ('locality', 'cell_id'):
            if name not in columns:
                c.execute(f'ALTER TABLE reports ADD COLUMN {name} TEXT DEFAULT ""')
    return c


def digest(p, s):
    return hashlib.pbkdf2_hmac('sha256', p.encode(), bytes.fromhex(s), 200000).hex()


def register(n, p):
    s = secrets.token_hex(16)
    try:
        with connect() as c:
            c.execute('INSERT INTO users VALUES(?,?,?)', (n, s, digest(p, s)))
        return True
    except sqlite3.IntegrityError:
        return False


def login(n, p):
    with connect() as c:
        r = c.execute('SELECT * FROM users WHERE name=?', (n,)).fetchone()
    return bool(r and secrets.compare_digest(r['hash'], digest(p, r['salt'])))


def delete_report(report_id, *, owner=None, officer=False):
    # The caller must be authenticated. Citizens can delete only their own reports.
    with connect() as c:
        if officer:
            result = c.execute('DELETE FROM reports WHERE id=?', (report_id,))
        elif owner:
            result = c.execute('DELETE FROM reports WHERE id=? AND owner=?', (report_id, owner))
        else:
            raise PermissionError('Authentication required')
        return result.rowcount == 1


def photo_bytes(upload):
    if not upload:
        return None
    if upload.size > 8*1024*1024:
        raise ValueError('Photo must be under 8 MB.')
    im = Image.open(upload)
    im.thumbnail((1200, 1200))
    out = io.BytesIO()
    im.convert('RGB').save(out, format='JPEG', quality=85)
    return out.getvalue()


# Balanced sets of text prompts. These are NOT reference images or fine-tuning.
PROMPTS = {
    'Flood': [
        'a photograph of a flooded residential street with muddy water covering the entire road',
        'a photograph of people walking through deep standing water between houses',
        'a photograph of an inundated road and buildings surrounded by floodwater',
    ],
    'Landslide': [
        'a photograph of a collapsed hillside with soil and rock debris',
        'a photograph of a landslide blocking a mountain road',
        'a photograph of a mudslide with fallen earth and rocks',
    ],
    'No visible disaster': [
        'a photograph of an ordinary dry asphalt road with traffic',
        'a photograph of a dry residential street with pedestrians and houses',
        'a photograph of a peaceful river flowing between natural banks',
    ],
}
# Conservative review rule, not a validated accuracy or authenticity threshold.
MIN_MATCH = 0.80
MIN_MARGIN = 0.25


@st.cache_resource
def vision():
    from transformers import pipeline
    return pipeline('zero-shot-image-classification', model='openai/clip-vit-base-patch32', device=-1)


def screen_scores(raw):
    by_prompt = {item['label']: float(item['score']) for item in raw}
    scores = {category: sum(by_prompt[prompt] for prompt in prompts) for category, prompts in PROMPTS.items()}
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    (best, score), (_, runner_up) = ranked[:2]
    if score < MIN_MATCH or score - runner_up < MIN_MARGIN:
        decision = 'Uncertain — manual review needed'
    elif best == 'No visible disaster':
        decision = 'No clear disaster pattern in this photo — manual review'
    else:
        decision = f'Possible {best.lower()} pattern — field verification needed'
    return {'decision': decision, 'scores': ranked}


def assess(photo):
    with Image.open(io.BytesIO(photo)) as im:
        raw = vision()(im.convert('RGB'), candidate_labels=[p for prompts in PROMPTS.values() for p in prompts], hypothesis_template="{}")
    return screen_scores(raw)


def report_location(row):
    return row['locality'] or f"{grid_name(row['lat'], row['lon'])} (older report)"


def delete_control(report_id, role, owner):
    with st.expander('Delete this report'):
        st.caption('Permanently removes this report and its uploaded photo.')
        approved = st.checkbox('Confirm deletion', key=f'del_confirm_{role}_{report_id}_{owner}')
        if st.button('Delete report', key=f'del_{role}_{report_id}_{owner}', disabled=not approved):
            if delete_report(report_id, owner=owner, officer=(role == 'officer')):
                st.session_state.pop(f'screen_{report_id}', None)
                st.session_state['report_notice'] = f'Report #{report_id} deleted.'
                st.rerun()
            else:
                st.error('Report no longer exists or you do not have permission.')


def portal(d, officer=False):
    role = 'officer' if officer else 'citizen'
    key = 'auth_'+role
    st.title('Incident review desk' if officer else 'Community reporting')
    st.caption('Prototype reporting network • not connected to emergency services')
    if not st.session_state.get(key):
        with st.form('login_'+role):
            n = st.text_input('Username')
            p = st.text_input('Password', type='password')
            action = st.radio('Action', ['Sign in'] if officer else ['Sign in', 'Create account'], horizontal=True)
            submit = st.form_submit_button('Continue')
        if submit:
            if officer:
                secret = os.environ.get('HAZARDLENS_OFFICER_PASSWORD', '')
                ok = bool(secret and n.strip() == 'officer' and secrets.compare_digest(p, secret))
            elif action == 'Create account':
                ok = bool(n.strip() and len(p) >= 8 and register(n.strip(), p))
            else:
                ok = login(n.strip(), p)
            if ok:
                st.session_state[key] = n.strip()
                st.rerun()
            else:
                st.error('Unable to sign in or register. Check credentials; new passwords need 8 characters.')
        if officer:
            st.caption('Demo administrator sets HAZARDLENS_OFFICER_PASSWORD before launching the app.')
        return

    user = st.session_state[key]
    if st.button('Sign out', key='out_'+role):
        del st.session_state[key]
        for item in list(st.session_state):
            if item.startswith('screen_'):
                del st.session_state[item]
        st.rerun()
    notice = st.session_state.pop('report_notice', '')
    if notice:
        st.success(notice)

    if not officer:
        st.subheader('Tell us what is happening')
        state = st.selectbox('State of the incident', ['Assam', 'Meghalaya'], key='report_state')
        towns = available_towns(d, state)
        manual = 'Other village / locality (select grid manually)'
        town = st.selectbox('Nearest town or city', [*towns, manual], key=f'town_{state}')
        if town == manual:
            areas = d.sort_values(['latitude', 'longitude']).reset_index(drop=True)
            st.caption('Find the nearest study cell using its map reference and coordinates.')
        else:
            areas = nearby_grids(d, *towns[town]).head(8)
            st.caption('The closest study grid is selected automatically. You may choose another nearby grid.')
        selectable = areas.set_index('cell_id', drop=False)
        def option(cell):
            row = selectable.loc[cell]
            suffix = f" · {row.town_distance_km:.1f} km from {town}" if 'town_distance_km' in selectable else ''
            return grid_label(row)+suffix
        cell = st.selectbox('Study grid (used for mapping and hotspot detection)', selectable.index.tolist(), format_func=option, key=f'grid_{state}_{town}')
        grid = selectable.loc[cell]
        st.plotly_chart(px.scatter_map(pd.DataFrame([grid]), lat='latitude', lon='longitude', zoom=10, map_style='open-street-map', height=280), use_container_width=True)
        st.caption(f'Grid centre: {grid.latitude:.1f}°N, {grid.longitude:.1f}°E. This is a selected study cell, not exact GPS.')
        with st.form('report'):
            detail = st.text_input('Village / neighbourhood / landmark'+(' (required)' if town == manual else ' (optional)'), max_chars=120)
            kind = st.selectbox('What did you observe?', ['Flood', 'Landslide', 'Other'])
            desc = st.text_area('Describe the incident', max_chars=1500)
            upload = st.file_uploader('Photo evidence (optional)', type=['jpg', 'jpeg', 'png'])
            send = st.form_submit_button('Submit for review', type='primary')
        if send:
            if not desc.strip():
                st.error('Please describe what you observed.')
            elif town == manual and not detail.strip():
                st.error('Please enter the name of your locality or landmark.')
            else:
                try:
                    photo = photo_bytes(upload)
                    locality = detail.strip() if town == manual else (f'{detail.strip()}, {town}' if detail.strip() else town)
                    with connect() as c:
                        cur = c.execute('INSERT INTO reports(owner,created,state,lat,lon,kind,description,photo,locality,cell_id) VALUES(?,?,?,?,?,?,?,?,?,?)', (user, datetime.now(timezone.utc).isoformat(), state, float(grid.latitude), float(grid.longitude), kind, desc.strip(), photo, locality, str(cell)))
                        rid = cur.lastrowid
                    st.success(f'Report #{rid} submitted for review.')
                except Exception as ex:
                    st.error(f'Could not submit report: {ex}')
        st.subheader('My reports')
        with connect() as c:
            rows = c.execute('SELECT id,created,state,lat,lon,kind,status,note,locality,cell_id FROM reports WHERE owner=? ORDER BY id DESC', (user,)).fetchall()
        if not rows:
            st.caption('No reports submitted yet.')
        for r in rows:
            st.write(f"#{r['id']} · {r['kind']} · {report_location(r)}, {r['state']} — **{r['status']}**")
            st.caption(f"Grid: {r['cell_id'] or str(r['lat'])+'_'+str(r['lon'])}")
            if r['note']:
                st.caption(r['note'])
            delete_control(r['id'], role, user)
        return

    with connect() as c:
        rows = [dict(r) for r in c.execute('SELECT * FROM reports ORDER BY id DESC')]
    a, b, c = st.columns(3)
    a.metric('Reports', len(rows))
    b.metric('Pending', sum(r['status'] == 'Pending' for r in rows))
    c.metric('Reviewed', sum(r['status'] != 'Pending' for r in rows))
    if not rows:
        st.info('No reports yet. Submit one through the citizen portal.')
        return
    df = enrich(pd.DataFrame(rows), d)
    df['location'] = [report_location(r) for r in rows]
    df['grid'] = df.apply(lambda r: r.cell_id or f'{r.lat}_{r.lon}', axis=1)
    st.markdown('### Command centre')
    active = hotspots(df[df.status.isin(['Pending', 'Needs field verification', 'Reviewed — plausible'])])
    clustered = active[active.cluster >= 0]
    x, y, z = st.columns(3)
    x.metric('Potential hotspots', clustered.cluster.nunique())
    y.metric('Reports in hotspots', len(clustered))
    z.metric('Assistance signals', int((df.review_priority == 'Review promptly').sum()))
    st.caption('DBSCAN groups two or more active reports within 15 km using the selected grid centres.')
    if not clustered.empty:
        clustered = clustered.copy()
        clustered['hotspot'] = clustered.cluster.map(lambda n: f'Hotspot {n+1}')
        st.plotly_chart(px.scatter_map(clustered, lat='lat', lon='lon', color='hotspot', hover_name='location', hover_data=['kind', 'grid', 'state'], zoom=6, map_style='open-street-map'), use_container_width=True)
    st.markdown('### Review queue')
    queue = df.assign(urgent=df.review_priority.eq('Review promptly')).sort_values(['urgent', 'risk_score_weighted'], ascending=False)
    st.dataframe(queue[['id', 'location', 'state', 'grid', 'kind', 'status', 'review_priority', 'risk_score_weighted']], hide_index=True, use_container_width=True)
    export = queue[['id', 'created', 'location', 'state', 'grid', 'lat', 'lon', 'kind', 'status', 'review_priority', 'risk_score_weighted', 'estimated_cell_population']]
    st.download_button('Download incident brief (CSV)', export.to_csv(index=False), 'incident-brief.csv', 'text/csv')
    st.plotly_chart(px.scatter_map(df, lat='lat', lon='lon', color='status', hover_name='location', hover_data=['kind', 'grid', 'state'], zoom=6, map_style='open-street-map'), use_container_width=True)
    options = queue.set_index('id')
    selected = st.selectbox('Review report', queue.id.tolist(), format_func=lambda rid: f"#{rid} · {options.loc[rid, 'location']} · {options.loc[rid, 'kind']}")
    r = next(r for r in rows if r['id'] == selected)
    st.write(r['kind'], f"{report_location(r)}, {r['state']}", r['created'])
    st.caption(f"Grid: {r['cell_id'] or str(r['lat'])+'_'+str(r['lon'])} | citizen-selected, not verified GPS")
    st.text(r['description'])
    insight = analyze(r['description'])
    st.markdown('#### Text screening')
    st.write('Suggested incident:', insight['type'])
    st.write('Reported signals:', insight['signals'])
    st.write('Review suggestion:', insight['priority'])
    st.caption('Keyword-based NLP screening; officer interpretation required.')
    match = d[(d.latitude == r['lat']) & (d.longitude == r['lon'])]
    if not match.empty:
        st.metric('Estimated residents in study area', f"{match.iloc[0].estimated_cell_population:,.0f}")
    if r['photo']:
        st.image(r['photo'], width=420)
        screen_key = f'screen_{selected}'
        # Hash the image too: SQLite may reuse a deleted report ID.
        photo_id = hashlib.sha256(r['photo']).hexdigest()
        if st.button('AI image screening (optional)', key=f'cv_{selected}'):
            try:
                with st.spinner('Running CLIP image screening…'):
                    st.session_state[screen_key] = (photo_id, assess(r['photo']))
            except Exception:
                st.session_state.pop(screen_key, None)
                st.info('Image model unavailable. Manual review remains available.')
        stored = st.session_state.get(screen_key)
        if stored and stored[0] == photo_id:
            result = stored[1]
            st.info(result['decision'])
            for name, score in result['scores']:
                st.write(f'{name}: {score:.1%} relative image match')
                st.progress(float(min(1, max(0, score))))
            st.caption('Conservative review rule: 80% lead score and 25 percentage-point margin; not calibrated confidence, authenticity, or automatic verification.')
    review_key = f"{selected}_{r['created']}"
    status = st.selectbox('Review decision', STATUSES, index=STATUSES.index(r['status']) if r['status'] in STATUSES else 0, key=f'status_{review_key}')
    note = st.text_area('Review note', value=r['note'], key=f'note_{review_key}')
    if st.button('Save review', type='primary'):
        with connect() as c:
            c.execute('UPDATE reports SET status=?,note=? WHERE id=?', (status, note, selected))
        st.rerun()
    delete_control(selected, role, user)
