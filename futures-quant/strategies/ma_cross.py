"""Dual moving average crossover strategy (backtrader).

Long when fast MA crosses above slow MA, close when fast MA crosses below slow MA.
Parameters:
    fast: fast moving average period (default 5)
    slow: slow moving average period (default 20)

vnpy 移植版: strategies/vnpy/ma_cross_strategy.py → ~/.vntrader/strategies/
"""
import backtrader as bt


class MACrossStrategy(bt.Strategy):
    params = (
        ("fast", 5),
        ("slow", 20),
    )

    def __init__(self):
        self.ma_fast = bt.indicators.SimpleMovingAverage(self.data.close, period=self.params.fast)
        self.ma_slow = bt.indicators.SimpleMovingAverage(self.data.close, period=self.params.slow)
        self.crossover = bt.indicators.CrossOver(self.ma_fast, self.ma_slow)

    def next(self):
        if self.crossover > 0:
            if self.position.size < 0:
                self.close()
            self.buy()
        elif self.crossover < 0:
            if self.position.size > 0:
                self.close()
            self.sell()
