#!/usr/bin/env python3
"""Bybit Demo live-order runner: 6-pair M30 EMA200 Donchian -> M3 execution.

Runs safely via cron every 1 minute. Silent when no event.
Credentials/config: ~/.agent/credentials/bybit-demo.env
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import socket
import time
import urllib.parse
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN, ROUND_UP
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Any

import pandas as pd
import numpy as np
import requests

from fetch_data import doh_resolve, get_via_ip, HOSTNAME

# ---- DoH-backed getaddrinfo (bypass ISP DNS poisoning for *.bybit.com) ----
_DOH_HOSTS = ("api.bybit.com", "api-demo.bybit.com", "api-testnet.bybit.com")
_DOH_CACHE: dict[str, tuple[float, list[str]]] = {}
_DOH_TTL = 300.0  # 5 min
_orig_getaddrinfo = socket.getaddrinfo


def _doh_getaddrinfo(host, port, *args, **kwargs):
    if host in _DOH_HOSTS:
        now = time.time()
        cached = _DOH_CACHE.get(host)
        if cached and now - cached[0] < _DOH_TTL:
            ips = cached[1]
        else:
            try:
                ips = doh_resolve(host)
                _DOH_CACHE[host] = (now, ips)
            except Exception:
                ips = cached[1] if cached else []
        if ips:
            results = []
            for ip in ips:
                try:
                    results.extend(_orig_getaddrinfo(ip, port, *args, **kwargs))
                except Exception:
                    continue
            if results:
                return results
    return _orig_getaddrinfo(host, port, *args, **kwargs)


socket.getaddrinfo = _doh_getaddrinfo
# ---- end DoH patch ----

ROOT = Path(__file__).parent
FWD = ROOT / "forward"
FWD.mkdir(exist_ok=True)
CRED = Path.home() / ".agent" / "credentials" / "bybit-demo.env"
STATE_PATH = FWD / "bot-trading-bybit-state.json"
HEALTH_PATH = FWD / "bot-trading-bybit-health.json"

CATEGORY = "linear"
FEE_PCT = 0.00055
SLIP_PCT = 0.0005
ATR_PERIOD = 14
ATR_MULT = 1.5
DONCHIAN_N = 20



def utc_now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def iso(ts) -> str:
    return pd.Timestamp(ts).isoformat()


def load_env(path: Path = CRED) -> dict[str, str]:
    env: dict[str, str] = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


ENV = load_env()
SYMBOLS = [s.strip() for s in ENV.get("BYBIT_SYMBOLS", "SOLUSDT,HYPEUSDT").split(",") if s.strip()]
BASE_URL = ENV.get("BYBIT_BASE_URL", "https://api-demo.bybit.com").rstrip("/")
ACCOUNT_TYPE = ENV.get("BYBIT_ACCOUNT_TYPE", "UNIFIED")
VIRTUAL_EQUITY = float(ENV.get("BYBIT_VIRTUAL_EQUITY", "500"))
RISK_PCT = float(ENV.get("BYBIT_RISK_PCT", "0.02"))
RISK_DOLLARS = VIRTUAL_EQUITY * RISK_PCT
LEVERAGE = int(float(ENV.get("BYBIT_LEVERAGE", "50")))
RR_TARGET = float(ENV.get("BYBIT_RR_TARGET", "3"))
TP_DOLLARS = RISK_DOLLARS * RR_TARGET
SIGNAL_INTERVAL = ENV.get("BYBIT_SIGNAL_INTERVAL", "60")
EXEC_INTERVAL = ENV.get("BYBIT_EXEC_INTERVAL", "5")
SIGNAL_LABEL = ENV.get("BYBIT_SIGNAL_LABEL", f"M{SIGNAL_INTERVAL}" if SIGNAL_INTERVAL != "60" else "H1")
EXEC_LABEL = ENV.get("BYBIT_EXEC_LABEL", f"M{EXEC_INTERVAL}")
SIGNAL_MINUTES = int(float(SIGNAL_INTERVAL))
ENTRY_EXPIRY_MIN = int(float(ENV.get("BYBIT_ENTRY_EXPIRY_MIN", "45")))
DAILY_SL_LIMIT = int(float(ENV.get("BYBIT_DAILY_SL_LIMIT_R", "3")))
DAILY_TZ = ZoneInfo(ENV.get("BYBIT_DAILY_TZ", "Asia/Jakarta"))
MAX_OPEN = int(float(ENV.get("BYBIT_MAX_OPEN_POSITIONS", "2")))


class Bybit:
    def __init__(self) -> None:
        self.key = ENV["BYBIT_API_KEY"]
        self.secret = ENV["BYBIT_API_SECRET"]
        self.recv = "20000"
        self.time_offset_ms = 0
        self._sync_time()

    def _sync_time(self) -> None:
        """Keep signed requests inside Bybit's server-time window."""
        try:
            local_before = int(time.time() * 1000)
            r = requests.get(BASE_URL + "/v5/market/time", timeout=10)
            local_after = int(time.time() * 1000)
            data = r.json()
            server_ms = int(data.get("time") or int(data["result"]["timeNano"]) // 1_000_000)
            local_mid = (local_before + local_after) // 2
            self.time_offset_ms = server_ms - local_mid
        except Exception:
            self.time_offset_ms = 0

    def _timestamp_ms(self) -> str:
        # Bybit rejects timestamps more than ~1s ahead; bias slightly behind server time.
        return str(int(time.time() * 1000) + self.time_offset_ms - 500)

    def _sign(self, ts: str, payload: str) -> str:
        raw = ts + self.key + self.recv + payload
        return hmac.new(self.secret.encode(), raw.encode(), hashlib.sha256).hexdigest()

    def _headers(self, payload: str) -> dict[str, str]:
        ts = self._timestamp_ms()
        return {
            "X-BAPI-API-KEY": self.key,
            "X-BAPI-SIGN": self._sign(ts, payload),
            "X-BAPI-TIMESTAMP": ts,
            "X-BAPI-RECV-WINDOW": self.recv,
            "Content-Type": "application/json",
        }

    def _request(self, method: str, url: str, payload: str, **kwargs) -> dict[str, Any]:
        last_err = None
        for attempt in range(3):
            try:
                if method == "GET":
                    r = requests.get(url, headers=self._headers(payload), timeout=20, **kwargs)
                else:
                    r = requests.post(url, headers=self._headers(payload), timeout=20, **kwargs)
                data = r.json()
                if data.get("retCode") == 10002:
                    self._sync_time()
                    last_err = RuntimeError(f"{method} {url} retCode=10002 {data.get('retMsg')}")
                    time.sleep(0.35 * (attempt + 1))
                    continue
                return data
            except (requests.RequestException, ValueError) as e:
                last_err = e
                time.sleep(0.5 * (attempt + 1))
        if last_err:
            raise last_err
        raise RuntimeError(f"{method} {url} failed after retries")

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = params or {}
        qs = urllib.parse.urlencode(params)
        url = BASE_URL + path + (("?" + qs) if qs else "")
        data = self._request("GET", url, qs)
        if data.get("retCode") != 0:
            raise RuntimeError(f"GET {path} retCode={data.get('retCode')} {data.get('retMsg')}")
        return data

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body, separators=(",", ":"))
        data = self._request("POST", BASE_URL + path, payload, data=payload)
        if data.get("retCode") != 0:
            raise RuntimeError(f"POST {path} retCode={data.get('retCode')} {data.get('retMsg')} body={body}")
        return data


