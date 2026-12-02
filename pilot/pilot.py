"""EXPLORATORY: not part of the confirmatory analysis in prereg-v1.
June (29.06.2026) against September (09.09.2026) retrieval of ENTSO-E A75 for 2025. Thin layer over src/analyse.py."""
import csv, hashlib, json, os, sys
from collections import Counter, defaultdict
import numpy as np, pandas as pd
H = os.path.expanduser
R = H('~/dev/khepri-revisjon')
if hashlib.sha256(open(R + '/src/analyse.py', 'rb').read()).hexdigest() != '466a3b6ba456ab3525d62b61c1d82301364d750bd81479c05dddff9645952b61':
    sys.exit('analyse.py er ikke den låste')
sys.path.insert(0, R + '/src')
import analyse as A
ci = A.load_khepri(H('~/khepri-v15'))
D = H('~/khepri-data/')
PUB = dict(NO1='23.31', NO2='23.85', NO3='21.46', NO4='39.65', NO5='24.46', SE1='20.63', SE2='20.11', SE3='14.53', SE4='17.42')
sha = {r['sti']: r['sha256'] for r in csv.DictReader(open(H('~/ClaudeWork/drift/DQ-L2_uttaksliste_nordeval_v1_2026-12-02.csv')))}

def paths(z):
    sub = 'raw/entsoe-rest' if z[0] == 'N' else 'se/raw/entsoe-rest'
    return D + f'{sub}/{z}_generation_2025.csv', D + f'udekket-europa/raw/{z[:2]}_{z[2]}_generation_2025.csv'

def load(p):
    b = open(p, 'rb').read()
    if hashlib.sha256(b).hexdigest() != sha[p]:
        sys.exit('sha256 stemmer ikke: ' + p)
    df = ci.load_zone(p)
    info = {'rader': len(df), 'usortert': not df.index.is_monotonic_increasing, 'dubletter': int(df.index.duplicated().sum())}
    return df.sort_index(), info

def hours(df):
    """{type: {hour: (MW, step)}} with to_hours from the locked code, plus counters."""
    ix = df.index
    q = [t for t in ix if t.minute]
    sw = q[0].floor('h') if q else ix[-1] + pd.Timedelta('1h')
    step = [15 if t >= sw else 60 for t in ix]
    gap = [(b - a).total_seconds() / 60 for a, b in zip(ix[:-1], ix[1:])]
    odd = [str(ix[i]) for i, g in enumerate(gap) if g != step[i]]
    ant = {'bytte_til_15min': str(sw) if q else None, 'uventet_avstand': odd[:5], 'n_uventet_avstand': len(odd)}
    out = {}
    for c in df.columns:
        parts = {t.to_pydatetime(): (float(v), s) for t, v, s in zip(ix, df[c].to_numpy(), step) if v == v}
        out[c] = A.to_hours(parts)
    return out, ant

