#include "order_book.hpp"
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <vector>
using namespace trading;
int main() {
  constexpr int warmup = 10000, count = 100000;
  OrderBook book;
  std::vector<std::int64_t> samples;
  samples.reserve(count);
  for (int i = -warmup; i < count; ++i) {
    const auto id = static_cast<OrderId>(i + warmup + 1);
    const auto start = std::chrono::steady_clock::now();
    book.submit(id, Side::Buy, 10000 - (i % 100 + 100) % 100, 1);
    book.cancel(id);
    const auto end = std::chrono::steady_clock::now();
    if (i >= 0) samples.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(end-start).count());
  }
  std::sort(samples.begin(), samples.end());
  auto percentile = [&](double p) { return samples[static_cast<std::size_t>((samples.size()-1)*p)]; };
  std::cout << "workload=single-thread add+cancel; samples=" << samples.size()
            << "; unit=ns; p50=" << percentile(.5) << "; p99=" << percentile(.99)
            << "; p99.9=" << percentile(.999) << '\n';
  std::cout << "This is an isolated microbenchmark, not end-to-end trading latency.\n";
}
