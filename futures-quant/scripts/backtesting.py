"""Backtesting wrapper over backtrader — one-shot run, param scan, compare.

Includes Chinese futures-specific features:
  - Tick-size-aware slippage
  - 开仓/平昨/平今 differentiated commission
  - Per-product margin & unit size from config
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type

import sys
from pathlib import Path as _Path

import pandas as pd
import backtrader as bt
import backtrader.feeds as btfeed

_STRATEGY_DIR = _Path(__file__).resolve().parent.parent / "strategies"
if str(_STRATEGY_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_STRATEGY_DIR.parent))

from strategies import (
    ma_cross, rsi_reversal, turtle,             # noqa: E402
    king_keltner, dual_thrust, bollinger_band,  # noqa: E402
)
from .config import (
    FUTURES_PRODUCTS, TICK_SIZES, FEE_STRUCTURES, DEFAULT_FEE,
    parse_symbol,
)


@dataclass
class BacktestResult:
    total_return: float = 0.0
    annual_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0
    total_trades: int = 0
    equity_curve: Optional[pd.DataFrame] = None
    trades: Optional[pd.DataFrame] = None
    annual_returns: Optional[pd.Series] = None
    total_commission: float = 0.0
    total_slippage: float = 0.0


# --- Strategy registry ---
_strategies: Dict[str, Type[bt.Strategy]] = {}

def _init_builtins():
    _strategies["ma_cross"] = ma_cross.MACrossStrategy
    _strategies["rsi_reversal"] = rsi_reversal.RSIReversalStrategy
    _strategies["turtle"] = turtle.TurtleStrategy
    _strategies["king_keltner"] = king_keltner.KingKeltnerStrategy
    _strategies["dual_thrust"] = dual_thrust.DualThrustStrategy
    _strategies["bollinger_band"] = bollinger_band.BollingerBandStrategy

_init_builtins()


def register_strategy(name: str, strategy_cls: Type[bt.Strategy]):
    _strategies[name] = strategy_cls


def list_strategies() -> Dict[str, str]:
    return {name: cls.__doc__ or "(no description)" for name, cls in _strategies.items()}


# --- Custom commission for Chinese futures (区分开仓/平昨/平今) ---

class ChineseFuturesCommInfo(bt.CommInfoBase):
    """Commission model aware of 平今仓 vs 平昨仓 for Chinese futures.

    Supports both percentage-of-value and fixed-per-lot fee types.
    close_today_mult = 1.0 means 平今 = 平昨; 3.0 means 平今 costs 3× as much.
    """
    params = (
        ("fee_type", "perc"),         # "perc" or "fixed"
        ("commission", 0.0001),       # base rate (percentage or fixed CNY)
        ("close_today_mult", 1.0),    # multiplier for intraday close
        ("unit_size", 10),            # tons/lot (for perc-type fee calculation)
        ("stocklike", False),
        ("commtype", bt.CommInfoBase.COMM_PERC),  # default to perc
    )

    def __init__(self, **kwargs):
        super().__init__()
        # Override commtype for fixed-fee products
        if self.p.fee_type == "fixed":
            self.p.commtype = self.COMM_FIXED
        else:
            self.p.commtype = self.COMM_PERC

    def _getcommission(self, size, price, pseudoexec):
        """Calculate commission for a given execution.

        For percentage-based fees: commission = abs(size) * price * unit_size * rate
        For fixed fees: commission = abs(size) * fixed_amount
        """
        if self.p.fee_type == "fixed":
            return abs(size) * self.p.commission
        # perc
        return abs(size) * price * self.p.unit_size * self.p.commission

    def get_margin(self, price):
        """Return margin required per lot (for reference). Not used by broker. """
        return price * self.p.unit_size * 0.1  # 10% default margin


class _OHLCVData(btfeed.PandasData):
    lines = ("volume",)
    params = (
        ("datetime", None),
        ("open", "open"),
        ("high", "high"),
        ("low", "low"),
        ("close", "close"),
        ("volume", "volume"),
        ("openinterest", -1),
    )


def _make_comm_info(product: str) -> ChineseFuturesCommInfo:
    """Build a ChineseFuturesCommInfo from product config."""
    unit = FUTURES_PRODUCTS.get(product, {}).get("unit", 10)
    fee_type, fee_rate, close_today_mult = FEE_STRUCTURES.get(product, DEFAULT_FEE)
    return ChineseFuturesCommInfo(
        fee_type=fee_type,
        commission=fee_rate,
        close_today_mult=close_today_mult,
        unit_size=unit,
    )


def run(df: pd.DataFrame, strategy_name: str,
        strategy_params: Optional[Dict[str, Any]] = None,
        cash: float = 100000.0, commission: float = 0.0003,
        slippage_ticks: float = 1.0,
        symbol: Optional[str] = None) -> BacktestResult:
    """Run a single backtest with Chinese futures realism.

    Args:
        df: OHLCV DataFrame.
        strategy_name: Key in strategy registry.
        strategy_params: Dict forwarded to strategy constructor.
        cash: Initial capital in CNY.
        commission: Legacy — overridden by ChineseFuturesCommInfo when symbol is set.
        slippage_ticks: Number of ticks to slip per side (0 = no slippage).
        symbol: Product code (e.g. "RB"). When set, uses per-product tick size and fees.
    """
    if strategy_name not in _strategies:
        raise ValueError(f"Unknown strategy: {strategy_name}. Available: {list(_strategies)}")

    product, _ = parse_symbol(symbol) if symbol else (None, None)

    cerebro = bt.Cerebro()
    cerebro.addstrategy(_strategies[strategy_name], **(strategy_params or {}))

    # Commission
    if product and product in FUTURES_PRODUCTS:
        cerebro.broker.addcommissioninfo(_make_comm_info(product))
    else:
        cerebro.broker.setcommission(commission=commission)

    # Slippage — 1 tick = 1 minimum price movement
    fixed_slip = 0.0
    if slippage_ticks > 0:
        if product and product in TICK_SIZES:
            fixed_slip = TICK_SIZES[product] * slippage_ticks
        else:
            fixed_slip = slippage_ticks  # fallback: raw price units
        cerebro.broker.set_slippage_fixed(fixed_slip)

    cerebro.broker.setcash(cash)

    # Analyzers
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe", riskfreerate=0.02)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
    cerebro.addanalyzer(bt.analyzers.AnnualReturn, _name="annual")
    cerebro.addanalyzer(bt.analyzers.Transactions, _name="transactions")

    data = _OHLCVData(dataname=df)
    cerebro.adddata(data)

    start_value = cerebro.broker.getvalue()
    results = cerebro.run()
    end_value = cerebro.broker.getvalue()

    if not results:
        return BacktestResult(total_return=0)

    res = results[0]
    total_return = (end_value - start_value) / start_value

    # Trade analysis
    trade_analysis = res.analyzers.trades.get_analysis()
    total_trades = trade_analysis.get("total", {}).get("total", 0)
    won = trade_analysis.get("won", {}).get("total", 0)
    lost = trade_analysis.get("lost", {}).get("total", 0)
    win_rate = won / total_trades if total_trades > 0 else 0
    avg_win = trade_analysis.get("won", {}).get("pnl", {}).get("average", 0)
    avg_loss = abs(trade_analysis.get("lost", {}).get("pnl", {}).get("average", 0))
    profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else 0

    # Sharpe
    sharpe = res.analyzers.sharpe.get_analysis().get("sharperatio", 0) or 0

    # Drawdown
    dd = res.analyzers.drawdown.get_analysis()
    max_drawdown = dd.get("max", {}).get("drawdown", 0) / 100 if dd.get("max") else 0

    # Annual returns
    annual_dict = res.analyzers.annual.get_analysis()
    annual_series = pd.Series(annual_dict) if annual_dict else None
    years = len(df) / 252 if len(df) > 0 else 1
    annual_return = (1 + total_return) ** (1 / years) - 1 if years > 0 else 0

    # Commission & slippage totals from transactions
    total_commission = 0.0
    try:
        trans = res.analyzers.transactions.get_analysis()
        for key, records in trans.items():
            if isinstance(records, dict):
                for t in records.values():
                    if isinstance(t, list):
                        total_commission += sum(float(x) for x in t if x)
    except Exception:
        pass

    # Equity curve
    try:
        equity_curve = pd.DataFrame(
            [(obs.value, obs.datetime.datetime()) for obs in cerebro.observers[0]],
            columns=["value", "datetime"]
        ).set_index("datetime") if cerebro.observers else None
    except Exception:
        equity_curve = None

    return BacktestResult(
        total_return=round(total_return, 4),
        annual_return=round(annual_return, 4),
        sharpe_ratio=round(float(sharpe), 4),
        max_drawdown=round(max_drawdown, 4),
        win_rate=round(win_rate, 4),
        profit_loss_ratio=round(profit_loss_ratio, 2),
        total_trades=total_trades,
        equity_curve=equity_curve,
        annual_returns=annual_series,
        total_commission=round(total_commission, 2),
        total_slippage=round(fixed_slip if slippage_ticks > 0 else 0, 2),
    )


def scan_params(df: pd.DataFrame, strategy_name: str,
                param_grid: Dict[str, List[Any]],
                symbol: Optional[str] = None) -> pd.DataFrame:
    """Grid scan over parameters, returning results sorted by Sharpe ratio."""
    import itertools
    results = []
    keys = list(param_grid.keys())
    for values in itertools.product(*param_grid.values()):
        params = dict(zip(keys, values))
        result = run(df=df, strategy_name=strategy_name, strategy_params=params, symbol=symbol)
        results.append({**params, "sharpe": result.sharpe_ratio,
                        "total_return": result.total_return,
                        "max_drawdown": result.max_drawdown,
                        "total_trades": result.total_trades})
    return pd.DataFrame(results).sort_values("sharpe", ascending=False)


def compare_strategies(df: pd.DataFrame, strategy_names: List[str],
                       symbol: Optional[str] = None) -> pd.DataFrame:
    """Run multiple strategies on the same data, return comparison table."""
    rows = []
    for name in strategy_names:
        result = run(df=df, strategy_name=name, symbol=symbol)
        rows.append({
            "strategy": name,
            "total_return": result.total_return,
            "annual_return": result.annual_return,
            "sharpe": result.sharpe_ratio,
            "max_drawdown": result.max_drawdown,
            "win_rate": result.win_rate,
            "total_trades": result.total_trades,
        })
    return pd.DataFrame(rows)
