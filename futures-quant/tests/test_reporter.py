import pytest
import pandas as pd
import numpy as np
from scripts.reporter import (
    quote_card, indicator_report, backtest_report, daily_report,
    seasonality_report, comparison_report, push_report,
)
from scripts.backtesting import BacktestResult


@pytest.fixture
def sample_quote():
    return {"symbol": "RB2501", "product": "RB", "price": 3567.0, "change_pct": 1.23,
            "volume": 500000, "open_interest": 200000, "basis": -15.0,
            "open": 3550.0, "high": 3580.0, "low": 3540.0, "prev_close": 3524.0}


@pytest.fixture
def sample_indicators():
    return {
        "rsi": {"value": 65.2, "signal": "neutral", "action": "RSI 中性"},
        "macd": {"dif": 12.5, "dea": 8.3, "macd": 4.2, "signal": "bullish", "action": "多头趋势"},
        "ma": {"ma5": 3570, "ma10": 3550, "ma20": 3500, "alignment": "bullish"},
        "bollinger": {"upper": 3600, "middle": 3520, "lower": 3440, "percent_b": 0.6, "signal": "mid_zone", "action": "中轨"},
    }


def test_quote_card_returns_markdown(sample_quote):
    md = quote_card("RB", sample_quote)
    assert "RB2501" in md
    assert "3567" in md


def test_indicator_report_returns_markdown(sample_indicators):
    md = indicator_report("RB2501", None, sample_indicators)
    assert "RB2501" in md
    assert "技术分析" in md


def test_backtest_report_returns_markdown():
    dates = pd.date_range("2024-01-01", periods=100, freq="B")
    eq = pd.DataFrame({"value": 100000 + np.cumsum(np.random.randn(100) * 200)}, index=dates)
    result = BacktestResult(
        total_return=0.15, annual_return=0.12, sharpe_ratio=1.5,
        max_drawdown=-0.08, win_rate=0.55, profit_loss_ratio=1.8,
        total_trades=20, equity_curve=eq, annual_returns=pd.Series({"2024": 0.12})
    )
    md = backtest_report(result)
    assert "回测结果" in md
    assert "15.00%" in md


def test_daily_report_returns_markdown():
    watchlist = [{"symbol": "RB2501", "price": 3567, "change_pct": 1.23},
                 {"symbol": "I2501", "price": 780, "change_pct": -0.5}]
    md = daily_report(watchlist)
    assert isinstance(md, str)
    assert len(md) > 0


def test_seasonality_report_returns_markdown():
    result = {
        1: {"win_rate": 0.55, "avg_return": 0.012, "count": 60},
        2: {"win_rate": 0.48, "avg_return": -0.005, "count": 55},
        5: {"win_rate": 0.62, "avg_return": 0.023, "count": 58},
    }
    md = seasonality_report("RB", result)
    assert "季节性" in md
    assert "RB" in md
    assert "55.0%" in md or "55%" in md
    assert isinstance(md, str)


def test_seasonality_report_handles_empty():
    md = seasonality_report("RB", {})
    assert "数据不足" in md or "暂无" in md


def test_comparison_report_returns_markdown():
    import pandas as pd
    comp = pd.DataFrame([
        {"strategy": "ma_cross", "total_return": 0.15, "sharpe": 1.2, "max_drawdown": -0.08, "win_rate": 0.55, "total_trades": 20},
        {"strategy": "turtle", "total_return": 0.22, "sharpe": 1.5, "max_drawdown": -0.12, "win_rate": 0.42, "total_trades": 10},
    ])
    md = comparison_report(comp)
    assert "策略对比" in md
    assert "ma_cross" in md
    assert "turtle" in md


def test_push_report_formats_content():
    md = push_report("日报", "今日市场整体偏强，涨幅前三：...")
    assert "日报" in md
    assert "今日市场" in md
    assert isinstance(md, str)


def test_push_report_truncates_long_content():
    long_text = "数据" * 500
    md = push_report("测试", long_text)
    assert len(md) < len(long_text) + 200  # should be reasonably short
    assert "..." in md or len(md) < 3000
