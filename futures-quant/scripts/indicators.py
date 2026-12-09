"""Technical indicators for futures market analysis.

All functions accept a pandas DataFrame with OHLCV columns and return a
structured dict with computed values plus human-readable signal text.
"""
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


def compute_all(df: pd.DataFrame) -> dict:
    """Run all indicators and return a combined summary dict."""
    return {
        "ma": ma(df),
        "macd": macd(df),
        "rsi": rsi(df),
        "bollinger": bollinger(df),
        "kdj": kdj(df),
        "volatility": volatility(df),
        "volume": volume_analysis(df),
        "candles": {"doji": detect_doji(df), "patterns": detect_patterns(df)},
        "sr_levels": support_resistance(df),
        "obv": obv(df),
    }


# ── Trend ──────────────────────────────────────────────────────────────

def ma(df: pd.DataFrame, periods: List[int] = None) -> dict:
    if periods is None:
        periods = [5, 10, 20, 60]
    result = {}
    available = [p for p in periods if len(df) >= p]
    for p in available:
        vals = df["close"].rolling(p).mean()
        result[f"ma{p}"] = round(float(vals.iloc[-1]), 2) if not pd.isna(vals.iloc[-1]) else None
    if all(result.get(f"ma{p}") is not None for p in [5, 10, 20] if p in available):
        if result.get("ma5") and result.get("ma10") and result["ma5"] > result["ma10"]:
            if result.get("ma20") and result["ma10"] > result["ma20"]:
                result["alignment"] = "bullish"
            else:
                result["alignment"] = "mixed"
        elif result.get("ma5") and result.get("ma10") and result["ma5"] < result["ma10"]:
            if result.get("ma20") and result["ma10"] < result["ma20"]:
                result["alignment"] = "bearish"
            else:
                result["alignment"] = "mixed"
        else:
            result["alignment"] = "mixed"
    else:
        result["alignment"] = "insufficient_data"
    return result


def macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> dict:
    ema_fast = df["close"].ewm(span=fast, adjust=False).mean()
    ema_slow = df["close"].ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    macd_bar = 2 * (dif - dea)

    dif_val = round(float(dif.iloc[-1]), 2)
    dea_val = round(float(dea.iloc[-1]), 2)
    macd_val = round(float(macd_bar.iloc[-1]), 2)

    if len(dif) >= 2:
        prev_dif, prev_dea = dif.iloc[-2], dea.iloc[-2]
        cur_dif, cur_dea = dif.iloc[-1], dea.iloc[-1]
        if prev_dif <= prev_dea and cur_dif > cur_dea:
            sig = "golden_cross"
            action = "金叉信号，短期看多"
        elif prev_dif >= prev_dea and cur_dif < cur_dea:
            sig = "death_cross"
            action = "死叉信号，短期看空"
        elif cur_dif > cur_dea:
            sig = "bullish"
            action = "DIF 在 DEA 上方，多头趋势"
        else:
            sig = "bearish"
            action = "DIF 在 DEA 下方，空头趋势"
    else:
        sig, action = "neutral", "数据不足"

    return {"dif": dif_val, "dea": dea_val, "macd": macd_val, "signal": sig, "action": action}


def bollinger(df: pd.DataFrame, n: int = 20, k: float = 2.0) -> dict:
    mid = df["close"].rolling(n).mean()
    std = df["close"].rolling(n).std()
    upper = mid + k * std
    lower = mid - k * std
    price = df["close"].iloc[-1]
    bb_upper = round(float(upper.iloc[-1]), 2)
    bb_mid = round(float(mid.iloc[-1]), 2)
    bb_lower = round(float(lower.iloc[-1]), 2)
    pct_b = (price - bb_lower) / (bb_upper - bb_lower) if bb_upper != bb_lower else 0.5

    if pct_b > 1:
        band_signal = "above_upper"
        action = "价格突破上轨，超强但注意回调"
    elif pct_b < 0:
        band_signal = "below_lower"
        action = "价格跌破下轨，超弱但注意反弹"
    elif pct_b > 0.8:
        band_signal = "upper_zone"
        action = "价格接近上轨，偏强"
    elif pct_b < 0.2:
        band_signal = "lower_zone"
        action = "价格接近下轨，偏弱"
    else:
        band_signal = "mid_zone"
        action = "价格在中轨附近震荡"

    return {"upper": bb_upper, "middle": bb_mid, "lower": bb_lower,
            "percent_b": round(pct_b, 2), "signal": band_signal, "action": action}


