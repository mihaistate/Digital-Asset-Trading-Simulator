# Reading and demonstrating the project

Start with the Go engine, then the Python strategy. Treat understanding and independent changes as part of completing the portfolio project.

## Architecture

```mermaid
flowchart TD
    Feed[Demo, replay or Coinbase feed] --> Book[Go local order book]
    Book --> OMS[Go order and execution engine]
    Python[Python strategy] -->|HTTP order requests| OMS
    Book -->|HTTP observations| Python
    OMS --> Portfolio[Cash, inventory and risk]
    Portfolio --> UI[Browser dashboard via SSE]
```

The application is one Go process plus an optional Python process. There is no Kafka, Kubernetes or database dependency. Keeping account changes within one mutex makes order acceptance, reservations and fills atomic; the HTTP server and feed run concurrently without independently modifying the account.

## Read in this order

1. `internal/engine/decimal.go`: decimal parsing, integer units and conservative rounding.
2. `internal/engine/engine.go`: Request, Order, Fill and Portfolio types; then Submit → reserve → match → State.
3. `internal/feed/feed.go`: snapshot/update adapter, reconnect, synthetic feed and CSV replay.
4. `internal/httpapi/api.go`: API validation, idempotency conflict handling and SSE.
5. `python/strategy/signals.py`: the strategy is a small pure state machine.
6. `python/strategy/runner.py`: sampling, target-to-order conversion and idempotent retries.
7. `python/strategy/backtest.py`: why execution uses the following observation.
8. Tests: change a fee or price, predict the result, then run the test.

## Five-minute demo

1. Start the Go demo and open the dashboard. Explain bids, asks, spread, and why buying uses asks.
2. Buy 0.01 BTC. Show the fill price, fee, cash deduction, BTC balance and unrealized P&L.
3. Place a low buy limit, show reserved cash, then cancel it and show the released reservation.
4. Try a sell larger than holdings. Explain why the risk rejection is recorded without changing the account.
5. Start Python with `--fast 2 --slow 6 --threshold-bps 0`. Watch orders labelled python-sma. Explain target inventory rather than an unconditional buy every tick.
6. Enable halt. Open orders cancel and the Python runner pauses. Resume only when desired.
7. Show a backtest JSON, explicitly distinguish synthetic data from recorded public observations, and discuss fees and model limitations.

## Questions you should be able to answer

- Order book versus OMS: the first describes external liquidity; the second tracks this account's requests and states.
- Execution versus strategy: Python decides a desired position; Go decides whether/how a request can execute.
- Why a mutex rather than many account workers? One serialized account makes consistency easy to test. A single-owner command loop is an alternative; distributed accounts would need different ownership and persistence decisions.
- Why reserve balances? Multiple open orders must not promise the same cash or BTC.
- Why integer cents/satoshis and decimal strings? Prevent binary floating-point accounting errors; define rounding deliberately.
- Why isn't a limit order filled simply because a market trade occurs at its price? We lack order-level queue information and cannot assume queue priority.
- Why does a stale feed block fills? An old quote is not reliable execution evidence.
- How do retries avoid duplicate orders? Client ID + identical payload returns the existing lifecycle record.
- Why are price maps sorted repeatedly? Simplicity at this scale. Explain O(n log n) and how an ordered index could change the cost without claiming performance measurements.
- What would production require? Durable orders/fills, account isolation, authentication, reconciliation, stronger feed integrity, load tests, monitoring and recovery. These are extensions, not features claimed by this implementation.

## Candidate positioning

For an Elwood application, emphasize OMS states, market connectivity, risk reservations and Go concurrency/testing. For a Python-oriented application, emphasize the separately runnable strategy, Decimal accounting, recorded datasets, next-observation backtesting and tests. Both descriptions should accurately describe the same project.

The linked IMC Graduate Software Engineer (2026) listing explicitly requires C++ or Java, with Python preferred, and advertises Java/C++ interview language choice. Its published 2026 start dates also warrant checking the current intake. This project is relevant domain evidence; it does not substitute for those language or eligibility requirements.
