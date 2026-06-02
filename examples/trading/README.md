# Trading Examples

Production trading scripts showcasing Karen's backtesting and live trading capabilities.

## Files

### `ema200-donchian-backtest.py`
**Donchian channel breakout with EMA200 trend filter**

- Multi-pair backtesting (6 top-volume pairs)
- EMA200 trend filter: only long above EMA200, only short below
- Donchian breakout: 20/10 periods (entry/exit channels)
- Risk-reward ratio: 2:1 minimum
- Position sizing: 1% risk per trade, max 3 concurrent positions
- Timeframe: M30 decision, M3 execution
- Validation period: YTD (Year-to-date)

**Key features:**
- Trend-following bias reduces whipsaws in ranging markets
- Vectorized backtesting for speed
- Proper stop-loss and take-profit placement
- Trade-level logging for post-analysis
- Equity curve generation

---

### `walk-forward-analysis.py`
**Out-of-sample validation with rolling windows**

- Walk-forward optimization to prevent overfitting
- 6-pair portfolio backtesting
- Automatic data gap filling and timestamp alignment
- Rolling train/test windows for robust validation
- Performance tracking across multiple forward periods

**Key features:**
- In-sample parameter optimization
- Out-of-sample performance verification
- Stability analysis across market regimes
- Degradation detection (in-sample vs out-of-sample performance gap)

---

### `strategy-optimizer.py`
**Grid search parameter optimization**

- Multi-dimensional grid search (timeframe, risk/reward, max positions)
- 1-year historical data backtesting
- Automated best-parameter selection
- Performance comparison across variants

**Key features:**
- Exhaustive parameter exploration
- Statistical significance testing
- Overfitting detection via train/test split
- Result ranking by Sharpe ratio and drawdown

---

### `live-bot-bybit.py`
**Production trading bot for Bybit futures**

- Real-time WebSocket market data streaming
- Donchian breakout signal detection
- Automated order placement and position management
- Dynamic stop-loss and take-profit adjustment
- Risk management: max drawdown limits, daily loss caps
- Telegram alert integration for trade notifications

**Key features:**
- Top-volume pair rotation (tracks liquidity)
- Open interest and volume filters for signal quality
- Multi-timeframe confirmation (H1 trend, M30 entry, M3 execution)
- Error recovery with exponential backoff
- Position tracking and P&L monitoring

**Safety:**
- Demo account default (switch to live requires explicit flag)
- Position size limits enforced
- Emergency kill switch via Telegram command
- Automatic trading suspension on max drawdown breach

---

## Usage

### Backtesting
```bash
# Run EMA200 + Donchian backtest
python ema200-donchian-backtest.py

# Walk-forward validation
python walk-forward-analysis.py

# Parameter optimization
python strategy-optimizer.py
```

### Live Trading (Demo)
```bash
# Requires Bybit API credentials in ~/.agent/credentials/bybit.env
python live-bot-bybit.py
```

**Credentials format:**
```env
BYBIT_API_KEY=your_key_here
BYBIT_API_SECRET=your_secret_here
BYBIT_TESTNET=true  # false for live trading
```

---

## Performance Metrics

All backtest scripts output:
- **Total Return** — cumulative P&L percentage
- **Sharpe Ratio** — risk-adjusted returns
- **Max Drawdown** — largest peak-to-trough decline
- **Win Rate** — percentage of profitable trades
- **Profit Factor** — gross profit / gross loss
- **Expectancy** — average profit per trade
- **Trade Count** — total trades executed

---

## Dependencies

```bash
pip install pandas numpy requests websocket-client python-telegram-bot
```

Optional for visualization:
```bash
pip install matplotlib seaborn
```

---

## Notes

- **Data source:** Bybit public API (no authentication required for historical data)
- **Backtesting engine:** Vectorized pandas operations for speed
- **Live execution:** WebSocket for real-time data, REST for order placement
- **Risk management:** All scripts enforce position size limits and stop-loss placement
- **No lookahead bias:** All signals use only data available at decision time

---

*Example scripts sanitized for public release. Production instances include additional risk controls and performance optimizations.*
