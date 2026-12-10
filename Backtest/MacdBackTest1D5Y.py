import datetime
import json
import os
from pathlib import Path
import backtrader as bt
import yfinance as yf
import pandas as pd
import numpy as np

# --- MASTER CONFIGURATION & PATHS ---
TRADE_ASSET = "ETH"
BASE_VOLUME = 50.0  # 50 ETH per tranche
FEE_RATE = 0.0012   # 0.12% single-leg commission (0.24% round trip)
ROUND_TRIP_FEE_MARGIN = 0.0024
INITIAL_CAPITAL = 1_000_000.0

SCRIPT_DIR = Path(__file__).resolve().parent
BASE_DIR = os.getcwd()
DB_FOLDER = os.path.join(BASE_DIR, "db_data")
JSON_STATE_FILE = os.path.join(DB_FOLDER, f"conditional_trades_{TRADE_ASSET.lower()}.json")

if not os.path.exists(DB_FOLDER):
    os.makedirs(DB_FOLDER, exist_ok=True)

def log(message, error=False, silent=False):
    prefix = "❌" if error else "ℹ️"
    if not silent:
        print(f"{prefix} {message}", flush=True)

# --- JSON PERSISTENCE & PROFITABILITY CHECKER ---
def save_condition_to_json(condition_data):
    try:
        data_list = []
        if os.path.exists(JSON_STATE_FILE):
            with open(JSON_STATE_FILE, 'r') as f:
                try:
                    data_list = json.load(f)
                except json.JSONDecodeError:
                    data_list = []
        data_list.append(condition_data)
        with open(JSON_STATE_FILE, 'w') as f:
            json.dump(data_list, f, indent=4)
        log(f"💾 [JSON SAVE] Recorded Action={condition_data.get('action')}, Price=${condition_data.get('close'):.2f}", silent=True)
    except Exception as e:
        log(f"⚠️ Failed to save condition to JSON: {e}", error=True)


# --- PURE MACD MULTI-TRANCHE STRATEGY CLASS ---
class PureMacdStrategy(bt.Strategy):
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_signal', 9),
        ('fee_margin', ROUND_TRIP_FEE_MARGIN),      # 0.24% round-trip fee margin constraint
        ('trade_volume', BASE_VOLUME),      # 50 ETH per tranche
        ('printlog', True),
    )

    def log_strat(self, txt, dt=None):
        if self.params.printlog:
            dt = dt or self.datas[0].datetime.date(0)
            print(f'{dt.isoformat()} | {txt}')

    def __init__(self):
        self.data_close = self.datas[0].close
        
        # MACD Indicator setup
        self.macd = bt.indicators.MACD(
            self.data_close,
            period_me1=self.params.macd_fast,
            period_me2=self.params.macd_slow,
            period_signal=self.params.macd_signal
        )
        self.macd_hist = self.macd.macd - self.macd.signal

        self.order = None
        self.entry_prices = []

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            timestamp_str = self.datas[0].datetime.datetime(0).strftime("%Y-%m-%d %H:%M:%S")
            macd_hist_val = float(self.macd_hist[0])
            
            if order.isbuy():
                self.log_strat(f'🚀 BUY EXECUTED | Price: ${order.executed.price:,.2f} | Cost: ${order.executed.value:,.2f} | Fee: ${order.executed.comm:,.2f}')
                self.entry_prices.append(order.executed.price)
                
                avg_entry = sum(self.entry_prices) / len(self.entry_prices)
                self.log_strat(f'📊 [POSITION UPDATE] Total Tranches: {len(self.entry_prices)} | Weighted Avg Entry: ${avg_entry:,.2f}')

                save_condition_to_json({
                    "timestamp": timestamp_str,
                    "action": "BUY",
                    "close": order.executed.price,
                    "rsi": 0.0,
                    "macd_hist": macd_hist_val,
                    "kraken_fee": order.executed.comm
                })
            elif order.issell():
                avg_entry = sum(self.entry_prices) / len(self.entry_prices) if self.entry_prices else 0.0
                self.log_strat(f'🎯 SELL EXECUTED | Price: ${order.executed.price:,.2f} | Avg Entry Was: ${avg_entry:,.2f} | Revenue: ${order.executed.value:,.2f} | Fee: ${order.executed.comm:,.2f}')
                self.entry_prices.clear()
                save_condition_to_json({
                    "timestamp": timestamp_str,
                    "action": "SELL",
                    "close": order.executed.price,
                    "rsi": 0.0,
                    "macd_hist": macd_hist_val,
                    "kraken_fee": order.executed.comm
                })

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log_strat(f'⚠️ Order Canceled / Margin / Rejected')

        self.order = None

    def next(self):
        required_bars = max(self.params.macd_slow + self.params.macd_signal, 50)
        if len(self) < required_bars:
            return  

        current_price = self.data_close[0]

        hist_curr = self.macd_hist[0]
        hist_prev1 = self.macd_hist[-1]
        hist_prev2 = self.macd_hist[-2]

        def get_sign(val):
            return 0 if val == 0 else (1 if val > 0 else -1)

        s_prev1 = get_sign(hist_prev1)
        s_prev2 = get_sign(hist_prev2)

        macd_cross_up = (s_prev1 in (0, 1) and s_prev2 == -1) or (s_prev1 == 1 and s_prev2 in (-1, 0))
        macd_cross_down = (s_prev1 in (0, -1) and s_prev2 == 1) or (s_prev1 == -1 and s_prev2 in (1, 0))

        position_size = self.position.size

        # 1. Multi-Tranche Accumulation: Buy on MACD Cross Up if no order is pending
        if macd_cross_up and not self.order:
            self.log_strat(f'📈 [BUY SIGNAL] MACD Cross UP triggered at ${current_price:,.2f}')
            self.order = self.buy(size=self.params.trade_volume)

        # 2. Sell Execution: Position Active + MACD Cross Down + Fee Clearance Check across accumulated tranches
        elif position_size > 0 and macd_cross_down and not self.order:
            avg_buy = sum(self.entry_prices) / len(self.entry_prices) if self.entry_prices else current_price
            required_clearance = avg_buy * (1.0 + self.params.fee_margin)

            if current_price >= required_clearance:
                self.log_strat(f'🎯 [SELL SIGNAL] MACD Cross Down & Price (${current_price:,.2f}) >= Required Clearance (${required_clearance:,.2f})')
                self.order = self.sell(size=position_size)
            else:
                self.log_strat(f'🛡️ [SELL BLOCKED] MACD cross down met, but price (${current_price:,.2f}) is below fee clearance threshold (${required_clearance:,.2f}). Holding position.')

