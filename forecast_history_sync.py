#!/usr/bin/env python3
"""Official 2024~2025 history for the forecast only (1++ rate, carcass weight, auction price, head count).

Reads the same public mtrace tables the site already uses (E1080008 national carcass
results, E1050005 grade incidence) and writes quality_history.json. Site data files are
not touched. Months are only saved when the official table returns them and they pass
the same validation as the daily collectors.
"""
import json, sys, tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

import update
import grade_sync
from market_supply_sync import capture, query_months

ROOT = Path(__file__).resolve().parent
DEST = ROOT / 'quality_history.json'
START = '2024-01'


def month_list(start, end):
    y, m = map(int, start.split('-')); out = []
    while f'{y:04d}-{m:02d}' <= end:
        out.append(f'{y:04d}{m:02d}'); m += 1
        if m == 13: y += 1; m = 1
    return out


def parse_carcass(raw):
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', suffix='.json', delete=False) as f:
        json.dump(raw, f, ensure_ascii=False); p = Path(f.name)
    try:
        return update.parse_saved_response(p, min_month=None)
    finally:
        p.unlink(missing_ok=True)


def main():
    now = datetime.now(ZoneInfo('Asia/Seoul'))
    y, m = now.year, now.month - 1
    if m == 0: y, m = y - 1, 12
    end = f'{y:04d}-{m:02d}'
    months = month_list(START, end)
    carcass, grades, errors = {}, {}, []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox'])
        ctx = browser.new_context(locale='ko-KR', timezone_id='Asia/Seoul')
        try:
            # The grade table misaligns columns when several months are requested together,
            # so it is read one month at a time (verified against the site's 2026 values).
            for table, parser, store, size in (('DT_323903_E1080008', parse_carcass, carcass, 3),
                                               ('DT_323903_E1050005', lambda r: grade_sync.parse_grade_response(r, min_month=None), grades, 1)):
                post, _ = capture(ctx, table)
                for i in range(0, len(months), size):
                    batch = months[i:i + size]
                    for attempt in ([batch] + ([[mo] for mo in batch] if len(batch) > 1 else [])):
                        try:
                            rows = parser(query_months(ctx, table, post, attempt))
                            for r in rows: store[(r['month'], r['sex'])] = r
                            break
                        except Exception as exc:
                            errors.append(f'{table} {attempt}: {str(exc)[:120]}')
        finally:
            browser.close()
    out = []
    for mo in sorted({k[0] for k in carcass} | {k[0] for k in grades}):
        for sex in ('거세우', '암소'):
            c, g = carcass.get((mo, sex)), grades.get((mo, sex))
            if not c and not g: continue
            rec = {'month': mo, 'sex': sex}
            if c: rec.update(count=c['count'], weight=c['weight'], marbling=c['marbling'], price=c['price'])
            if g and c and abs(g['count'] - c['count']) > max(200, c['count'] * .02):
                errors.append(f'{mo} {sex}: grade total {g["count"]} vs carcass {c["count"]} mismatch; grade skipped')
                g = None
            if g:
                rec['graded_count'] = g['count']
                rec['rate_1pp'] = g['grades']['1++']['rate']
                rec['rate_1plus_up'] = round(g['grades']['1++']['rate'] + g['grades']['1+']['rate'], 1)
            out.append(rec)
    if len({r['month'] for r in out}) < 12:
        print('FORECAST_HISTORY errors', errors[:6]); raise SystemExit('Too few official months returned; nothing saved')
    DEST.write_text(json.dumps({
        'purpose': '예측용 과거 자료 (홈페이지 표시 데이터와 별도)',
        'source_carcass': update.__dict__.get('URL', 'mtrace DT_323903_E1080008'),
        'source_grade': grade_sync.URL,
        'checked_at_kst': now.strftime('%Y-%m-%d %H:%M KST'),
        'errors': errors[:12], 'records': out}, ensure_ascii=False, indent=1), encoding='utf-8')
    print('FORECAST_HISTORY saved', len(out), 'rows', out[0]['month'], '~', out[-1]['month'], 'errors', len(errors))


if __name__ == '__main__':
    main()
