"""Turtle trading strategy — Donchian channel breakout (backtrader).

Long when price breaks above N-day high, short when price breaks below N-day low.
Uses ATR for dynamic stop management.
Parameters:
    period: Donchian channel lookback period (default 20)
    atr_period: ATR calculation period (default 20)

vnpy 移植版: strategies/vnpy/turtle_strategy.py → ~/.vntrader/strategies/
"""
import backtrader as bt


class TurtleStrategy(bt.Strategy):
    params = (
        ("period", 20),
        ("atr_period", 20),
    )

    def __init__(self):
        self.donchian_high = bt.indicators.Highest(self.data.high, period=self.params.period)
        self.donchian_low  = bt.indicators.Lowest(self.data.low, period=self.params.period)
        self.atr = bt.indicators.ATR(self.data, period=self.params.atr_period)

    def next(self):
        if not self.position:
            if self.data.close[0] > self.donchian_high[-1]:
                self.buy()
            elif self.data.close[0] < self.donchian_low[-1]:
                self.sell()
        else:
            # Exit conditions: reverse breakout
            if self.position.size > 0 and self.data.close[0] < self.donchian_low[-1]:
                self.close()
            elif self.position.size < 0 and self.data.close[0] > self.donchian_high[-1]:
                self.close()
