"""
6-Pair 1-Year M30->M3 RR3 backtest, grid max_open 2/3/4/5/6.
Pairs: SOL, HYPE, XRP, DOGE, TON, INJ (LINK dropped — weakest in 7-pair attribution)
Risk 2% per SL ($10 fixed), daily SL stop 3.
"""
from __future__ import annotations
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).parent
DATA = ROOT / 'data'
OUT = ROOT / 'results'; OUT.mkdir(exist_ok=True)

# Last 1 year period (skip 30d warmup, use full year for stats)
END = pd.Timestamp.now(tz='UTC').floor('h')
START = (END - pd.Timedelta(days=365)).floor('D')

START_EQUITY = 500.0
RISK_DOLLARS = 10.0
FEE_PCT = 0.00055
SLIP_PCT = 0.0005
ATR_PERIOD = 14
ATR_MULT = 1.5
RR_TARGET = 3.0
DONCHIAN_N = 20
CI_PERIOD = 14
CI_GATE = 38.2
OI_LOOKBACK_H1 = 8
OI_BREAKOUT_TH = 1.0
DAILY_SL_LIMIT = 3
MAX_OPEN_GRID = [2, 3, 4, 5, 6]

SYMBOLS = {
    'SOLUSDT':  {'m3': DATA/'sol_3m_1y.csv',  'oi': DATA/'sol_oi_h1_1y.csv'},
    'HYPEUSDT': {'m3': DATA/'hype_3m_1y.csv', 'oi': DATA/'hype_oi_h1_1y.csv'},
    'XRPUSDT':  {'m3': DATA/'xrp_3m_1y.csv',  'oi': DATA/'xrp_oi_h1_1y.csv'},
    'DOGEUSDT': {'m3': DATA/'doge_3m_1y.csv', 'oi': DATA/'doge_oi_h1_1y.csv'},
    'TONUSDT':  {'m3': DATA/'ton_3m_1y.csv',  'oi': DATA/'ton_oi_h1_1y.csv'},
    'INJUSDT':  {'m3': DATA/'inj_3m_1y.csv',  'oi': DATA/'inj_oi_h1_1y.csv'},
}


