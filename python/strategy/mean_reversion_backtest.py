"""Run the existing spot backtest with a mean-reversion signal."""
import argparse
import json
from decimal import Decimal
from pathlib import Path
from .backtest import load_rows, run
from .mean_reversion import MeanReversion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', help='Existing spot top-of-book CSV format')
    parser.add_argument('--window', type=int, default=20)
    parser.add_argument('--entry-z', default='1.5')
    parser.add_argument('--exit-z', default='0.3')
    parser.add_argument('--target', default='0.05')
    parser.add_argument('--fee-bps', default='10')
    parser.add_argument('--output', default='mean-reversion-backtest.json')
    args = parser.parse_args()
    strategy = MeanReversion(args.window, args.entry_z, args.exit_z, args.target)
    result = run(load_rows(args.csv), strategy, fee_bps=Decimal(args.fee_bps))
    result['strategy'] = 'long-only rolling z-score mean reversion'
    Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('fills','equity_curve')}, indent=2))

if __name__ == '__main__':
    main()
