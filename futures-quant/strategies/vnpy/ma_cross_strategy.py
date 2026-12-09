"""
双均线交叉策略 (Dual Moving Average Crossover) — vnpy CtaTemplate 版本

快线上穿慢线 → 做多；快线下穿慢线 → 做空。
对应 backtrader strategies/ma_cross.py 的 vnpy 移植。

参数:
    fast_window: 快线周期 (默认 5)
    slow_window: 慢线周期 (默认 20)
"""

from vnpy_ctastrategy import (
    CtaTemplate,
    BarData,
    TickData,
)
from vnpy.trader.constant import Direction


class MaCrossStrategy(CtaTemplate):
    """双均线交叉策略"""

    author = "futures-quant"

    # 参数（GUI 中可调）
    fast_window = 5
    slow_window = 20
    fixed_size = 1      # 每次交易手数

    # 变量（GUI 中可见）
    fast_ma = 0.0
    slow_ma = 0.0

    parameters = ["fast_window", "slow_window", "fixed_size"]
    variables = ["fast_ma", "slow_ma"]

    def on_init(self) -> None:
        """初始化"""
        self.write_log(f"双均线策略初始化: fast={self.fast_window} slow={self.slow_window}")

    def on_start(self) -> None:
        """启动"""
        self.write_log("双均线策略启动")

    def on_stop(self) -> None:
        """停止"""
        self.write_log("双均线策略停止")

    def on_tick(self, tick: TickData) -> None:
        """Tick 推送（CTA 策略一般用 on_bar，忽略 tick）"""
        pass

    def on_bar(self, bar: BarData) -> None:
        """K 线推送 — 核心逻辑"""
        am = self.am
        am.update_bar(bar)

        if not am.inited:
            return

        # 当前均线值
        self.fast_ma = am.sma(self.fast_window, array=True)[-1]
        self.slow_ma = am.sma(self.slow_window, array=True)[-1]

        # 上一周期均线值（判断交叉）
        fast_ma_prev = am.sma(self.fast_window, array=True)[-2]
        slow_ma_prev = am.sma(self.slow_window, array=True)[-2]

        # 金叉：快线上穿慢线
        cross_over = fast_ma_prev < slow_ma_prev and self.fast_ma > self.slow_ma
        # 死叉：快线下穿慢线
        cross_below = fast_ma_prev > slow_ma_prev and self.fast_ma < self.slow_ma

        if cross_over:
            # 先平空
            if self.pos < 0:
                self.cover(bar.close_price, abs(self.pos))
            # 开多
            if self.pos == 0:
                self.buy(bar.close_price, self.fixed_size)

        elif cross_below:
            # 先平多
            if self.pos > 0:
                self.sell(bar.close_price, abs(self.pos))
            # 开空
            if self.pos == 0:
                self.short(bar.close_price, self.fixed_size)

        self.put_event()
