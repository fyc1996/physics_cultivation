#include "cultivation/content.hpp"
#include "test_support.hpp"
#include <limits>
using namespace cultivation;
int main() { return suite([] {
    const auto catalog = compiled_catalog();
    run("selected stages and versions", [&] {
        CHECK(catalog.content_version == "0.14.0");
        CHECK(catalog.stages.size() == 16);
        CHECK(catalog.methods.size() == 3);
        CHECK(catalog.sources.size() == 7);
        CHECK(catalog.stage("realm.qi.layer_01").work_days == 180);
        CHECK(catalog.stage("realm.foundation.late").work_days == 12600);
    });
    run("Qi budget and finite lifespan", [&] {
        std::int64_t days = 0;
        for (const auto& stage : catalog.stages) if (stage.realm == "realm.qi") days += stage.work_days;
        CHECK(days == 29 * 360);
        CHECK(catalog.stage("realm.qi.layer_13").life_years == 120);
        CHECK(catalog.stage("realm.foundation.early").life_years == 240);
    });
    run("method adaptation is separate from IDs", [&] {
        Aptitudes roots{50, 60, 70, 80, 60};
        CHECK(catalog.method("method.clear_balance").fit_permille(roots) == 1000);
        CHECK(catalog.method("method.red_furnace").fit_permille(roots) == 1500);
        roots.fire = 29;
        CHECK(catalog.method("method.red_furnace").fit_permille(roots) == 500);
        roots.fire = 30;
        CHECK(catalog.method("method.red_furnace").fit_permille(roots) == 1000);
        CHECK(catalog.method("method.hidden_return").fit_permille(roots) == 1500);
    });
    run("unknown definitions and malformed attributes reject", [&] {
        rejects([&] { (void)catalog.stage("realm.core.early"); });
        rejects([&] { (void)catalog.method("missing"); });
        rejects([&] { (void)catalog.method("method.clear_balance").fit_permille({-1, 0, 0, 0, 0}); });
    });
    run("exact daily and factor progress", [&] {
        const auto& stage = catalog.stage("realm.qi.layer_01");
        auto value = integrate_growth(stage, {1000, 1000, 1000}, day, {});
        CHECK(value.state.progress == 55);
        CHECK(value.state.remainder_numerator == 5);
        CHECK(value.state.remainder_denominator == 9);
        CHECK(integrate_growth(stage, {500, 1000, 1000}, day, {}).state.progress == 27);
        CHECK(integrate_growth(stage, {1500, 1000, 1000}, day, {}).state.progress == 83);
        CHECK(integrate_growth(stage, {1000, 1250, 1000}, day, {}).state.progress == 69);
        CHECK(integrate_growth(stage, {1000, 1000, 1200}, day, {}).state.progress == 66);
    });
    run("fragmentation and target clamp", [&] {
        const auto& stage = catalog.stage("realm.qi.layer_01");
        ProgressState state;
        for (int i = 0; i < 997; ++i) state = integrate_growth(stage, {}, 1, state).state;
        state = integrate_growth(stage, {}, day - 997, state).state;
        CHECK(state == integrate_growth(stage, {}, day, {}).state);
        const auto end = integrate_growth(stage, {}, std::numeric_limits<Duration>::max(), {});
        CHECK(end.state.progress == 10000);
        CHECK(end.state.remainder_numerator == 0);
        CHECK(end.elapsed == 180 * day);
        CHECK(time_to_full(stage, {}, {}) == 180 * day);
    });
    run("zero supply and invalid arithmetic inputs", [&] {
        const auto& stage = catalog.stage("realm.qi.layer_01");
        CHECK(integrate_growth(stage, {1000, 0, 1000}, day, {}).state.progress == 0);
        CHECK(!time_to_full(stage, {1000, 0, 1000}, {}).has_value());
        rejects([&] { (void)integrate_growth(stage, {}, -1, {}); });
        rejects([&] { (void)integrate_growth(stage, {600, 1000, 1000}, 1, {}); });
        rejects([&] { (void)integrate_growth(stage, {}, 1, {0, 1, 0}); });
        rejects([&] { (void)integrate_growth(stage, {}, 1, {0, 2, 2}); });
        rejects([&] { (void)integrate_growth(stage, {}, 1, {1, 1, std::numeric_limits<Duration>::max()}); });
    });
    run("lifespan from birth and overflow reject", [&] {
        CHECK(life_deadline(3 * year, 120, 1000) == 123 * year);
        CHECK(life_deadline(0, 240, 900) == 216 * year);
        rejects([] { (void)life_deadline(std::numeric_limits<SimTime>::max(), 120, 1000); });
        rejects([] { (void)life_deadline(-1, 120, 1000); });
    });
}); }
