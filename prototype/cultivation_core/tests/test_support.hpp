#pragma once
#include <functional>
#include <iostream>
#include <stdexcept>
#include <string>
inline int test_count = 0;
inline void check(bool value, const char* expression) {
    if (!value) throw std::runtime_error(expression);
}
#define CHECK(x) check((x), #x)
template<class F> void rejects(F operation) {
    bool rejected = false;
    try { operation(); } catch (const std::exception&) { rejected = true; }
    CHECK(rejected);
}
inline void run(const char* name, const std::function<void()>& test) {
    test(); ++test_count; std::cout << "PASS " << name << '\n';
}
template<class F> int suite(F tests) {
    try { tests(); std::cout << "TOTAL " << test_count << " PASS\n"; return 0; }
    catch (const std::exception& error) { std::cerr << "FAIL " << error.what() << '\n'; return 1; }
}