def run_backtest():
    if os.path.exists(JSON_STATE_FILE):
        os.remove(JSON_STATE_FILE)

    cerebro = bt.Cerebro()
    cerebro.addstrategy(PureMacdStrategy)

    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.0)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')

    # Fetching historical daily data for ETH-USD over a 5-year window (1d timeframe)
    print("📥 Downloading historical daily data for ETH-USD (5-year window, 1d timeframe)...")
    df = yf.download("ETH-USD", period="5y", interval="1d", progress=False, auto_adjust=True)
    
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.dropna()

    data = bt.feeds.PandasData(
        dataname=df,
        datetime=None,
        open='Open',
        high='High',
        low='Low',
        close='Close',
        volume='Volume',
        openinterest=None
    )
    cerebro.adddata(data)

    cerebro.broker.setcash(INITIAL_CAPITAL)
    cerebro.broker.setcommission(commission=FEE_RATE)

    print(f'🚀 Starting Daily Portfolio Value: ${INITIAL_CAPITAL:,.2f}\n')
    
    results = cerebro.run()
    strat = results[0]
    
    final_value = cerebro.broker.getvalue()
    net_profit = final_value - INITIAL_CAPITAL
    return_pct = (net_profit / INITIAL_CAPITAL) * 100

    sharpe_analysis = strat.analyzers.sharpe.get_analysis()
    sharpe_ratio = sharpe_analysis.get('sharperatio', None)
    sharpe_str = f"{sharpe_ratio:.3f}" if (sharpe_ratio is not None and not np.isnan(sharpe_ratio)) else "N/A"

    dd_analysis = strat.analyzers.drawdown.get_analysis()
    max_drawdown = dd_analysis.get('max', {}).get('drawdown', 0.0)
    max_dd_money = dd_analysis.get('max', {}).get('moneydown', 0.0)

    trade_analysis = strat.analyzers.trades.get_analysis()
    total_trades = trade_analysis.get('total', {}).get('total', 0)
    won_trades = trade_analysis.get('won', {}).get('total', 0)
    lost_trades = trade_analysis.get('lost', {}).get('total', 0)
    win_rate = (won_trades / total_trades * 100) if total_trades > 0 else 0.0
    
    print(f'\n{"="*50}')
    print(f'📊 === DAILY BACKTEST PERFORMANCE REPORT (MACD) ===')
    print(f'{"="*50}')
    print(f'💰 Starting Capital:        ${INITIAL_CAPITAL:,.2f}')
    print(f'💰 Ending Portfolio Value:  ${final_value:,.2f}')
    print(f'📈 Cumulative Net Profit:   ${net_profit:+,.2f} ({return_pct:+.2f}%)')
    print(f'-'*50)
    print(f'📉 Max Drawdown (%):        {max_drawdown:.2f}%')
    print(f'📉 Max Drawdown ($):        ${max_dd_money:,.2f}')
    print(f'⚡ Sharpe Ratio:            {sharpe_str}')
    print(f'-'*50)
    print(f'📋 Total Completed Trades:  {total_trades}')
    print(f'✅ Winning Trades:          {won_trades}')
    print(f'❌ Losing Trades:           {lost_trades}')
    print(f'🎯 Win Rate:                {win_rate:.1f}%')
    print(f'💾 State Ledger Saved To:   {JSON_STATE_FILE}')
    print(f'{"="*50}\n')

if __name__ == '__main__':
    run_backtest()
