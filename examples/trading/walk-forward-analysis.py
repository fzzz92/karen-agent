"""
Walk-forward stability test for 6-pair POST-FILL-FIX bot.

Goal: split the full 2-year window into 4 consecutive non-overlapping
6-month sub-periods. Run the EXACT SAME parameters on each sub-period
independently. If all sub-periods are profitable with similar WR/PF,
the edge is robust across regimes (not curve-fit). If one or more
sub-periods crash, the edge is fragile.

NO PARAMETER TUNING. Same CI_GATE=38.2, OI_TH=1.0, ATR_MULT=1.5, RR=3.

Windows (anchored):
  W1: 2024-06-01 -> 2024-12-01 (early)
  W2: 2024-12-01 -> 2025-06-01
  W3: 2025-06-01 -> 2025-12-01
  W4: 2025-12-01 -> 2026-06-01 (latest)

Each window restarts equity from $500 to compare apples-to-apples.
"""
from __future__ import annotations
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)

START_EQUITY = 500.0
RISK_PCT = 0.02
RISK_DOLLARS = START_EQUITY * RISK_PCT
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
MAX_OPEN = 3

WINDOWS = [
    ("W1 2024-H2", "2024-06-01", "2024-12-01"),
    ("W2 2024Dec-2025May", "2024-12-01", "2025-06-01"),
    ("W3 2025Jun-2025Nov", "2025-06-01", "2025-12-01"),
    ("W4 2025Dec-2026May", "2025-12-01", "2026-06-01"),
]

SYMBOLS = {
    "SOLUSDT":  {"m3": DATA / "sol_3m_2y.csv",  "oi": DATA / "sol_oi_h1_2y.csv"},
    "HYPEUSDT": {"m3": DATA / "hype_3m_2y.csv", "oi": DATA / "hype_oi_h1_2y.csv"},
    "XRPUSDT":  {"m3": DATA / "xrp_3m_2y.csv",  "oi": DATA / "xrp_oi_h1_2y.csv"},
    "DOGEUSDT": {"m3": DATA / "doge_3m_2y.csv", "oi": DATA / "doge_oi_h1_2y.csv"},
    "TONUSDT":  {"m3": DATA / "ton_3m_2y.csv",  "oi": DATA / "ton_oi_h1_2y.csv"},
    "INJUSDT":  {"m3": DATA / "inj_3m_2y.csv",  "oi": DATA / "inj_oi_h1_2y.csv"},
}


def atr_series(df, n):
    h, l, c = df.high, df.low, df.close
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def ci_series(df, n=14):
    h, l, c = df.high, df.low, df.close
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    rng = (h.rolling(n).max() - l.rolling(n).min()).replace(0, np.nan)
    return 100 * np.log10(tr.rolling(n).sum() / rng) / np.log10(n)


def resample(df, rule):
    return (
        df.set_index("open_time")
        .resample(rule, label="left", closed="left")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
        .reset_index()
    )


def safety_qty(side, entry, sl_safety):
    if side == "long":
        sl_exit = sl_safety * (1 - SLIP_PCT)
        loss_unit = (entry - sl_exit) + FEE_PCT * (entry + sl_exit)
    else:
        sl_exit = sl_safety * (1 + SLIP_PCT)
        loss_unit = (sl_exit - entry) + FEE_PCT * (entry + sl_exit)
    return 0 if loss_unit <= 0 else RISK_DOLLARS / loss_unit


def post_fill_sltp(side, entry, qty):
    if side == "long":
        sl = (entry * (1 + FEE_PCT) - RISK_DOLLARS / qty) / (1 - FEE_PCT)
        tp = entry + (RR_TARGET * RISK_DOLLARS) / qty
    else:
        sl = (entry * (1 - FEE_PCT) + RISK_DOLLARS / qty) / (1 + FEE_PCT)
        tp = entry - (RR_TARGET * RISK_DOLLARS) / qty
    return sl, tp


