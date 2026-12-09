"""Bollinger Band mean-reversion strategy (backtrader).

Short when price touches upper band, long when price touches lower band.
Close when price crosses back to the middle band.

Parameters:
    bb_period: SMA period (default 20)
    bb_std:    standard deviation multiplier (default 2.0)

vnpy 移植版: strategies/vnpy/bollinger_band_strategy.py → ~/.vntrader/strategies/
"""
import backtrader as bt


class BollingerBandStrategy(bt.Strategy):
    params = (
        ("bb_period", 20),
        ("bb_std", 2.0),
    )

    def __init__(self):
        self.bb = bt.indicators.BollingerBands(
            self.data.close,
            period=self.params.bb_period,
            devfactor=self.params.bb_std,
        )
        self.mid = self.bb.lines.mid
        self.top = self.bb.lines.top
        self.bot = self.bb.lines.bot

    def next(self):
        if not self.position:
            if self.data.close[0] <= self.bot[0]:
                self.buy()
            elif self.data.close[0] >= self.top[0]:
                self.sell()
        elif self.position.size > 0:
            if self.data.close[0] >= self.mid[0]:
                self.close()
        elif self.position.size < 0:
            if self.data.close[0] <= self.mid[0]:
                self.close()
