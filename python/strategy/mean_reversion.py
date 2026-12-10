"""Long-only z-score mean reversion; compatible with existing spot backtester.

Targets are BTC units, not portfolio percentages. No lookahead: the backtester
executes the target on the *next* observation.
"""
from collections import deque
from decimal import Decimal


class MeanReversion:
    def __init__(self, window=20, entry_z='1.5', exit_z='0.3', target='0.05'):
        if not 3 <= window <= 10000:
            raise ValueError('window must be 3..10000')
        self.window = window
        self.entry = Decimal(str(entry_z))
        self.exit = Decimal(str(exit_z))
        self.target = Decimal(str(target))
        if not (self.entry > self.exit >= 0 and 0 < self.target <= Decimal('0.5')):
            raise ValueError('invalid z thresholds or target')
        self.prices = deque(maxlen=window)
        self.position = Decimal(0)

    def update(self, mid):
        mid = Decimal(str(mid))
        if not mid.is_finite() or mid <= 0:
            raise ValueError('invalid price')
        self.prices.append(mid)
        if len(self.prices) < self.window:
            return None
        mean = sum(self.prices, Decimal(0)) / self.window
        variance = sum(((x-mean)**2 for x in self.prices), Decimal(0)) / self.window
        if not variance:
            return self.position
        z = (mid-mean) / variance.sqrt()
        if self.position == 0 and z <= -self.entry:
            self.position = self.target
        elif self.position > 0 and z >= -self.exit:
            self.position = Decimal(0)
        return self.position
