CXX ?= g++
CXXFLAGS ?= -std=c++20 -O2 -Wall -Wextra -Wpedantic
.PHONY: test bench compare clean
test: test_order_book test_comparison
	./test_order_book
	./test_comparison
bench: benchmark
	./benchmark
test_order_book: test_order_book.cpp order_book.hpp
	$(CXX) $(CXXFLAGS) -o $@ test_order_book.cpp
benchmark: benchmark.cpp order_book.hpp
	$(CXX) $(CXXFLAGS) -o $@ benchmark.cpp
compare: compare_benchmark
	./compare_benchmark
test_comparison: test_comparison.cpp order_book.hpp reference_book.hpp
	$(CXX) $(CXXFLAGS) -o $@ test_comparison.cpp
compare_benchmark: compare_benchmark.cpp order_book.hpp reference_book.hpp
	$(CXX) $(CXXFLAGS) -o $@ compare_benchmark.cpp
clean:
	rm -f test_order_book benchmark test_comparison compare_benchmark
