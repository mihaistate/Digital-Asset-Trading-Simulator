#include "order_book.hpp"
#include <cassert>
#include <iostream>
#include <stdexcept>
using namespace trading;
int main() {
  OrderBook b;
  assert(!b.best_bid() && !b.best_ask());
  b.submit(1, Side::Sell, 101, 5);
  b.submit(2, Side::Sell, 101, 7);
  b.submit(3, Side::Sell, 102, 9);
  auto r = b.submit(4, Side::Buy, 102, 15);
  assert(r.filled == 15 && r.remaining == 0 && r.trades.size() == 3);
  assert(r.trades[0].maker == 1 && r.trades[0].quantity == 5);
  assert(r.trades[1].maker == 2 && r.trades[1].quantity == 7);
  assert(r.trades[2].maker == 3 && r.trades[2].quantity == 3);
  assert(b.best_ask()->price == 102 && b.best_ask()->quantity == 6);
  assert(!b.cancel(1) && b.cancel(3) && !b.best_ask());
  b.submit(5, Side::Buy, 100, 8);
  auto partial = b.submit(6, Side::Sell, 100, 10);
  assert(partial.filled == 8 && partial.remaining == 2);
  assert(b.best_ask()->quantity == 2 && !b.best_bid());
  auto ioc = b.submit(7, Side::Buy, 0, 5, true);
  assert(ioc.filled == 2 && ioc.remaining == 3 && !b.best_ask());
  assert(!b.cancel(7));
  b.submit(8, Side::Buy, 99, 1);
  bool duplicate = false;
  try { b.submit(8, Side::Buy, 99, 1); } catch (const std::invalid_argument&) { duplicate = true; }
  assert(duplicate);
  assert(b.cancel(8));
  std::cout << "C++ order book tests passed\n";
}
