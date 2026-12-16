"""Builds compact per-edition player JSON files for the FIFA/PES companion app."""
import json, re, unicodedata, os, collections
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DS = os.environ.get('DATASETS', os.path.join(ROOT, 'datasets'))
OUT = os.environ.get('OUT', os.path.join(ROOT, 'data'))
os.makedirs(OUT, exist_ok=True)

FIFA_POS = {'GK','CB','LB','RB','LWB','RWB','CDM','CM','CAM','LM','RM','LW','RW','ST','CF'}
PES2FIFA = {'GK':'GK','CB':'CB','LB':'LB','RB':'RB','DMF':'CDM','CMF':'CM','AMF':'CAM','LMF':'LM','RMF':'RM','LWF':'LW','RWF':'RW','CF':'ST','SS':'CF'}
CN_POS = {'中锋':'CF','中后卫':'CB','中前卫':'CMF','门将':'GK','后腰':'DMF','前腰':'AMF','左边锋':'LWF','右边锋':'RWF','右后卫':'RB','左后卫':'LB','右前卫':'RMF','影锋':'SS','左前卫':'LMF'}


def feats(o, a, g, gk):
    o = np.asarray(o, float); a = np.asarray(a, float); g = np.asarray(g, float); gk = np.asarray(gk, float)
    return np.column_stack([np.ones_like(o), o, o**2, o**3, a, a**2, a*o, g, g*a, gk])


def fit(df, col, floor):
    x = df[(df[col] > 0) & df.overall.notna() & df.age.notna()]
    X = feats(x.overall, x.age, x.potential - x.overall, x.gk)
    b, *_ = np.linalg.lstsq(X, np.log(np.maximum(x[col].values, floor)), rcond=None)
    return b


def predict(b, df):
    return np.exp(feats(df.overall, df.age, df.potential - df.overall, df.gk) @ b)


def knn_table(ref, col):
    ref = ref[(ref[col] > 0) & ref.overall.notna() & ref.age.notna()]
    t = collections.defaultdict(list)
    for o, a, g, v in zip(ref.overall.astype(int), ref.age.astype(int).clip(upper=38), ref.gk.astype(int), ref[col]):
        t[(o, a, g)].append(v)
    return {k: float(np.median(v)) for k, v in t.items()}, float(ref[col].max())


def knn_predict(table, mx, df):
    out = []
    for o, a, g in zip(df.overall.astype(int), df.age.astype(int).clip(upper=38), df.gk.astype(int)):
        v = None
        for gg, f in ((g, 1.0), (1 - g, 0.6 if g else 1.0)):
            for r in range(0, 14):
                vals = [table[(o + do, a + da, gg)] for do in range(-r, r + 1) for da in range(-r, r + 1)
                        if abs(do) + abs(da) == r and (o + do, a + da, gg) in table]
                if vals:
                    v = float(np.median(vals)) * f
                    break
            if v is not None:
                break
        if v is None:
            v = 1000.0
        out.append(min(v, mx))
    return np.array(out)


def nrm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]+', ' ', s).strip()


def money(s):
    s = str(s).replace('€', '').strip()
    if s in ('', 'nan', 'N/A'): return 0
    m = 1
    if s.endswith('M'): m, s = 1e6, s[:-1]
    elif s.endswith('K'): m, s = 1e3, s[:-1]
    try: return float(s) * m
    except ValueError: return 0


def clean_pos(lst):
    out = []
    for p in lst:
        p = str(p).strip().upper()
        if p in FIFA_POS and p not in out: out.append(p)
    return out



