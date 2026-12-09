"""RSI overbought/oversold reversal strategy (backtrader).

Long when RSI crosses above oversold threshold, short when RSI crosses below overbought.
Parameters:
    rsi_period: RSI calculation period (default 14)
    oversold: oversold threshold (default 30)
    overbought: overbought threshold (default 70)

vnpy 移植版: strategies/vnpy/rsi_reversal_strategy.py → ~/.vntrader/strategies/
"""
import backtrader as bt


class RSIReversalStrategy(bt.Strategy):
    params = (
        ("rsi_period", 14),
        ("oversold", 30),
        ("overbought", 70),
    )

    def __init__(self):
        self.rsi = bt.indicators.RSI(self.data.close, period=self.params.rsi_period)

    def next(self):
        if self.rsi < self.params.oversold:
            if self.position.size <= 0:
                if self.position.size < 0:
                    self.close()
                self.buy()
        elif self.rsi > self.params.overbought:
            if self.position.size >= 0:
                if self.position.size > 0:
                    self.close()
                self.sell()
