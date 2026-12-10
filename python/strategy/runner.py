"""Run a Python algorithm against the Go paper engine, never an exchange."""
import argparse
import json
import logging
import os
import time
import urllib.error
import urllib.request
import uuid
from decimal import Decimal, ROUND_DOWN
from .signals import MovingAverage

log = logging.getLogger('strategy')


class Client:
    def __init__(self, base, token=''):
        self.base = base.rstrip('/')
        self.token = token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(self, path, body=None):
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        raw = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=raw, headers=headers)
        for attempt in range(3):
            try:
                with self.opener.open(request, timeout=3) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                if error.code < 500:
                    raise RuntimeError(error.read().decode()) from error
                if attempt == 2:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == 2:
                    raise
            time.sleep(0.2 * (attempt + 1))
        raise RuntimeError('request failed')


def make_order(state, target, client_id):
    position = Decimal(state['portfolio']['position'])
    difference = target - position
    quantity = abs(difference).quantize(Decimal('0.00000001'), rounding=ROUND_DOWN)
    if quantity < Decimal('0.00000001'):
        return None
    return {'client_order_id': client_id, 'product': 'BTC-USD',
            'side': 'buy' if difference > 0 else 'sell', 'type': 'market',
            'quantity': str(quantity), 'source': 'python-sma'}


def run(args):
    strategy = MovingAverage(args.fast, args.slow, args.threshold_bps, args.target)
    client = Client(args.url, os.getenv('API_TOKEN', ''))
    last_time = None
    count = 0
    while args.steps == 0 or count < args.steps:
        try:
            state = client.request('/api/state')
            if state['stale'] or state['halted'] or not state['ready']:
                log.info('paused: feed unavailable, stale or trading halted')
                strategy = MovingAverage(args.fast, args.slow, args.threshold_bps, args.target)
                last_time = None
            elif state['updated_at'] != last_time:
                last_time = state['updated_at']
                count += 1
                target = strategy.update(state['mid'])
                if target is not None:
                    order = make_order(state, target, 'sma-' + uuid.uuid4().hex)
                    if order:
                        response = client.request('/api/orders', order)
                        log.info('%s %s BTC -> %s (%s)', order['side'], order['quantity'], response['status'], response.get('reason', ''))
            time.sleep(args.interval)
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            log.warning('strategy iteration failed: %s', error)
            time.sleep(max(1, args.interval))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default=os.getenv('ENGINE_URL', 'http://127.0.0.1:8080'))
    parser.add_argument('--fast', type=int, default=5)
    parser.add_argument('--slow', type=int, default=20)
    parser.add_argument('--threshold-bps', type=Decimal, default=Decimal(2))
    parser.add_argument('--target', default='0.05')
    parser.add_argument('--interval', type=float, default=0.5)
    parser.add_argument('--steps', type=int, default=0)
    args = parser.parse_args()
    if args.interval <= 0 or args.steps < 0:
        parser.error('interval must be positive; steps cannot be negative')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
    try:
        run(args)
    except KeyboardInterrupt:
        log.info('strategy stopped; holdings remain in the paper engine')


if __name__ == '__main__':
    main()