def load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"created_at": iso(utc_now()), "processed_signals": [], "pending": [], "open": {}, "closed": []}


def save_state(st: dict[str, Any]) -> None:
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2, sort_keys=True))
    tmp.replace(STATE_PATH)


def write_health(status: str, **extra: Any) -> None:
    health = {"status": status, "time": iso(utc_now()), **extra}
    tmp = HEALTH_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(health, indent=2, sort_keys=True))
    tmp.replace(HEALTH_PATH)


def api_get_public(path: str, ips: list[str]) -> dict[str, Any]:
    last = None
    for attempt in range(3):
        for ip in ips:
            try:
                data = get_via_ip(ip, HOSTNAME, path)
                if data.get("retCode") == 0:
                    return data
                last = data
            except Exception as e:
                last = repr(e)
        try:
            r = requests.get(BASE_URL + path, timeout=20)
            data = r.json()
            if data.get("retCode") == 0:
                return data
            last = data
        except Exception as e:
            last = repr(e)
        time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"public api failed {path}: {last}")


def fetch_klines(symbol: str, interval: str, limit: int, ips: list[str]) -> pd.DataFrame:
    path = f"/v5/market/kline?category={CATEGORY}&symbol={symbol}&interval={interval}&limit={limit}"
    rows = api_get_public(path, ips).get("result", {}).get("list", [])
    df = pd.DataFrame(rows, columns=["open_time", "open", "high", "low", "close", "volume", "turnover"])
    df["open_time"] = pd.to_datetime(pd.to_numeric(df["open_time"]), unit="ms", utc=True)
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = df[c].astype(float)
    df = df[["open_time", "open", "high", "low", "close", "volume"]].drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    minutes = int(interval)
    cutoff = (utc_now() - pd.Timedelta(minutes=minutes)).floor(f"{minutes}min")
    return df[df["open_time"] <= cutoff].reset_index(drop=True)