PT = {'Brazil':'Brasil','Italy':'Itália','Spain':'Espanha','England':'Inglaterra','Germany':'Alemanha','France':'França','Austria':'Áustria','Switzerland':'Suíça',
      'Greece':'Grécia','Russia':'Rússia','Ukraine':'Ucrânia','South Africa':'África do Sul','China PR':'China','India':'Índia','Chile':'Chile','Uruguay':'Uruguai',
      'Peru':'Peru','Venezuela':'Venezuela','Saudi Arabia':'Arábia Saudita','United Arab Emirates':'Emirados Árabes','Scotland':'Escócia','Argentina':'Argentina','Belgium':'Bélgica','Ecuador':'Equador','Colombia':'Colômbia','Japan':'Japão','Korea Republic':'Coreia do Sul','Mexico':'México','United States':'EUA','Netherlands':'Holanda','Turkey':'Turquia','Denmark':'Dinamarca','Norway':'Noruega','Sweden':'Suécia','Poland':'Polônia','Croatia':'Croácia','Czech Republic':'Tchéquia','Romania':'Romênia','Paraguay':'Paraguai','Bolivia':'Bolívia','Cyprus':'Chipre','Hungary':'Hungria','Israel':'Israel','Qatar':'Catar','Egypt':'Egito','Australia':'Austrália'}
BIG = {('Serie A','Italy'),('Premier League','England'),('Bundesliga','Germany'),('Ligue 1','France'),('La Liga','Spain')}

def fix_leagues(df):
    if 'lid' not in df.columns: return df
    df = df.copy()
    cnt = {}
    for (lg, lid), g in df.groupby(['league', 'lid']):
        cnt[(lg, lid)] = g.nation.mode().iat[0] if len(g) else ''
    country = pd.Series([cnt.get((a, b), '') for a, b in zip(df.league, df.lid)], index=df.index)
    out = []
    groups = df.assign(country=country).groupby('league').country.nunique()
    multi = set(groups[groups > 1].index)
    for lg, ct in zip(df.league, country):
        if lg in multi and (lg, ct) not in BIG:
            out.append('Brasileirão Série A' if (ct == 'Brazil' and lg == 'Serie A') else f"{lg} ({PT.get(ct, ct)})")
        else:
            out.append(lg)
    df['league'] = out
    return df.drop(columns=['lid'])