# ── Oscillators ──────────────────────────────────────────────────────────

def rsi(df: pd.DataFrame, period: int = 14) -> dict:
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, 1e-10)
    rsi_vals = 100 - (100 / (1 + rs))
    rsi_val = round(float(rsi_vals.iloc[-1]), 2)

    if rsi_val > 80:
        return {"value": rsi_val, "signal": "overbought", "action": "严重超买，回调风险高"}
    elif rsi_val > 70:
        return {"value": rsi_val, "signal": "overbought", "action": "超买区域，注意回调风险"}
    elif rsi_val < 20:
        return {"value": rsi_val, "signal": "oversold", "action": "严重超卖，反弹机会大"}
    elif rsi_val < 30:
        return {"value": rsi_val, "signal": "oversold", "action": "超卖区域，注意反弹机会"}
    else:
        return {"value": rsi_val, "signal": "neutral", "action": "RSI 中性区域"}


def kdj(df: pd.DataFrame, n: int = 9, m1: int = 3, m2: int = 3) -> dict:
    low_n = df["low"].rolling(n).min()
    high_n = df["high"].rolling(n).max()
    rsv = ((df["close"] - low_n) / (high_n - low_n + 1e-10)) * 100
    k = rsv.ewm(alpha=1/m1, adjust=False).mean()
    d = k.ewm(alpha=1/m2, adjust=False).mean()
    j = 3 * k - 2 * d
    return {"k": round(float(k.iloc[-1]), 2),
            "d": round(float(d.iloc[-1]), 2),
            "j": round(float(j.iloc[-1]), 2)}


def wr(df: pd.DataFrame, n: int = 14) -> dict:
    high_n = df["high"].rolling(n).max()
    low_n  = df["low"].rolling(n).min()
    wr_val = ((high_n - df["close"]) / (high_n - low_n + 1e-10)) * -100
    v = round(float(wr_val.iloc[-1]), 2)
    if v > -20:
        return {"value": v, "signal": "overbought", "action": "威廉指标显示超买"}
    elif v < -80:
        return {"value": v, "signal": "oversold", "action": "威廉指标显示超卖"}
    return {"value": v, "signal": "neutral", "action": "威廉指标中性"}


# ── Volume / OI ──────────────────────────────────────────────────────────

def obv(df: pd.DataFrame) -> dict:
    obv_vals = (np.sign(df["close"].diff()) * df["volume"]).fillna(0).cumsum()
    latest = float(obv_vals.iloc[-1])
    if len(obv_vals) >= 10:
        trend = "rising" if obv_vals.iloc[-1] > obv_vals.iloc[-10] else "falling"
    else:
        trend = "unknown"
    return {"latest": latest, "trend": trend}


def volume_analysis(df: pd.DataFrame, lookback: int = 20) -> dict:
    recent = df["volume"].iloc[-lookback:]
    prev  = df["volume"].iloc[-lookback*2:-lookback]
    if len(prev) == 0 or prev.mean() == 0:
        return {"vol_ratio": 1.0, "trend": "normal", "action": "成交量正常"}
    ratio = round(float(recent.mean() / prev.mean()), 2)
    if ratio > 1.5:
        return {"vol_ratio": ratio, "trend": "surging", "action": "放量明显，关注方向"}
    elif ratio < 0.5:
        return {"vol_ratio": ratio, "trend": "shrinking", "action": "缩量明显，交投清淡"}
    return {"vol_ratio": ratio, "trend": "normal", "action": "成交量正常"}


# ── Patterns ─────────────────────────────────────────────────────────────