def prepare_full(symbol, cfg):
    """Prepare full M3+M30+OI dataframe with indicators (computed across all data, not per-window)."""
    m3 = pd.read_csv(cfg["m3"], parse_dates=["open_time"])
    m3["open_time"] = pd.to_datetime(m3.open_time, utc=True)
    m30 = resample(m3, "30min")
    oi = pd.read_csv(cfg["oi"], parse_dates=["oi_time"])
    oi["oi_time"] = pd.to_datetime(oi.oi_time, utc=True)
    m3["atr_m3"] = atr_series(m3, ATR_PERIOD)
    m30["ci_m30"] = ci_series(m30, CI_PERIOD)
    m30["don_hi"] = m30.high.rolling(DONCHIAN_N).max().shift(1)
    m30["don_lo"] = m30.low.rolling(DONCHIAN_N).min().shift(1)
    m30 = pd.merge_asof(
        m30.sort_values("open_time"),
        oi.sort_values("oi_time"),
        left_on="open_time",
        right_on="oi_time",
        direction="backward",
        tolerance=pd.Timedelta("2h"),
    )
    m30["oi_chg_8h"] = m30.open_interest.pct_change(OI_LOOKBACK_H1 * 2) * 100
    m30 = m30.dropna(subset=["ci_m30", "don_hi", "don_lo", "open_interest", "oi_chg_8h"]).reset_index(drop=True)
    m3 = m3.dropna(subset=["atr_m3"]).reset_index(drop=True)
    return m30, m3


def signals(m30):
    rows = []
    for _, r in m30.iterrows():
        side = None
        if r.ci_m30 < CI_GATE and r.oi_chg_8h >= OI_BREAKOUT_TH:
            if r.close > r.don_hi:
                side = "long"
            elif r.close < r.don_lo:
                side = "short"
        if side:
            rows.append({"signal_time": r.open_time, "side": side, "oi_chg_8h": r.oi_chg_8h, "ci": r.ci_m30})
    return pd.DataFrame(rows)