def write(key, df, value_b=None, wage_b=None, extra_meta=None):
    """df columns: id,name,lname,pos(list),overall,potential,age,club,league,level,nation,value,wage,contract,pac..phy,src"""
    df = fix_leagues(df.copy())
    df['gk'] = df['pos'].map(lambda p: 1.0 if p and p[0] == 'GK' else 0.0)
    df['club'] = df['club'].fillna('').astype(str).str.strip()
    df.loc[df.club == '', 'league'] = 'Sem clube'
    df.loc[df.club == '', 'club'] = 'Sem clube (livre)'
    df['league'] = df['league'].fillna('Outros').astype(str).str.strip().replace('', 'Outros')
    # estimate missing values/wages
    df['value'] = pd.to_numeric(df['value'], errors='coerce').fillna(0).astype(float)
    df['wage'] = pd.to_numeric(df['wage'], errors='coerce').fillna(0).astype(float)
    for k in ('overall','potential','age'): df[k] = pd.to_numeric(df[k], errors='coerce')
    df = df[df.overall.notna() & df.age.notna()]
    df['potential'] = df.potential.fillna(df.overall)
    ref = df if value_b is None else value_b
    ref = ref.assign(gk=ref['pos'].map(lambda p: 1.0 if p and p[0] == 'GK' else 0.0))
    miss = ~(df.value > 0)
    if miss.any():
        t, mx = knn_table(ref, 'value'); df.loc[miss, 'value'] = knn_predict(t, mx, df[miss])
    missw = ~(df.wage > 0)
    if missw.any():
        t, mx = knn_table(ref, 'wage'); df.loc[missw, 'wage'] = knn_predict(t, mx, df[missw])
    df = df.sort_values(['overall', 'value'], ascending=False)
    clubs, leagues, nations = {}, {}, {}
    cl_rows, lg_rows, na_rows = [], [], []
    rows = []
    for r in df.itertuples(index=False):
        lg = r.league
        if lg not in leagues:
            leagues[lg] = len(lg_rows); lg_rows.append(lg)
        ck = (r.club, lg)
        if ck not in clubs:
            clubs[ck] = len(cl_rows); cl_rows.append([r.club, leagues[lg]])
        na = r.nation if isinstance(r.nation, str) and r.nation else '—'
        if na not in nations:
            nations[na] = len(na_rows); na_rows.append(na)
        def i(v):
            return int(v) if v == v and v is not None else 0
        ln = r.lname if isinstance(r.lname, str) and nrm(r.lname) != nrm(r.name) else ''
        rows.append([i(r.id), r.name, ln, ' '.join(r.pos) or 'CM', i(r.overall), i(max(r.potential, r.overall)), i(r.age),
                     clubs[ck], nations[na], int(round(r.value / 1000)), int(round(r.wage / 100)) , i(r.contract),
                     i(r.pac), i(r.sho), i(r.pas), i(r.dri), i(r.dfn), i(r.phy), i(r.src)])
    meta = {'key': key, 'count': len(rows),
            'cols': ['id','n','ln','pos','ovr','pot','age','c','na','v','w','ct','pac','sho','pas','dri','def','phy','src'],
            'units': {'v': 'mil €', 'w': 'centenas de € por semana'}}
    if extra_meta: meta.update(extra_meta)
    with open(f'{OUT}/{key}.json', 'w', encoding='utf-8') as f:
        f.write('{"meta":' + json.dumps(meta, ensure_ascii=False) + ',\n"leagues":' + json.dumps(lg_rows, ensure_ascii=False)
                + ',\n"clubs":' + json.dumps(cl_rows, ensure_ascii=False) + ',\n"nations":' + json.dumps(na_rows, ensure_ascii=False)
                + ',\n"rows":[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows) + '\n]}\n')
    print(key, len(rows), 'players', len(cl_rows), 'clubs', round(os.path.getsize(f'{OUT}/{key}.json') / 1e6, 2), 'MB')
    return df


# ---------- FIFA 15 - FC 24 (and FC 26) — sofifa schema ----------
def sofifa_frame(x):
    return pd.DataFrame({
        'id': x.player_id, 'name': x.short_name, 'lname': x.long_name,
        'pos': x.player_positions.fillna('').map(lambda s: clean_pos(s.split(','))),
        'overall': x.overall, 'potential': x.potential, 'age': x.age,
        'club': x.club_name, 'league': x.league_name, 'nation': x.nationality_name,
        'value': x.value_eur.fillna(0), 'wage': x.wage_eur.fillna(0),
        'contract': x.club_contract_valid_until_year.fillna(0),
        'pac': x.pace, 'sho': x.shooting, 'pas': x.passing, 'dri': x.dribbling, 'dfn': x.defending, 'phy': x.physic,
        'src': 0, 'lid': x.league_id.fillna(-1).astype(int)})

big = pd.read_csv(f'{DS}/BafanaCode_Advanced-Data-Analysis-and-Visualization-fc24-analysis/male_players.csv', low_memory=False)
frames = {}
models = {}
for v in range(15, 25):
    x = big[big.fifa_version == v]
    f = sofifa_frame(x)
    f['gk'] = f.pos.map(lambda p: 1.0 if p and p[0] == 'GK' else 0.0)
    vb, wb = fit(f.rename(columns={'value': 'value_eur'}).assign(value_eur=f.value), 'value_eur', 1000), fit(f.assign(wage_eur=f.wage), 'wage_eur', 500)
    models[v] = (vb, wb)
    key = f'fifa{v}' if v < 24 else 'fc24'
    frames[v] = write(key, f)

