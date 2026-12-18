# Experimental C++20 limit order book

An **independent research component**, not connected to the existing Go execution engine or browser dashboard. The Go simulator remains the source of truth for portfolio accounting and risk checks.

The C++ implementation supports price-time priority, resting GTC limits, immediate-or-cancel market orders, partial fills, FIFO matching at each price level, and cancellation by order ID. Prices and quantities are positive integer ticks/lots. It deliberately excludes portfolio accounting, risk limits, external market data, persistence, concurrency and exchange connectivity. 

## Build and run

```sh
make -C cpp test
make -C cpp bench
```

The benchmark measures a single-threaded add+cancel pair using `steady_clock`, after warmup. Reported p50/p99/p99.9 timings are machine-dependent and include clock overhead. Use repeated runs, fixed CPU affinity, compiler flags, and multiple workloads for reasonable performance claims.

Potential next work: deterministic event replay shared with Go, property-based invariants, pre-trade risk checks, cross-language correctness comparisons, and richer performance workloads.

## Reference implementation and comparison

`reference_book.hpp` provides an implementation with
identical basic order matching semantics. `test_comparison.cpp` checks fills,
trades, best prices and resting order counts against the indexed book on a
seeded mixed workload.

```sh
make -C cpp test
make -C cpp compare
./cpp/compare_benchmark 3000 42
```

The comparison workload exercises *non-crossing* order additions and
cancellations. It does not benchmark matching under crossing order flow. 