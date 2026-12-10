# Multi-Tranche ETH-USD Backtest with MACD (12, 26, 9) & Kraken OHLCV Data

## Overview

This repository implements a backtesting workflow in **`backtrader`** for a multi-tranche **ETH-USD** strategy driven by **MACD (`12, 26, 9`)** histogram crossovers, fixed **50 ETH** accumulation tranches, a **0.24%** round-trip fee-clearance exit rule, and **Kraken** OHLCV market data. Executed orders and strategy state snapshots are logged to JSON alongside portfolio performance metrics.

> **Disclaimer:** This project is provided strictly for educational, research, and software-development purposes. **Nothing in this repository or documentation constitutes financial, investment, tax, or legal advice.** Trading digital assets involves significant risk, including potential loss of principal, slippage, market volatility, liquidity constraints, and exchange or network outages. Always perform your own due diligence and consult a licensed financial advisor before committing real capital.

---

## Strategy Rules & Mechanics

### 1. Core Parameters
* **Asset & Pair:** `ETH` traded on `ETHUSD` (configurable via environment variables).
* **MACD Configuration:** Fast EMA = **`12`**, Slow EMA = **`26`**, Signal EMA = **`9`**, with histogram defined as `macd - signal`.
* **Tranche Size (`BASE_VOLUME = 50.0`):** Each buy signal places an order for **50 ETH**, appending the execution price to an active entry list so the strategy can track open tranches and compute a running weighted average entry price.
* **Fee & Clearance Threshold (`FEE_RATE = 0.0012`, `ROUND_TRIP_FEE_MARGIN = 0.0024`):** Models a **0.12%** commission per side (**0.24%** round-trip). A sell exit is gated behind a minimum clearance price calculated from the average buy entry price.

### 2. Entry & Exit Logic
* **Entry (Bullish MACD Histogram Cross-Up):** When the MACD histogram transitions upward across zero (evaluated on prior closed bars), the strategy logs a buy signal and submits a **50 ETH** buy order. Repeated bullish cross-ups can layer additional **50 ETH** tranches while a position is open.
* **Exit (Bearish MACD Histogram Cross-Down + 0.24% Fee Clearance):** When holding a positive ETH position and a bearish MACD histogram cross-down occurs:
  * **Cleared Exit:** If `current_price >= avg_entry * (1 + 0.0024)`, the strategy sells the open position and clears the tracked entry prices.
  * **Blocked Exit:** If `current_price < avg_entry * (1 + 0.0024)`, the sell order is blocked so the position is not closed below the **0.24%** round-trip fee-clearance threshold.

---

## Data Feed & Project Layout

### Kraken OHLCV Data Source
* Pulls candle data (`Open`, `High`, `Low`, `Close`, `Volume`) from Kraken's public `/0/public/OHLC` REST endpoint using `pair` (default `ETHUSD`) and `interval` in minutes (default `1440` for 1-day bars).
* Kraken's public OHLC endpoint typically returns up to ~720 most recent committed bars plus the active forming candle per request, which are parsed into UTC-derived naive timestamps and passed into `bt.feeds.PandasData`.

### Repository Structure
```text
macd-long-term-investment/
├── .env                          # Local runtime configuration & optional keys (git-ignored)
├── .env.example                  # Sample environment variable template
├── .gitignore                    # Excludes .env, .venv/, db_data/, and cache artifacts
├── kraken_source.py              # Kraken OHLC fetcher, indicator helpers & paper ledger
├── README.md                     # Project documentation
├── requirements.txt              # Python dependencies
└── tests/
    └── backtest_macd_source.py   # Backtrader strategy, runner, JSON logger & metrics report


```markdown
# Multi-Tranche ETH-USD Backtest with MACD (12, 26, 9) & Kraken OHLCV Data

## Overview

This repository implements a backtesting workflow in **`backtrader`** for a multi-tranche **ETH-USD** strategy driven by **MACD (`12, 26, 9`)** histogram crossovers, fixed **50 ETH** accumulation tranches, a **0.24%** round-trip fee-clearance exit rule, and **Kraken** OHLCV market data. Executed orders and strategy state snapshots are logged to JSON alongside portfolio performance metrics.

