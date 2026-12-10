"""Top-of-book historical execution, next-observation fills and explicit fees."""
import argparse
import csv
import json
from datetime import datetime
from decimal import Decimal, ROUND_CEILING, ROUND_DOWN
from pathlib import Path
from .signals import MovingAverage

CENT = Decimal('0.01')
SATOSHI = Decimal('0.00000001')


def cash_round(value, up=False):
    return value.quantize(CENT, rounding=ROUND_CEILING if up else ROUND_DOWN)


def load_rows(path):
    rows = []
    previous = None
    with open(path, newline='') as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != ['timestamp', 'bid', 'ask', 'bid_size', 'ask_size']:
            raise ValueError('CSV header must be timestamp,bid,ask,bid_size,ask_size')
        for raw in reader:
            timestamp = datetime.fromisoformat(raw['timestamp'].replace('Z', '+00:00'))
            if timestamp.tzinfo is None or (previous is not None and timestamp <= previous):
                raise ValueError('timestamps must include a zone and strictly increase')
            previous = timestamp
            row = {'timestamp': raw['timestamp']}
            for key in ['bid', 'ask', 'bid_size', 'ask_size']:
                value = Decimal(raw[key])
                precision = CENT if key in ('bid', 'ask') else SATOSHI
                if not value.is_finite() or value <= 0 or value != value.quantize(precision):
                    raise ValueError('invalid price or size precision')
                row[key] = value
            if row['bid'] >= row['ask']:
                raise ValueError('crossed book')
            rows.append(row)
    if len(rows) < 2:
        raise ValueError('at least two observations required')
    return rows


def run(rows, strategy, initial_cash=Decimal('100000'), fee_bps=Decimal(10)):
    if initial_cash <= 0 or not 0 <= fee_bps < 10000:
        raise ValueError('invalid cash or fee rate')
    cash = initial_cash
    position = Decimal(0)
    basis = Decimal(0)
    realized = Decimal(0)
    fees = Decimal(0)
    target = None
    peak = initial_cash
    drawdown = Decimal(0)
    fills = []
    curve = []
    for row in rows:
        # Only a target computed on the previous observation can execute here.
        if target is not None and target != position:
            buy = target > position
            size = min(abs(target - position), row['ask_size' if buy else 'bid_size'])
            size = size.quantize(SATOSHI, rounding=ROUND_DOWN)
            price = row['ask' if buy else 'bid']
            gross = cash_round(size * price, up=buy)
            fee = cash_round(gross * fee_bps / 10000, up=True)
            if size > 0 and gross <= 10000 and (not buy or (gross + fee <= cash and position + size <= Decimal('0.5'))):
                if buy:
                    cash -= gross + fee
                    position += size
                    basis += gross + fee
                else:
                    allocated = basis if size == position else cash_round(basis * size / position)
                    cash += gross - fee
                    position -= size
                    basis -= allocated
                    realized += gross - fee - allocated
                fees += fee
                fills.append({'timestamp': row['timestamp'], 'side': 'buy' if buy else 'sell', 'quantity': str(size), 'price': str(price), 'fee': str(fee)})
        equity = cash + cash_round(position * row['bid'])
        peak = max(peak, equity)
        drawdown = max(drawdown, (peak - equity) / peak)
        curve.append({'timestamp': row['timestamp'], 'equity': str(equity)})
        target = strategy.update((row['bid'] + row['ask']) / 2)
    last = rows[-1]
    equity = cash + cash_round(position * last['bid'])
    return {'initial_cash': str(initial_cash), 'ending_equity': str(equity),
            'cash': str(cash), 'position': str(position), 'realized_pnl': str(realized),
            'unrealized_pnl': str(cash_round(position * last['bid']) - basis),
            'fees': str(fees), 'return_pct': str((equity / initial_cash - 1) * 100),
            'max_drawdown_pct': str(drawdown * 100), 'fill_count': len(fills),
            'fills': fills, 'equity_curve': curve,
            'model': 'next-observation top-of-book; long-only; no queue model; no forced final liquidation'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv')
    parser.add_argument('--output', default='backtest.json')
    parser.add_argument('--fast', type=int, default=5)
    parser.add_argument('--slow', type=int, default=20)
    parser.add_argument('--threshold-bps', type=Decimal, default=Decimal(2))
    parser.add_argument('--target', default='0.05')
    parser.add_argument('--fee-bps', type=Decimal, default=Decimal(10))
    args = parser.parse_args()
    result = run(load_rows(args.csv), MovingAverage(args.fast, args.slow, args.threshold_bps, args.target), fee_bps=args.fee_bps)
    Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    summary = {}
    for key, value in result.items():
        if key not in ('fills', 'equity_curve'):
            summary[key] = value
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
