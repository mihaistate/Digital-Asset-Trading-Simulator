#include "order_book.hpp"
#include "reference_book.hpp"
#include <cassert>
#include <iostream>
#include <random>
using namespace trading;
static void same(const Result& a,const Result& b) {
  assert(a.filled==b.filled && a.remaining==b.remaining && a.trades.size()==b.trades.size());
  for(size_t i=0;i<a.trades.size();++i) {
    assert(a.trades[i].maker==b.trades[i].maker && a.trades[i].taker==b.trades[i].taker);
    assert(a.trades[i].price==b.trades[i].price && a.trades[i].quantity==b.trades[i].quantity);
  }
}
int main(){
  OrderBook indexed; ReferenceBook baseline;
  std::mt19937 rng(42);
  for(OrderId id=1;id<=2500;++id){
    Side side=rng()%2?Side::Buy:Side::Sell;
    Integer price=9900+static_cast<Integer>(rng()%201);
    Integer qty=1+static_cast<Integer>(rng()%20);
    bool market=rng()%10==0;
    same(indexed.submit(id,side,price,qty,market),baseline.submit(id,side,price,qty,market));
    if(id%7==0) assert(indexed.cancel(id-1)==baseline.cancel(id-1));
    assert(indexed.resting_orders()==baseline.resting_orders());
    auto a=indexed.best_bid(),b=baseline.best_bid(),c=indexed.best_ask(),d=baseline.best_ask();
    assert(bool(a)==bool(b) && bool(c)==bool(d));
    if(a) assert(a->price==b->price && a->quantity==b->quantity);
    if(c) assert(c->price==d->price && c->quantity==d->quantity);
  }
  std::cout<<"reference/indexed differential test passed\n";
}