fc26 = pd.read_csv(f'{DS}/ismailoksuz_EAFC26-DataHub/data/players.csv', low_memory=False)
f26 = sofifa_frame(fc26.rename(columns={'club_joined_date': 'cj'}))
f26['gk'] = f26.pos.map(lambda p: 1.0 if p and p[0] == 'GK' else 0.0)
vb26, wb26 = fit(f26.assign(value_eur=f26.value), 'value_eur', 1000), fit(f26.assign(wage_eur=f26.wage), 'wage_eur', 500)
models[26] = (vb26, wb26)
frames[26] = write('fc26', f26)

# ---------- FC 25 ----------
f25r = pd.read_csv(f'{DS}/BBBtp_FC25-players-dataset/data/male_players.csv')
pid = f25r.url.str.extract(r'/(\d+)$')[0].astype(float).fillna(0).astype(int)
pot24 = frames[24].set_index('id').potential.to_dict()
pot26 = frames[26].set_index('id').potential.to_dict()
con26 = frames[26].set_index('id').contract.to_dict()
pots = []
for i, o in zip(pid, f25r.OVR):
    c = [p for p in (pot24.get(i), pot26.get(i)) if p == p and p]
    pots.append(max(o, round(sum(c) / len(c))) if c else o)
f25 = pd.DataFrame({
    'id': pid, 'name': f25r.Name, 'lname': '',
    'pos': [clean_pos([p] + (str(a).split(',') if a == a else [])) for p, a in zip(f25r.Position, f25r['Alternative positions'])],
    'overall': f25r.OVR, 'potential': pots, 'age': f25r.Age, 'club': f25r.Team, 'league': f25r.League, 'nation': f25r.Nation,
    'value': 0, 'wage': 0, 'contract': 0,
    'pac': f25r.PAC, 'sho': f25r.SHO, 'pas': f25r.PAS, 'dri': f25r.DRI, 'dfn': f25r.DEF, 'phy': f25r.PHY, 'src': 0})
# value model in FC 25 era: average of FC 24 and FC 26 coefficients' predictions -> use FC 26 model (closest market)
write('fc25', f25, pd.concat([frames[24], frames[26]]), None, {'estimated': 'value,wage,potential'})

# ---------- FC 27 (partial; matched to FC 26 ids) ----------
f27r = pd.read_csv(f'{DS}/mattabelhom_fc-27-players-dataset/fc27-players-2026-10-11.csv', encoding='utf-8-sig')
b26 = frames[26].set_index('id')
club_league = collections.Counter()
for c, l in zip(f26.club, f26.league): club_league[(c, l)] += 1
c2l = {}
for (c, l), n in club_league.items():
    if c not in c2l or n > club_league[(c, c2l[c])]: c2l[c] = l
rows = []
for r in f27r.to_dict('records'):
    r = type('R', (), r)
    if r.base_id not in b26.index: continue
    p = b26.loc[r.base_id]
    if isinstance(p, pd.DataFrame): p = p.iloc[0]
    pos = clean_pos([r.position, r.position_alt, r.position_alt_2, r.position_alt_3])
    lg = c2l.get(r.club_name) or (r.league_name if r.league_name != 'League' else 'Outros')
    rows.append({'id': r.base_id, 'name': p['name'], 'lname': p['lname'], 'pos': pos or p['pos'],
                 'overall': r.rating, 'potential': max(r.rating, p['potential']), 'age': p['age'] + 1,
                 'club': r.club_name, 'league': lg, 'nation': r.nation_name, 'value': 0, 'wage': 0,
                 'contract': p['contract'], 'pac': r.pac, 'sho': r.sho, 'pas': r.pas, 'dri': r.dri, 'dfn': getattr(r, 'def'), 'phy': r.phy, 'src': 0})
f27 = pd.DataFrame(rows)
write('fc27', f27, frames[26], None, {'estimated': 'value,wage,age,potential', 'partial': True})

