#!/usr/bin/env python3
"""Read-only diagnostic (temporary): re-read 육우 거세우 national values for 2026-04..08 from the
official table, mapping columns by header names (month / region '00' / item T001..T008), and
compare with beef_national_data.json. Writes nothing."""
import json
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from market_supply_sync import capture, query_months

ROOT = Path(__file__).resolve().parent
NAMES = ['count', 'live', 'weight', 'fat', 'area', 'yield_index', 'marbling', 'price']

def national_rows(raw):
    t = BeautifulSoup(raw['result'][0], 'html.parser').select_one('#mainTable')
    head = t.select('thead tr')
    rep = lambda tr, attr: [x for c in tr.find_all(['th', 'td'], recursive=False) for x in [c.get(attr, '')] * int(c.get('colspan', 1))]
    months, regions, items = rep(head[0], 'name'), rep(head[1], 'name'), rep(head[2], 'name')
    idx = {}
    for i, (m, r, it) in enumerate(zip(months, regions, items)):
        if m.startswith('M20') and r == '00':
            idx.setdefault(m[1:5] + '-' + m[5:], {})[it] = i
    out = {}; cur = ['', '', '']
    for tr in t.select('tbody tr'):
        cells = tr.find_all('td', recursive=False)
        if len(cells) < 4: continue
        for k in range(3):
            v = cells[k].get('title', '').strip() or cells[k].get_text(strip=True)
            if v: cur[k] = v
        vals = cells[3:]
        for month, f in idx.items():
            rec = {}
            i4 = f.get('T004')
            for j, name in enumerate(NAMES):
                c = f.get(f'T{j+1:03}')
                if c is None and i4 is not None and j < 3: c = i4 - 3 + j  # contiguous item block
                rec[name] = vals[c].get('title', '').strip() if c is not None and c < len(vals) else None
            rec['_hdr'] = [items[i4 - 3 + j] + '/' + regions[i4 - 3 + j] for j in range(8)] if i4 is not None else None
            out[(tuple(cur), month)] = rec
        # header names of items for transparency
    return out, idx

stored = {r['month']: r for r in json.loads((ROOT / 'beef_national_data.json').read_text('utf8'))['records']}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=['--no-sandbox'])
    ctx = b.new_context(locale='ko-KR', timezone_id='Asia/Seoul')
    post, raw0 = capture(ctx, 'DT_323903_E1080008')
    for mo in ['202604', '202605', '202606', '202607', '202608']:
        try:
            raw = query_months(ctx, 'DT_323903_E1080008', post, [mo])
            rows, idx = national_rows(raw)
            key = mo[:4] + '-' + mo[4:]
            beef = rows.get((('육우', '거세', '전체'), key))
            hanwoo = rows.get((('한우', '거세', '전체'), key))
            print('BEEF_LIVE_CHECK', key, 'items', sorted(idx.get(key, {})), '| official 육우거세', beef, '| stored', {k: stored.get(key, {}).get(k) for k in NAMES}, '| 한우거세 live/weight', hanwoo and (hanwoo['live'], hanwoo['weight']))
        except Exception as e:
            print('BEEF_LIVE_CHECK', mo, 'FAILED', str(e)[:200])
    b.close()