> **Disclaimer:** This project is provided strictly for educational, research, and software-development purposes. **Nothing in this repository or documentation constitutes financial, investment, tax, or legal advice.** Trading digital assets involves significant risk, including potential loss of principal, slippage, market volatility, liquidity constraints, and exchange or network outages. Always perform your own due diligence and consult a licensed financial advisor before committing real capital.

---

## Strategy Rules & Mechanics

### 1. Core Parameters
* **Asset & Pair:** `ETH` traded on `ETHUSD` (configurable via environment variables).
* **MACD Configuration:** Fast EMA = **`12`**, Slow EMA = **`26`**, Signal EMA = **`9`**, with histogram defined as `macd - signal`.
* **Tranche Size (`BASE_VOLUME = 50.0`):** Each buy signal places an order for **50 ETH**, appending the execution price to an active entry list so the strategy can track open tranches and compute a running weighted average entry price.
* **Fee & Clearance Threshold (`FEE_RATE = 0.0012`, `ROUND_TRIP_FEE_MARGIN = 0.0024`):** Models a **0.12%** commission per side (**0.24%** round-trip). A sell exit is gated behind a minimum clearance price calculated from the average buy entry price.

### 2. Entry & Exit Logic
* **Entry (Bullish MACD Histogram Cross-Up):** When the MACD histogram transitions upward across zero (evaluated on prior closed bars), the strategy logs a buy signal and submits a **50 ETH** buy order. Repeated bullish cross-ups can layer additional **50 ETH** tranches while a position is open.
* **Exit (Bearish MACD Histogram Cross-Down + 0.24% Fee Clearance):** When holding a positive ETH position and a bearish MACD histogram cross-down occurs:
  * **Cleared Exit:** If `current_price >= avg_entry * (1 + 0.0024)`, the strategy sells the open position and clears the tracked entry prices.
  * **Blocked Exit:** If `current_price < avg_entry * (1 + 0.0024)`, the sell order is blocked so the position is not closed below the **0.24%** round-trip fee-clearance threshold.

---

## Data Feed & Project Layout

### Kraken OHLCV Data Source
* Pulls candle data (`Open`, `High`, `Low`, `Close`, `Volume`) from Kraken's public `/0/public/OHLC` REST endpoint using `pair` (default `ETHUSD`) and `interval` in minutes (default `1440` for 1-day bars).
* Kraken's public OHLC endpoint typically returns up to ~720 most recent committed bars plus the active forming candle per request, which are parsed into UTC-derived naive timestamps and passed into `bt.feeds.PandasData`.

### Repository Structure
```text
macd-long-term-investment/
├── .env                          # Local runtime configuration & optional keys (git-ignored)
├── .env.example                  # Sample environment variable template
├── .gitignore                    # Excludes .env, .venv/, db_data/, and cache artifacts
├── kraken_source.py              # Kraken OHLC fetcher, indicator helpers & paper ledger
├── README.md                     # Project documentation
├── requirements.txt              # Python dependencies
└── Backtest/
    └── MacdBackTest1D5y.py   # Backtrader strategy, runner, JSON logger & metrics report   
```

---

## Trade Logging & Performance Metrics

### JSON Trade Ledger (`db_data/`)

* Before a fresh backtest run, prior state logs in `db_data/conditional_trades_eth.json` are reset, and each completed `BUY` or `SELL` order appends an entry containing:
* `timestamp` (bar timestamp)
* `action` (`BUY` or `SELL`)
* `close` (executed price)
* `volume` (executed ETH size)
* `avg_entry` (recorded on `SELL` exits)
* `macd`, `signal`, and `macd_hist` values at execution
* `kraken_fee` (commission charged by the broker model)



### Summary Report Metrics

Upon completion, the runner prints a performance summary covering:

* **Starting Capital & Ending Portfolio Value**
* **Cumulative Net Profit** (in currency and percentage return)
* **Maximum Drawdown** (percentage and dollar peak-to-trough drop)
* **Sharpe Ratio** (risk-free rate set to `0.0` in the analyzer configuration)
* **Trade Breakdown:** Total completed trades, winning trades, losing trades, and win rate (%)

---

## Running the Project

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Verify Kraken OHLC retrieval and indicator output
python3 kraken_source.py

# Execute the backtest and generate JSON logs and metrics
python3 tests/backtest_macd_source.py
