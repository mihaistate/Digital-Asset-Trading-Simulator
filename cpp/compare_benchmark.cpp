#include "order_book.hpp"
#include "reference_book.hpp"
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>
#include <vector>
using namespace trading;
struct Event {OrderId id; Side side; Integer price, qty; bool cancel;};
std::vector<Event> workload(int count, unsigned seed) {
  std::mt19937 rng(seed);
  std::vector<Event> events;
  events.reserve(count);
  // 70% insertions, 30% cancellations; prices deliberately do not cross.
  std::vector<OrderId> live;
  for(int i=0;i<count;++i) {
    if(!live.empty() && rng()%10<3) {
      auto index=static_cast<std::size_t>(rng()%live.size());
      events.push_back({live[index],Side::Buy,0,0,true});
      live[index]=live.back(); live.pop_back();
    } else {
      Side side=(rng()%2==0)?Side::Buy:Side::Sell;
      Integer price=(side==Side::Buy?9900:10100)+static_cast<Integer>(rng()%100);
      OrderId id=static_cast<OrderId>(i+1);
      events.push_back({id,side,price,1+static_cast<Integer>(rng()%10),false});
      live.push_back(id);
    }
  }
  return events;
}
template<typename Book> void verify(const std::vector<Event>& events) {
  Book book;
  for(const auto& e:events) {
    if(e.cancel) {if(!book.cancel(e.id)) std::abort();}
    else book.submit(e.id,e.side,e.price,e.qty);
  }
}
template<typename Book> void run(const std::vector<Event>& events, const char* name) {
  Book book;
  std::vector<long long> ns; ns.reserve(events.size());
  auto start_total=std::chrono::steady_clock::now();
  for(const auto& e:events) {
    auto begin=std::chrono::steady_clock::now();
    if(e.cancel) book.cancel(e.id);
    else book.submit(e.id,e.side,e.price,e.qty);
    auto end=std::chrono::steady_clock::now();
    ns.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(end-begin).count());
  }
  auto total=std::chrono::duration<double>(std::chrono::steady_clock::now()-start_total).count();
  std::sort(ns.begin(),ns.end());
  auto p=[&](double q){return ns[static_cast<std::size_t>((ns.size()-1)*q)];};
  std::cout<<name<<","<<events.size()<<","<<std::fixed<<std::setprecision(1)
           <<events.size()/total<<","<<p(.5)<<","<<p(.99)<<","<<p(.999)<<"\n";
}
int main(int argc,char** argv) {
  int n=20000; unsigned seed=42;
  if(argc>1) n=std::stoi(argv[1]);
  if(argc>2) seed=static_cast<unsigned>(std::stoul(argv[2]));
  if(n<100 || n>200000) {std::cerr<<"events must be 100..200000\n";return 2;}
  auto events=workload(n,seed);
  // Separate pre-run to avoid measuring first-use initialization.
  auto warmup=workload(1000,seed+1);
  verify<OrderBook>(warmup); verify<ReferenceBook>(warmup);
  std::cout<<"implementation,events,events_per_second,p50_ns,p99_ns,p999_ns\n";
  run<OrderBook>(events,"indexed");
  run<ReferenceBook>(events,"linear_scan");
  std::cerr<<"Synthetic non-crossing book; one thread; timings include clock overhead; not production latency.\n";
}
