import unittest
from decimal import Decimal
from strategy.mean_reversion import MeanReversion
from strategy.futures import simulate


class ExtensionsTest(unittest.TestCase):
    def test_mean_reversion_warmup_and_entry_exit(self):
        s = MeanReversion(window=3, entry_z='1', exit_z='0.2')
        self.assertIsNone(s.update(100))
        self.assertIsNone(s.update(100))
        self.assertEqual(s.update(90), Decimal('0.05'))
        self.assertEqual(s.update(110), Decimal(0))

    def test_mean_reversion_constant_prices(self):
        s = MeanReversion(window=3)
        for x in (100, 100):
            self.assertIsNone(s.update(x))
        self.assertEqual(s.update(100), Decimal(0))

    def test_futures_mark_to_market_no_lookahead(self):
        data = [(f'2026-01-{i:02d}', Decimal(x)) for i, x in enumerate(
            [100, 101, 102, 103, 104, 105, 106], 1)]
        result = simulate(data, fast=1, slow=2, max_contracts=1, multiplier=1,
                          initial_cash=100, initial_margin=10, maintenance_margin=5,
                          fee_per_contract=0)
        self.assertEqual(result['fills'][0]['date'], '2026-01-03')
        self.assertEqual(result['equity_curve'][2]['variation_margin'], '0')
        self.assertEqual(result['ending_equity'], '104')

    def test_futures_margin_forced_liquidation(self):
        data = [(f'2026-01-{i:02d}', Decimal(x)) for i, x in enumerate(
            [100, 110, 120, 10, 10], 1)]
        result = simulate(data, fast=1, slow=2, max_contracts=1, multiplier=1,
                          initial_cash=100, initial_margin=60, maintenance_margin=50,
                          fee_per_contract=0)
        self.assertTrue(any(x['forced'] for x in result['fills']))


if __name__ == '__main__':
    unittest.main()
