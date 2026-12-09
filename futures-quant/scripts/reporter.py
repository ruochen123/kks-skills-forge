"""Report generation: Markdown cards, tech analysis reports, backtest summaries."""
import base64
import io
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .backtesting import BacktestResult


def quote_card(product: str, data: dict) -> str:
    """Generate a single-contract real-time quote card in Markdown."""
    sign = "+" if data.get("change_pct", 0) >= 0 else ""
    change_str = f"{sign}{data.get('change_pct', 0):.2f}%"
    return f"""---
**{data.get('symbol', product)} {FuturesProductLookup.name(product)}**
---
**最新价:** {data.get('price', '-')}   **涨跌幅:** {change_str}
**开盘:** {data.get('open', '-')}   **最高:** {data.get('high', '-')}   **最低:** {data.get('low', '-')}
**昨结:** {data.get('prev_close', '-')}   **成交量:** {data.get('volume', '-')}   **持仓量:** {data.get('open_interest', '-')}
**基差:** {data.get('basis', '-')}
"""


def indicator_report(symbol: str, df: Optional[pd.DataFrame],
                     indicators: Dict[str, Any]) -> str:
    """Generate a full technical analysis report in Markdown."""
    lines = [f"## {symbol} 技术分析报告\n"]

    # RSI
    rsi_data = indicators.get("rsi", {})
    lines.append(f"**RSI(14):** {rsi_data.get('value', '-')} — {rsi_data.get('action', '')}")

    # MACD
    macd_data = indicators.get("macd", {})
    lines.append(f"**MACD:** DIF {macd_data.get('dif', '-')} / DEA {macd_data.get('dea', '-')} / 柱 {macd_data.get('macd', '-')}")
    lines.append(f"> {macd_data.get('action', '')}")

    # MA
    ma_data = indicators.get("ma", {})
    ma_parts = []
    for k, v in ma_data.items():
        if k.startswith("ma"):
            ma_parts.append(f"{k.upper()}:{v}")
    if ma_parts:
        lines.append(f"**均线:** {' | '.join(ma_parts)}")
    lines.append(f"**排列:** {ma_data.get('alignment', '-')}")

    # Bollinger
    bb = indicators.get("bollinger", {})
    lines.append(f"**布林带(20):** 上{bb.get('upper','-')} / 中{bb.get('middle','-')} / 下{bb.get('lower','-')}")
    lines.append(f"**%B:** {bb.get('percent_b','-')} — {bb.get('action','')}")

    # Volume
    vol = indicators.get("volume", {})
    lines.append(f"**成交量:** {vol.get('action', '-')} (量比 {vol.get('vol_ratio', '-')})")

    # Patterns
    candles = indicators.get("candles", {})
    doji_info = candles.get("doji", {}).get("latest", [])
    patterns_info = candles.get("patterns", {}).get("latest", [])
    if doji_info or patterns_info:
        lines.append(f"**K线形态:** {', '.join(doji_info + patterns_info)}")

    # Support/Resistance
    sr = indicators.get("sr_levels", {})
    if sr.get("support") and sr.get("resistance"):
        lines.append(f"**支撑/压力:** {sr['support']} / {sr['resistance']}")

    return "\n".join(lines)


def backtest_report(result: BacktestResult) -> str:
    """Generate backtest performance report in Markdown."""
    lines = [
        "## 回测结果\n",
        "| 指标 | 数值 |",
        "|------|------|",
        f"| 总收益率 | {result.total_return*100:.2f}% |",
        f"| 年化收益率 | {result.annual_return*100:.2f}% |",
        f"| 夏普比率 | {result.sharpe_ratio:.2f} |",
        f"| 最大回撤 | {result.max_drawdown*100:.2f}% |",
        f"| 胜率 | {result.win_rate*100:.1f}% |",
        f"| 盈亏比 | {result.profit_loss_ratio:.2f} |",
        f"| 交易次数 | {result.total_trades} |",
    ]
    # Show fee + slippage detail when available
    if result.total_commission > 0:
        lines.append(f"| 手续费合计 | ¥{result.total_commission:,.2f} |")
    if result.total_slippage > 0:
        lines.append(f"| 单次滑点 | {result.total_slippage} 跳 |")
    return "\n".join(lines)


