import pytest
from dataclasses import asdict
from scripts.backtesting import BacktestResult, list_strategies, register_strategy
import backtrader as bt


class SimpleTestStrategy(bt.Strategy):
    params = (("period", 10),)
    def __init__(self):
        self.sma = bt.indicators.SimpleMovingAverage(self.data.close, period=self.params.period)
    def next(self):
        if self.data.close[0] > self.sma[0] and not self.position:
            self.buy()
        elif self.data.close[0] < self.sma[0] and self.position:
            self.close()


def test_backtest_result_dataclass():
    r = BacktestResult(
        total_return=0.15, annual_return=0.12, sharpe_ratio=1.5,
        max_drawdown=-0.08, win_rate=0.55, profit_loss_ratio=1.8,
        total_trades=20, equity_curve=None, trades=None, annual_returns=None,
    )
    d = asdict(r)
    assert d["sharpe_ratio"] == 1.5
    assert d["max_drawdown"] == -0.08


def test_register_and_list_strategies():
    register_strategy("test_simple", SimpleTestStrategy)
    strategies = list_strategies()
    assert "test_simple" in strategies
    assert "ma_cross" in strategies


def test_list_strategies_includes_all_builtins():
    strategies = list_strategies()
    for name in ["ma_cross", "rsi_reversal", "turtle"]:
        assert name in strategies, f"{name} missing from strategies"


def test_run_returns_backtest_result():
    from scripts.backtesting import run
    import pandas as pd
    import numpy as np

    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=200, freq="B")
    close = 3500 + np.cumsum(np.random.randn(200) * 15)
    df = pd.DataFrame({
        "open": close - np.random.rand(200) * 10,
        "high": close + np.random.rand(200) * 15,
        "low": close - np.random.rand(200) * 15,
        "close": close,
        "volume": np.random.randint(50000, 200000, 200),
    }, index=dates)

    result = run(df=df, strategy_name="ma_cross", strategy_params={"fast": 5, "slow": 20})
    assert isinstance(result, BacktestResult)
    assert result.total_trades >= 0
    assert result.total_return is not None
