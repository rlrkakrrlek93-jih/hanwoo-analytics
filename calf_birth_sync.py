#!/usr/bin/env python3
"""Monthly nationwide Hanwoo calf births (2024-01 onward) from the official public table.

Source: 축산물품질평가원 축산유통 통계누리, 농장지역(시도)별 소의 품종별 성별 출생두수
(DT_323901_A200000001, 소 이력제 출생신고 기준). Public HTML table; no keys.

Rules:
- Only nationwide (전국) Hanwoo rows. Female + male must equal the published total.
- Every run re-reads every month, because late birth reports can revise past months.
- Unpublished months are left out; nothing is estimated. On any failure the
  previously published JSON stays unchanged.
"""
from __future__ import annotations
import argparse, json, os, re, tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'calf_birth_data.json'
TABLE = 'DT_323901_A200000001'
SOURCE = 'https://mtrace.go.kr/statHtml/statHtml.do?conn_path=I2&orgId=323&tblId=' + TABLE
INTEGER = re.compile(r'^\d[\d,]*$')
FETCH_JS = """async body => {
  const r = await fetch('/statHtml/html.do', {method:'POST', body,
    headers:{'Content-Type':'application/x-www-form-urlencoded; charset=UTF-8','X-Requested-With':'XMLHttpRequest'}});
  return {status:r.status, text:await r.text()};
}"""


def kst_now():
    return datetime.now(ZoneInfo('Asia/Seoul')).strftime('%Y-%m-%d %H:%M KST')


def wanted_months():
    t = datetime.now(ZoneInfo('Asia/Seoul'))
    y, m, out = 2024, 1, []
    while (y, m) < (t.year, t.month):
        out.append(f'{y:04d}{m:02d}')
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def expand(cells):
    out = []
    for c in cells:
        out += [c.get('name', '')] * int(c.get('colspan', '1'))
    return out


def count(cell):
    s = (cell.get('title') or cell.get_text(' ', strip=True)).replace(' ', '').strip()
    if s in ('-', ''):
        return 0
    if not INTEGER.fullmatch(s):
        raise ValueError('Non-integer official count: ' + repr(s))
    return int(s.replace(',', ''))


def parse(html):
    """Return {'YYYY-MM': {'total','female','male'}} for nationwide Hanwoo."""
    table = BeautifulSoup(html, 'html.parser').select_one('table#mainTable')
    if table is None:
        raise ValueError('mainTable missing')
    head = table.select('thead tr')
    if len(head) < 3:
        raise ValueError('Expected month / breed / sex header rows')
    first = head[0].find_all(['th', 'td'], recursive=False)
    months = expand(first[1:])
    breeds = expand(head[1].find_all(['th', 'td'], recursive=False))
    sexes = expand(head[2].find_all(['th', 'td'], recursive=False))
    if not (len(months) == len(breeds) == len(sexes)):
        raise ValueError('Header width mismatch')
    nation = None
    for tr in table.select('tbody tr'):
        c = tr.find_all(['th', 'td'], recursive=False)
        if c and c[0].get_text(strip=True) == '전국':
            nation = c
            break
    if nation is None or len(nation) - 1 != len(months):
        raise ValueError('Nationwide row missing or wrong width')
    vals = {}
    for i, (mo, br, sx) in enumerate(zip(months, breeds, sexes)):
        if br == '01' and sx in ('00', '01', '02') and re.fullmatch(r'M20\d{4}', mo):
            vals.setdefault(mo[1:5] + '-' + mo[5:], {})[sx] = count(nation[1 + i])
    out = {}
    for month, v in vals.items():
        if set(v) != {'00', '01', '02'}:
            raise ValueError('Hanwoo total/female/male incomplete ' + month)
        if v['01'] + v['02'] != v['00']:
            raise ValueError('Female + male != total ' + month)
        if v['00'] == 0:  # month listed but not yet published
            continue
        if not 20000 <= v['00'] <= 200000:
            raise ValueError(f'Implausible Hanwoo births {month}: {v["00"]}')
        out[month] = {'total': v['00'], 'female': v['01'], 'male': v['02']}
    return out


