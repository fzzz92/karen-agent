# Karen — AI Trading Strategy Development Agent

> An autonomous agent for crypto trading strategy development, backtesting, and portfolio management — powered by multi-LLM routing and natural language workflow automation through Telegram.

## What is Karen

Karen is an AI-powered trading strategy development assistant built on [Hermes Agent](https://hermes-agent.nousresearch.com/docs). It runs continuously on a WSL-based server and is operated remotely through Telegram, enabling traders to develop, backtest, and deploy trading strategies through natural language commands.

The agent is designed around three core principles:

1. **Natural language → executable code** — describe a strategy idea, get working backtest code with performance metrics.
2. **Persistent context** — remembers your trading preferences, risk parameters, market observations, and strategy evolution across sessions.
3. **Skill-based workflows** — proven trading patterns (backtesting, walk-forward analysis, risk management) are encoded as reusable skills that load on demand.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Telegram Gateway                         │
│              (mobile-first, voice + text)                    │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│                       Hermes Agent                           │
│   Tool router · Memory store · Skill registry · Cron        │
└────────────────────────────┬────────────────────────────────┘
                             │
            ┌────────────────┼────────────────┐
            │                │                │
┌───────────▼─────────┐  ┌───▼─────┐  ┌──────▼───────────┐
│   LLM Providers     │  │ Skills  │  │  Tool Surface    │
│ ───────────────     │  │ ─────── │  │ ───────────────  │
│ • Claude Sonnet 4.7 │  │ 9+      │  │ • Terminal       │
│ • OpenClaw routing  │  │ skills  │  │ • Browser (CDP)  │
│ • Local fallbacks   │  │ on disk │  │ • CloakBrowser   │
└─────────────────────┘  └─────────┘  │ • Web search     │
                                       │ • File I/O       │
                                       │ • Wallet (EVM+   │
                                       │    Solana RPC)   │
                                       │ • X/Twitter API  │
                                       │ • Gmail OAuth    │
                                       └──────────────────┘
```

## Capabilities

### Trading Strategy Development
Natural language to executable trading logic:
- **Strategy ideation** — "Test Donchian breakout with 20/10 periods on BTC, 2% risk per trade"
- **Automatic code generation** — Agent writes complete backtest script with data fetching, indicator calculation, and performance metrics
- **Parameter optimization** — Grid search across timeframes, risk/reward ratios, and position sizing
- **Walk-forward analysis** — Out-of-sample validation to prevent overfitting

### Backtesting & Analysis
Comprehensive performance evaluation:
- **Historical data fetching** — Bybit API integration for OHLCV data across 60+ pairs
- **Multi-pair backtesting** — Test strategies across asset universes (top volume, sector rotation)
- **Risk metrics** — Sharpe ratio, max drawdown, win rate, profit factor, expectancy
- **Trade-level analysis** — Entry/exit visualization, drawdown periods, equity curves

### Live Trading Operations
Automated execution and monitoring:
- **Exchange API integration** — Bybit demo and live accounts (REST + WebSocket)
- **Position management** — Dynamic stop-loss, take-profit, trailing stops
- **Portfolio monitoring** — Real-time P&L tracking, risk exposure, margin utilization
- **Alert system** — Telegram notifications for signals, fills, and risk events

### Research & Market Intelligence
Data-driven decision making:
- **Market scanning** — Top volume pairs, open interest changes, funding rate extremes
- **Multi-timeframe analysis** — H1 trend filter with M5 execution patterns
- **Volatility regime detection** — Donchian width, ATR-based market state classification
- **Economic calendar parsing** — Filter high-impact events for strategy suspension

## Skill library

Karen's procedural memory lives in `skills/` as Markdown files with YAML frontmatter. Each skill captures: trigger conditions, prerequisites, numbered steps with exact commands, pitfalls observed in production, and verification recipes.

Currently published skills:

| Category | Skill | Purpose |
|---|---|---|
| trading | `backtest-workflow` | Standard backtesting pattern with data fetch, indicator calc, performance metrics |
| trading | `walk-forward-analysis` | Out-of-sample validation to prevent overfitting |
| trading | `risk-management-patterns` | Position sizing, stop-loss placement, drawdown limits |
| trading | `multi-pair-strategy` | Portfolio-level backtesting across asset universes |
| automation | `browser-testing` | Automated testing of trading dashboards and web-based tools |
| credential-management | `credential-management` | Secure credential referencing pattern (no inline secrets) |

Skills are loaded on-demand based on user intent — not preloaded — to keep context windows small and focused.

## Tech stack

- **Runtime:** WSL (Ubuntu 24.04) on Windows 11
- **Agent framework:** Hermes Agent (custom trading-focused configuration)
- **Primary LLM:** Claude Sonnet 4 (Anthropic) for strategy reasoning
- **Backtesting:** Python 3.11+ with pandas, numpy for vectorized calculations
- **Exchange APIs:** Bybit REST + WebSocket (demo and live accounts)
- **Data pipeline:** OHLCV fetching with automatic gap filling and timestamp alignment
- **Languages:** Python (backtesting, bot logic), Node.js (browser automation for exchange monitoring)
- **Auth & secrets:** Disk-only credential files at `~/.agent/credentials/*.env` (chmod 600) — no environment variables, no inline strings, never committed

## Multi-LLM routing strategy

Karen routes tasks to the most cost-effective model that meets the quality bar:

| Task type | Model preference | Why |
|---|---|---|
| Strategy reasoning & code generation | Claude Sonnet 4 | Highest quality on complex multi-step trading logic |
| Backtest result analysis | GPT-4 Turbo / GPT Pro (planned) | Strong numerical reasoning, clear insights from performance data |
| Simple queries / classification | Cost-optimized providers | Routine tasks (parse ticker symbols, format timestamps) |
| Strategy optimization loops | Codex / GPT Pro (planned) | Iterative code generation for parameter tuning |

This is an active area where GPT Pro would directly extend Karen's capabilities: **autonomous strategy code generation** is currently the primary bottleneck. The agent can reason about strategy ideas and explain concepts, but generating production-ready backtest code with proper data handling, indicator calculation, and performance metrics requires substantial manual intervention.

**Target with GPT Pro integration:**
- User: "Test Donchian breakout on top 6 volume pairs, 2% risk, 3:1 RR"
- Agent: Generates complete Python script with Bybit data fetching, indicator logic, vectorized backtest engine, and performance report
- Current: Manual scripting takes 1-2 hours per strategy variant
- Goal: Fully autonomous generation in under 2 minutes

## Production usage

Karen is in active daily use for:

- **Live trading operations** — Running Donchian breakout strategy on Bybit demo account (May-June 2026)
- **Strategy development cycle** — 60+ backtest variants tested across multiple timeframes, pairs, and risk parameters
- **Walk-forward validation** — Out-of-sample testing on 1-year, 2-year, and 6-year datasets to prevent overfitting
- **Multi-pair portfolio management** — Testing across BTC, SOL, ETH, XRP, DOGE, TON, and other top-volume pairs
- **Performance tracking** — Automated trade logging, equity curve generation, drawdown analysis
- **Telegram-based monitoring** — Real-time position alerts, P&L updates, risk notifications delivered to mobile

## Active Development & Roadmap

Karen is under active development with a focus on **autonomous trading strategy code generation and self-optimizing backtests**. See [ROADMAP.md](./ROADMAP.md) for detailed Q2-Q3 2026 plans.

### Current priorities (June 2026):

1. **GPT Pro / Codex integration** for autonomous strategy code generation
   - Natural language → complete backtest script pipeline
   - Self-optimizing parameter grids (timeframe, risk/reward, position limits)
   - Automatic error recovery for API failures and data gaps

2. **Advanced backtesting workflows**
   - Walk-forward analysis automation with rolling windows
   - Monte Carlo simulation for strategy robustness testing
   - Multi-pair correlation analysis to reduce portfolio risk

3. **Live trading enhancements**
   - WebSocket-based real-time signal execution
   - Dynamic position sizing based on volatility regime
   - Drawdown-based strategy suspension and recovery

**Why GPT Pro matters for Karen:**
- Current bottleneck: manual scripting for each strategy variant (1-2 hours per backtest)
- Target: agent generates working backtest code from natural language description alone
- Impact: 30x faster iteration, enabling comprehensive strategy exploration and optimization
- Measurable: can A/B test Codex-generated vs manually-written backtest code on correctness and performance

## Repository layout

```
.
├── README.md                  # this file
├── LICENSE                    # MIT
├── ROADMAP.md                 # Q2-Q3 2026 development priorities
├── CONTRIBUTING.md            # contribution guidelines
├── architecture/              # diagrams + design notes
│   └── overview.md
├── skills/                    # trading workflow skills
│   ├── trading/
│   │   ├── backtest-workflow/
│   │   ├── walk-forward-analysis/
│   │   ├── risk-management-patterns/
│   │   └── multi-pair-strategy/
│   ├── automation/
│   │   └── browser-testing/
│   └── credential-management/
└── examples/                  # trading scripts and tools
    ├── trading/
    │   ├── donchian-breakout-backtest.py
    │   ├── walk-forward-analysis.py
    │   ├── live-bot-bybit.py
    │   └── strategy-optimizer.py
    └── browser/
        ├── cdp-show-window.js
        └── cdp-extract-cookies.js
```

## Status

This repository showcases Karen's architecture, trading workflow skills, and example backtest scripts. The production trading instance runs privately on the developer's server with full API credentials and real-time market data access.

For collaboration, integration ideas, or questions about the trading workflows: contact via the email associated with this GitHub account.

---

*Last updated: June 2026*