def run_window(window_name, start_ts, end_ts, full_data):
    """Run one walk-forward window. full_data = pre-computed indicators."""
    syms = {}
    for sym, (m30_full, m3_full) in full_data.items():
        m3 = m3_full[(m3_full.open_time >= start_ts) & (m3_full.open_time < end_ts)].reset_index(drop=True)
        sig_full = signals(m30_full)
        sig = sig_full[(sig_full.signal_time >= start_ts) & (sig_full.signal_time < end_ts)].reset_index(drop=True)
        syms[sym] = {"m3": m3, "sig": sig}

    all_times = sorted(set().union(*[set(s["m3"].open_time) for s in syms.values() if not s["m3"].empty]))
    if not all_times:
        return None
    px = {sym: s["m3"].set_index("open_time") for sym, s in syms.items() if not s["m3"].empty}

    pending = {sym: [] for sym in SYMBOLS}
    sig_idx = {sym: 0 for sym in SYMBOLS}
    sigs = {sym: syms[sym]["sig"] for sym in SYMBOLS}

    open_pos = {}
    trades = []
    daily_sl = {}
    equity = START_EQUITY
    eq_curve = []

    for ts in all_times:
        day = str(ts.date())
        for sym in SYMBOLS:
            sg = sigs[sym]
            while sig_idx[sym] < len(sg) and sg.iloc[sig_idx[sym]].signal_time <= ts:
                row = sg.iloc[sig_idx[sym]]
                pending[sym].append({"signal_time": row.signal_time, "side": row.side, "age": 0, "oi_chg_8h": row.oi_chg_8h, "ci": row.ci})
                sig_idx[sym] += 1

        for sym in list(open_pos):
            if sym not in px or ts not in px[sym].index:
                continue
            r = px[sym].loc[ts]
            p = open_pos[sym]
            p["bars_held"] += 1
            exited = False; reason = None; exit_px = None
            if p["side"] == "long":
                if r.low <= p["sl"]: exit_px = p["sl"] * (1 - SLIP_PCT); reason = "SL"; exited = True
                elif r.high >= p["tp"]: exit_px = p["tp"] * (1 - SLIP_PCT); reason = "TP"; exited = True
            else:
                if r.high >= p["sl"]: exit_px = p["sl"] * (1 + SLIP_PCT); reason = "SL"; exited = True
                elif r.low <= p["tp"]: exit_px = p["tp"] * (1 + SLIP_PCT); reason = "TP"; exited = True
            if exited:
                gross = ((exit_px - p["entry"]) if p["side"] == "long" else (p["entry"] - exit_px)) * p["qty"]
                fees = (p["entry"] * p["qty"] + exit_px * p["qty"]) * FEE_PCT
                net = gross - fees
                equity += net
                trades.append({
                    "symbol": sym, "entry_time": p["entry_time"], "exit_time": ts,
                    "side": p["side"], "entry": p["entry"], "exit": exit_px,
                    "qty": p["qty"], "net": net, "reason": reason,
                    "hours_held": p["bars_held"] * 3 / 60, "r_multiple": net / RISK_DOLLARS,
                })
                if reason == "SL":
                    d = str(p["entry_time"].date())
                    daily_sl[d] = daily_sl.get(d, 0) + 1
                del open_pos[sym]

        for sym in SYMBOLS:
            if sym not in px or ts not in px[sym].index: continue
            if sym in open_pos: continue
            if not pending[sym]: continue
            if daily_sl.get(day, 0) >= DAILY_SL_LIMIT:
                pending[sym] = []
                continue
            if len(open_pos) >= MAX_OPEN:
                p = pending[sym][0]; p["age"] += 1
                if p["age"] > 1: pending[sym].pop(0)
                continue
            p = pending[sym][0]
            p["age"] += 1
            if p["age"] == 1:
                r = px[sym].loc[ts]; atr = r.atr_m3
                if pd.isna(atr) or atr <= 0:
                    pending[sym].pop(0); continue
                side = p["side"]; c = r.close
                if side == "long":
                    entry = c * (1 + SLIP_PCT)
                    sl_safety = entry - ATR_MULT * atr
                else:
                    entry = c * (1 - SLIP_PCT)
                    sl_safety = entry + ATR_MULT * atr
                qty = safety_qty(side, entry, sl_safety)
                if qty <= 0:
                    pending[sym].pop(0); continue
                sl, tp = post_fill_sltp(side, entry, qty)
                open_pos[sym] = {
                    "side": side, "entry": entry, "sl": sl, "tp": tp, "qty": qty,
                    "entry_time": ts, "bars_held": 0,
                }
                pending[sym].pop(0)
            elif p["age"] > 1:
                pending[sym].pop(0)

        eq_curve.append({"time": ts, "equity": equity})

    trades = pd.DataFrame(trades)
    eq = pd.DataFrame(eq_curve)
    n = len(trades)
    if n == 0:
        return {"name": window_name, "n": 0, "wr": 0, "pf": 0, "ret": 0, "dd": 0, "trades": trades, "eq": eq}

    wr = (trades.net > 0).mean() * 100
    w = trades[trades.net > 0]; l = trades[trades.net <= 0]
    pf = w.net.sum() / abs(l.net.sum()) if len(l) and l.net.sum() != 0 else float("inf")
    arr = eq.equity.values
    peak = np.maximum.accumulate(arr)
    dd = ((arr - peak) / peak).min() * 100 if len(arr) else 0
    ret_pct = trades.net.sum() / START_EQUITY * 100
    avg_w = w.net.mean() if len(w) else 0
    avg_l = l.net.mean() if len(l) else 0

    # Per-pair breakdown
    per_pair = {}
    for sym in SYMBOLS:
        t = trades[trades.symbol == sym]
        if t.empty:
            per_pair[sym] = None
            continue
        ws = t[t.net > 0]; ls = t[t.net <= 0]
        pfs = ws.net.sum() / abs(ls.net.sum()) if len(ls) and ls.net.sum() != 0 else float("inf")
        per_pair[sym] = {"n": len(t), "wr": (t.net > 0).mean() * 100, "pf": pfs, "net": t.net.sum()}

    return {
        "name": window_name, "n": n, "wr": wr, "pf": pf, "ret": ret_pct, "dd": dd,
        "avg_w": avg_w, "avg_l": avg_l, "trades": trades, "eq": eq,
        "start": eq.time.iloc[0], "end": eq.time.iloc[-1],
        "per_pair": per_pair,
    }