def atr(df: pd.DataFrame, n: int) -> pd.Series:
    h, l, c = df.high, df.low, df.close
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    return df.set_index("open_time").resample(rule, label="left", closed="left").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna().reset_index()


def prepare(symbol: str, ips: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    exec_df = fetch_klines(symbol, EXEC_INTERVAL, 1000, ips)
    signal_df = fetch_klines(symbol, SIGNAL_INTERVAL, 1000, ips)
    exec_df["atr_exec"] = atr(exec_df, ATR_PERIOD)
    signal_df["ema200"] = signal_df.close.ewm(span=200, adjust=False).mean()
    signal_df["don_hi"] = signal_df.high.rolling(DONCHIAN_N).max().shift(1)
    signal_df["don_lo"] = signal_df.low.rolling(DONCHIAN_N).min().shift(1)
    signal_df = signal_df.dropna(subset=["ema200", "don_hi", "don_lo"]).reset_index(drop=True)
    exec_df = exec_df.dropna(subset=["atr_exec"]).reset_index(drop=True)
    return signal_df, exec_df


def latest_signal(signal_df: pd.DataFrame) -> dict[str, Any] | None:
    if signal_df.empty:
        return None
    r = signal_df.iloc[-1]
    side = None
    if r.close > r.ema200 and r.close > r.don_hi:
        side = "long"
    elif r.close < r.ema200 and r.close < r.don_lo:
        side = "short"
    if not side:
        return None
    return {"signal_time": iso(r.open_time), "side": side, "m30_close": float(r.close), "ema200": float(r.ema200)}


def dec_floor(x: float, step: str) -> str:
    d = Decimal(str(x)); s = Decimal(step)
    q = (d / s).to_integral_value(rounding=ROUND_DOWN) * s
    return format(q.normalize(), "f")


def dec_price(x: float, tick: str, side_round: str) -> str:
    d = Decimal(str(x)); s = Decimal(tick)
    rounding = ROUND_DOWN if side_round == "down" else ROUND_UP
    q = (d / s).to_integral_value(rounding=rounding) * s
    return format(q.normalize(), "f")


def dec_price_nearest(x: float, tick: str) -> str:
    d = Decimal(str(x)); s = Decimal(tick)
    q = (d / s).to_integral_value() * s
    return format(q.normalize(), "f")


def instruments(client: Bybit, symbol: str) -> dict[str, Any]:
    row = client.get("/v5/market/instruments-info", {"category": CATEGORY, "symbol": symbol})["result"]["list"][0]
    return row


def positions(client: Bybit) -> list[dict[str, Any]]:
    rows = client.get("/v5/position/list", {"category": CATEGORY, "settleCoin": "USDT"})["result"]["list"]
    return [r for r in rows if float(r.get("size") or 0) > 0]


def daily_date(ts: Any | None = None) -> str:
    """Trading day boundary follows configured local timezone (default WIB)."""
    base = utc_now() if ts is None else pd.Timestamp(ts)
    return base.tz_convert(DAILY_TZ).strftime("%Y-%m-%d")


def daily_sl_count(st: dict[str, Any]) -> int:
    today = daily_date()
    count = 0
    for x in st.get("closed", []):
        if x.get("reason") != "SL":
            continue
        try:
            trade_day = daily_date(x.get("time"))
        except Exception:
            trade_day = str(x.get("date"))
        if trade_day == today:
            count += 1
    return count


def wallet_balance(client: Bybit) -> float | None:
    try:
        data = client.get("/v5/account/wallet-balance", {"accountType": ACCOUNT_TYPE, "coin": "USDT"})
        coins = ((data.get("result", {}).get("list") or [{}])[0].get("coin") or [])
        for coin in coins:
            if coin.get("coin") == "USDT":
                return float(coin.get("walletBalance") or coin.get("equity") or 0)
    except Exception:
        return None
    return None


def fmt_usd(x: float | None) -> str:
    if x is None:
        return "$-"
    return f"${x:,.0f}" if abs(x - round(x)) < 0.005 else f"${x:,.2f}"


def _fetch_all_closed(client: Bybit) -> list[dict[str, Any]]:
    """Pull full closed-pnl history from Bybit for all tracked symbols."""
    seen = {(c["symbol"], round(float(c["pnl"]), 4), c.get("time", "")) for c in []}  # rebuilt below
    all_trades: list[dict[str, Any]] = []
    for sym in SYMBOLS:
        try:
            data = client.get("/v5/position/closed-pnl", {"category": CATEGORY, "symbol": sym, "limit": 50})
            for row in data.get("result", {}).get("list", []):
                pnl = float(row.get("closedPnl") or 0)
                updated_ms = int(row.get("updatedTime") or 0)
                if updated_ms:
                    ts = datetime.fromtimestamp(updated_ms / 1000, tz=timezone.utc)
                else:
                    ts = utc_now()
                all_trades.append({
                    "symbol": sym,
                    "pnl": round(pnl, 4),
                    "reason": "TP" if pnl > 0 else "SL",
                    "date": daily_date(ts),
                    "time": iso(ts),
                })
        except Exception:
            pass
    return all_trades


def sync_closed(client: Bybit, st: dict[str, Any]) -> list[str]:
    msgs: list[str] = []
    live_syms = {p["symbol"] for p in positions(client)}
    balance = None

    # --- Phase 1: detect vanished tracked positions (original logic) ---
    for sym, op in list(st.get("open", {}).items()):
        if sym in live_syms:
            continue
        reason = "CLOSED"
        pnl = None
        exit_price = None
        try:
            data = client.get("/v5/position/closed-pnl", {"category": CATEGORY, "symbol": sym, "limit": 10})
            rows = data.get("result", {}).get("list", [])
            opened_ms = int(pd.Timestamp(op.get("opened_at", 0)).timestamp() * 1000) if op.get("opened_at") else 0
            rows = [r for r in rows if int(r.get("updatedTime") or 0) >= opened_ms] or rows
            rows = sorted(rows, key=lambda r: int(r.get("updatedTime") or 0), reverse=True)
            if rows:
                row0 = rows[0]
                pnl = float(row0.get("closedPnl") or 0)
                expected_tp = float(op.get("tp") or 0)
                expected_sl = float(op.get("sl") or 0)
                exit_price = float(row0.get("avgExitPrice") or 0)
                if exit_price and expected_tp and abs(exit_price - expected_tp) / expected_tp < 0.002:
                    reason = "TP"
                elif exit_price and expected_sl and abs(exit_price - expected_sl) / expected_sl < 0.002:
                    reason = "SL"
                else:
                    reason = "TP" if pnl > 0 else "SL" if pnl < 0 else "CLOSE"
                updated_ms = int(row0.get("updatedTime") or 0)
                if updated_ms:
                    ts = datetime.fromtimestamp(updated_ms / 1000, tz=timezone.utc)
                else:
                    ts = utc_now()
        except Exception:
            ts = utc_now()
        st.setdefault("closed", []).append({"symbol": sym, "date": daily_date(ts), "reason": reason, "pnl": round(pnl, 4) if pnl is not None else None, "time": iso(ts)})
        st["open"].pop(sym, None)
        if balance is None:
            balance = wallet_balance(client)
        entry_px = fmt_price(op.get("actual_entry", op.get("entry_est", "-")))
        if reason == "TP":
            tp_px = fmt_price(op.get("tp", "-"))
            pnl_text = f"+${abs(pnl):.2f}" if pnl is not None else "+$-"
            msgs.append(
                f"🟢 TAKE PROFIT {sym}\n"
                f"Entry {entry_px} → TP {tp_px}\n"
                f"Profit {pnl_text}\n"
                f"Balance : {fmt_usd(balance)}\n"
                f"Daily Loss: {daily_sl_count(st)}/{DAILY_SL_LIMIT}"
            )
        elif reason == "SL":
            sl_px = fmt_price(op.get("sl", "-"))
            pnl_text = f"-${abs(pnl):.2f}" if pnl is not None else "-$-"
            msgs.append(
                f"🔴 STOP LOSS {sym}\n"
                f"Entry {entry_px} → SL {sl_px}\n"
                f"Loss {pnl_text}\n"
                f"Balance : {fmt_usd(balance)}\n"
                f"Daily Loss: {daily_sl_count(st)}/{DAILY_SL_LIMIT}"
            )
        else:
            # CLOSE/manual close notifications are intentionally muted; only TP/SL are useful alerts.
            pass

    # --- Phase 2: reconcile with full Bybit closed-pnl history ---
    existing_keys = {(c["symbol"], round(float(c["pnl"]), 4), c.get("time", "")) for c in st.get("closed", [])}
    bybit_trades = _fetch_all_closed(client)
    new_count = 0
    for trade in bybit_trades:
        key = (trade["symbol"], trade["pnl"], trade["time"])
        if key not in existing_keys:
            st.setdefault("closed", []).append(trade)
            existing_keys.add(key)
            new_count += 1

    # Deduplicate by (symbol, time) keeping latest pnl
    seen: dict[tuple, dict] = {}
    for c in st.get("closed", []):
        k = (c["symbol"], c.get("time", ""))
        seen[k] = c  # last write wins (shouldn't matter for unique keys)
    st["closed"] = sorted(seen.values(), key=lambda x: x.get("time", ""))[-200:]

    return msgs


def get_filled_position(client: Bybit, symbol: str, max_attempts: int = 5) -> dict[str, Any] | None:
    """Poll position list until the new position appears (filled). Returns None if never appears."""
    for _ in range(max_attempts):
        time.sleep(0.4)
        rows = client.get("/v5/position/list", {"category": CATEGORY, "symbol": symbol})["result"]["list"]
        for r in rows:
            sz = float(r.get("size") or 0)
            if sz > 0:
                return r
    return None


def compute_post_fill_sltp(side: str, entry: float, qty: float, pricef: dict[str, str], atr: float) -> tuple[str, str]:
    """SL targets net -RISK_DOLLARS after fees; TP targets TP_DOLLARS gross."""
    fee_unit = FEE_PCT * (entry + entry)
    net_sl_dist = max((RISK_DOLLARS / qty) - fee_unit, ATR_MULT * atr * 0.1)
    tp_dist = TP_DOLLARS / qty
    if side == "long":
        sl_raw = entry - net_sl_dist
        tp_raw = entry + tp_dist
        sl_str = dec_price(sl_raw, pricef["tickSize"], "down")
        tp_str = dec_price(tp_raw, pricef["tickSize"], "up")
    else:
        sl_raw = entry + net_sl_dist
        tp_raw = entry - tp_dist
        sl_str = dec_price(sl_raw, pricef["tickSize"], "up")
        tp_str = dec_price(tp_raw, pricef["tickSize"], "down")
    return sl_str, tp_str


def make_order(client: Bybit, symbol: str, sig: dict[str, Any], bar: pd.Series) -> dict[str, Any]:
    info = instruments(client, symbol)
    lot = info["lotSizeFilter"]; pricef = info["priceFilter"]
    side = sig["side"]
    c = float(bar.close); a = float(bar.atr_exec)

    # Pre-order qty sizing: cap qty so a maximally-bad SL hit (ATR*1.5 distance + worst slip + fees)
    # would still net no worse than -RISK_DOLLARS. This is a SAFETY cap on size; actual SL price
    # is set AFTER fill so realized loss matches RISK_DOLLARS exactly.
    if side == "long":
        entry_est = c * (1 + SLIP_PCT)
        sl_safety = entry_est - ATR_MULT * a
        loss_unit = (entry_est - sl_safety * (1 - SLIP_PCT)) + FEE_PCT * (entry_est + sl_safety * (1 - SLIP_PCT))
        order_side = "Buy"; pos_idx = 0
    else:
        entry_est = c * (1 - SLIP_PCT)
        sl_safety = entry_est + ATR_MULT * a
        loss_unit = (sl_safety * (1 + SLIP_PCT) - entry_est) + FEE_PCT * (entry_est + sl_safety * (1 + SLIP_PCT))
        order_side = "Sell"; pos_idx = 0

    qty_raw = RISK_DOLLARS / loss_unit
    qty_str = dec_floor(qty_raw, lot["qtyStep"])
    qty_f = float(qty_str)
    if qty_f <= 0 or entry_est * qty_f < float(lot.get("minNotionalValue", 5)):
        raise RuntimeError(f"qty too small {symbol}: qty={qty_str} notional={entry_est*qty_f:.2f}")

    try:
        client.post("/v5/position/set-leverage", {"category": CATEGORY, "symbol": symbol, "buyLeverage": str(LEVERAGE), "sellLeverage": str(LEVERAGE)})
    except Exception as e:
        if "110043" not in str(e):
            raise

    # Step 1: market order without SL/TP (we'll set after fill).
    body = {
        "category": CATEGORY,
        "symbol": symbol,
        "side": order_side,
        "orderType": "Market",
        "qty": qty_str,
        "timeInForce": "IOC",
        "positionIdx": pos_idx,
        "orderLinkId": f"karen-demo-{symbol}-{int(time.time())}",
    }
    client.post("/v5/order/create", body)

    # Step 2: poll for filled position to get actual entry price.
    pos = get_filled_position(client, symbol)
    if not pos:
        raise RuntimeError(f"order placed but position not visible for {symbol} after polling")
    actual_entry = float(pos.get("avgPrice") or pos.get("entryPrice") or 0)
    actual_qty = float(pos.get("size") or 0)
    if actual_entry <= 0 or actual_qty <= 0:
        raise RuntimeError(f"invalid filled position {symbol}: entry={actual_entry} qty={actual_qty}")

    # Step 3: compute exact SL/TP from actual entry, actual qty, and ATR.
    sl_str, tp_str = compute_post_fill_sltp(side, actual_entry, actual_qty, pricef, a)

    # Step 4: set trading-stop on the position.
    ts_body = {
        "category": CATEGORY,
        "symbol": symbol,
        "positionIdx": pos_idx,
        "tpslMode": "Full",
        "stopLoss": sl_str,
        "takeProfit": tp_str,
        "tpTriggerBy": "LastPrice",
        "slTriggerBy": "LastPrice",
    }
    client.post("/v5/position/trading-stop", ts_body)

    return {
        "symbol": symbol,
        "side": side,
        "qty": qty_str,
        "actual_qty": actual_qty,
        "entry_est": entry_est,
        "actual_entry": actual_entry,
        "sl": sl_str,
        "tp": tp_str,
        "risk_dollars": RISK_DOLLARS,
        "tp_dollars": TP_DOLLARS,
        "rr_target": RR_TARGET,
        "signal_time": sig["signal_time"],
        "opened_at": iso(utc_now()),
    }


def fmt_price(x: Any) -> str:
    try:
        v = float(x)
        return f"{v:,.3f}" if abs(v) >= 1000 else f"{v:.4f}"
    except Exception:
        return str(x)


def run() -> list[str]:
    client = Bybit()
    st = load_state()
    msgs = sync_closed(client, st)
    live_positions = positions(client)
    ips = doh_resolve(HOSTNAME)

    if daily_sl_count(st) >= DAILY_SL_LIMIT:
        save_state(st)
        return msgs

    # Batch-strict mode: after any entry opens, stop taking new entries until
    # every tracked/live position is closed. This prevents slot refills from
    # stacking losses beyond the intended 3-position batch.
    if live_positions or st.get("open"):
        save_state(st)
        return msgs

    live_symbols = {p["symbol"] for p in live_positions}
    for symbol in SYMBOLS:
        if symbol in live_symbols or symbol in st.get("open", {}):
            continue
        if daily_sl_count(st) >= DAILY_SL_LIMIT or len(positions(client)) >= MAX_OPEN:
            break
        signal_df, exec_df = prepare(symbol, ips)
        sig = latest_signal(signal_df)
        if sig:
            sig_id = f"{symbol}:{sig['signal_time']}:{sig['side']}"
            already = sig_id in st.get("processed_signals", []) or any(p.get("id") == sig_id for p in st.get("pending", []))
            if not already:
                st.setdefault("pending", []).append({"id": sig_id, "symbol": symbol, **sig, "created_at": iso(utc_now())})
                st.setdefault("processed_signals", []).append(sig_id)
                st["processed_signals"] = st["processed_signals"][-500:]
                # Entry/signal notifications are muted; only TP/SL alerts are sent.

        new_pending = []
        for p in st.get("pending", []):
            if p["symbol"] != symbol:
                new_pending.append(p); continue
            signal_close = pd.Timestamp(p["signal_time"]) + pd.Timedelta(minutes=SIGNAL_MINUTES)
            bars = exec_df[exec_df.open_time >= signal_close]
            if bars.empty:
                new_pending.append(p); continue
            if utc_now() - signal_close > pd.Timedelta(minutes=ENTRY_EXPIRY_MIN):
                continue
            order = make_order(client, symbol, p, bars.iloc[0])
            st.setdefault("open", {})[symbol] = order
            # Entry/order notifications are muted; only TP/SL alerts are sent.
        st["pending"] = new_pending
    save_state(st)
    return msgs


if __name__ == "__main__":
    # Smart mute: swallow transient network blips (DoH/DNS/SSL/timeout),
    # but ALWAYS surface if there's a pending entry near expiry — that's what we care about.
    FAIL_COUNTER = FWD / "consecutive_network_fails.txt"
    MUTE_THRESHOLD = 10  # 10min of consecutive network blips before alerting
    PENDING_ALERT_AGE_MIN = 30  # if pending signal older than this, never mute (entry at risk)

    def _read_fail_count() -> int:
        try:
            return int(FAIL_COUNTER.read_text().strip())
        except Exception:
            return 0

    def _write_fail_count(n: int) -> None:
        try:
            FAIL_COUNTER.write_text(str(n))
        except Exception:
            pass

    def _has_pending_at_risk() -> bool:
        try:
            st = load_state()
            now = utc_now()
            for p in st.get("pending", []):
                age = now - pd.Timestamp(p["signal_time"])
                if age > pd.Timedelta(minutes=PENDING_ALERT_AGE_MIN):
                    return True
        except Exception:
            return True  # fail-open: if state unreadable, alert
        return False

    def _is_transient(exc: Exception) -> bool:
        name = type(exc).__name__
        msg = str(exc).lower()
        if name in ("ConnectionError", "Timeout", "ReadTimeout", "ConnectTimeout",
                    "SSLError", "MaxRetryError", "NewConnectionError", "ConnectTimeoutError"):
            return True
        for marker in ("retcode=10002", "server timestamp", "recv_window", "doh", "ssl",
                       "timed out", "timeout", "name resolution", "no a record",
                       "all doh providers", "certificate verify", "hostname mismatch",
                       "max retries", "temporarily unavailable", "bad gateway"):
            if marker in msg:
                return True
        return False

    try:
        out = run()
        _write_fail_count(0)  # success -> reset
        write_health("ok", consecutive_fails=0)
        if out:
            print("\n\n".join(out))
    except Exception as e:
        n = _read_fail_count() + 1
        _write_fail_count(n)
        at_risk = _has_pending_at_risk()
        write_health("error", consecutive_fails=n, error=f"{type(e).__name__}: {e}", pending_at_risk=at_risk)
        if _is_transient(e) and not at_risk:
            if n < MUTE_THRESHOLD:
                # Silent: cron sees exit 0, no notif for short exchange/network blips.
                import sys
                sys.exit(0)
            print(f"🚨 Bybit demo runner: {n} consecutive transient fails — last error: {type(e).__name__}: {e}")
            raise
        # Non-transient OR pending at risk -> always alert.
        print(f"🚨 Bybit demo runner error: {type(e).__name__}: {e}")
        raise
