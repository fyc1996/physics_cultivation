#include "cultivation/content.hpp"
#include "generated_content.hpp"
#include <array>
#include <algorithm>
#include <limits>
#include <numeric>
#include <stdexcept>

namespace cultivation {
int MethodDefinition::fit_permille(const Aptitudes& roots) const {
    for (int value : {roots.metal, roots.wood, roots.fire, roots.water, roots.earth})
        if (value < 0 || value > 100) throw std::invalid_argument("invalid aptitude");
    const int score = fit_rule == FitRule::Constant ? constant_score :
        fit_rule == FitRule::Fire ? roots.fire : (roots.water + roots.wood) / 2;
    return score < 30 ? 500 : score < 70 ? 1000 : 1500;
}
const StageDefinition& ContentCatalog::stage(const std::string& id) const {
    for (const auto& value : stages) if (value.id == id) return value;
    throw std::invalid_argument("unknown stage definition");
}
const MethodDefinition& ContentCatalog::method(const std::string& id) const {
    for (const auto& value : methods) if (value.id == id) return value;
    throw std::invalid_argument("unknown method definition");
}
ContentCatalog compiled_catalog() { return generated_catalog(); }

namespace {
using I = std::int64_t;
I product(I a, I b) {
    if (a < 0 || b < 0 || (b && a > std::numeric_limits<I>::max() / b))
        throw std::overflow_error("integer multiplication outside supported range");
    return a * b;
}
I sum(I a, I b) {
    if (a < 0 || b < 0 || a > std::numeric_limits<I>::max() - b)
        throw std::overflow_error("integer addition outside supported range");
    return a + b;
}
struct Rate { I units, denominator, remainder; };
Rate normalized_rate(const StageDefinition& stage, const GrowthFactors& factors, ProgressState state) {
    validate_progress(state);
    if (stage.work_days <= 0 || stage.work_days > 1000000 ||
        (factors.fit != 500 && factors.fit != 1000 && factors.fit != 1500) ||
        (factors.environment != 0 && factors.environment != 1000 && factors.environment != 1250) ||
        factors.aid < 1000 || factors.aid > 2000)
        throw std::invalid_argument("unsupported growth parameters");
    if (!factors.environment) return {0, state.remainder_denominator, state.remainder_numerator};
    std::array<I, 4> top{10000, factors.fit, factors.environment, factors.aid};
    std::array<I, 5> bottom{stage.work_days, day, 1000, 1000, 1000};
    for (auto& a : top) for (auto& b : bottom) {
        const I common = std::gcd(a, b); a /= common; b /= common;
    }
    I n = 1, d = 1;
    for (I a : top) n = product(n, a);
    for (I b : bottom) d = product(d, b);
    const I common = std::gcd(d, state.remainder_denominator);
    const I denominator = product(d / common, state.remainder_denominator);
    return {product(n, state.remainder_denominator / common), denominator,
            product(state.remainder_numerator, d / common)};
}
std::optional<Duration> boundary(const Rate& rate, ProgressState state) {
    if (state.progress == 10000) return 0;
    if (!rate.units) return std::nullopt;
    const I needed = product(10000 - state.progress, rate.denominator) - rate.remainder;
    return needed / rate.units + (needed % rate.units ? 1 : 0);
}
}
void validate_progress(const ProgressState& state) {
    if (state.progress < 0 || state.progress > 10000 || state.remainder_denominator < 1 ||
        state.remainder_numerator < 0 || state.remainder_numerator >= state.remainder_denominator ||
        std::gcd(state.remainder_numerator, state.remainder_denominator) != 1 ||
        (state.progress == 10000 && state.remainder_numerator != 0))
        throw std::invalid_argument("invalid progress or rational remainder");
}
std::optional<Duration> time_to_full(const StageDefinition& stage, const GrowthFactors& factors, ProgressState state) {
    return boundary(normalized_rate(stage, factors, state), state);
}
GrowthResult integrate_growth(const StageDefinition& stage, const GrowthFactors& factors, Duration seconds, ProgressState state) {
    if (seconds < 0) throw std::invalid_argument("negative duration");
    const auto rate = normalized_rate(stage, factors, state);
    const auto full = boundary(rate, state);
    if (full && seconds >= *full) return {{10000, 0, 1}, *full, true};
    if (rate.units) {
        const I raw = sum(rate.remainder, product(rate.units, seconds));
        state.progress += static_cast<int>(raw / rate.denominator);
        state.remainder_numerator = raw % rate.denominator;
        state.remainder_denominator = rate.denominator;
        const I common = std::gcd(state.remainder_numerator, state.remainder_denominator);
        state.remainder_numerator /= common; state.remainder_denominator /= common;
    }
    return {state, seconds, false};
}
SimTime life_deadline(SimTime birth_at, int base_years, int constitution_permille) {
    if (birth_at < 0 || base_years <= 0 || base_years > 100000 || constitution_permille < 900 || constitution_permille > 1100)
        throw std::invalid_argument("invalid life parameters");
    return sum(birth_at, product(product(base_years, year), constitution_permille) / 1000);
}
}