def atr_series(df, n):
    h, l, c = df.high, df.low, df.close; pc = c.shift(1)
    tr = pd.concat([(h-l), (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def ci_series(df, n=14):
    h, l, c = df.high, df.low, df.close; pc = c.shift(1)
    tr = pd.concat([(h-l), (h-pc).abs(), (l-pc).abs()], axis=1).max(axis=1)
    rng = (h.rolling(n).max() - l.rolling(n).min()).replace(0, np.nan)
    return 100 * np.log10(tr.rolling(n).sum()/rng) / np.log10(n)


def resample_30(df):
    return df.set_index('open_time').resample('30min', label='left', closed='left').agg(
        {'open':'first','high':'max','low':'min','close':'last','volume':'sum'}).dropna().reset_index()


def fixed_qty(side, entry, sl):
    if side == 'long':
        sl_exit = sl * (1 - SLIP_PCT)
        loss_unit = (entry - sl_exit) + FEE_PCT * (entry + sl_exit)
    else:
        sl_exit = sl * (1 + SLIP_PCT)
        loss_unit = (sl_exit - entry) + FEE_PCT * (entry + sl_exit)
    return 0 if loss_unit <= 0 else RISK_DOLLARS / loss_unit


def prepare(symbol, cfg):
    m1 = pd.read_csv(cfg['m3'], parse_dates=['open_time'])
    m1['open_time'] = pd.to_datetime(m1.open_time, utc=True)
    m30 = resample_30(m1)
    oi = pd.read_csv(cfg['oi'], parse_dates=['oi_time'])
    oi['oi_time'] = pd.to_datetime(oi.oi_time, utc=True)
    m1['atr_m1'] = atr_series(m1, ATR_PERIOD)
    m30['ci_m30'] = ci_series(m30, CI_PERIOD)
    m30['don_hi'] = m30.high.rolling(DONCHIAN_N).max().shift(1)
    m30['don_lo'] = m30.low.rolling(DONCHIAN_N).min().shift(1)
    m30 = pd.merge_asof(m30.sort_values('open_time'), oi.sort_values('oi_time'),
                        left_on='open_time', right_on='oi_time', direction='backward',
                        tolerance=pd.Timedelta('2h'))
    m30['oi_chg_8h'] = m30.open_interest.pct_change(OI_LOOKBACK_H1*2) * 100
    m30 = m30.dropna(subset=['ci_m30','don_hi','don_lo','open_interest','oi_chg_8h']).reset_index(drop=True)
    m1 = m1.dropna(subset=['atr_m1']).reset_index(drop=True)
    return (m30[m30.open_time >= START].reset_index(drop=True),
            m1[m1.open_time >= START].reset_index(drop=True))


def signals(m30):
    rows = []
    for _, r in m30.iterrows():
        side = None
        if r.ci_m30 < CI_GATE and r.oi_chg_8h >= OI_BREAKOUT_TH:
            if r.close > r.don_hi: side = 'long'
            elif r.close < r.don_lo: side = 'short'
        if side: rows.append({'signal_time': r.open_time, 'side': side,
                              'oi_chg_8h': r.oi_chg_8h, 'ci': r.ci_m30})
    return pd.DataFrame(rows)


def run_portfolio(syms_data, max_open, daily_limit=DAILY_SL_LIMIT):
    px = {sym: s['m1'].set_index('open_time') for sym, s in syms_data.items()}
    sigs = {sym: s['sig'] for sym, s in syms_data.items()}
    all_times = sorted(set().union(*[set(s['m1'].open_time) for s in syms_data.values()]))
    pending = {sym: [] for sym in syms_data}
    sig_idx = {sym: 0 for sym in syms_data}
    open_pos = {}; trades = []; daily_sl = {}; equity = START_EQUITY; eq_curve = []; skipped = 0
    for ts in all_times:
        day = str(ts.date())
        for sym in syms_data:
            sg = sigs[sym]
            while sig_idx[sym] < len(sg) and sg.iloc[sig_idx[sym]].signal_time <= ts:
                row = sg.iloc[sig_idx[sym]]
                pending[sym].append({'signal_time': row.signal_time, 'side': row.side, 'age': 0})
                sig_idx[sym] += 1
        for sym in list(open_pos):
            if ts not in px[sym].index: continue
            r = px[sym].loc[ts]; p = open_pos[sym]; p['bars_held'] += 1
            exited = False; reason = None; exit_px = None
            if p['side'] == 'long':
                if r.low <= p['sl']: exit_px = p['sl']*(1-SLIP_PCT); reason = 'SL'; exited = True
                elif r.high >= p['tp']: exit_px = p['tp']*(1-SLIP_PCT); reason = 'TP'; exited = True
            else:
                if r.high >= p['sl']: exit_px = p['sl']*(1+SLIP_PCT); reason = 'SL'; exited = True
                elif r.low <= p['tp']: exit_px = p['tp']*(1+SLIP_PCT); reason = 'TP'; exited = True
            if exited:
                gross = ((exit_px - p['entry']) if p['side'] == 'long' else (p['entry'] - exit_px)) * p['qty']
                fees = (p['entry']*p['qty'] + exit_px*p['qty']) * FEE_PCT
                net = gross - fees; equity += net
                trades.append({'symbol': sym, 'entry_time': p['entry_time'], 'exit_time': ts,
                               'side': p['side'], 'entry': p['entry'], 'exit': exit_px,
                               'qty': p['qty'], 'net': net, 'reason': reason,
                               'hours_held': p['bars_held']*3/60})
                if reason == 'SL':
                    d = str(p['entry_time'].date())
                    daily_sl[d] = daily_sl.get(d, 0) + 1
                del open_pos[sym]
        for sym in syms_data:
            if ts not in px[sym].index: continue
            if sym in open_pos: continue
            if len(open_pos) >= max_open: continue
            if not pending[sym]: continue
            if daily_sl.get(day, 0) >= daily_limit:
                skipped += len(pending[sym]); pending[sym] = []; continue
            p = pending[sym][0]; p['age'] += 1
            if p['age'] == 1:
                r = px[sym].loc[ts]; atr = r.atr_m1
                if pd.isna(atr) or atr <= 0:
                    pending[sym].pop(0); continue
                side = p['side']; c = r.close
                if side == 'long':
                    entry = c*(1+SLIP_PCT); sl = entry - ATR_MULT*atr; tp = entry + RR_TARGET*(entry-sl)
                else:
                    entry = c*(1-SLIP_PCT); sl = entry + ATR_MULT*atr; tp = entry - RR_TARGET*(sl-entry)
                qty = fixed_qty(side, entry, sl)
                if qty > 0:
                    open_pos[sym] = {'side': side, 'entry': entry, 'sl': sl, 'tp': tp,
                                     'qty': qty, 'entry_time': ts, 'bars_held': 0}
                pending[sym].pop(0)
            elif p['age'] > 1:
                pending[sym].pop(0)
        eq_curve.append({'time': ts, 'equity': equity})
    return pd.DataFrame(trades), pd.DataFrame(eq_curve), daily_sl, skipped


def stats(t, e, daily_sl, skipped):
    n = len(t)
    if n == 0: return {'trades': 0}
    w = t[t.net > 0]; l = t[t.net <= 0]
    pf = w.net.sum()/abs(l.net.sum()) if len(l) and l.net.sum() != 0 else float('inf')
    arr = e.equity.values
    peak = np.maximum.accumulate(arr)
    dd = ((arr - peak) / peak).min() * 100
    return {'trades': n, 'wr': (t.net > 0).mean()*100, 'pf': pf,
            'net': t.net.sum(), 'ret': t.net.sum()/START_EQUITY*100,
            'dd': dd, 'final': e.equity.iloc[-1],
            'tp_pct': (t.reason == 'TP').mean()*100,
            'sl_pct': (t.reason == 'SL').mean()*100,
            'avg_h': t.hours_held.mean(),
            'days_limit': sum(1 for v in daily_sl.values() if v >= DAILY_SL_LIMIT),
            'skipped': skipped}


def main():
    print(f'6-pair 1Y backtest | period {START} -> {END}')
    print('Loading data...')
    syms_data = {}
    for sym, cfg in SYMBOLS.items():
        m30, m1 = prepare(sym, cfg); sig = signals(m30)
        syms_data[sym] = {'m1': m1, 'sig': sig}
        print(f'  {sym}: signals={len(sig)} m1_bars={len(m1)} '
              f'range={m1.open_time.min()} -> {m1.open_time.max()}')

    grid_results = {}
    eq_curves = {}
    by_pair_all = {}
    print('\nRunning grid: max_open in', MAX_OPEN_GRID)
    for mo in MAX_OPEN_GRID:
        t, e, dl, sk = run_portfolio(syms_data, max_open=mo)
        s = stats(t, e, dl, sk)
        grid_results[mo] = s
        eq_curves[mo] = e
        by_pair_all[mo] = t.groupby('symbol').agg(
            trades=('net', 'count'),
            wr=('net', lambda x: (x > 0).mean()*100),
            net=('net', 'sum'),
            avg_h=('hours_held', 'mean')).reset_index().sort_values('net', ascending=False)
        t.to_csv(OUT/f'6pair_1y_rr3_max{mo}_trades.csv', index=False)
        print(f'  max_open={mo}: trades={s["trades"]} net=${s["net"]:.2f} '
              f'ret={s["ret"]:.2f}% DD={s["dd"]:.2f}% PF={s["pf"]:.2f} '
              f'WR={s["wr"]:.2f}% days_limit={s["days_limit"]} skipped={s["skipped"]}')

    # Summary
    summary = []
    summary.append('=== 6-Pair 1Y M30->M3 RR3 | Risk 2% | DL 3 | Grid Max-Open ===')
    summary.append(f'Pairs: {", ".join(SYMBOLS.keys())}')
    summary.append(f'Period: {START} -> {END} (~{(END-START).days}d)')
    summary.append('')
    summary.append('--- Grid comparison ---')
    summary.append(f'{"MaxOpen":<8}{"Trades":>8}{"WR%":>8}{"PF":>7}{"Net$":>11}'
                   f'{"Ret%":>9}{"DD%":>8}{"DLdays":>8}{"Skip":>7}{"AvgH":>7}')
    for mo in MAX_OPEN_GRID:
        s = grid_results[mo]
        summary.append(f'{mo:<8}{s["trades"]:>8}{s["wr"]:>8.2f}{s["pf"]:>7.2f}'
                       f'{s["net"]:>11.2f}{s["ret"]:>9.2f}{s["dd"]:>8.2f}'
                       f'{s["days_limit"]:>8}{s["skipped"]:>7}{s["avg_h"]:>7.1f}')
    summary.append('')
    summary.append('--- Per-pair contribution per max_open setting ---')
    for mo in MAX_OPEN_GRID:
        summary.append(f'\n[max_open={mo}]')
        summary.append(f'{"Symbol":<10}{"Trades":>8}{"WR%":>8}{"Net$":>10}{"AvgH":>7}')
        for _, r in by_pair_all[mo].iterrows():
            summary.append(f'{r["symbol"]:<10}{int(r.trades):>8}{r.wr:>8.1f}'
                           f'{r.net:>10.2f}{r.avg_h:>7.1f}')

    text = '\n'.join(summary)
    (OUT/'6pair_1y_rr3_grid_maxopen_summary.txt').write_text(text)

    # Equity curves overlaid
    fig, ax = plt.subplots(figsize=(14, 6))
    colors = {'2': '#10b981', '3': '#3b82f6', '4': '#8b5cf6', '5': '#f59e0b', '6': '#ef4444'}
    for mo in MAX_OPEN_GRID:
        ec = eq_curves[mo]
        ax.plot(ec.time, ec.equity, label=f'max_open={mo} (${grid_results[mo]["net"]:+.0f})',
                color=colors[str(mo)], lw=1.1)
    ax.axhline(START_EQUITY, color='gray', ls='--', lw=.7, alpha=.5)
    ax.set_title('6-Pair 1Y M30->M3 RR3 — Max Open Position Grid')
    ax.set_xlabel('Date'); ax.set_ylabel('Equity ($)')
    ax.legend(loc='upper left'); ax.grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(OUT/'6pair_1y_rr3_grid_maxopen_equity.png', dpi=120)

    print('\n' + text)
    print('\nSaved: results/6pair_1y_rr3_grid_maxopen_summary.txt')
    print('Saved: results/6pair_1y_rr3_grid_maxopen_equity.png')


if __name__ == '__main__':
    main()
