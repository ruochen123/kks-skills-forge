---
name: futures-quant
description: 当用户需要查询国内期货行情、分析期货技术面、回测期货策略、生成期货日报、监控自选品种时使用。覆盖螺纹钢/铁矿石/焦炭/沪铜/沪金/豆粕/PTA/甲醇/股指期货等35个品种的实时报价、RSI/MACD/布林带等指标分析、双均线/海龟策略回测。不处理股票、外汇或期权。
---

# futures-quant — 期货量化分析

国内期货市场量化分析工具，集成 AKShare 行情数据、技术指标计算、backtrader 策略回测和飞书报告推送。

## 使用方式

用户通过 `/fq-*` 命令调用，skill 自动路由到对应的 Python 脚本执行。

## 命令列表

### 实时行情
- `/fq-quote <symbol>` — 获取合约实时报价。示例: `/fq-quote RB2501`
- `/fq-watchlist` — 批量拉取自选品种行情
- `/fq-minline <symbol>` — 分时数据（1分钟粒度），含价格、均价、成交量、持仓量。示例: `/fq-minline RB`

### 技术分析
- `/fq-analyze <symbol> [-p <period>]` — 完整技术分析报告。示例: `/fq-analyze RB -p 60m`
- `/fq-seasonality <symbol>` — 季节性规律分析（月度涨跌概率）
- `/fq-spreads` — 跨期价差矩阵 / 跨品种比价

### 策略回测
- `/fq-backtest <symbol> -s <strategy> [-p <params>] [--slippage <n>]` — 运行策略回测（支持滑点模型 + 国内期货手续费）。示例: `/fq-backtest RB -s ma_cross -p 5,20 --slippage 1`
- `/fq-compare <symbol> -s <s1,s2>` — 多策略对比
- `/fq-list-strategies` — 列出可用策略

### CTP 交易
- `/fq-ctp-test` — CTP 桥接模拟测试（验证信号流，可在 macOS 运行）
- `/fq-ctp-connect <simnow|openctp>` — 连接 CTP 网关（需 Linux 环境）

### 报告
- `/fq-daily-report` — 当日市场概览（可推送飞书）
- `/fq-push-report <content>` — 推送分析结果到飞书私聊

### 配置
- `/fq-config` — 查看/编辑自选列表和默认参数
- `/fq-symbols` — 品种代码查询

## 实现说明

所有命令从 skill 根目录 (`/Users/zhj/.claude/skills/futures-quant/`) 执行，`run.py` 会自动检测并使用 `.venv` 中的 Python。

```bash
# 实时报价
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py quote <symbol>

# 技术分析
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py analyze <symbol> [--period <period>]

# 策略回测（国内期货真实摩擦）
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py backtest <symbol> --strategy <name> [--params <p1,p2>] [--slippage <n>]

# 日报
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py daily-report [--push]

# 品种查询
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py symbols [<keyword>]

# 自选行情
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py watchlist

# 季节性
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py seasonality <symbol>

# 价差
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py spreads

# 分时数据
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py minline <symbol> [--date <YYYY-MM-DD>]

# 多策略对比
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py compare <symbol> --strategies <s1,s2>

# 列出策略
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py list-strategies

# CTP 桥接测试
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py ctp-test [--strategy <name>]

# 配置管理
cd /Users/zhj/.claude/skills/futures-quant && python3 scripts/run.py config
```

`run.py` 启动时会自动检测项目 `.venv/` 并使用其 Python 解释器，无论外层 `python3` 指向哪个版本。

## 策略矩阵

六个策略同时维护 **backtrader**（回测）和 **vnpy CtaTemplate**（实盘）两套实现：

| 策略 | 类型 | 参数 | 适用场景 |
|------|------|------|---------|
| 双均线交叉 | 趋势 | `fast(5) slow(20)` | 趋势行情 |
| RSI 反转 | 反转 | `period(14) oversold(30) overbought(70)` | 震荡行情 |
| 海龟交易 | 趋势 | `period(20) atr_period(20)` | 大趋势 + ATR 止损 |
| King Keltner | 趋势 | `ema(40) atr(20) mult(2.0)` | EMA+ATR 通道突破 |
| Dual Thrust | 日内 | `lookback(4) k1(0.7) k2(0.7)` | 日内区间突破（经典） |
| Bollinger Band | 反转 | `period(20) std(2.0)` | 均值回归 |

**文件映射：**
```
strategies/
├── ma_cross.py / rsi_reversal.py / turtle.py        ← backtrader
├── king_keltner.py / dual_thrust.py / bollinger_band.py
└── vnpy/
    ├── ma_cross_strategy.py / rsi_reversal_strategy.py
    ├── turtle_strategy.py / king_keltner_strategy.py
    ├── dual_thrust_strategy.py / bollinger_band_strategy.py
```

vnpy 策略部署路径: `~/.vntrader/strategies/`（已同步）。

## 依赖

- akshare (已安装)
- backtrader (已安装)
- vnpy + vnpy_ctastrategy (已安装)
- pandas, numpy, matplotlib (已安装)
- pyarrow (已安装)
- tabulate (已安装)
