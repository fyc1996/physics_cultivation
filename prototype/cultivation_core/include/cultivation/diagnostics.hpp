#pragma once
#include <chrono>
#include <cstdint>

namespace cultivation {
struct TimingCounter { std::uint64_t count=0; double total_ms=0; };
class ScopedTiming {
    TimingCounter& counter_;
    std::chrono::steady_clock::time_point started_=std::chrono::steady_clock::now();
public:
    explicit ScopedTiming(TimingCounter& counter):counter_(counter) {}
    ~ScopedTiming() noexcept {
        ++counter_.count;
        counter_.total_ms+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-started_).count();
    }
};
struct CoreDiagnostics { TimingCounter backup, validation; };
}
