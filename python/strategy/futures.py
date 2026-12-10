"""Commodity futures backtest with daily variation margin.

One synthetic contract; integer contracts, USD quote, fixed contract multiplier.
No exchange connectivity, calendar spreads, expiry rolls, delivery or slippage.
"""
import argparse
import csv
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def load_settlements(path):
    data = []
    previous = None
    with open(path, newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ['date', 'settlement']:
            raise ValueError('expected date,settlement')
        for row in reader:
            day = datetime.strptime(row['date'], '%Y-%m-%d').date()
            price = Decimal(row['settlement'])
            if not price.is_finite() or price <= 0 or (previous is not None and day <= previous):
                raise ValueError('invalid date or settlement')
            data.append((day.isoformat(), price))
            previous = day
    if len(data) < 3:
        raise ValueError('at least three daily settlements required')
    return data


def simulate(data, *, initial_cash=Decimal('50000'), multiplier=Decimal('1000'),
             initial_margin=Decimal('6000'), maintenance_margin=Decimal('4500'),
             fee_per_contract=Decimal('2'), fast=3, slow=7, max_contracts=2):
    """Moving-average momentum, signal at day t, trade at t+1 settlement.

    Each day's P&L is settled in cash at that day's settlement. Trade occurs
    after marking the prior position to market, and does not earn same-day P&L.
    Insufficient maintenance margin triggers liquidation at that settlement.
    """
    initial_cash, multiplier, initial_margin, maintenance_margin, fee_per_contract = map(
        Decimal, (initial_cash, multiplier, initial_margin, maintenance_margin, fee_per_contract))
    if not (initial_cash > 0 and multiplier > 0 and initial_margin > 0 and
            0 < maintenance_margin <= initial_margin and fee_per_contract >= 0 and
            1 <= fast < slow and max_contracts >= 1):
        raise ValueError('invalid simulation parameters')
    cash = initial_cash
    position = 0
    target = 0
    previous_price = None
    total_fees = Decimal(0)
    fills, curve = [], []
    for i, (date, price) in enumerate(data):
        variation = Decimal(0) if previous_price is None else Decimal(position) * multiplier * (price - previous_price)
        cash += variation
        # Force close on maintenance margin breach; no borrowing or replenishment.
        forced = position != 0 and cash < abs(position) * maintenance_margin
        desired = 0 if forced else target
        if desired != position:
            change = desired - position
            fee = abs(change) * fee_per_contract
            if desired == 0 or cash - fee >= abs(desired) * initial_margin:
                cash -= fee
                total_fees += fee
                fills.append({'date': date, 'change': change, 'position': desired,
                              'settlement': str(price), 'fee': str(fee), 'forced': forced})
                position = desired
        if forced and position != 0:
            raise RuntimeError('unable to liquidate breached position')
        curve.append({'date': date, 'cash_equity': str(cash), 'position': position,
                      'variation_margin': str(variation)})
        if i + 1 >= slow:
            fast_avg = sum((p for _, p in data[i-fast+1:i+1]), Decimal(0)) / fast
            slow_avg = sum((p for _, p in data[i-slow+1:i+1]), Decimal(0)) / slow
            target = max_contracts if fast_avg > slow_avg else (-max_contracts if fast_avg < slow_avg else 0)
        previous_price = price
    return {'instrument': 'synthetic crude-oil-like futures (not exchange contract)',
            'initial_cash': str(initial_cash), 'ending_equity': str(cash),
            'net_pnl': str(cash-initial_cash), 'total_fees': str(total_fees),
            'final_position': position, 'multiplier': str(multiplier),
            'initial_margin_per_contract': str(initial_margin),
            'maintenance_margin_per_contract': str(maintenance_margin),
            'fills': fills, 'equity_curve': curve,
            'assumptions': 'daily settlement, next-day execution, no bid/ask spread, no slippage, no expiry or delivery'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv')
    parser.add_argument('--output', default='futures-backtest.json')
    parser.add_argument('--fast', type=int, default=3)
    parser.add_argument('--slow', type=int, default=7)
    parser.add_argument('--max-contracts', type=int, default=2)
    args = parser.parse_args()
    result = simulate(load_settlements(args.csv), fast=args.fast, slow=args.slow, max_contracts=args.max_contracts)
    Path(args.output).write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('fills','equity_curve')}, indent=2))

if __name__ == '__main__':
    main()
