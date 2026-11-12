#include "cultivation/core.hpp"
#include "test_support.hpp"
#include <algorithm>
#include <limits>
using namespace cultivation;
Command grow(std::string id = "c1", std::string actor = "person-0") {
    Command c; c.id = id; c.actor = actor; c.kind = Kind::BeginCultivation; c.environment = "room-0"; return c;
}
Command cancel(std::string id, std::string actor, std::string target) {
    Command c; c.id = id; c.actor = actor; c.kind = Kind::Cancel; c.target_action = target; return c;
}
int main() { return suite([] {
    const auto catalog = compiled_catalog();
    run("snapshot shares immutable state and detaches on mutation", [&] {
        Core original(make_growth_fixture(),catalog);
        Core snapshot=original;
        CHECK(&snapshot.state()==&original.state());
        const auto before=original.state();
        CHECK(snapshot.submit(grow("snapshot-start")).accepted);
        CHECK(original.state()==before);
        CHECK(&snapshot.state()!=&original.state());
        const auto snapshot_before=snapshot.state();
        snapshot.advance_to(snapshot.state().now+3600);
        CHECK(original.state()==before);
        CHECK(snapshot.state().now==snapshot_before.now+3600);
    });
    run("real prerequisites reject without progress", [&] {
        for (int change = 0; change < 8; ++change) {
            auto w = make_growth_fixture(); auto& a = w.actors.at("person-0"); auto& e = w.environments.at("room-0");
            if (change == 0) a.chapter_learned = false;
            if (change == 1) a.method_control = 19;
            if (change == 2) a.body_allows_cultivation = false;
            if (change == 3) e.tier = 0;
            if (change == 4) e.access.erase(a.id);
            if (change == 5) a.location = "elsewhere";
            if (change == 6) a.root_eligible = false;
            if (change == 7) a.progress = {10000, 0, 1};
            Core core(w, catalog);
            CHECK(!core.submit(grow()).accepted);
            CHECK(core.state().actors.at(a.id).progress == a.progress);
            CHECK(core.state().actions.empty());
        }
    });
    run("begin, progress and cancellation", [&] {
        Core core(make_growth_fixture(), catalog);
        const auto start = core.state().now;
        auto receipt = core.submit(grow()); CHECK(receipt.accepted);
        CHECK(core.state().actors.at("person-0").progress.progress == 0);
        core.advance_to(start + day / 2);
        const auto progress = core.state().actors.at("person-0").progress;
        CHECK(progress.progress == 27);
        CHECK(core.submit(cancel("stop", "person-0", receipt.action_id)).accepted);
        core.advance_to(start + 3 * day);
        CHECK(core.state().actors.at("person-0").progress == progress);
        CHECK(core.state().environments.at("room-0").occupancy.empty());
    });
    run("command replay cannot duplicate or reuse payload", [&] {
        Core core(make_growth_fixture(), catalog);
        auto first = core.submit(grow()); auto state = core.state();
        CHECK(core.submit(grow()) == first);
        CHECK(core.state() == state);
        CHECK(!core.submit(grow("c1", "person-1")).accepted);
        CHECK(core.state() == state);
        CHECK(!core.submit(cancel("wrong-owner", "person-1", first.action_id)).accepted);
    });
    run("single slot competition follows actual submit order", [&] {
        Core core(make_growth_fixture(), catalog);
        auto b = core.submit(grow("b", "person-1")); CHECK(b.accepted);
        CHECK(!core.submit(grow("a", "person-0")).accepted);
        CHECK(core.submit(cancel("b-stop", "person-1", b.action_id)).accepted);
        CHECK(core.submit(grow("a-retry", "person-0")).accepted);
        CHECK(core.state().environments.at("room-0").occupancy.size() == 1);
    });
    run("bottleneck stops without promotion or overflow", [&] {
        Core core(make_growth_fixture(), catalog); auto start = core.state().now;
        auto r = core.submit(grow()); core.advance_to(start + 181 * day);
        const auto& a = core.state().actors.at("person-0");
        CHECK(a.stage_id == "realm.qi.layer_01"); CHECK(a.progress == (ProgressState{10000, 0, 1}));
        CHECK(core.state().actions.at(r.action_id).status == ActionStatus::Completed);
        CHECK(a.active_action.empty()); CHECK(!core.submit(grow("again")).accepted);
    });
    run("lifespan wins simultaneous stage completion", [&] {
        auto w = make_growth_fixture(); auto& a = w.actors.at("person-0");
        a.birth_at = w.now + day - 120 * year;
        a.progress = integrate_growth(catalog.stage(a.stage_id), {}, 179 * day, {}).state;
        Core core(w, catalog); auto r = core.submit(grow()); core.advance_to(w.now + day);
        CHECK(!core.state().actors.at("person-0").alive);
        CHECK(core.state().actions.at(r.action_id).status == ActionStatus::Interrupted);
        CHECK(core.state().environments.at("room-0").occupancy.empty());
        CHECK(std::count_if(core.state().events.begin(), core.state().events.end(), [](const auto& e) { return e.kind == "StageFull"; }) == 0);
    });
    run("fragmented advance equals full advance", [&] {
        auto w = make_growth_fixture(); Core one(w, catalog), many(w, catalog);
        one.submit(grow()); many.submit(grow());
        one.advance_to(w.now + 181 * day);
        for (auto offset : {Duration{7}, Duration{12345}, 100 * day, 180 * day, 181 * day}) many.advance_to(w.now + offset);
        CHECK(one.state() == many.state());
        auto before = many.state(); rejects([&] { many.advance_to(w.now); }); CHECK(many.state() == before);
    });
    run("wait does not create cultivation or other assets", [&] {
        Core core(make_growth_fixture(), catalog); auto start = core.state().now;
        Command c; c.id = "wait"; c.actor = "person-0"; c.kind = Kind::Wait; c.duration = day;
        CHECK(core.submit(c).accepted); CHECK(!core.submit(grow()).accepted);
        core.advance_to(start + 2 * day);
        CHECK(core.state().actors.at("person-0").progress == ProgressState{});
        CHECK(core.state().actors.at("person-0").method_control == 20);
    });
    run("forged accepted receipts cannot borrow another action or cancel", [&] {
        for (int variant = 0; variant < 5; ++variant) {
            Core core(make_growth_fixture(), catalog); auto receipt = core.submit(grow());
            if (variant >= 3) CHECK(core.submit(cancel("real-cancel", "person-0", receipt.action_id)).accepted);
            auto world = core.state();
            Command fake = variant == 0 ? grow("ghost", "person-1") :
                cancel("ghost", variant == 1 || variant == 3 ? "person-1" : "person-0",
                       variant == 1 ? "missing-action" : receipt.action_id);
            world.commands.emplace(fake.id, fake);
            world.receipts.emplace(fake.id, Receipt{fake.id, receipt.action_id, {}, true});
            rejects([&] { validate_world(world, catalog); });
        }
    });
    run("unrepresentable in-flight rational is rejected before world replacement", [&] {
        Core core(make_growth_fixture(), catalog); core.submit(grow()); auto world = core.state();
        world.actors.at("person-0").progress = {0, 1, std::numeric_limits<std::int64_t>::max()};
        rejects([&] { validate_world(world, catalog); });
    });
}); }
