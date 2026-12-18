# Digital Asset Trading Simulator

A complete paper-trading application with a Go execution backend and a Python algorithm package. One BTC-USD spot account connects market data, a local order book, order management, simulated fills, portfolio accounting and risk limits. A browser dashboard shows the whole flow.


## FastAPI strategy service

The Python component exposes a strategy evaluation, spot backtesting and a Go-engine gateway using FastAPI, Pydantic and HTTPX. Run `python3 -m pip install -r python/requirements-dev.txt` in a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r python/requirements-dev.txt

python -m uvicorn strategy.api.main:app --app-dir python --port 8000
```

Open **http://127.0.0.1:8000/docs**. The Go dashboard is on port 8080. To compute live runner signals through FastAPI, use `PYTHONPATH=python python -m strategy.runner --signal-url http://127.0.0.1:8000` after starting both servers. 


## Run the demo

Requires Go 1.24+ and Python 3.11+. From this directory:

```bash
go run ./cmd/server
```

Open **http://127.0.0.1:8080**. The feed starts automatically, with $100,000 paper cash and no BTC. No exchange account or credentials are needed. Submit a 0.01 BTC market buy, place a limit order, cancel it, and try the halt/resume controls.

In another terminal, from the same directory:

```bash
PYTHONPATH=python python3 -m strategy.runner
```

The Python algorithm collects 20 distinct sampled observations before making trading decisions, buys toward a 0.05 BTC target when the fast moving average is above the slow one, and sells toward zero when it is below. A 0.02% tolerance band helps prevent frequent changes in trading directions. Both the strategy and dashboard use the same paper account. Run the strategy on its own session if you want independent results. Stopping Python process does not automatically close existing positions.

Windows PowerShell:

```powershell
go run ./cmd/server
# In a second terminal:
$env:PYTHONPATH="python"
python -m strategy.runner
```

The FastAPI service requires the dependencies in `python/requirements.txt`; test dependencies are in `python/requirements-dev.txt`. Installing `python/` as a package is optional (`python -m pip install -e ./python`); then PYTHONPATH is unnecessary.

## Docker

```bash
docker compose up --build
# Or include the Python strategy:
docker compose --profile algo up --build
```

The dashboard remains at http://127.0.0.1:8080. Both containers run as unprivileged users. Docker builds were not executed in the implementation environment.

## Live public market data

```bash
FEED_MODE=coinbase go run ./cmd/server
```

The gateway uses Coinbase Exchange's public `level2_batch` WebSocket channel for BTC-USD and a heartbeat subscription. It loads a full snapshot before accepting updates, which are absolute sizes, with zero deleting a price level. It discards execution readiness on disconnect or invalid/crossed books, reconnects with bounded exponential backoff, and waits for a fresh snapshot. Coinbase's documented protocol has no sequence field on these messages; the API's `sequence` is a local revision counter, not an exchange gap-detection guarantee.

Only public market-data messages are sent to Coinbase. All orders are simulated locally; there is no broker adapter, exchange order endpoint, API-key input or real-money trading path. Network access to Coinbase was not verified here; the adapter and subscription were tested with a local mock WebSocket server. Exchange availability can vary by environment.

## Offline research and replay

```bash
PYTHONPATH=python python3 -m strategy.sample --output sample.csv
PYTHONPATH=python python3 -m strategy.backtest sample.csv --output backtest.json
# Record observations from a running demo or public feed:
PYTHONPATH=python python3 -m strategy.record --output recorded.csv --rows 600
# Replay any valid CSV through the Go engine:
FEED_MODE=replay REPLAY_FILE=sample.csv go run ./cmd/server
```

CSV schema: `timestamp,bid,ask,bid_size,ask_size`. Prices have at most two nonzero decimal places; quantities have at most eight. The recorder samples the exchange's visible top level, not simulated remaining liquidity. The sample generator is explicitly synthetic, not a historical price dataset.

