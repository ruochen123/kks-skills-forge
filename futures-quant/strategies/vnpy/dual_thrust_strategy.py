"""
Dual Thrust 突破策略 — vnpy CtaTemplate 版本

用前 N 日最高/最低/收盘价计算 Range，在当日开盘价 ± K×Range 设突破线。
本版本用于**日线**周期；日内分钟线版本需额外接入日线数据计算 Range。

对应 backtrader strategies/dual_thrust.py 的 vnpy 移植。

参数:
    lookback: Range 回顾天数 (默认 4)
    k1:       上轨乘数 (默认 0.7)
    k2:       下轨乘数 (默认 0.7)
"""

from vnpy_ctastrategy import (
    CtaTemplate,
    BarData,
    TickData,
)


class DualThrustStrategy(CtaTemplate):
    """Dual Thrust 突破策略 (日线版)"""

    author = "futures-quant"

    # 参数
    lookback = 4
    k1 = 0.7
    k2 = 0.7
    fixed_size = 1

    # 变量
    buy_trig = 0.0
    sell_trig = 0.0
    range_val = 0.0

    parameters = ["lookback", "k1", "k2", "fixed_size"]
    variables = ["buy_trig", "sell_trig", "range_val"]

    def on_init(self) -> None:
        self.write_log(
            f"Dual Thrust初始化: lookback={self.lookback} "
            f"k1={self.k1} k2={self.k2}"
        )

    def on_start(self) -> None:
        self.write_log("Dual Thrust策略启动")

    def on_stop(self) -> None:
        self.write_log("Dual Thrust策略停止")

    def on_tick(self, tick: TickData) -> None:
        pass

    def on_bar(self, bar: BarData) -> None:
        am = self.am
        am.update_bar(bar)

        if not am.inited:
            return

        # 计算前 N 日的 Range
        n = min(self.lookback, len(am.close) - 1)
        if n <= 0:
            return

        # 前 N 根 bar（跳过当前 bar）的最高/最低/收盘极值
        hh = max(am.high[-n-1:-1])
        ll = min(am.low[-n-1:-1])
        hc = max(am.close[-n-1:-1])
        lc = min(am.close[-n-1:-1])
        self.range_val = max(hh - lc, hc - ll)

        if self.range_val <= 0:
            return

        # 突破线 = 当日开盘 ± K × Range
        self.buy_trig = bar.open_price + self.k1 * self.range_val
        self.sell_trig = bar.open_price - self.k2 * self.range_val

        # === 交易逻辑 ===
        if self.pos == 0:
            if bar.close_price > self.buy_trig:
                self.buy(bar.close_price, self.fixed_size)
            elif bar.close_price < self.sell_trig:
                self.short(bar.close_price, self.fixed_size)
        else:
            # 平仓：反向突破
            if self.pos > 0 and bar.close_price < self.sell_trig:
                self.sell(bar.close_price, abs(self.pos))
                self.short(bar.close_price, self.fixed_size)
            elif self.pos < 0 and bar.close_price > self.buy_trig:
                self.cover(bar.close_price, abs(self.pos))
                self.buy(bar.close_price, self.fixed_size)

        self.put_event()