res = {'merke': 'EXPLORATORY: not part of the confirmatory analysis in prereg-v1', 'soner': {}}
rows, tops = [], []
for z in A.KHEPRI_ZONES:
    pj, ps = paths(z)
    dj, ij = load(pj); ds, is_ = load(ps)
    rj, rs = ci.compute(dj), ci.compute(ds)
    if f"{rj['ci']:.2f}" != PUB[z]:
        sys.exit(f'STOPP anker {z}: {rj["ci"]:.4f} mot {PUB[z]}')
    hj, aj = hours(dj); hs, as_ = hours(ds)
    Z = {'juni': {**ij, **aj}, 'sept': {**is_, **as_}, 'bare_juni_typer': sorted(set(hj) - set(hs)), 'bare_sept_typer': sorted(set(hs) - set(hj))}
    common = sorted(set(hj) & set(hs))
    allp, cand, resdiff, edge, stepfill, same_shift = [], Counter(), 0, 0, 0, 0
    only = Counter(); chtimes = set(); nan_side = Counter()
    by = defaultdict(list); big = {}
    alltimes = set()
    for c in common:
        a, b = hj[c], hs[c]
        ka, kb = set(a), set(b)
        for t in ka - kb: only[('bare_juni', c)] += 1; by[('oj', t.month)].append(1)
        for t in kb - ka: only[('bare_sept', c)] += 1; by[('os', t.month)].append(1)
        for t in ka & kb:
            (x, sx), (y, sy) = a[t], b[t]
            by[('p', t.month)].append((x, y)); allp.append((x, y)); alltimes.add(t)
            if A.above(abs(y - x), A.CHANGED):
                if sx != sy:
                    resdiff += 1; by[('art', t.month)].append(1); continue
                cand[c] += 1; chtimes.add(t)
                by[('rev', t.month)].append(1)
                if (t.day == 1 and t.hour == 0) or (pd.Timestamp(t) + pd.Timedelta('1h')).month != t.month: edge += 1
                pv = t - pd.Timedelta('1h').to_pytimedelta()
                if (pv in b and b[pv][0] == y) or (pv in a and a[pv][0] == x): stepfill += 1
                if (pv in a and abs(a[pv][0] - y) < 1e-9) or (pv in b and abs(b[pv][0] - x) < 1e-9): same_shift += 1
                big[(abs(y - x), str(t), c)] = (x, y)
    arr = np.array(allp, dtype=float).reshape(-1, 2); diff = arr[:, 1] - arr[:, 0]
    S = A.summarise(allp)
    for m in range(1, 13):
        P = by[('p', m)]; s = A.summarise(P); d = np.array([y - x for x, y in P])
        rows.append([z, m, s['compared'], s['changed'], s['share'], s['changed_abs_sensitivity'], s['changed_1pct'],
                     float(d.mean()) if len(d) else '', float(np.abs(d).mean()) if len(d) else '', len(by[('oj', m)]), len(by[('os', m)]),
                     len(by[('rev', m)]), len(by[('art', m)])])
    dc = float(rs['ci'] - rj['ci']); pct = 100 * dc / float(rj['ci'])
    top = sorted(big.items(), reverse=True)[:1]
    Z.update({'sammenlignet': S['compared'], 'endret': S['changed'], 'andel_endret': S['share'], 'endret_1MW': S['changed_abs_sensitivity'],
              'endret_1pst': S['changed_1pct'], 'rel_grunnlag': S['relative_base'], 'snitt_rev': float(diff.mean()), 'snitt_abs_rev': float(np.abs(diff).mean()),
              'klokketimer': len(alltimes), 'klokketimer_med_kandidat': len(chtimes), 'kandidater': sum(cand.values()), 'kandidater_per_type': dict(cand),
              'artefakt_oppløsning': resdiff, 'ved_månedskant': edge, 'lik_forrige_time': stepfill, 'ligner_timeforskyvning': same_shift,
              'bare_ett_uttak': {f'{k[0]} {k[1]}': v for k, v in only.items()},
              'største': [{'mw': k[0], 'tid': k[1], 'type': k[2], 'juni': v[0], 'sept': v[1]} for k, v in top],
              'ci_juni': float(rj['ci']), 'ci_sept': float(rs['ci']), 'dci': dc, 'dci_pst': pct, 'nivå': A.level(dc, pct),
              'dekning_juni': float(rj['coverage_pct']), 'dekning_sept': float(rs['coverage_pct']),
              'materiell_skifte': sorted(set(rj['material']) ^ set(rs['material']))})
    res['soner'][z] = Z
with open('pilot_resultat.json', 'x') as f: json.dump(res, f, indent=1, ensure_ascii=False)
with open('pilot_sone_maaned.csv', 'x', newline='') as f:
    w = csv.writer(f); w.writerow('sone maaned sammenlignet endret andel endret_1MW endret_1pst snitt_rev snitt_abs_rev bare_juni bare_sept kandidat_revisjon artefakt_opplosning'.split()); w.writerows(rows)
for z, Z in res['soner'].items():
    print(z, {k: v for k, v in Z.items() if k not in ('kandidater_per_type',)}); print('   per type', Z['kandidater_per_type'])