The standalone Python backtester uses the same signal code as the live runner. A signal computed from observation t executes at the bid/ask of observation t+1, subject to displayed top-level quantity, cash, a $10,000 fill-notional limit and a 0.5 BTC position cap. It reports fees, cash, position, realized/unrealized P&L, return, drawdown, fills and an equity curve. It does not annualize returns or claim statistical significance. It marks remaining inventory at the final bid rather than forcibly liquidating it.

The backtester is a deliberately simpler top-of-book model, not a bit-for-bit port of Go's multi-level execution model. Its observations can be sampled at a different frequency from the paper runner. Compare results only when data, parameters, sampling and execution assumptions match. `docs/sample-backtest.json` illustrates the synthetic example; its performance is not evidence of a profitable strategy.

## Implemented behaviour

| Area | Behaviour |
| --- | --- |
| Market data | Synthetic feed, CSV replay, public Coinbase snapshot/updates and reconnect |
| Book | Sorted bid/ask depth, spread, midpoint, visible and simulated-available quantity |
| Orders | Market IOC and limit GTC; fills across levels; partial fills; cancellation |
| Order lifecycle | OPEN → PARTIALLY_FILLED → FILLED, or CANCELLED; REJECTED for risk failures |
| Idempotency | Repeated client ID + identical request returns the existing order; different payload returns 409 |
| Portfolio | USD cash, BTC inventory, reserved balances, average-cost basis, realized/unrealized P&L and fees |
| Risk | Cash/inventory reservations, no shorts, pending-buy position cap, notional limit, max open count, market-price collar, stale-data gate and kill switch |
| Algorithms | Python moving-average target strategy, configurable windows, target and threshold |
| Dashboard | Server-sent state updates, order entry/cancellation, account, fills, events and price trace |
| Quality | Go unit/API/WebSocket tests, race detector, Python unit tests, integration script and CI workflow |

### Execution and accounting assumptions

- Go represents USD prices and cash in integer cents and BTC quantities in integer satoshis. API financial values are decimal strings. `math/big` provides wide intermediates for multiplication; monetary values are never computed using binary floats. Float use in the synthetic generator and dashboard is for generating/displaying prices only.
- Fees are 10 bps per fill, rounded up to a cent. Buy notional rounds up; sell notional rounds down. Average-cost allocation on partial sales rounds down, with the remaining basis allocated on final sale. Equity is cash plus inventory marked at the best visible bid, before prospective liquidation fees. Therefore `equity - initial_cash = realized_pnl + unrealized_pnl`.
- Market orders have a 1% collar around the current best opposing quote. Unfilled market remainder cancels immediately. A partially filled market order can finish as CANCELLED with nonzero `filled_quantity`.
- Default risk: $10,000 per order, 0.5 BTC including pending buys, 20 open orders, and stale after five seconds without a valid book change/snapshot. Market buy reservation uses the worst allowed price including fees; it can reject an order whose best-quote notional alone appears affordable.
- Limit orders fill only when marketable against the external book; there is no assumed fill merely because a trade touched a resting order's price. On feed updates, more aggressive simulated limit prices get priority, then arrival order at equal price. Incoming marketable orders execute immediately on arrival.
- Visible exchange depth is separate from simulated consumed depth. Multiple orders cannot reuse the same available displayed quantity until that price level is refreshed by an absolute venue update (or a full snapshot). Refreshes optimistically replenish simulated liquidity; real queue priority, market impact, hidden liquidity, network latency and adverse selection are not modelled.
- Once a feed goes stale/disconnects, open orders remain reserved but do not execute until synchronization returns. Halt cancels all open orders and rejects new ones until resumed.
- `connected`, `ready` and `stale` are separate states. A connected feed can be stale. Stale account marks are the last valid bid, not a fresh valuation.
- State is in memory and resets on restart. There is one shared account, no authentication/user isolation beyond an optional mutation token, and no durable event-sourcing claim. The API retains the latest 100 orders/fills in state views and 200 events. Session storage is bounded at 10,000 accepted/rejected order records and 100,000 fills; capacity failures are explicit.
- Maps plus sorted price slices keep the implementation readable. Sorted views cost O(n log n); this is an educational simulator, not a benchmarked high-frequency execution platform.

