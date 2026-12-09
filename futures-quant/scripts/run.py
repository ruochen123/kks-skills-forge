#!/usr/bin/env python3
"""CLI entry point for futures-quant skill. Dispatches /fq-* commands."""
import argparse
import os
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_DIR = _SCRIPT_DIR.parent

# Auto-redirect to .venv Python if available and not already using it
_VENV_PYTHON = _PROJECT_DIR / ".venv" / "bin" / "python3"
if _VENV_PYTHON.is_file() and os.path.realpath(sys.executable) != os.path.realpath(str(_VENV_PYTHON)):
    os.execv(str(_VENV_PYTHON), [str(_VENV_PYTHON), __file__] + sys.argv[1:])

sys.path.insert(0, str(_PROJECT_DIR))

from scripts.config import DEFAULT_WATCHLIST, FUTURES_PRODUCTS, parse_symbol, RETRY_COUNT, REQUEST_TIMEOUT, CACHE_DIR
from scripts.data_fetcher import AKShareAdapter
from scripts.indicators import compute_all
from scripts.backtesting import run as bt_run, list_strategies, compare_strategies, scan_params
from scripts.reporter import (
    quote_card, indicator_report, backtest_report, daily_report,
    seasonality_report, comparison_report, push_report, minline_report,
)

adapter = AKShareAdapter()


def cmd_quote(args):
    symbol = args.symbol.upper()
    data = adapter.get_realtime_quote(symbol)
    product, _ = parse_symbol(symbol)
    print(quote_card(product, data))
    return data


def cmd_watchlist(args):
    results = []
    for s in DEFAULT_WATCHLIST:
        try:
            data = adapter.get_realtime_quote(s)
            results.append(data)
        except Exception as e:
            results.append({"symbol": s, "error": str(e)})
    print(daily_report(results))
    return results


def cmd_analyze(args):
    symbol = args.symbol.upper()
    product, contract = parse_symbol(symbol)
    period = args.period or "day"

    print(f"正在获取 {product} {period} 数据...")
    df = adapter.get_history(product, period=period)
    if df is None or df.empty:
        print(f"无法获取 {product} 的历史数据")
        return None

    print(f"获取到 {len(df)} 条数据，正在计算指标...")
    indicators = compute_all(df)
    report = indicator_report(contract or product, df, indicators)
    print(report)
    return {"df": df, "indicators": indicators}


def cmd_backtest(args):
    symbol = args.symbol.upper()
    product, _ = parse_symbol(symbol)
    strategy = args.strategy
    slippage = float(getattr(args, "slippage", 1.0))
    params = {}
    if args.params:
        parts = args.params.split(",")
        param_defs = {"ma_cross": ["fast", "slow"],
                      "rsi_reversal": ["rsi_period", "oversold", "overbought"],
                      "turtle": ["period", "atr_period"],
                      "king_keltner": ["ema_period", "atr_period", "atr_mult"],
                      "dual_thrust": ["lookback", "k1", "k2"],
                      "bollinger_band": ["bb_period", "bb_std"]}
        keys = param_defs.get(strategy, [])
        for i, v in enumerate(parts):
            if i < len(keys):
                # Auto-detect int or float
                params[keys[i]] = float(v) if "." in v else int(v)

    print(f"正在获取 {product} 历史数据...")
    df = adapter.get_history(product, period="day", start=args.start, end=args.end)
    if df is None or df.empty:
        print(f"无法获取 {product} 的历史数据")
        return None

    print(f"正在回测 {strategy} 策略 (滑点: {slippage}跳, 品种: {product})...")
    result = bt_run(df=df, strategy_name=strategy, strategy_params=params,
                    symbol=symbol, slippage_ticks=slippage)
    print(backtest_report(result))

    from scripts.reporter import equity_curve_chart
    chart_b64 = equity_curve_chart(result)
    if chart_b64:
        print(f"\n[权益曲线图已生成, base64 长度: {len(chart_b64)}]")
    return result