def detect_doji(df: pd.DataFrame) -> dict:
    """Detect single-candle patterns: doji, hammer, shooting star."""
    latest = []
    if len(df) < 1:
        return {"latest": latest}
    row = df.iloc[-1]
    body = abs(row["close"] - row["open"])
    total_range = row["high"] - row["low"]
    body_ratio = body / total_range if total_range > 0 else 1

    if body_ratio < 0.1:
        latest.append("cross_doji" if body < total_range * 0.01 else "doji")
    else:
        upper_wick = row["high"] - max(row["close"], row["open"])
        lower_wick = min(row["close"], row["open"]) - row["low"]
        if body > 0 and total_range > 0:
            if lower_wick > body * 2 and upper_wick < body * 0.5:
                latest.append("hammer")
            elif upper_wick > body * 2 and lower_wick < body * 0.5:
                latest.append("shooting_star")
    return {"latest": latest}


def detect_patterns(df: pd.DataFrame) -> dict:
    """Detect multi-candle patterns: engulfing, harami, morning/evening star."""
    latest = []
    if len(df) < 3:
        return {"latest": latest}
    c = df.iloc
    prev_open, prev_close = c[-2]["open"], c[-2]["close"]
    cur_open, cur_close  = c[-1]["open"], c[-1]["close"]

    prev_body = abs(prev_close - prev_open)
    cur_body  = abs(cur_close - cur_open)
    prev_bull = prev_close > prev_open
    cur_bull  = cur_close > cur_open

    # Engulfing
    if prev_bull != cur_bull and cur_body > prev_body:
        if cur_bull and cur_open <= prev_close and cur_close >= prev_open:
            latest.append("bullish_engulfing")
        elif not cur_bull and cur_open >= prev_close and cur_close <= prev_open:
            latest.append("bearish_engulfing")

    # Harami
    if prev_bull != cur_bull and cur_body < prev_body * 0.8:
        if cur_open >= min(prev_open, prev_close) and cur_close <= max(prev_open, prev_close):
            latest.append("bullish_harami" if cur_bull else "bearish_harami")

    # Morning/Evening star (3-candle)
    if len(df) >= 3:
        p3_open, p3_close = c[-3]["open"], c[-3]["close"]
        p3_body = abs(p3_close - p3_open)
        if p3_body > 0 and prev_body < p3_body * 0.3:
            if not (p3_close > p3_open) and cur_bull and cur_close > (p3_open + p3_close) / 2:
                latest.append("morning_star")
            elif p3_close > p3_open and not cur_bull and cur_close < (p3_open + p3_close) / 2:
                latest.append("evening_star")

    return {"latest": latest}


def support_resistance(df: pd.DataFrame, window: int = 20) -> dict:
    """Identify recent support and resistance levels from local min/max."""
    if len(df) < window:
        return {"support": None, "resistance": None}
    prices = df["close"].iloc[-window:]
    support = round(float(prices.min()), 2)
    resistance = round(float(prices.max()), 2)
    return {"support": support, "resistance": resistance}


# ── Statistics ───────────────────────────────────────────────────────────

def volatility(df: pd.DataFrame, period: int = 20) -> dict:
    returns = df["close"].pct_change().dropna()
    if len(returns) < period:
        return {"value": 0, "annualized": 0}
    daily_vol = returns.iloc[-period:].std()
    annual_vol = daily_vol * np.sqrt(252)
    return {"value": round(float(daily_vol), 4), "annualized": round(float(annual_vol), 4)}


def beta_hs300(df: pd.DataFrame) -> dict:
    """Placeholder: beta vs CSI300 requires external benchmark data."""
    return {"value": None, "note": "需要沪深300基准数据，当前版本暂不支持"}


def seasonality(df: pd.DataFrame, years: int = 3) -> dict:
    """Monthly seasonality: win rate and average return per calendar month."""
    if len(df) < 252:
        return {"note": "数据不足一年，无法计算季节性"}
    df = df.copy()
    df["month"] = df.index.month
    df["return"] = df["close"].pct_change()
    monthly = df.groupby("month")["return"].agg(["mean", "std", "count",
                                                   lambda x: (x > 0).sum() / len(x)])
    monthly.columns = ["avg_return", "std", "count", "win_rate"]
    result = {}
    for m, row in monthly.iterrows():
        result[int(m)] = {
            "avg_return": round(float(row["avg_return"]), 4),
            "win_rate": round(float(row["win_rate"]), 2),
            "count": int(row["count"]),
        }
    return result
