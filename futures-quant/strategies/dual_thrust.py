"""Dual Thrust intraday breakout strategy (backtrader).

Classic day-trading strategy: compute N-day range, set upper/lower thresholds
relative to today's open. Buy on upside breakout, sell on downside breakout.

Parameters:
    lookback:  range lookback days (default 4)
    k1:        upper breakout multiplier (default 0.7)
    k2:        lower breakout multiplier (default 0.7)

vnpy 移植版: strategies/vnpy/dual_thrust_strategy.py → ~/.vntrader/strategies/
"""
import backtrader as bt


class DualThrustStrategy(bt.Strategy):
    params = (
        ("lookback", 4),
        ("k1", 0.7),
        ("k2", 0.7),
    )

    def __init__(self):
        # HH: N-day highest high,  LL: N-day lowest low
        self.hh = bt.indicators.Highest(self.data.high, period=self.params.lookback)
        self.ll = bt.indicators.Lowest(self.data.low, period=self.params.lookback)
        # HC: N-day highest close, LC: N-day lowest close
        self.hc = bt.indicators.Highest(self.data.close, period=self.params.lookback)
        self.lc = bt.indicators.Lowest(self.data.close, period=self.params.lookback)

        # Range = max(HH - LC, HC - LL)
        self.range_val = bt.Max(self.hh - self.lc, self.hc - self.ll)

        # Upper/Lower = today's open ± k * range(safe: use yesterday's range)
        self.buy_trig = self.data.open + self.params.k1 * self.range_val(-1)
        self.sell_trig = self.data.open - self.params.k2 * self.range_val(-1)

    def next(self):
        if not self.position:
            if self.data.close[0] > self.buy_trig[0]:
                self.buy()
            elif self.data.close[0] < self.sell_trig[0]:
                self.sell()
        # Exit on opposite signal
        elif self.position.size > 0 and self.data.close[0] < self.sell_trig[0]:
            self.close()
            self.sell()
        elif self.position.size < 0 and self.data.close[0] > self.buy_trig[0]:
            self.close()
            self.buy()