def cmd_compare(args):
    symbol = args.symbol.upper()
    product, _ = parse_symbol(symbol)
    strategies = [s.strip() for s in args.strategies.split(",")]

    print(f"正在获取 {product} 历史数据...")
    df = adapter.get_history(product, period="day")
    if df is None or df.empty:
        print(f"无法获取 {product} 的历史数据")
        return None

    print(f"正在对比 {strategies}...")
    comp = compare_strategies(df=df, strategy_names=strategies, symbol=symbol)
    print(comparison_report(comp))
    return comp


def cmd_list_strategies(_args):
    strategies = list_strategies()
    for name, desc in strategies.items():
        print(f"  {name}: {desc}")


def cmd_daily_report(args):
    results = []
    for s in DEFAULT_WATCHLIST:
        try:
            data = adapter.get_realtime_quote(s)
            results.append(data)
        except Exception as e:
            results.append({"symbol": s, "error": str(e)})
    report = daily_report(results)
    print(report)
    if args.push:
        print("\n[推送到飞书 — 通过 lark-im skill 发送]")
    return report


def cmd_symbols(args):
    keyword = args.keyword.lower() if args.keyword else ""
    for code, info in sorted(FUTURES_PRODUCTS.items()):
        if keyword and keyword not in code.lower() and keyword not in info["name"]:
            continue
        print(f"  {code:4s} | {info['name']:12s} | {info['exchange']:6s} | 每手 {info['unit']}")


def cmd_seasonality(args):
    symbol = args.symbol.upper()
    product, _ = parse_symbol(symbol)
    print(f"正在获取 {product} 3年历史数据...")
    df = adapter.get_history(product, period="day",
                             start="2023-01-01", end="2026-05-17")
    if df is None or df.empty:
        print(f"无法获取 {product} 的历史数据")
        return
    from scripts.indicators import seasonality as calc_seasonality
    result = calc_seasonality(df)
    print(seasonality_report(product, result))


def cmd_spreads(_args):
    print("正在获取跨期价差...")
    results = {}
    for s in DEFAULT_WATCHLIST[:5]:
        contracts = adapter.get_all_contracts(s)
        results[s] = contracts[:4] if len(contracts) >= 4 else contracts
    for product, contracts in results.items():
        name = FUTURES_PRODUCTS.get(product, {}).get("name", product)
        print(f"\n{product} {name}: {', '.join(contracts)}")
    print("\n更详细的跨期价差计算需要拉取各合约实时价格，当前仅展示合约列表。")


def cmd_config(_args):
    print("当前配置:")
    print(f"  自选品种: {DEFAULT_WATCHLIST}")
    print(f"  AKShare 重试次数: {RETRY_COUNT}")
    print(f"  请求超时(秒): {REQUEST_TIMEOUT}")
    print(f"  缓存目录: {CACHE_DIR}")
    print()
    print("实盘相关配置:")
    from scripts.config import SIMNOW_DEFAULT, OPENCTP_DEFAULT, TICK_SIZES, FEE_STRUCTURES
    print(f"  SimNow  交易前置: {SIMNOW_DEFAULT['td_front']}")
    print(f"  SimNow  行情前置: {SIMNOW_DEFAULT['md_front']}")
    print(f"  OpenCTP 交易前置: {OPENCTP_DEFAULT['td_front']}")
    print(f"  OpenCTP 行情前置: {OPENCTP_DEFAULT['md_front']}")
    print(f"  已配置 {len(TICK_SIZES)} 个品种的最小变动价位")
    print(f"  已配置 {len(FEE_STRUCTURES)} 个品种的手续费结构")


