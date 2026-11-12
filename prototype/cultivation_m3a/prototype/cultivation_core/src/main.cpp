#include "cultivation/core.hpp"
#include "cultivation/save.hpp"
#include <iostream>
#include <limits>
#include <stdexcept>

using namespace cultivation;
namespace {
Command grow(const std::string& id) {
    Command c; c.id = id; c.actor = "person-0"; c.kind = Kind::BeginCultivation; c.environment = "room-0"; return c;
}
Command cancel(const std::string& id, const Core& core) {
    Command c; c.id = id; c.actor = "person-0"; c.kind = Kind::Cancel; c.target_action = core.state().actors.at(c.actor).active_action; return c;
}
void expect(bool condition, const char* message) { if (!condition) throw std::runtime_error(message); }
void display(const Core& core) {
    const auto& actor = core.state().actors.at("person-0");
    std::cout << "Stage: " << actor.stage_id << "\nProgress: " << actor.progress.progress
              << "\nActive: " << (actor.active_action.empty() ? "no" : "yes")
              << "\nAlive: " << (actor.alive ? "yes" : "no")
              << "\nSimulated seconds: " << core.state().now << '\n';
}
int scripted() {
    const auto catalog = compiled_catalog(); Core original(make_growth_fixture(), catalog);
    const auto start = original.state().now;
    expect(original.submit(grow("demo-begin")).accepted, "begin rejected");
    original.advance_to(start + day / 2 + 997);
    save_atomic(original.state(), catalog, "demo.save");
    Core resumed(load_snapshot("demo.save", catalog), catalog);
    expect(resumed.state() == original.state(), "checkpoint differs");
    const auto progress = resumed.state().actors.at("person-0").progress;
    for (Core* core : {&original, &resumed}) {
        expect(core->submit(cancel("demo-cancel", *core)).accepted, "cancel rejected");
        core->advance_to(core->state().now + day);
        expect(core->state().actors.at("person-0").progress == progress, "pause added progress");
        expect(core->submit(grow("demo-resume")).accepted, "resume rejected");
        core->advance_to(start + 181 * day);
    }
    expect(original.state() == resumed.state(), "resumed final world differs");
    const auto& actor = resumed.state().actors.at("person-0");
    expect(actor.progress.progress == 10000 && actor.stage_id == "realm.qi.layer_01" && actor.active_action.empty(), "incorrect final stage");
    std::cout << "W DEBUG - authoring fixture, not a personal decision view\nSCRIPTED: PASS\nResume-equivalent: yes\n";
    display(resumed);
    std::cout << "No automatic promotion: yes\n";
    return 0;
}
int interactive() {
    const auto catalog = compiled_catalog(); Core core(make_growth_fixture(), catalog);
    std::cout << "W DEBUG - development controls, not a player/NPC knowledge view\n"
              << "Initial learning is declared fixture history; this is not mortal entry or learning simulation.\n";
    while (true) {
        std::cout << "1 Begin cultivation | 2 Advance seconds | 3 Cancel | 4 Save | 5 Load | 6 State | 0 Exit\n> ";
        int choice = 0; if (!(std::cin >> choice) || choice == 0) break;
        try {
            if (choice == 1 || choice == 3) {
                if (core.state().sequence == std::numeric_limits<std::uint64_t>::max()) throw std::overflow_error("command sequence exhausted");
                const auto id = "ui-" + std::to_string(core.state().sequence + 1);
                const auto receipt = core.submit(choice == 1 ? grow(id) : cancel(id, core));
                std::cout << (receipt.accepted ? "Accepted" : "Rejected: " + receipt.reason) << '\n';
            } else if (choice == 2) {
                std::cout << "Duration in world seconds: "; Duration seconds = 0; if (!(std::cin >> seconds)) break;
                if (seconds < 0 || seconds > std::numeric_limits<SimTime>::max() - core.state().now) throw std::invalid_argument("invalid duration");
                core.advance_to(core.state().now + seconds);
            } else if (choice == 4) {
                save_atomic(core.state(), catalog, "interactive.save"); std::cout << "Saved\n";
            } else if (choice == 5) {
                core = Core(load_snapshot("interactive.save", catalog), catalog); std::cout << "Loaded\n";
            } else if (choice != 6) std::cout << "Unknown option\n";
            display(core);
        } catch (const std::exception& e) { std::cout << "Rejected: " << e.what() << '\n'; }
    }
    display(core); std::cout << "Exited without automatic advancement or save\n"; return 0;
}
}
int main(int argc, char** argv) {
    try {
        if (argc == 1 || (argc == 2 && std::string(argv[1]) == "--scripted")) return scripted();
        if (argc == 2 && std::string(argv[1]) == "--interactive") return interactive();
        throw std::invalid_argument("usage: cultivation_demo [--scripted|--interactive]");
    } catch (const std::exception& e) { std::cerr << "FAIL " << e.what() << '\n'; return 1; }
}
