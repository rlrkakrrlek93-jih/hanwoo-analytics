#!/usr/bin/env python3
"""Hanwoo steer 'top 10% by auction price' yearly averages from the official grading yearbook.

Source: 축산물품질평가원 '축산물등급판정 통계연보' (published every March for the previous year).
Table '경락가격 상위 10%의 품종별, 성별 도체성적' > 한우-거세, plus 표 1-17 for the all-steer average.

Rules:
- The yearbook list is checked every run; the PDF is downloaded only when a newer year appears.
- The all-steer average price must match between the two tables, otherwise nothing is written.
- On any failure the previously published JSON stays unchanged. Nothing is estimated.
"""
from __future__ import annotations
import argparse, json, os, re, tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'yearbook_top10_data.json'
BASE = 'https://www.ekape.or.kr'
LIST = BASE + '/board/list.do?boardInfoNo=0032&menuId=menu138629'
VIEW = BASE + '/board/view.do?menuId=menu138629&boardNo={}'
FILE = BASE + '/attachfile/attachfileDownload.do?boardInfoNo=0032&boardNo={}&fileSn={}'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; statistics-reader)'}
NUM = r'(\d[\d,]*(?:\.\d+)?)'
KEYS = ('weight', 'fat', 'rea', 'marbling')
LIMITS = {'price': (8000, 60000), 'weight': (350, 700), 'fat': (3, 30), 'rea': (70, 170), 'marbling': (1, 9)}


def num(s):
    return float(s.replace(',', ''))


def find_yearbooks(html):
    """{year: boardNo} from the official list page."""
    found = {}
    for board, title in re.findall(r"goBoardView\('(\d+)'\);?\"[^>]*>\s*([^<]+?)\s*<", html):
        m = re.fullmatch(r'(20\d{2})년\s*축산물\s*등급판정\s*통계연보', title)
        if m:
            found[int(m[1])] = board
    if not found:
        raise ValueError('No yearbook found on the official list page')
    return found


def parse_top10(text, year):
    """Row of `year` in the nationwide 한우-거세 top-10% table."""
    part = text.split('한우-거세', 1)[1]
    pm = NUM + r'\s*±\s*[\d.]+'
    row = re.search(rf'^\s*{year}\s+{NUM}\s+{NUM}\s+{pm}\s+{pm}\s+{pm}\s+{pm}', part, re.M)
    if not row:
        raise ValueError(f'Top-10% steer row for {year} not found')
    v = [num(x) for x in row.groups()]
    return v[0], {'price': int(v[1]), **dict(zip(KEYS, v[2:]))}


def parse_average(text):
    """'계' row of 거세 in 표 1-17 (order: 전체, 암, 수, 거세)."""
    rows = re.findall(rf'^\s*계\s+{NUM}\s+{NUM}\s+{NUM}\s+{NUM}\s+{NUM}\s+{NUM}\s', text, re.M)
    if len(rows) != 4:
        raise ValueError(f'Expected 4 total rows in table 1-17, got {len(rows)}')
    v = [num(x) for x in rows[3]]
    if sum(num(r[0]) for r in rows[1:]) != num(rows[0][0]):
        raise ValueError('Female + male + steer != total head count')
    return {'count': int(v[0]), 'price': int(v[1]), **dict(zip(KEYS, v[2:]))}


def parse_pdf(content, year):
    import pymupdf
    top = avg = None
    with pymupdf.open(stream=content, filetype='pdf') as doc:
        for i, page in enumerate(doc):
            plain = page.get_text()
            if avg is None and '[표 1-17]' in plain and '500kg이상' in plain:
                avg = parse_average(page.get_text(sort=True))
            elif top is None and '한우-거세' in plain and '상위 10%' in plain and '전국 도매시장' in plain:
                text = page.get_text(sort=True)
                printed = re.search(r'Ⅰ\.\s*소\s+(\d+)\s*$', text, re.M) or re.search(r'^\s*(\d+)\s+20\d{2} 축산물', text, re.M)
                top = (*parse_top10(text, year), int(printed[1]) if printed else None, i + 1)
            if top and avg:
                break
    if not top or not avg:
        raise ValueError('Yearbook tables not found')
    table_avg_price, top10, printed_page, pdf_page = top
    if table_avg_price != avg['price']:
        raise ValueError(f'All-steer price differs between tables: {table_avg_price} vs {avg["price"]}')
    for name, row in (('top10', top10), ('average', avg)):
        for k, (lo, hi) in LIMITS.items():
            if not lo <= row[k] <= hi:
                raise ValueError(f'Implausible {name}.{k}: {row[k]}')
    if not (top10['price'] > avg['price'] and top10['marbling'] > avg['marbling']):
        raise ValueError('Top 10% is not above the average')
    return {'year': year, 'top10': top10, 'average': avg, 'page': printed_page, 'pdf_page': pdf_page}


def get(url):
    r = requests.get(url, headers=UA, timeout=90)
    r.raise_for_status()
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--force', action='store_true', help='re-read the latest yearbook even if already stored')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    data = json.loads(OUT.read_text('utf8')) if OUT.exists() else {'records': []}
    stored = max((r['year'] for r in data['records']), default=0)
    books = find_yearbooks(get(LIST).text)
    year = max(books)
    if year < stored or (year == stored and not a.force):
        print('YEARBOOK_TOP10 no newer yearbook; stored', stored, 'listed', year)
        return
    board = books[year]
    files = re.findall(r"attachfileDownload\('[^']+','0032','" + board + r"','(\d+)'\)\"[^>]*>([^<]*\.pdf)", get(VIEW.format(board)).text)
    if not files:
        raise ValueError('No PDF attached to the yearbook post')
    pdf = get(FILE.format(board, files[0][0])).content
    if not pdf.startswith(b'%PDF'):
        raise ValueError('Attachment is not a PDF')
    rec = parse_pdf(pdf, year)
    rec['source_url'] = VIEW.format(board)
    out = {
        'schema_version': 1,
        'source': '축산물품질평가원 축산물등급판정 통계연보',
        'basis': '도매시장 상장 한우 거세 중 일일 경락가격 상위 10% 도체의 연간 평균 (상위 10% 진입 기준선이 아님)',
        'last_success_kst': datetime.now(ZoneInfo('Asia/Seoul')).strftime('%Y-%m-%d %H:%M KST'),
        'records': sorted([r for r in data['records'] if r['year'] != year] + [rec], key=lambda r: r['year']),
    }
    print('YEARBOOK_TOP10', json.dumps(rec, ensure_ascii=False))
    if a.dry_run:
        return
    fd, tmp = tempfile.mkstemp(dir=ROOT, prefix='.top10_', suffix='.json')
    try:
        with os.fdopen(fd, 'w', encoding='utf8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
            f.write('\n')
        os.chmod(tmp, 0o644)
        os.replace(tmp, OUT)
    finally:
        Path(tmp).unlink(missing_ok=True)


if __name__ == '__main__':
    main()