# ---------- FIFA 07 - 14 (sofifa scrape) ----------
old = {}
for y in range(7, 15):
    x = pd.read_csv(f'{DS}/Big-Data-FC_datasets/{y:02d}.csv', low_memory=False)
    f = pd.DataFrame({
        'id': x.sofifa_id, 'name': x.short_name, 'lname': '',
        'pos': x.player_positions.fillna('').map(lambda s: clean_pos(re.split(r'[ ,]+', s))),
        'overall': x.bov, 'potential': x.bov + x.growth.fillna(0).clip(lower=0), 'age': x.age,
        'club': x.club_name, 'league': x.league_name, 'nation': x.nationality,
        'value': x.value.map(money), 'wage': x.wage.map(money), 'contract': 0,
        'pac': x.pac, 'sho': x.sho, 'pas': x.pas, 'dri': x.dri, 'dfn': x['def'], 'phy': x.phy, 'src': 0})
    f = f.drop_duplicates('id')
    f['gk'] = f.pos.map(lambda p: 1.0 if p and p[0] == 'GK' else 0.0)
    old[y] = f
ref = pd.concat([old[12], old[13], old[14]])
vb_old = fit(ref.assign(value_eur=ref.value), 'value_eur', 1000)
wb_old = fit(ref.assign(wage_eur=ref.wage), 'wage_eur', 500)
for y in range(7, 15):
    est = {'estimated': 'value,wage'} if y < 12 else None
    write(f'fifa{y:02d}', old[y], ref if y < 12 else None, None, est)


# ---------- PES 2019 / 2020: FIFA base of the same season + real PES ratings ----------
def build_index(base):
    idx = collections.defaultdict(set)
    toks = {}
    for i, r in enumerate(base.itertuples(index=False)):
        t = set(nrm(r.name).split()) | set(nrm(r.lname).split() if isinstance(r.lname, str) else [])
        toks[i] = t
        for w in t: idx[w].add(i)
    return idx, toks

NAT_FIX = {'usa': 'united states', 'ivory coast': 'cote d ivoire', 'czech republic': 'czech republic', 'korea dpr': 'korea dpr',
           'fyr macedonia': 'north macedonia', 'macedonia': 'north macedonia', 'republic of ireland': 'republic of ireland',
           'china': 'china pr', 'kyrgyz republic': 'kyrgyzstan', 'cape verde islands': 'cape verde islands'}

def match(base, pes_rows):
    """pes_rows: list of dict(name, nation, age, height, ovr, pos). returns {base_index: pes_row}"""
    idx, toks = build_index(base)
    bn = [nrm(n) for n in base.nation]
    ages = base.age.values; ovr = base.overall.values; heights = base.height.values
    used, out = set(), {}
    for p in sorted(pes_rows, key=lambda r: -r['ovr']):
        words = nrm(p['name']).split()
        if not words: continue
        initial = None
        if len(words[0]) == 1: initial = words[0]
        words = [w for w in words if len(w) > 1]
        if not words: continue
        cand = set.intersection(*[idx.get(w, set()) for w in words])
        loose = False
        if not cand:
            cand = set().union(*[idx.get(w, set()) for w in words if len(w) > 3]) if any(len(w) > 3 for w in words) else set()
            loose = True
        pn = NAT_FIX.get(nrm(p['nation']), nrm(p['nation']))
        best, bs = None, -1e9
        for c in cand:
            if c in used: continue
            if abs(ages[c] - p['age']) > 1: continue
            s = 0
            if initial:
                ln = base.lname.iat[c] if isinstance(base.lname.iat[c], str) and base.lname.iat[c] else base.name.iat[c]
                if not nrm(ln).startswith(initial) and not nrm(base.name.iat[c]).startswith(initial): s -= 2
            s += 3 if bn[c] == pn else 0
            if loose and (bn[c] != pn or abs(ovr[c] - p['ovr']) > 6): continue
            if loose: s -= 1
            if not set(words) & set(nrm(base.name.iat[c]).split()): s -= 1.5
            s -= abs(ages[c] - p['age'])
            if heights[c] == heights[c] and p.get('height'): s -= min(abs(heights[c] - p['height']), 8) / 3
            s -= abs(ovr[c] - p['ovr']) / 4
            if s > bs: best, bs = c, s
        if best is not None and bs > -2.5:
            used.add(best); out[best] = p
    return out

