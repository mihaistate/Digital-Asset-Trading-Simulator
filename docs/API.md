# HTTP interface

Base URL: `http://127.0.0.1:8080`. Responses use JSON except the embedded dashboard and event stream. All financial values in requests/responses are decimal strings, except explicitly named integer-unit fields in `risk`.

| Method | Path | Result |
| --- | --- | --- |
| GET | /healthz | Process liveness, not market-data readiness |
| GET | /api/state | Book, portfolio, recent orders/fills/events and risk settings |
| GET | /api/events | SSE `state` messages every 500 ms; complete latest state, not a durable event replay |
| POST | /api/orders | Validate, risk-check and process an order |
| POST | /api/orders/{id}/cancel | Cancel a live order; terminal orders return unchanged |
| POST | /api/risk/halt | Enable/disable halt; enabling cancels all active orders |

## Submit a market order

```bash
curl -X POST http://127.0.0.1:8080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"client_order_id":"manual-1","product":"BTC-USD","side":"buy","type":"market","quantity":"0.01","source":"manual"}'
```

Market orders must omit limit_price. For limits use `"type":"limit","limit_price":"59000.00"`. A client ID uniquely identifies a request within this session. Its exact request fields, including source and decimal-string spelling, must match on retry; IDs remain reserved even after rejection/cancellation.

Successful processing returns 200 with an order. Risk rejection also returns an order with `status: REJECTED` and a reason, because that rejection is part of the recorded lifecycle. Malformed requests return 400, conflicting client IDs return 409, absent cancellation IDs return 404, and token/origin failures return 401/403. Error shape: `{"error":"message"}`. Request bodies are limited to 8 KiB; unknown fields and trailing JSON values are rejected.

```bash
curl -X POST http://127.0.0.1:8080/api/orders/ord-000001/cancel
curl -X POST http://127.0.0.1:8080/api/risk/halt \
  -H 'Content-Type: application/json' -d '{"enabled":true}'
```

If API_TOKEN is set, add `-H 'Authorization: Bearer YOUR_TOKEN'` to mutation requests. Stop the Python runner before resuming manual-only trading; otherwise it will resume submitting signals after the warmup.

## State fields

`updated_at` changes only on valid market snapshots/updates. Python uses it to avoid counting an order event or duplicate HTTP poll as another price observation. `sequence` is a local engine revision; it is not an exchange sequence number. SSE uses it as a display revision; Last-Event-ID is not replayed.

Each book level includes `price`, venue `quantity`, and simulated `available`. `spread` and `mid` use venue best prices. `portfolio` includes cash, reserved/available cash, position, reserved sell inventory, total remaining cost basis, realized/unrealized P&L, equity and cumulative fees.
