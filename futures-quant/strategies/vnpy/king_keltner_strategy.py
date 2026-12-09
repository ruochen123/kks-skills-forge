"""
King Keltner 通道突破策略 — vnpy CtaTemplate 版本

Keltner Channel = EMA 中轨 ± ATR 乘数。
价格突破上轨 → 做多；跌破中轨 → 平多。
价格跌破下轨 → 做空；升破中轨 → 平空。

对应 backtrader strategies/king_keltner.py 的 vnpy 移植。

参数:
    ema_period: EMA 中轨周期 (默认 40)
    atr_period: ATR 周期 (默认 20)
    atr_mult:   ATR 通道宽度乘数 (默认 2.0)
"""

from vnpy_ctastrategy import (
    CtaTemplate,
    BarData,
    TickData,
)

class KingKeltnerStrategy(CtaTemplate):
    """King Keltner 通道突破策略"""

    author = "futures-quant"

    # 参数
    ema_period = 40
    atr_period = 20
    atr_mult = 2.0
    fixed_size = 1

    # 变量
    ema_mid = 0.0
    atr_value = 0.0
    upper_band = 0.0
    lower_band = 0.0

    parameters = ["ema_period", "atr_period", "atr_mult", "fixed_size"]
    variables = ["ema_mid", "atr_value", "upper_band", "lower_band"]

    def on_init(self) -> None:
        self.write_log(
            f"King Keltner初始化: ema={self.ema_period} "
            f"atr={self.atr_period} mult={self.atr_mult}"
        )

    def on_start(self) -> None:
        self.write_log("King Keltner策略启动")

    def on_stop(self) -> None:
        self.write_log("King Keltner策略停止")

    def on_tick(self, tick: TickData) -> None:
        pass

    def on_bar(self, bar: BarData) -> None:
        am = self.am
        am.update_bar(bar)

        if not am.inited:
            return

        # 计算通道
        self.ema_mid = am.ema(self.ema_period, array=True)[-1]
        self.atr_value = am.atr(self.atr_period, array=True)[-1]
        self.upper_band = self.ema_mid + self.atr_mult * self.atr_value
        self.lower_band = self.ema_mid - self.atr_mult * self.atr_value

        # === 交易逻辑 ===
        if self.pos == 0:
            if bar.close_price > self.upper_band:
                self.buy(bar.close_price, self.fixed_size)
            elif bar.close_price < self.lower_band:
                self.short(bar.close_price, self.fixed_size)

        elif self.pos > 0:
            # 多仓：价格回落到中轨下方 → 平多
            if bar.close_price < self.ema_mid:
                self.sell(bar.close_price, abs(self.pos))

        elif self.pos < 0:
            # 空仓：价格回升到中轨上方 → 平空
            if bar.close_price > self.ema_mid:
                self.cover(bar.close_price, abs(self.pos))

        self.put_event()