def pes_edition(key, v, pes_rows, note):
    seen = {}
    for r in sorted(pes_rows, key=lambda r: -r['ovr']):
        seen.setdefault((r['name'], r['age'], r['nation']), r)
    pes_rows = list(seen.values())
    x = big[big.fifa_version == v]
    base = sofifa_frame(x).reset_index(drop=True)
    base['height'] = x.height_cm.values
    m = match(base, pes_rows)
    for i, p in m.items():
        fp = PES2FIFA[p['pos']]
        base.at[i, 'pos'] = [fp] + [q for q in base.at[i, 'pos'] if q != fp][:2]
        base.at[i, 'potential'] = max(base.at[i, 'potential'] + (p['ovr'] - base.at[i, 'overall']), p['ovr'])
        base.at[i, 'overall'] = p['ovr']
        base.at[i, 'src'] = 1
    print(key, 'matched', len(m), 'of', len(pes_rows))
    write(key, base.drop(columns=['height']), None, None, {'pesReal': len(m), 'note': note})

p19 = pd.read_csv(f'{DS}/harshkava_PES-Player-analysis-using-Deep-learning/datasets/PES2019.csv').dropna(subset=['Player Name'])
rows19 = [dict(name=r['Player Name'], nation=r.Nationality, age=int(r.Age), height=float(r.Height), ovr=int(r['Overall Rating']), pos=r.Position)
          for _, r in p19.iterrows() if r.Position in PES2FIFA]
pes_edition('pes2019', 19, rows19, 'Notas e posições reais do PES 2019; clubes, valores e demais dados da mesma temporada (2018/19).')

import openpyxl
wb = openpyxl.load_workbook(f'{DS}/g4seek_pes2020/实况足球2020.xlsx', read_only=True)
cn_nat = {r[1]: r[0] for r in wb['国家'].iter_rows(min_row=2, values_only=True) if r[0] and r[1]}
rows20 = []
for l in open(f'{DS}/g4seek_pes2020/data/result.txt', encoding='utf-8'):
    c = l.rstrip('\n').split('\t')
    if c[2] not in CN_POS: continue
    rows20.append(dict(name=c[1], nation=cn_nat.get(c[6], c[6]), age=int(c[9]), height=float(c[7]), ovr=int(c[11]), pos=CN_POS[c[2]]))
pes_edition('pes2020', 20, rows20, 'Notas e posições reais do PES 2020 para os principais jogadores; demais jogadores estimados pela base da mesma temporada (2019/20).')

if os.environ.get('DEBUG'):
    for key, v, rows in (('pes2019', 19, rows19), ('pes2020', 20, rows20)):
        x = big[big.fifa_version == v]
        base = sofifa_frame(x).reset_index(drop=True); base['height'] = x.height_cm.values
        seen = {}
        for r in sorted(rows, key=lambda r: -r['ovr']): seen.setdefault((r['name'], r['age'], r['nation']), r)
        rows = list(seen.values())
        m = match(base, rows)
        got = {id(p) for p in m.values()}
        un = sorted([p for p in rows if id(p) not in got], key=lambda r: -r['ovr'])
        print(key, 'UNMATCHED top:', [(p['name'], p['nation'], p['age'], p['ovr']) for p in un[:25]])
        import random; random.seed(1)
        sample = random.sample(list(m.items()), 25)
        print(key, 'SAMPLE:', [(p['name'], '->', base.name.iat[i], int(base.overall.iat[i]), p['ovr']) for i, p in sample])
