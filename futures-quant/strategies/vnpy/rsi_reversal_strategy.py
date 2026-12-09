"""
RSI 超买超卖反转策略 — vnpy CtaTemplate 版本

RSI 低于超卖线 → 做多；RSI 高于超买线 → 做空。
对应 backtrader strategies/rsi_reversal.py 的 vnpy 移植。

参数:
    rsi_period: RSI 计算周期 (默认 14)
    rsi_oversold: 超卖阈值 (默认 30)
    rsi_overbought: 超买阈值 (默认 70)
"""

from vnpy_ctastrategy import (
    CtaTemplate,
    BarData,
    TickData,
)
from vnpy.trader.constant import Direction


class RsiReversalStrategy(CtaTemplate):
    """RSI 超买超卖反转策略"""

    author = "futures-quant"

    # 参数
    rsi_period = 14
    rsi_oversold = 30
    rsi_overbought = 70
    fixed_size = 1

    # 变量
    rsi_value = 0.0

    parameters = ["rsi_period", "rsi_oversold", "rsi_overbought", "fixed_size"]
    variables = ["rsi_value"]

    def on_init(self) -> None:
        """初始化"""
        self.write_log(
            f"RSI反转策略初始化: period={self.rsi_period} "
            f"oversold={self.rsi_oversold} overbought={self.rsi_overbought}"
        )

    def on_start(self) -> None:
        """启动"""
        self.write_log("RSI反转策略启动")

    def on_stop(self) -> None:
        """停止"""
        self.write_log("RSI反转策略停止")

    def on_tick(self, tick: TickData) -> None:
        """Tick 推送（忽略）"""
        pass

    def on_bar(self, bar: BarData) -> None:
        """K 线推送 — 核心逻辑"""
        am = self.am
        am.update_bar(bar)

        if not am.inited:
            return

        self.rsi_value = am.rsi(self.rsi_period, array=True)[-1]

        # 超卖 → 做多
        if self.rsi_value < self.rsi_oversold:
            # 有空头先平
            if self.pos < 0:
                self.cover(bar.close_price, abs(self.pos))
            # 无仓位或已有多头，不再开新仓
            if self.pos == 0:
                self.buy(bar.close_price, self.fixed_size)

        # 超买 → 做空
        elif self.rsi_value > self.rsi_overbought:
            # 有多头先平
            if self.pos > 0:
                self.sell(bar.close_price, abs(self.pos))
            # 开空
            if self.pos == 0:
                self.short(bar.close_price, self.fixed_size)

        self.put_event()