## API

See [docs/API.md](docs/API.md). The Go binary embeds the dashboard, so it can run from any working directory. No frontend build step is needed.

Environment variables (shell-exported; `.env` is not automatically read outside Compose):

| Variable | Default | Meaning |
| --- | --- | --- |
| HTTP_ADDR | 127.0.0.1:8080 | Go listen address |
| FEED_MODE | demo | demo, coinbase or replay |
| REPLAY_FILE | none | Required CSV path in replay mode |
| API_TOKEN | empty | Optional bearer token for order/cancel/halt requests |
| ENGINE_URL | http://127.0.0.1:8080 | Python runner's engine URL |

If API_TOKEN is configured, enter the same value in the dashboard and export it for the strategy. Read endpoints remain public; this is a local demo, not an internet-facing multiuser service. Compose publishes only to localhost. Cross-origin browser mutations are rejected.

## Verification

```bash
go test -race ./...
go vet ./...
PYTHONPATH=python python3 -m unittest discover -s python/tests -v
python3 scripts/smoke.py
```

The smoke script builds the Go server, runs it on a temporary local port, executes the real Python strategy, checks for generated orders/fills, and shuts everything down. [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) explains the code and interview discussion points. [docs/VALIDATION.md](docs/VALIDATION.md) records the checks actually run.

## Source references

- [Coinbase Exchange WebSocket channel specification](https://docs.cdp.coinbase.com/exchange/websocket-feed/channels): snapshot, absolute updates and unauthenticated level2_batch.
- [Go data-race detector](https://go.dev/doc/articles/race_detector).
- [Python decimal arithmetic](https://docs.python.org/3/library/decimal.html).

The project is an educational implementation, not affiliated with Coinbase, Elwood or IMC.

## Experimental C++ order-book module

See [cpp/README.md](cpp/README.md). This is a standalone research implementation and benchmark; it is **not integrated** into the Go engine or Python strategy.

## Additional research modules (November 2026)

The following experimental additions are separate from the live Go execution engine:

**C++ differential testing and performance comparison**

```sh
make -C cpp test
make -C cpp compare_benchmark
./cpp/compare_benchmark 3000 42
```

The benchmark compares the indexed order book with a deliberately straightforward
linear-scan reference implementation using the same seeded add/cancel workload.
Its synthetic workload uses non-crossing prices, so this is **not** a benchmark
of matching throughput or real exchange latency. CSV output contains operations
per second and p50/p99/p99.9 nanosecond measurements. Compare across machines
only with controlled CPU/compilation conditions and repeated runs.

**Synthetic commodity futures backtest**

```sh
PYTHONPATH=python python -m strategy.futures examples/synthetic_futures.csv --output futures-result.json
```

Uses a synthetic crude-oil-like price series, daily variation margin, contract
multiplier, initial/maintenance margin, a momentum signal, next-day settlement
execution and per-contract fees. It does not model exchange contract expiry,
rollover, delivery, intraday margin, bid/ask spreads, market impact or slippage.
No claims of strategy profitability should be drawn from the sample data.

**Additional spot strategy: z-score mean reversion**

```sh
PYTHONPATH=python python -m strategy.mean_reversion_backtest path/to/top_of_book.csv --output mean-reversion-result.json
```

Requires the existing spot backtest CSV columns:
`timestamp,bid,ask,bid_size,ask_size`. Uses the same next-observation execution
and fee/accounting assumptions as the original moving-average backtester.

**Tests:** `PYTHONPATH=python python -m unittest discover -s python/tests -v`.
