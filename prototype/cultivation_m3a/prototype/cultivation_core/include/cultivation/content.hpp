#pragma once
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace cultivation {
using SimTime = std::int64_t;
using Duration = std::int64_t;
inline constexpr SimTime day = 86400;
inline constexpr SimTime year = 360 * day;
struct Aptitudes {
    int metal = 0, wood = 0, fire = 0, water = 0, earth = 0;
    bool operator==(const Aptitudes&) const = default;
};
enum class FitRule { Constant, Fire, WaterWood };
struct MethodDefinition {
    std::string id, version;
    FitRule fit_rule = FitRule::Constant;
    int constant_score = 60, control_min = 20;
    int fit_permille(const Aptitudes& roots) const;
};
struct StageDefinition {
    std::string id, realm;
    std::int64_t work_days = 0;
    int min_environment = 1, life_years = 0;
};
struct SourceBinding { std::string file, version, sha256; };
struct ContentCatalog {
    std::string content_version, binding_hash;
    std::vector<SourceBinding> sources;
    std::vector<StageDefinition> stages;
    std::vector<MethodDefinition> methods;
    const StageDefinition& stage(const std::string& id) const;
    const MethodDefinition& method(const std::string& id) const;
};
ContentCatalog compiled_catalog();
struct ProgressState {
    int progress = 0;
    std::int64_t remainder_numerator = 0, remainder_denominator = 1;
    bool operator==(const ProgressState&) const = default;
};
struct GrowthFactors { int fit = 1000, environment = 1000, aid = 1000; };
struct GrowthResult { ProgressState state; Duration elapsed = 0; bool reached_target = false; };
void validate_progress(const ProgressState& state);
GrowthResult integrate_growth(const StageDefinition&, const GrowthFactors&, Duration, ProgressState);
std::optional<Duration> time_to_full(const StageDefinition&, const GrowthFactors&, ProgressState);
SimTime life_deadline(SimTime birth_at, int base_years, int constitution_permille);
}
