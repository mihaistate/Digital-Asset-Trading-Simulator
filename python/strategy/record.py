"""Record top-of-book observations from the Go API for offline experiments."""
import argparse
import csv
import time
from .runner import Client


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8080')
    parser.add_argument('--output', default='recorded.csv')
    parser.add_argument('--rows', type=int, default=600)
    parser.add_argument('--interval', type=float, default=1)
    args = parser.parse_args()
    if args.rows <= 0 or args.interval <= 0:
        parser.error('rows and interval must be positive')
    client = Client(args.url)
    previous = None
    count = 0
    with open(args.output, 'w', newline='') as output:
        writer = csv.writer(output)
        writer.writerow(['timestamp', 'bid', 'ask', 'bid_size', 'ask_size'])
        while count < args.rows:
            state = client.request('/api/state')
            stamp = state['updated_at']
            if not state['stale'] and state['bids'] and state['asks'] and stamp != previous:
                bid, ask = state['bids'][0], state['asks'][0]
                writer.writerow([stamp, bid['price'], ask['price'], bid['quantity'], ask['quantity']])
                output.flush()
                previous = stamp
                count += 1
            time.sleep(args.interval)


if __name__ == '__main__':
    main()
