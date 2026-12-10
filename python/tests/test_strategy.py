import csv
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from strategy.signals import MovingAverage
from strategy.runner import make_order, Client
from strategy.backtest import run, load_rows
from unittest.mock import patch
from urllib.error import URLError


def row(index, bid='99', ask='101', size='1'):
    return {'timestamp': f'2026-01-01T00:00:{index:02d}Z',
            'bid': Decimal(bid), 'ask': Decimal(ask),
            'bid_size': Decimal(size), 'ask_size': Decimal(size)}


class TestStrategy(unittest.TestCase):
    def test_warmup_and_direction(self):
        sma = MovingAverage(2, 3, 0)
        self.assertIsNone(sma.update('100'))
        self.assertIsNone(sma.update('101'))
        self.assertEqual(sma.update('102'), Decimal('.05'))
        self.assertEqual(sma.update('95'), Decimal(0))

    def test_hysteresis(self):
        sma = MovingAverage(1, 2, 100)
        sma.update('100')
        self.assertEqual(sma.update('110'), Decimal('.05'))
        self.assertEqual(sma.update('110'), Decimal('.05'))
        self.assertEqual(sma.update('90'), Decimal(0))

    def test_invalid_parameters(self):
        for fast, slow in [(0, 2), (2, 2), (3, 2)]:
            with self.assertRaises(ValueError):
                MovingAverage(fast, slow)
        with self.assertRaises(ValueError):
            MovingAverage(target='1')
        with self.assertRaises(ValueError):
            MovingAverage().update('NaN')

    def test_target_order(self):
        state = {'portfolio': {'position': '0.03000000'}}
        self.assertEqual(make_order(state, Decimal('.05'), 'id')['quantity'], '0.02000000')
        self.assertEqual(make_order(state, Decimal(0), 'id')['side'], 'sell')
        self.assertIsNone(make_order(state, Decimal('.03'), 'id'))

    def test_no_same_observation_execution(self):
        class Signal:
            def update(self, mid):
                return Decimal('.05')
        result = run([row(0), row(1, '199', '201')], Signal(), fee_bps=Decimal(0))
        self.assertEqual(result['fills'][0]['timestamp'], row(1)['timestamp'])
        self.assertEqual(result['fills'][0]['price'], '201')
        self.assertEqual(result['cash'], '99989.95')
        self.assertEqual(result['ending_equity'], '99999.90')

    def test_fees_basis_and_accounting(self):
        class Signal:
            def __init__(self):
                self.calls = 0
            def update(self, mid):
                self.calls += 1
                return Decimal('.05') if self.calls == 1 else Decimal(0)
        result = run([row(0), row(1), row(2, '109', '111')], Signal())
        self.assertEqual(result['position'], '0E-8')
        self.assertEqual(result['realized_pnl'], '0.38')
        self.assertEqual(result['fees'], '0.02')
        self.assertEqual(Decimal(result['ending_equity']) - Decimal(result['initial_cash']), Decimal(result['realized_pnl']))

    def test_partial_volume_and_no_negative_cash(self):
        class Signal:
            def update(self, mid):
                return Decimal('.05')
        result = run([row(0, size='.01'), row(1, size='.01'), row(2, size='.01')], Signal())
        self.assertEqual(Decimal(result['position']), Decimal('.02'))
        poor = run([row(0), row(1)], Signal(), initial_cash=Decimal(1))
        self.assertEqual(poor['fill_count'], 0)
        self.assertEqual(poor['cash'], '1')

    def test_csv_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.csv'
            path.write_text('timestamp,bid,ask,bid_size,ask_size\n2026-01-01T00:00:00Z,99,101,1,1\n2026-01-01T00:00:01Z,99,101,1,1\n')
            self.assertEqual(len(load_rows(path)), 2)
            path.write_text(path.read_text().replace('00:00:01Z', '00:00:00Z'))
            with self.assertRaises(ValueError):
                load_rows(path)

    def test_retries_reuse_exact_client_id(self):
        client = Client('http://localhost:8080')
        class Response:
            def __enter__(self):
                import io
                return io.BytesIO(b'{"status":"FILLED"}')
            def __exit__(self, *args):
                pass
        requests = []
        def open_request(request, timeout):
            requests.append(request.data)
            if len(requests) == 1:
                raise URLError('timeout')
            return Response()
        with patch.object(client.opener, 'open', open_request), patch('time.sleep'):
            client.request('/api/orders', {'client_order_id': 'same'})
        self.assertEqual(requests[0], requests[1])


if __name__ == '__main__':
    unittest.main()
