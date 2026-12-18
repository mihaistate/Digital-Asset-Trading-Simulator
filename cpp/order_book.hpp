#pragma once
#include <cstdint>
#include <list>
#include <map>
#include <optional>
#include <stdexcept>
#include <unordered_map>
#include <vector>

namespace trading {
using Integer = std::int64_t; // fixed-point ticks and lots; no floating-point accounting
using OrderId = std::uint64_t;
enum class Side { Buy, Sell };
struct Trade { OrderId maker; OrderId taker; Integer price; Integer quantity; };
struct Result { Integer filled = 0; Integer remaining = 0; std::vector<Trade> trades; };
struct Quote { Integer price; Integer quantity; };
class OrderBook {
  struct Order { OrderId id; Integer quantity; };
  using Queue = std::list<Order>;
  using Bids = std::map<Integer, Queue, std::greater<Integer>>;
  using Asks = std::map<Integer, Queue>;
  Bids bids_;
  Asks asks_;
  struct Location { Side side; Integer price; Queue::iterator order; };
  std::unordered_map<OrderId, Location> locations_;
  template <typename Levels>
  static std::optional<Quote> top(const Levels& levels) {
    if (levels.empty()) return std::nullopt;
    Integer total = 0;
    for (const auto& order : levels.begin()->second) total += order.quantity;
    return Quote{levels.begin()->first, total};
  }
  template <typename Levels>
  void match(Levels& opposite, OrderId taker, Integer limit, bool market,
             Side taker_side, Result& result) {
    while (result.remaining > 0 && !opposite.empty()) {
      auto level = opposite.begin();
      const Integer price = level->first;
      if (!market && ((taker_side == Side::Buy && price > limit) ||
                      (taker_side == Side::Sell && price < limit))) break;
      auto& queue = level->second;
      auto& maker = queue.front();
      const Integer executed = std::min(result.remaining, maker.quantity);
      result.trades.push_back({maker.id, taker, price, executed});
      result.filled += executed;
      result.remaining -= executed;
      maker.quantity -= executed;
      if (maker.quantity == 0) {
        locations_.erase(maker.id);
        queue.pop_front();
        if (queue.empty()) opposite.erase(level);
      }
    }
  }
public:
  // Market orders are IOC. Unfilled limit quantity rests as GTC.
  Result submit(OrderId id, Side side, Integer price, Integer quantity, bool market = false) {
    if (id == 0 || quantity <= 0 || (!market && price <= 0) || locations_.count(id))
      throw std::invalid_argument("invalid or duplicate resting order");
    Result result{0, quantity, {}};
    if (side == Side::Buy) match(asks_, id, price, market, side, result);
    else match(bids_, id, price, market, side, result);
    if (!market && result.remaining > 0) {
      if (side == Side::Buy) {
        auto& queue = bids_[price];
        queue.push_back({id, result.remaining});
        locations_.emplace(id, Location{side, price, std::prev(queue.end())});
      } else {
        auto& queue = asks_[price];
        queue.push_back({id, result.remaining});
        locations_.emplace(id, Location{side, price, std::prev(queue.end())});
      }
    }
    return result;
  }
  bool cancel(OrderId id) {
    auto found = locations_.find(id);
    if (found == locations_.end()) return false;
    const auto loc = found->second;
    if (loc.side == Side::Buy) {
      auto level = bids_.find(loc.price);
      level->second.erase(loc.order);
      if (level->second.empty()) bids_.erase(level);
    } else {
      auto level = asks_.find(loc.price);
      level->second.erase(loc.order);
      if (level->second.empty()) asks_.erase(level);
    }
    locations_.erase(found);
    return true;
  }
  std::optional<Quote> best_bid() const { return top(bids_); }
  std::optional<Quote> best_ask() const { return top(asks_); }
  std::size_t resting_orders() const { return locations_.size(); }
};
} // namespace trading
