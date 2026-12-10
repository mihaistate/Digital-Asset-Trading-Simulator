"""Generate repeatable synthetic observations, not historical exchange data."""
import argparse
import csv
import math
from datetime import datetime, timezone, timedelta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='sample.csv')
    parser.add_argument('--rows', type=int, default=600)
    args = parser.parse_args()
    if args.rows < 2:
        parser.error('need at least two rows')
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with open(args.output, 'w', newline='') as output:
        writer = csv.writer(output)
        writer.writerow(['timestamp', 'bid', 'ask', 'bid_size', 'ask_size'])
        for index in range(args.rows):
            mid = 60000 + 180 * math.sin(index / 12) + 30 * math.sin(index / 3)
            stamp = (start + timedelta(seconds=index)).isoformat().replace('+00:00', 'Z')
            writer.writerow([stamp, f'{mid - 1:.2f}', f'{mid + 1:.2f}', '0.04000000', '0.04000000'])


if __name__ == '__main__':
    main()