def equity_curve_chart(result: BacktestResult) -> Optional[str]:
    """Generate equity curve as base64 PNG string."""
    if result.equity_curve is None or result.equity_curve.empty:
        return None
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(result.equity_curve.index, result.equity_curve["value"], linewidth=1.5)
    ax.set_title("Equity Curve")
    ax.set_ylabel("Portfolio Value")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


def daily_report(watchlist_results: List[dict]) -> str:
    """Generate daily market overview report."""
    if not watchlist_results:
        return "暂无行情数据"

    lines = ["## 期货市场日度概览\n"]
    sorted_results = sorted(watchlist_results, key=lambda x: abs(x.get("change_pct", 0)), reverse=True)

    lines.append("| 合约 | 最新价 | 涨跌幅 | 成交量 | 持仓量 |")
    lines.append("|------|--------|--------|--------|--------|")
    for r in sorted_results:
        symbol = r.get("symbol", "-")
        price = r.get("price", "-")
        change = r.get("change_pct", 0)
        change_str = f"{'+' if change >=0 else ''}{change:.2f}%"
        volume = r.get("volume", "-")
        oi = r.get("open_interest", "-")
        lines.append(f"| {symbol} | {price} | {change_str} | {volume} | {oi} |")

    # Top movers
    gainers = [r for r in sorted_results if r.get("change_pct", 0) > 0][:3]
    losers = [r for r in sorted_results if r.get("change_pct", 0) < 0][:3]
    if gainers:
        g_str = ' | '.join("{} +{:.2f}%".format(g["symbol"], g["change_pct"]) for g in gainers)
        lines.append(f"\n**涨幅前三:** {g_str}")
    if losers:
        l_str = ' | '.join("{} {:.2f}%".format(l["symbol"], l["change_pct"]) for l in losers)
        lines.append(f"\n**跌幅前三:** {l_str}")

    return "\n".join(lines)


def seasonality_report(symbol: str, result: dict) -> str:
    """Generate seasonality analysis report in Markdown."""
    if not result or "note" in result:
        note = result.get("note", "数据不足，无法计算季节性")
        return f"## {symbol} 季节性分析\n\n> {note}"

    lines = [f"## {symbol} 季节性分析\n"]
    lines.append("| 月份 | 上涨概率 | 平均收益率 | 样本数 |")
    lines.append("|------|---------|-----------|--------|")

    for month in sorted(result.keys()):
        stats = result[month]
        if not isinstance(stats, dict):
            continue
        wr = stats.get("win_rate", 0)
        ar = stats.get("avg_return", 0)
        cnt = stats.get("count", 0)
        # Highlight strong months
        flag = " 🔥" if wr > 0.6 else " ❄️" if wr < 0.4 else ""
        lines.append(
            f"| {month:2d}月{flag} | {wr:.0%} | {ar:+.2%} | {cnt} |"
        )

    # Summary
    months_data = [(m, s) for m, s in result.items() if isinstance(s, dict)]
    if months_data:
        best = max(months_data, key=lambda x: x[1].get("avg_return", float("-inf")))
        worst = min(months_data, key=lambda x: x[1].get("avg_return", float("inf")))
        lines.append(f"\n**最佳月份:** {best[0]}月 (平均收益 {best[1]['avg_return']:+.2%})")
        lines.append(f"**最差月份:** {worst[0]}月 (平均收益 {worst[1]['avg_return']:+.2%})")

    return "\n".join(lines)


