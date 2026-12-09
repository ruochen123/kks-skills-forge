import pytest
import pandas as pd
import numpy as np
from scripts.indicators import (
    compute_all, ma, macd, rsi, bollinger, kdj,
    detect_doji, detect_patterns, volume_analysis,
    volatility, seasonality, support_resistance, obv,
)


@pytest.fixture
def ohlcv():
    """30 days of synthetic OHLCV data with an uptrend."""
    np.random.seed(42)
    dates = pd.date_range("2025-01-02", periods=30, freq="B")
    close = 3500 + np.cumsum(np.random.randn(30) * 20)
    df = pd.DataFrame({
        "open":  close - np.random.rand(30) * 10,
        "high":  close + np.random.rand(30) * 15,
        "low":   close - np.random.rand(30) * 15,
        "close": close,
        "volume": np.random.randint(50000, 200000, 30),
    }, index=dates)
    df["high"] = df[["open", "high", "close"]].max(axis=1)
    df["low"]  = df[["open", "low", "close"]].min(axis=1)
    return df


def test_compute_all_returns_dict(ohlcv):
    result = compute_all(ohlcv)
    assert isinstance(result, dict)
    assert "rsi" in result
    assert "macd" in result
    assert "ma" in result

def test_ma_returns_expected_keys(ohlcv):
    result = ma(ohlcv, periods=[5, 10, 20])
    assert "ma5" in result
    assert "ma10" in result
    assert "ma20" in result
    assert "alignment" in result
    assert result["alignment"] in ("bullish", "bearish", "mixed")

def test_macd_returns_signal(ohlcv):
    result = macd(ohlcv)
    assert "dif" in result
    assert "dea" in result
    assert "macd" in result
    assert "signal" in result

def test_rsi_range(ohlcv):
    result = rsi(ohlcv)
    assert 0 <= result["value"] <= 100
    assert "signal" in result
    if result["value"] > 70:
        assert result["signal"] == "overbought"
    elif result["value"] < 30:
        assert result["signal"] == "oversold"

def test_bollinger_returns_bands(ohlcv):
    result = bollinger(ohlcv)
    assert "upper" in result
    assert "middle" in result
    assert "lower" in result
    assert "percent_b" in result
    assert result["upper"] > result["middle"] > result["lower"]

def test_kdj_returns_three_values(ohlcv):
    result = kdj(ohlcv)
    for key in ("k", "d", "j"):
        assert key in result
        assert 0 <= result[key] <= 100

def test_detect_doji(ohlcv):
    result = detect_doji(ohlcv)
    assert "latest" in result
    assert isinstance(result["latest"], list)

def test_detect_patterns(ohlcv):
    result = detect_patterns(ohlcv)
    assert "latest" in result
    assert isinstance(result["latest"], list)

def test_volume_analysis(ohlcv):
    result = volume_analysis(ohlcv)
    assert "vol_ratio" in result
    assert "trend" in result

def test_volatility(ohlcv):
    result = volatility(ohlcv)
    assert "value" in result
    assert result["value"] > 0

def test_seasonality(ohlcv):
    result = seasonality(ohlcv)
    assert isinstance(result, dict)

def test_support_resistance(ohlcv):
    result = support_resistance(ohlcv)
    assert "support" in result
    assert "resistance" in result

def test_obv(ohlcv):
    result = obv(ohlcv)
    assert "latest" in result
    assert "trend" in result