def cmd_ctp_test(args):
    """Test CTP bridge signal flow with mock backend (safe on any platform)."""
    print("=== CTP Bridge 模拟测试 ===\n")
    from scripts.ctp_bridge import MockCTPBridge, TradeSignal

    bridge = MockCTPBridge({
        "name": "Mock CTP Test",
        "max_position": args.max_position,
        "daily_loss_limit": args.daily_loss_limit,
    })
    bridge.connect()
    bridge.subscribe(args.ctp_symbols.split(",") if args.ctp_symbols else ["RB", "AG"])

    # Demo: send a few signals
    demo_signals = [
        TradeSignal("09:00:00", "RB", "buy", 3174.0, 1, args.strategy or "ma_cross"),
        TradeSignal("10:00:00", "RB", "sell", 3180.0, 1, args.strategy or "ma_cross"),
        TradeSignal("11:00:00", "AG", "buy", 16454.0, 1, args.strategy or "rsi_reversal"),
    ]
    print(f"发送 {len(demo_signals)} 条演示信号...\n")
    for sig in demo_signals:
        bridge.push_signal(sig)
    bridge.process_signals()

    print(bridge.get_status_table())
    print("\n成交记录:")
    for t in bridge.trades:
        print(f"  [{t['timestamp']}] {t['direction']:>6s} {t['symbol']} x{t['size']} @ {t['price']}  [{t['ref']}]")
    print("\n✓ 信号流正常 — 可在 Linux 环境部署真实 CTP 连接")


def cmd_minline(args):
    symbol = args.symbol.upper()
    product, _ = parse_symbol(symbol)
    date = getattr(args, "date", None) or ""
    print(f"正在获取 {product} 分时数据...")
    df = adapter.get_min_line(symbol, date=date or None)
    if df is None or df.empty:
        print(f"无法获取 {product} 的分时数据")
        return None
    report = minline_report(product, df)
    print(report)
    return df


def cmd_push_report(args):
    report = push_report("期货量化分析", args.content)
    print("[通过 lark-im skill 推送到飞书私聊]")
    print(report)
    return report


def main():
    parser = argparse.ArgumentParser(description="futures-quant CLI")
    sub = parser.add_subparsers(dest="command")

    p_quote = sub.add_parser("quote")
    p_quote.add_argument("symbol")

    sub.add_parser("watchlist")

    p_analyze = sub.add_parser("analyze")
    p_analyze.add_argument("symbol")
    p_analyze.add_argument("--period", "-p", default="day")

    p_backtest = sub.add_parser("backtest")
    p_backtest.add_argument("symbol")
    p_backtest.add_argument("--strategy", "-s", required=True)
    p_backtest.add_argument("--params", "-p", default="")
    p_backtest.add_argument("--start", default="")
    p_backtest.add_argument("--end", default="")
    p_backtest.add_argument("--slippage", type=float, default=1.0,
                            help="Slippage in ticks (default 1, 0=disable)")

    p_compare = sub.add_parser("compare")
    p_compare.add_argument("symbol")
    p_compare.add_argument("--strategies", "-s", required=True)

    sub.add_parser("list-strategies")

    p_daily = sub.add_parser("daily-report")
    p_daily.add_argument("--push", action="store_true")
    p_daily.add_argument("--end", default="")

    p_symbols = sub.add_parser("symbols")
    p_symbols.add_argument("keyword", nargs="?")

    p_season = sub.add_parser("seasonality")
    p_season.add_argument("symbol")

    sub.add_parser("spreads")

    p_minline = sub.add_parser("minline")
    p_minline.add_argument("symbol")
    p_minline.add_argument("--date", default="")

    p_ctp = sub.add_parser("ctp-test")
    p_ctp.add_argument("--strategy", "-s", default="ma_cross",
                       help="Strategy to test (ma_cross, rsi_reversal, turtle)")
    p_ctp.add_argument("--ctp-symbols", default="",
                       help="Comma-separated symbols (default: RB,AG)")
    p_ctp.add_argument("--max-position", type=int, default=5)
    p_ctp.add_argument("--daily-loss-limit", type=float, default=0)

    sub.add_parser("config")

    p_push = sub.add_parser("push-report")
    p_push.add_argument("content")

    args = parser.parse_args()

    commands = {
        "quote": cmd_quote, "watchlist": cmd_watchlist, "analyze": cmd_analyze,
        "backtest": cmd_backtest, "compare": cmd_compare, "list-strategies": cmd_list_strategies,
        "daily-report": cmd_daily_report, "symbols": cmd_symbols,
        "seasonality": cmd_seasonality, "spreads": cmd_spreads,
        "minline": cmd_minline, "ctp-test": cmd_ctp_test,
        "config": cmd_config, "push-report": cmd_push_report,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