def comparison_report(comp: pd.DataFrame) -> str:
    """Generate strategy comparison report in Markdown with highlights."""
    lines = ["## 策略对比\n"]
    lines.append("| 策略 | 总收益率 | 年化收益 | 夏普比 | 最大回撤 | 胜率 | 交易数 |")
    lines.append("|------|---------|---------|--------|---------|------|--------|")

    best_sharpe = comp["sharpe"].max() if "sharpe" in comp.columns and len(comp) > 0 else 0
    best_return = comp["total_return"].max() if "total_return" in comp.columns and len(comp) > 0 else 0

    for _, row in comp.iterrows():
        name = row.get("strategy", "-")
        tr = row.get("total_return", 0)
        ar = row.get("annual_return", 0)
        sh = row.get("sharpe", 0)
        dd = row.get("max_drawdown", 0)
        wr = row.get("win_rate", 0)
        tt = row.get("total_trades", 0)
        # Mark best in each column
        tr_flag = " **" if tr == best_return else ""
        tr_end = "**" if tr == best_return else ""
        sh_flag = " **" if sh == best_sharpe else ""
        sh_end = "**" if sh == best_sharpe else ""
        lines.append(
            f"| {name} | {tr_flag}{tr*100:.2f}%{tr_end} | {ar*100:.2f}% | "
            f"{sh_flag}{sh:.2f}{sh_end} | {dd*100:.2f}% | {wr*100:.1f}% | {int(tt)} |"
        )

    lines.append(f"\n**最佳夏普:** {comp.iloc[comp['sharpe'].argmax()]['strategy'] if 'sharpe' in comp.columns else '-'}")
    return "\n".join(lines)


def minline_report(symbol: str, df: pd.DataFrame) -> str:
    """Generate intraday min-line summary in Markdown.

    Produces a compact overview: session range, current price, avg price,
    and a 30-point sparkline-like price summary.
    """
    if df is None or df.empty:
        return f"## {symbol} 分时数据\n\n暂无数据"

    trade_date = df.attrs.get("trade_date", "-")
    first_price = df["price"].iloc[0]
    last_price = df["price"].iloc[-1]
    session_high = df["price"].max()
    session_low = df["price"].min()
    change = (last_price - first_price) / first_price * 100 if first_price else 0
    last_avg = df["avg_price"].iloc[-1]
    total_vol = int(df["volume"].sum())
    points = len(df)

    sign = "+" if change >= 0 else ""
    lines = [
        f"## {symbol} 分时数据  [{trade_date}]",
        "",
        f"**点数:** {points}  |  **区间:** {session_low} – {session_high}",
        f"**当前价:** {last_price}  |  **均价:** {last_avg:.1f}",
        f"**涨跌:** {sign}{change:.2f}%  |  **成交量:** {total_vol}",
    ]

    # Simple sparkline — sample ~30 representative points
    step = max(1, len(df) // 30)
    sampled = df["price"].iloc[::step]
    spark = _sparkline(sampled, first_price)
    if spark:
        lines.append(f"\n```\n{spark}\n```")

    return "\n".join(lines)


def _sparkline(prices: pd.Series, baseline: float) -> str:
    """Build a simple ASCII sparkline showing relative price movement."""
    if len(prices) < 2:
        return ""
    mn, mx = prices.min(), prices.max()
    span = max(mx - mn, 0.01)
    chars = "▁▂▃▄▅▆▇█"
    line = ""
    for p in prices:
        idx = min(int((p - mn) / span * (len(chars) - 1)), len(chars) - 1)
        line += chars[idx]
    return line


def push_report(title: str, content: str, max_len: int = 2000) -> str:
    """Format a report for Feishu message push.

    Returns a compact Markdown string suitable for Feishu bot delivery.
    Truncates content if it exceeds max_len characters.
    """
    # Clean and truncate
    body = content.strip()
    if len(body) > max_len:
        body = body[: max_len - 3] + "..."

    lines = [
        f"**{title}**",
        "",
        body,
        "",
        f"---",
        f"📊 futures-quant | {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}",
    ]
    return "\n".join(lines)


class FuturesProductLookup:
    """Lazy import to avoid circular dependency."""
    @staticmethod
    def name(code: str) -> str:
        try:
            from .config import FUTURES_PRODUCTS
            return FUTURES_PRODUCTS.get(code, {}).get("name", code)
        except Exception:
            return code