def main():
    print("Pre-computing indicators on full 2y data...")
    full_data = {sym: prepare_full(sym, cfg) for sym, cfg in SYMBOLS.items()}

    results = []
    for name, start, end in WINDOWS:
        s = pd.Timestamp(start, tz="UTC")
        e = pd.Timestamp(end, tz="UTC")
        print(f"Running {name}: {start} -> {end}")
        r = run_window(name, s, e, full_data)
        if r:
            results.append(r)

    # Build summary
    lines = []
    lines.append("=== WALK-FORWARD STABILITY TEST | 6-pair POST-FILL-FIX | RR3 | Risk 2% | DL3SL ===")
    lines.append("Same parameters across all windows. NO tuning per-window.")
    lines.append(f"CI_GATE={CI_GATE} | OI_TH={OI_BREAKOUT_TH}% | ATR_MULT={ATR_MULT} | RR={RR_TARGET}")
    lines.append("")

    lines.append(f"{'Window':<22} {'Trades':>7} {'WR%':>6} {'PF':>5} {'Return%':>8} {'MaxDD%':>7} {'AvgW':>7} {'AvgL':>7}")
    lines.append("-" * 80)
    for r in results:
        if r["n"] == 0:
            lines.append(f"{r['name']:<22} {'0':>7} {'-':>6} {'-':>5} {'-':>8} {'-':>7} {'-':>7} {'-':>7}")
            continue
        lines.append(f"{r['name']:<22} {r['n']:>7} {r['wr']:>6.1f} {r['pf']:>5.2f} {r['ret']:>+8.1f} {r['dd']:>+7.2f} {r['avg_w']:>+7.2f} {r['avg_l']:>+7.2f}")
    lines.append("")

    # Per-pair breakdown
    lines.append("--- Per-pair PF by window ---")
    header = f"{'Pair':<10}" + "".join(f"{r['name'][:18]:>20}" for r in results)
    lines.append(header)
    for sym in SYMBOLS:
        row = f"{sym:<10}"
        for r in results:
            pp = r["per_pair"].get(sym)
            if pp is None:
                row += f"{'(none)':>20}"
            else:
                cell = f"PF={pp['pf']:.2f} (n={pp['n']})"
                row += f"{cell:>20}"
        lines.append(row)
    lines.append("")

    # Stability verdict
    pfs_active = [r["pf"] for r in results if r["n"] > 0 and r["pf"] != float("inf")]
    rets = [r["ret"] for r in results if r["n"] > 0]
    pf_min = min(pfs_active) if pfs_active else 0
    pf_max = max(pfs_active) if pfs_active else 0
    pf_avg = sum(pfs_active) / len(pfs_active) if pfs_active else 0
    ret_min = min(rets) if rets else 0
    ret_max = max(rets) if rets else 0
    losing_windows = sum(1 for r in results if r["n"] > 0 and r["ret"] <= 0)

    lines.append("--- Stability metrics ---")
    lines.append(f"PF range: {pf_min:.2f} -> {pf_max:.2f}  (avg {pf_avg:.2f})")
    lines.append(f"Return range: {ret_min:+.1f}% -> {ret_max:+.1f}%")
    lines.append(f"Losing windows: {losing_windows}/{len(results)}")
    lines.append("")

    if losing_windows == 0 and pf_min > 1.5:
        verdict = "🟢 STRONG — edge stable across all 4 sub-periods"
    elif losing_windows == 0 and pf_min > 1.2:
        verdict = "🟡 OK — edge persists but PF varies; expect haircut live"
    elif losing_windows <= 1 and pf_min > 1.0:
        verdict = "🟡 FRAGILE — barely positive in worst window"
    else:
        verdict = "🔴 CURVE-FIT or REGIME-DEPENDENT — strategy fails in some periods"
    lines.append(f"Verdict: {verdict}")

    text = "\n".join(lines)
    base = "walkforward_6pair_postfill"
    (OUT / f"{base}_summary.txt").write_text(text)

    # Plot equity curves side-by-side (each window restarts at $500)
    fig, axes = plt.subplots(2, 2, figsize=(14, 8))
    for ax, r in zip(axes.flat, results):
        if r["n"] == 0:
            ax.set_title(f"{r['name']} (no trades)")
            continue
        ax.plot(r["eq"].time, r["eq"].equity, color="#22c55e", lw=1.2)
        ax.axhline(START_EQUITY, color="gray", ls="--", lw=0.7)
        ax.set_title(f"{r['name']}\nPF {r['pf']:.2f} | Return {r['ret']:+.1f}% | DD {r['dd']:+.2f}% | n={r['n']}")
        ax.grid(alpha=0.3)
        ax.tick_params(axis="x", rotation=30, labelsize=8)
    fig.suptitle("Walk-forward 4 windows (each restarts at $500)", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUT / f"{base}_equity.png", dpi=120)

    print(text)
    print(f"\nSaved: results/{base}_summary.txt + _equity.png")


if __name__ == "__main__":
    main()
