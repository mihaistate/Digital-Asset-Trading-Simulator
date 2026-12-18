#pragma once
#include "order_book.hpp"
#include <algorithm>
#include <vector>
namespace trading {
// Deliberately simple linear-scan baseline, for correctness/performance comparison.
class ReferenceBook {
  struct Order { OrderId id; Side side; Integer price, quantity; std::uint64_t sequence; };
  std::vector<Order> orders_;
  std::uint64_t sequence_ = 0;
public:
  Result submit(OrderId id, Side side, Integer price, Integer quantity, bool market=false) {
    if (!id || quantity <= 0 || (!market && price <= 0) ||
        std::any_of(orders_.begin(), orders_.end(), [&](const auto& o){return o.id==id;}))
      throw std::invalid_argument("invalid or duplicate resting order");
    Result result{0, quantity, {}};
    while (result.remaining > 0) {
      std::size_t best = orders_.size();
      for (std::size_t i=0;i<orders_.size();++i) {
        const auto& o=orders_[i];
        if (o.side == side || (!market && (side==Side::Buy ? o.price>price : o.price<price))) continue;
        if (best==orders_.size() || (side==Side::Buy ? o.price<orders_[best].price : o.price>orders_[best].price) ||
            (o.price==orders_[best].price && o.sequence<orders_[best].sequence)) best=i;
      }
      if (best==orders_.size()) break;
      auto& maker=orders_[best];
      Integer filled=std::min(result.remaining,maker.quantity);
      result.trades.push_back({maker.id,id,maker.price,filled});
      result.filled+=filled; result.remaining-=filled; maker.quantity-=filled;
      if (!maker.quantity) orders_.erase(orders_.begin()+static_cast<std::ptrdiff_t>(best));
    }
    if (!market && result.remaining) orders_.push_back({id,side,price,result.remaining,sequence_++});
    return result;
  }
  bool cancel(OrderId id) {
    auto it=std::find_if(orders_.begin(),orders_.end(),[&](const auto& o){return o.id==id;});
    if (it==orders_.end()) return false;
    orders_.erase(it); return true;
  }
  std::optional<Quote> best_bid() const { return top(Side::Buy); }
  std::optional<Quote> best_ask() const { return top(Side::Sell); }
  std::size_t resting_orders() const {return orders_.size();}
private:
  std::optional<Quote> top(Side side) const {
    std::optional<Quote> q;
    for (const auto& o:orders_) if(o.side==side) {
      if (!q || (side==Side::Buy ? o.price>q->price : o.price<q->price)) q=Quote{o.price,o.quantity};
      else if (o.price==q->price) q->quantity+=o.quantity;
    }
    return q;
  }
};
}
