"""King Keltner channel breakout strategy (backtrader).

Keltner Channel: EMA middle band + ATR-based upper/lower bands.
Long when price breaks above upper band, close when price crosses back below middle.
Short when price breaks below lower band, close when price crosses back above middle.

Parameters:
    ema_period: EMA period for middle band (default 40)
    atr_period: ATR calculation period (default 20)
    atr_mult:   ATR multiplier for channel width (default 2.0)

vnpy 移植版: strategies/vnpy/king_keltner_strategy.py → ~/.vntrader/strategies/
"""
import backtrader as bt


class KingKeltnerStrategy(bt.Strategy):
    params = (
        ("ema_period", 40),
        ("atr_period", 20),
        ("atr_mult", 2.0),
    )

    def __init__(self):
        self.ema_mid = bt.indicators.EMA(self.data.close, period=self.params.ema_period)
        self.atr = bt.indicators.ATR(self.data, period=self.params.atr_period)
        self.upper = self.ema_mid + self.params.atr_mult * self.atr
        self.lower = self.ema_mid - self.params.atr_mult * self.atr

    def next(self):
        if not self.position:
            if self.data.close[0] > self.upper[0]:
                self.buy()
            elif self.data.close[0] < self.lower[0]:
                self.sell()
        elif self.position.size > 0:
            if self.data.close[0] < self.ema_mid[0]:
                self.close()
        elif self.position.size < 0:
            if self.data.close[0] > self.ema_mid[0]:
                self.close()