def request_body(form, months):
    rebuilt, matched = [], False
    for k, v in parse_qsl(form, keep_blank_values=True):
        if k == 'timeChkM':
            continue
        if k == 'fieldList':
            fields = json.loads(v)
            for f in fields:
                if f.get('targetId') == 'PRD':
                    f['prdValue'] = 'M,' + ','.join(reversed(months)) + ',@'
                    f['targetValue'] = ''
                    matched = True
            v = json.dumps(fields, ensure_ascii=False, separators=(',', ':'))
        rebuilt.append((k, v))
    if not matched:
        raise ValueError('Official form has no PRD month field')
    rebuilt += [('timeChkM', m) for m in reversed(months)]
    return urlencode(rebuilt)


def collect():
    found = {}
    with sync_playwright() as pw:
        exe = os.environ.get('CHROME_PATH') or None
        browser = pw.chromium.launch(headless=True, executable_path=exe, args=['--no-sandbox'])
        try:
            page = browser.new_page(locale='ko-KR', timezone_id='Asia/Seoul')
            forms = []

            def on_response(resp):
                if '/statHtml/html.do' in resp.url and resp.request.method == 'POST' and resp.status == 200:
                    try:
                        raw = resp.json()
                        if raw.get('result') and 'mainTable' in str(raw['result'][0]):
                            forms.append(resp.request.post_data or '')
                    except Exception:
                        pass
            page.on('response', on_response)
            page.goto(SOURCE, wait_until='domcontentloaded', timeout=60000)
            page.wait_for_timeout(8000)
            if not forms:
                try:
                    page.get_by_text('통계표조회', exact=True).first.click(timeout=5000)
                    page.wait_for_timeout(5500)
                except Exception:
                    pass
            if not forms:
                raise RuntimeError('Official table request not captured')
            form = forms[-1]
            months = wanted_months()
            for i in range(0, len(months), 4):
                batch = months[i:i + 4]
                r = page.evaluate(FETCH_JS, request_body(form, batch))
                if r['status'] != 200:
                    raise RuntimeError(f'Official table HTTP {r["status"]}')
                raw = json.loads(r['text'])
                if not raw.get('result'):
                    raise ValueError('Empty official response for ' + ','.join(batch))
                found.update(parse(raw['result'][0]))
        finally:
            browser.close()
    return found


def verify(records):
    prev = None
    for r in records:
        if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])', r['month']):
            raise ValueError('Bad month')
        if prev and r['month'] <= prev:
            raise ValueError('Months not increasing')
        if r['female'] + r['male'] != r['total']:
            raise ValueError('Breakdown mismatch ' + r['month'])
        prev = r['month']
    months = [r['month'] for r in records]
    if not months or months[0] != '2024-01':
        raise ValueError('Series must start at 2024-01')
    y, m = 2024, 1
    for mo in months:  # no holes between 2024-01 and the latest published month
        if mo != f'{y:04d}-{m:02d}':
            raise ValueError('Missing month before ' + mo)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def atomic_write(obj):
    fd, name = tempfile.mkstemp(dir=ROOT, prefix='.calfbirth_', suffix='.json')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write('\n')
        os.replace(name, OUT)
    finally:
        Path(name).unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    try:
        found = collect()
        records = [dict(month=m, **found[m]) for m in sorted(found)]
        verify(records)
    except Exception as exc:
        print('Calf birth collection failed; published file unchanged:', str(exc)[:300])
        return 0
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    revised = [r['month'] for r in records
               if any(o['month'] == r['month'] and o['total'] != r['total'] for o in old.get('records', []))]
    result = dict(
        schema_version=1,
        source=SOURCE,
        source_name='축산물품질평가원 축산유통 통계누리 · 농장지역(시도)별 소의 품종별 성별 출생두수',
        definition='해당 월 전국 한우 송아지 출생두수(소 이력제 출생신고 기준, 암·수)',
        note='출생신고가 늦게 들어오면 지난달 숫자가 소폭 바뀔 수 있어 매번 전체 월을 다시 확인합니다.',
        last_success_kst=kst_now(),
        latest_month=records[-1]['month'],
        records=records,
    )
    if revised:
        print('Official revisions applied:', revised)
    print('Verified calf births', result['latest_month'], len(records), 'months; latest', records[-1])
    if not args.dry_run:
        atomic_write(result)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
