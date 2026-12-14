#!/usr/bin/env python3
"""Hanwoo 6-month outlook from the data shown on the site (plus official 2024~ quality history).

Only official observed values are used as inputs. Every forecast is the average of a few
simple, explainable models; each model and the average are back-tested on 2025~2026
(as if forecasting blind at each past month) and the 80% range comes from those errors.
Writes forecast_data.json. Nothing here changes the site's observed data files.
"""
import json, math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np

ROOT = Path(__file__).resolve().parent
HORIZON = 6
Z80 = 1.2816
# Documented outlier already hidden on the site chart (official 2025-10 inventory 288.9만, see CLAUDE.md)
EXCLUDE = {('inventory', '2025-10')}


def mkey(y, m): return f'{y:04d}-{m:02d}'
def shift(month, k):
    y, m = map(int, month.split('-')); i = y * 12 + m - 1 + k
    return mkey(i // 12, i % 12 + 1)


def load():
    J = lambda f: json.loads((ROOT / f).read_text(encoding='utf-8'))
    s = {}
    def put(name, month, v):
        if v is None or (name, month) in EXCLUDE: return
        s.setdefault(name, {})[month] = float(v)
    for r in J('market_supply_data.json')['records']:
        m = r['month']; p = r.get('auction_price_by_sex', {}); g = r.get('graded_by_sex', {})
        put('steer_price', m, p.get('steer')); put('female_price', m, p.get('female')); put('beef_price', m, p.get('beef_steer'))
        put('graded_total', m, r.get('graded_head')); put('graded_steer', m, g.get('steer')); put('graded_female', m, g.get('female'))
        put('inventory', m, r.get('inventory_head'))
    for r in J('calf_price_data.json')['monthly_series']:
        put('calf_male', r['month'], r.get('male_6_7')); put('calf_female', r['month'], r.get('female_6_7'))
    for r in J('semen_sales_data.json')['records']:
        put('semen', r['month'], r.get('sold_thousand_str'))
    hist = ROOT / 'quality_history.json'
    rows = J('quality_history.json')['records'] if hist.exists() else []
    for r in rows:
        if r['sex'] == '거세우':
            put('rate_1pp_steer', r['month'], r.get('rate_1pp')); put('weight_steer', r['month'], r.get('weight'))
    # site files are authoritative for 2026 (and fill gaps)
    for r in J('grade_data.json')['records']:
        if r['sex'] == '거세우': put('rate_1pp_steer', r['month'], r['grades']['1++']['rate'])
    for r in J('data.json')['records']:
        if r['sex'] == '거세우': put('weight_steer', r['month'], r['weight'])
    return s


# ---------------- models: f(series, origin, h, ctx) -> value or None ----------------
def naive_last(y, t, h, ctx):
    """Benchmark: the latest month carries forward unchanged."""
    return y.get(t)


def seasonal_drift(y, t, h, ctx):
    """Same month last year x recent year-on-year change (last 3 months)."""
    base = y.get(shift(t, h - 12))
    g = [y[shift(t, -k)] / y[shift(t, -k - 12)] - 1 for k in range(3)
         if shift(t, -k) in y and shift(t, -k - 12) in y]
    if base is None or len(g) < 2: return None
    return base * (1 + float(np.mean(g)))


def seasonal_level(y, t, h, ctx):
    """Current level moved by last year's month-to-month pattern."""
    a, b, c = y.get(t), y.get(shift(t, h - 12)), y.get(shift(t, -12))
    if None in (a, b, c): return None
    return a * b / c


def trend_season(y, t, h, ctx):
    """Linear trend + calendar-month effect, fitted on everything up to the origin."""
    pts = sorted((m, v) for m, v in y.items() if m <= t)
    if len(pts) < 24: return None
    idx = lambda m: int(m[:4]) * 12 + int(m[5:]) - 1
    X = np.array([[1.0, idx(m)] + [1.0 if int(m[5:]) == k else 0.0 for k in range(2, 13)] for m, _ in pts])
    beta, *_ = np.linalg.lstsq(X, np.array([v for _, v in pts]), rcond=None)
    f = shift(t, h); row = np.array([1.0, idx(f)] + [1.0 if int(f[5:]) == k else 0.0 for k in range(2, 13)])
    return float(row @ beta)


def yoy(series, m):
    a, b = series.get(m), series.get(shift(m, -12))
    return None if a is None or b is None else a / b - 1


def driver_model(target, drivers):
    """Year-on-year change of the target explained by year-on-year changes of drivers.
    drivers: list of (series_name, lag). Driver values beyond the origin come from their
    own seasonal forecast made at the same origin (no future data is used)."""
    def f(y, t, h, ctx):
        S = ctx['series']
        def drv(name, month):
            if month <= t: return yoy(S[name], month)
            v = ensemble_point(S[name], t, months_between(t, month), ctx, base_only=True)
            prev = S[name].get(shift(month, -12))
            return None if v is None or prev is None else v / prev - 1
        rows, ys = [], []
        for m in sorted(y):
            if m > t: continue
            ty = yoy(y, m)
            xs = [yoy(S[n], shift(m, -lag)) if shift(m, -lag) <= t else None for n, lag in drivers]
            if ty is None or any(x is None for x in xs): continue
            rows.append([1.0] + xs); ys.append(ty)
        if len(rows) < 8 + 3 * len(drivers): return None
        beta, *_ = np.linalg.lstsq(np.array(rows), np.array(ys), rcond=None)
        fm = shift(t, h)
        xs = [drv(n, shift(fm, -lag)) for n, lag in drivers]
        base = y.get(shift(fm, -12))
        if base is None or any(x is None for x in xs): return None
        return base * (1 + float(np.array([1.0] + xs) @ beta))
    f.__name__ = 'driver:' + ','.join(f'{n}@-{l}' for n, l in drivers)
    return f


BASE_MODELS = [naive_last, seasonal_drift, seasonal_level, trend_season]


def months_between(a, b):
    return (int(b[:4]) * 12 + int(b[5:])) - (int(a[:4]) * 12 + int(a[5:]))


def ensemble_point(y, t, h, ctx, models=None, base_only=False, weights=None):
    models = BASE_MODELS if base_only else (models or BASE_MODELS)
    vals, ws = [], []
    for m in models:
        w = 1.0 if weights is None else weights.get(m.__name__, 0.0)
        if w <= 0: continue
        v = m(y, t, h, ctx)
        if v is not None and math.isfinite(v): vals.append(v); ws.append(w)
    return float(np.average(vals, weights=ws)) if vals else None


def model_weights(per_model):
    """Keep methods within 25% of the best back-tested error (at least 50 tests, so a method tested on few months cannot win by luck); weight by 1/error^2."""
    ok = {k: v for k, (v, n) in per_model.items() if v is not None and n >= 50}
    if not ok: return None
    best = min(ok.values())
    return {k: (1 / v ** 2 if v <= best * 1.25 else 0.0) for k, v in ok.items()}


TARGETS = {
    'steer_price':    dict(label='한우 거세우 경락가격', unit='원/kg', digits=0,
                           drivers=[('graded_steer', 0)],
                           why='거세우 판정두수(출하 물량) 증감과 작년 같은 달 가격 흐름'),
    'calf_male':      dict(label='수송아지 가격 (6~7개월령)', unit='천원/마리', digits=0,
                           drivers=[('steer_price', 1), ('semen', 17)],
                           why='한 달 전 거세우 경락가격, 17개월 전 정액 판매량(송아지 공급)'),
    'calf_female':    dict(label='암송아지 가격 (6~7개월령)', unit='천원/마리', digits=0,
                           drivers=[('steer_price', 1), ('semen', 17)],
                           why='한 달 전 거세우 경락가격, 17개월 전 정액 판매량(송아지 공급)'),
    'graded_total':   dict(label='한우 판정두수 (암·수·거세)', unit='두', digits=0, drivers=[],
                           why='작년 같은 달 출하 물량과 최근 감소 추세(명절 출하 시기 포함)'),
    'inventory':      dict(label='한우 사육두수 (이력제)', unit='두', digits=0, drivers=[],
                           why='작년 같은 달 사육두수와 최근 증감 추세'),
    'rate_1pp_steer': dict(label='거세우 1++ 출현율', unit='%', digits=1, drivers=[],
                           why='2024년부터 이어진 상승 추세와 계절 패턴'),
    'weight_steer':   dict(label='거세우 평균 도체중', unit='kg', digits=0, drivers=[],
                           why='2024년부터 이어진 증가 추세와 계절 패턴'),
}


def backtest(y, models, ctx, last, weights=None):
    """Pseudo out-of-sample: for each past origin, forecast 1..6 months ahead and compare."""
    errs = {h: [] for h in range(1, HORIZON + 1)}
    abs_err = []  # absolute errors in the target's own unit (for MAE / RMSE)
    per_model = {m.__name__: [] for m in models}
    origins = [m for m in sorted(y) if '2025-03' <= m < last]
    for t in origins:
        for h in range(1, HORIZON + 1):
            actual = y.get(shift(t, h))
            if actual is None or shift(t, h) > last: continue
            vals, ws = [], []
            for m in models:
                v = m(y, t, h, ctx)
                if v is not None and math.isfinite(v):
                    per_model[m.__name__].append(abs(v / actual - 1))
                    w = 1.0 if weights is None else weights.get(m.__name__, 0.0)
                    if w > 0: vals.append(v); ws.append(w)
            if vals:
                pred = float(np.average(vals, weights=ws))
                errs[h].append(pred / actual - 1)
                abs_err.append(pred - actual)
    backtest.last_abs = abs_err
    return errs, {k: (float(np.mean(v)) * 100 if v else None, len(v)) for k, v in per_model.items()}


def main():
    S = load(); ctx = {'series': S}
    now = datetime.now(ZoneInfo('Asia/Seoul'))
    out = {'generated_at_kst': now.strftime('%Y-%m-%d %H:%M KST'), 'horizon_months': HORIZON,
           'method': '모형 평균(작년 같은 달×최근 추세 / 작년 월별 흐름 / 추세+계절 / 요인 회귀). 범위는 2025~2026년 과거 시점 모의예측 오차로 계산한 80% 구간.',
           'excluded_outliers': sorted(f'{a} {b}' for a, b in EXCLUDE), 'targets': {}}
    for key, spec in TARGETS.items():
        y = S.get(key, {})
        if len(y) < 24: continue
        last = max(y)
        models = BASE_MODELS + ([driver_model(key, spec['drivers'])] if spec['drivers'] else [])
        _, per_model = backtest(y, models, ctx, last)
        weights = model_weights(per_model)
        errs, _ = backtest(y, models, ctx, last, weights)  # note: selection uses the same period (small-sample caveat)
        sig = {}
        for h in range(1, HORIZON + 1):
            e = errs[h]
            sig[h] = float(np.sqrt(np.mean(np.square(e)))) if len(e) >= 4 else None
        for h in range(2, HORIZON + 1):  # uncertainty never shrinks with horizon
            sig[h] = max(x for x in (sig[h], sig[h - 1]) if x is not None) if (sig[h] or sig[h - 1]) else None
        mape_all = [abs(x) for h in errs for x in errs[h]]
        rows = []
        for h in range(1, HORIZON + 1):
            p = ensemble_point(y, last, h, ctx, models, weights=weights)
            if p is None: continue
            s = sig[h] or 0.0
            d = spec['digits']; r = (lambda v: round(v, d) if d else int(round(v)))
            prev = y.get(shift(last, h - 12))
            rows.append({'month': shift(last, h), 'point': r(p), 'low': r(p * (1 - Z80 * s)), 'high': r(p * (1 + Z80 * s)),
                         'yoy_pct': round((p / prev - 1) * 100, 1) if prev else None})
        hist = [{'month': m, 'value': y[m]} for m in sorted(y)[-24:]]
        out['targets'][key] = {
            'label': spec['label'], 'unit': spec['unit'], 'based_on': spec['why'], 'last_observed': last,
            'last_value': y[last], 'forecast': rows, 'history': hist,
            'backtest_mape_pct': round(float(np.mean(mape_all)) * 100, 1) if mape_all else None,
            'backtest_points': len(mape_all),
            'backtest_mae': round(float(np.mean(np.abs(backtest.last_abs))), spec['digits'] + 1) if backtest.last_abs else None,
            'backtest_rmse': round(float(np.sqrt(np.mean(np.square(backtest.last_abs)))), spec['digits'] + 1) if backtest.last_abs else None,
            'backtest_note': '같은 기간으로 방법을 고르고 오차를 계산해 실제 오차는 조금 더 클 수 있음 (자료 2024년~)',
            'backtest_by_model_mape_pct': {k: (round(v, 1) if v is not None else None, n) for k, (v, n) in per_model.items()},
            'model_weights': {k: round(w / sum(weights.values()), 2) for k, w in weights.items() if w > 0} if weights else None,
            'range_pct_by_horizon': {h: round(Z80 * sig[h] * 100, 1) if sig[h] else None for h in sig}}
    (ROOT / 'forecast_data.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    for k, v in out['targets'].items():
        f = v['forecast']
        print(f"FORECAST {k:15s} last {v['last_observed']}={v['last_value']:.1f} | mape {v['backtest_mape_pct']}% n={v['backtest_points']} | "
              + ' '.join(f"{r['month'][2:]}:{r['point']}" for r in f), '|', v['backtest_by_model_mape_pct'])


if __name__ == '__main__':
    main()
