"""
布林带均值回归策略 — vnpy CtaTemplate 版本

价格触及下轨 → 做多；价格回归中轨 → 平多。
价格触及上轨 → 做空；价格回归中轨 → 平空。

对应 backtrader strategies/bollinger_band.py 的 vnpy 移植。

参数:
    bb_period: 布林带周期 (默认 20)
    bb_std:    标准差倍数 (默认 2.0)
"""

from vnpy_ctastrategy import (
    CtaTemplate,
    BarData,
    TickData,
)


class BollingerBandStrategy(CtaTemplate):
    """布林带均值回归策略"""

    author = "futures-quant"

    # 参数
    bb_period = 20
    bb_std = 2.0
    fixed_size = 1

    # 变量
    bb_mid = 0.0
    bb_upper = 0.0
    bb_lower = 0.0

    parameters = ["bb_period", "bb_std", "fixed_size"]
    variables = ["bb_mid", "bb_upper", "bb_lower"]

    def on_init(self) -> None:
        self.write_log(
            f"布林带策略初始化: period={self.bb_period} std={self.bb_std}"
        )

    def on_start(self) -> None:
        self.write_log("布林带策略启动")

    def on_stop(self) -> None:
        self.write_log("布林带策略停止")

    def on_tick(self, tick: TickData) -> None:
        pass

    def on_bar(self, bar: BarData) -> None:
        am = self.am
        am.update_bar(bar)

        if not am.inited:
            return

        # 布林带计算
        # ArrayManager.boll(n, dev, array=True) returns (up, mid, down)
        up_array, mid_array, down_array = am.boll(
            self.bb_period, self.bb_std, array=True
        )
        self.bb_upper = up_array[-1]
        self.bb_mid = mid_array[-1]
        self.bb_lower = down_array[-1]

        # === 交易逻辑 ===
        if self.pos == 0:
            # 触及下轨 → 做多（均值回归）
            if bar.close_price <= self.bb_lower:
                self.buy(bar.close_price, self.fixed_size)

            # 触及上轨 → 做空
            elif bar.close_price >= self.bb_upper:
                self.short(bar.close_price, self.fixed_size)

        elif self.pos > 0:
            # 多仓：价格回归中轨 → 平多
            if bar.close_price >= self.bb_mid:
                self.sell(bar.close_price, abs(self.pos))

        elif self.pos < 0:
            # 空仓：价格回归中轨 → 平空
            if bar.close_price <= self.bb_mid:
                self.cover(bar.close_price, abs(self.pos))

        self.put_event()
