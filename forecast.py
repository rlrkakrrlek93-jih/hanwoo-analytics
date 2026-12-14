#!/usr/bin/env python3
"""Hanwoo 6-month outlook from the data shown on the site (plus official 2024~ quality history).

Only official observed values are used as inputs. Every forecast is the average of a few
simple, explainable models; the weights and the range are re-chosen at every past month using only data known then
(nested back-test), and the reference range comes from those honest errors.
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


MODEL_KO = {'naive_last': '지난달 값 유지', 'seasonal_drift': '작년 같은 달×최근 증감폭',
            'seasonal_level': '현재 수준×작년 월별 흐름', 'trend_season': '추세+계절'}
RANGE_LABEL = '과거 오차 기반 참고 범위'
NAIVE_MARGIN = 0.95  # the model must be at least 5% better than "last month unchanged" to be called better


def nested_backtest(y, models, ctx, last):
    """Honest out-of-sample test: at every past origin t, choose the model weights AND the
    range width using only what was known at t, then forecast 1..6 months ahead.
    Nothing after t is used for selection, so the errors are not flattered by the selection."""
    rows = []
    for t in [m for m in sorted(y) if '2025-03' <= m < last]:
        _, pm = backtest(y, models, ctx, t)
        w = model_weights(pm)
        past, _ = backtest(y, models, ctx, t, w)
        sig = range_sigma(past)
        for h in range(1, HORIZON + 1):
            tm = shift(t, h)
            if tm > last or tm not in y: continue
            p = ensemble_point(y, t, h, ctx, models, weights=w)
            if p is None: continue
            a = y[tm]; s = sig.get(h)
            rows.append({'t': t, 'h': h, 'pred': p, 'actual': a, 'naive': y.get(t),
                         'inside': None if s is None else bool(p * (1 - Z80 * s) <= a <= p * (1 + Z80 * s))})
    return rows


def range_sigma(errs):
    sig = {h: (float(np.sqrt(np.mean(np.square(errs[h])))) if len(errs.get(h, [])) >= 4 else None) for h in range(1, HORIZON + 1)}
    for h in range(2, HORIZON + 1):  # uncertainty never shrinks with horizon
        if sig[h - 1] is not None and (sig[h] is None or sig[h] < sig[h - 1]): sig[h] = sig[h - 1]
    return sig


def summarize(rows, digits):
    def block(rs):
        if not rs: return None
        pe = np.array([r['pred'] / r['actual'] - 1 for r in rs]); ae = np.array([r['pred'] - r['actual'] for r in rs])
        ne = np.array([r['naive'] / r['actual'] - 1 for r in rs if r['naive'] is not None])
        ins = [r['inside'] for r in rs if r['inside'] is not None]
        return {'n': len(rs), 'origins': len({r['t'] for r in rs}),
                'mae': round(float(np.mean(np.abs(ae))), digits + 1), 'rmse': round(float(np.sqrt(np.mean(ae ** 2))), digits + 1),
                'mape_pct': round(float(np.mean(np.abs(pe))) * 100, 2), 'bias_pct': round(float(np.mean(pe)) * 100, 2),
                'naive_mape_pct': round(float(np.mean(np.abs(ne))) * 100, 2) if len(ne) else None,
                'range_coverage_pct': round(float(np.mean(ins)) * 100, 0) if ins else None, 'range_checks': len(ins)}
    return block(rows), {h: block([r for r in rows if r['h'] == h]) for h in range(1, HORIZON + 1)}


def describe(weights, drivers_spec):
    if not weights: return '단순 방법 평균'
    parts = []
    for k, w in sorted(weights.items(), key=lambda kv: -kv[1]):
        if w <= 0: continue
        name = MODEL_KO.get(k) or ('요인 회귀(' + k.split(':', 1)[1] + ')')
        parts.append(f'{name} {round(w * 100)}%')
    return ', '.join(parts)


def main():
    S = load(); ctx = {'series': S}
    now = datetime.now(ZoneInfo('Asia/Seoul'))
    out = {'generated_at_kst': now.strftime('%Y-%m-%d %H:%M KST'), 'horizon_months': HORIZON,
           'range_label': RANGE_LABEL,
           'method': ('단순 방법 평균(작년 같은 달×최근 증감 / 작년 월별 흐름 / 추세+계절 / 지난달 값 유지, 요인 회귀는 후보). '
                      '검증은 중첩 방식: 2025년 3월 이후 매달, 그때까지 자료만으로 방법을 고르고 범위를 정해 1~6개월 뒤를 맞혀 봄. '
                      f'범위는 이 검증 오차로 만든 {RANGE_LABEL}이며 80% 포함을 보장하지 않음(실제 포함률을 함께 기록).'),
           'excluded_outliers': sorted(f'{a} {b}' for a, b in EXCLUDE), 'targets': {}}
    for key, spec in TARGETS.items():
        y = S.get(key, {})
        if len(y) < 24: continue
        last = max(y)
        models = BASE_MODELS + ([driver_model(key, spec['drivers'])] if spec['drivers'] else [])
        # final forecast: weights chosen with all data up to the last month (allowed: no future is used)
        _, per_model = backtest(y, models, ctx, last)
        weights = model_weights(per_model)
        # honest evaluation + range width from the nested (out-of-sample) errors
        nrows = nested_backtest(y, models, ctx, last)
        errs = {h: [r['pred'] / r['actual'] - 1 for r in nrows if r['h'] == h] for h in range(1, HORIZON + 1)}
        sig = range_sigma(errs)
        overall, by_h = summarize(nrows, spec['digits'])
        beats = bool(overall and overall['naive_mape_pct'] and overall['mape_pct'] <= overall['naive_mape_pct'] * NAIVE_MARGIN)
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
        used = {k: w / sum(weights.values()) for k, w in weights.items() if w > 0} if weights else None
        dropped = [k for k in (weights or {}) if k.startswith('driver:') and weights[k] <= 0] + \
                  [m.__name__ for m in models if m.__name__.startswith('driver:') and (not weights or m.__name__ not in weights)]
        out['targets'][key] = {
            'label': spec['label'], 'unit': spec['unit'],
            'based_on': describe(used, spec['drivers']),
            'candidate_drivers_not_used': sorted(set(dropped)) or None,
            'last_observed': last, 'last_value': y[last], 'forecast': rows, 'history': hist,
            'range_label': RANGE_LABEL,
            # headline accuracy = nested (out-of-sample) errors pooled over 1..6 months
            'backtest_mape_pct': round(overall['mape_pct'], 1) if overall else None,
            'backtest_points': overall['n'] if overall else 0,
            'backtest_mae': overall['mae'] if overall else None,
            'backtest_rmse': overall['rmse'] if overall else None,
            'naive_mape_pct': round(overall['naive_mape_pct'], 1) if overall and overall['naive_mape_pct'] is not None else None,
            'beats_naive': beats,
            'range_coverage_pct': overall['range_coverage_pct'] if overall else None,
            'range_checks': overall['range_checks'] if overall else 0,
            'backtest_by_horizon': by_h,
            'backtest_note': ('중첩 검증(그때까지 자료만으로 방법 선택·범위 결정). 연속된 달의 예측은 오차가 서로 겹쳐 '
                              f'실제 독립 표본은 {overall["origins"] if overall else 0}개 시점 수준으로 적음. 자료 2024년~.'),
            'selection_mape_pct_by_model': {k: (round(v, 1) if v is not None else None, n) for k, (v, n) in per_model.items()},
            'model_weights': {k: round(w, 2) for k, w in used.items()} if used else None,
            'range_pct_by_horizon': {h: round(Z80 * sig[h] * 100, 1) if sig[h] else None for h in sig}}
    (ROOT / 'forecast_data.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    for k, v in out['targets'].items():
        f = v['forecast']
        print(f"FORECAST {k:15s} last {v['last_observed']}={v['last_value']:.1f} | nested mape {v['backtest_mape_pct']}% "
              f"(naive {v['naive_mape_pct']}%, beats={v['beats_naive']}) coverage {v['range_coverage_pct']}%/{v['range_checks']} | "
              + ' '.join(f"{r['month'][2:]}:{r['point']}" for r in f), '|', v['based_on'])


if __name__ == '__main__':
    main()
