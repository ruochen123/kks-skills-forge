"""
海龟交易策略 (Turtle Trading) — vnpy CtaTemplate 版本

Donchian 通道突破入场，反向突破出场。ATR 用于动态止损（可选）。
对应 backtrader strategies/turtle.py 的 vnpy 移植。

参数:
    donchian_period: Donchian 通道周期 (默认 20)
    atr_period: ATR 计算周期 (默认 20)
    atr_stop_mult: ATR 止损倍数 (默认 2.0, 0=禁用)
"""

from vnpy_ctastrategy import (
    CtaTemplate,
    BarData,
    TickData,
)
from vnpy.trader.constant import Direction


class TurtleStrategy(CtaTemplate):
    """海龟交易策略 — Donchian 通道突破"""

    author = "futures-quant"

    # 参数
    donchian_period = 20
    atr_period = 20
    atr_stop_mult = 2.0    # ATR 止损倍数，0 表示禁用
    fixed_size = 1

    # 变量
    donchian_up = 0.0
    donchian_down = 0.0
    atr_value = 0.0
    entry_price = 0.0      # 入场价，用于 ATR 止损

    parameters = ["donchian_period", "atr_period", "atr_stop_mult", "fixed_size"]
    variables = ["donchian_up", "donchian_down", "atr_value", "entry_price"]

    def on_init(self) -> None:
        """初始化"""
        self.write_log(
            f"海龟策略初始化: donchian={self.donchian_period} "
            f"atr={self.atr_period} stop={self.atr_stop_mult}xATR"
        )

    def on_start(self) -> None:
        """启动"""
        self.write_log("海龟策略启动")

    def on_stop(self) -> None:
        """停止"""
        self.write_log("海龟策略停止")

    def on_tick(self, tick: TickData) -> None:
        """Tick 推送（忽略）"""
        pass

    def on_bar(self, bar: BarData) -> None:
        """K 线推送 — 核心逻辑"""
        am = self.am
        am.update_bar(bar)

        if not am.inited:
            return

        # Donchian 通道（当前值 + 前一周期值用于判断突破）
        up_array, down_array = am.donchian(self.donchian_period, array=True)
        self.donchian_up = up_array[-1]
        self.donchian_down = down_array[-1]
        donchian_up_prev = up_array[-2]
        donchian_down_prev = down_array[-2]

        # ATR
        atr_array = am.atr(self.atr_period, array=True)
        self.atr_value = atr_array[-1]

        # === 入场逻辑 ===
        if self.pos == 0:
            # 向上突破上轨 → 做多
            if bar.close_price > donchian_up_prev:
                self.buy(bar.close_price, self.fixed_size)
                self.entry_price = bar.close_price

            # 向下突破下轨 → 做空
            elif bar.close_price < donchian_down_prev:
                self.short(bar.close_price, self.fixed_size)
                self.entry_price = bar.close_price

        # === 出场逻辑 ===
        elif self.pos > 0:
            # 多仓：反向突破下轨 → 平多
            if bar.close_price < donchian_down_prev:
                self.sell(bar.close_price, abs(self.pos))
                self.entry_price = 0.0

            # ATR 移动止损（多头：当前价低于入场价 - N*ATR）
            elif self.atr_stop_mult > 0 and self.entry_price > 0:
                stop_price = self.entry_price - self.atr_stop_mult * self.atr_value
                if bar.close_price < stop_price:
                    self.sell(bar.close_price, abs(self.pos))
                    self.entry_price = 0.0
                    self.write_log(
                        f"ATR止损触发: entry={self.entry_price} "
                        f"stop={stop_price:.1f} current={bar.close_price}"
                    )

        elif self.pos < 0:
            # 空仓：反向突破上轨 → 平空
            if bar.close_price > donchian_up_prev:
                self.cover(bar.close_price, abs(self.pos))
                self.entry_price = 0.0

            # ATR 移动止损（空头：当前价高于入场价 + N*ATR）
            elif self.atr_stop_mult > 0 and self.entry_price > 0:
                stop_price = self.entry_price + self.atr_stop_mult * self.atr_value
                if bar.close_price > stop_price:
                    self.cover(bar.close_price, abs(self.pos))
                    self.entry_price = 0.0
                    self.write_log(
                        f"ATR止损触发: entry={self.entry_price} "
                        f"stop={stop_price:.1f} current={bar.close_price}"
                    )

        self.put_event()
