"""Pure moving-average strategy shared by paper runner and backtester."""
from collections import deque
from decimal import Decimal


class MovingAverage:
    def __init__(self, fast=5, slow=20, threshold_bps=2, target='0.05'):
        if not 1 <= fast < slow <= 10000:
            raise ValueError('require 1 <= fast < slow <= 10000')
        self.threshold = Decimal(str(threshold_bps)) / Decimal(10000)
        self.target = Decimal(str(target))
        if not 0 <= self.threshold < 1 or not 0 < self.target <= Decimal('0.5'):
            raise ValueError('invalid threshold or target')
        self.fast = fast
        self.slow = slow
        self.prices = deque(maxlen=slow)
        self.regime = Decimal(0)

    def update(self, mid):
        mid = Decimal(str(mid))
        if not mid.is_finite() or mid <= 0:
            raise ValueError('mid must be finite and positive')
        self.prices.append(mid)
        if len(self.prices) < self.slow:
            return None
        prices = list(self.prices)
        fast_sum = Decimal(0)
        for price in prices[-self.fast:]:
            fast_sum += price
        fast_average = fast_sum / self.fast
        slow_average = sum(prices, Decimal(0)) / self.slow
        if fast_average > slow_average * (1 + self.threshold):
            self.regime = self.target
        elif fast_average < slow_average * (1 - self.threshold):
            self.regime = Decimal(0)
        return self.regime
