#include "interaction/core.hpp"
#include "interaction/console.hpp"
#include <iostream>
#include <stdexcept>
#include <string_view>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif
using namespace interaction;
namespace {
#ifdef _WIN32
struct Utf8Console {
    UINT previous = GetConsoleOutputCP();
    Utf8Console() { if (previous) SetConsoleOutputCP(CP_UTF8); }
    ~Utf8Console() { if (previous) SetConsoleOutputCP(previous); }
};
#endif
void run(Core& core, Command c) {
    const auto r = core.submit(c);
    if (r.status != Status::Running) throw std::runtime_error(r.reason);
    core.advance_to(core.state().actions.at(r.action_id).completes_at);
    if (core.state().receipts.at(c.id).status != Status::Succeeded) throw std::runtime_error(core.state().receipts.at(c.id).reason);
}
Command cmd(const std::string& id, const std::string& actor, Kind kind) {
    Command c; c.id = id; c.actor = actor; c.kind = kind; return c;
}
}
int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string_view(argv[1]) == "--interactive") {
#ifdef _WIN32
            Utf8Console encoding;
#endif
            Core core(make_sf0());
            return run_interactive(core,std::cin,std::cout,"interactive.save");
        }
        if (argc == 5 && std::string_view(argv[1]) == "--interactive-model") {
#ifdef _WIN32
            Utf8Console encoding;
#endif
            LocalLoanModel model(argv[2],argv[3],std::stoi(argv[4]));
            Core core(make_sf0());
            return run_interactive(core,std::cin,std::cout,"interactive.save",[&](const LoanView& view) { return model.decide(view); });
        }
        if (argc != 1) { std::cerr << "Usage: interaction_demo [--interactive | --interactive-model bridge session port]\n"; return 2; }
        Core core(make_sf0());
        auto c = cmd("approach","player",Kind::Move); c.destination = {-2,0}; run(core,c);
        c = cmd("offer1","player",Kind::MakeLoanOffer); c.other = "lan"; c.item = "furnace"; c.offer = "o1"; run(core,c);
        c = cmd("accept1","lan",Kind::AcceptLoanOffer); c.offer = "o1"; run(core,c);
        c = cmd("process1","player",Kind::Process); c.item = "furnace"; c.material = "raw_player";
        const auto processing = core.submit(c);
        if (processing.status != Status::Running) throw std::runtime_error(processing.reason);
        core.advance_to(core.state().now+15);
        save_atomic(core.state(),"s01_mid.save");
        core = Core(load_snapshot("s01_mid.save"));
        core.advance_to(core.state().now+15);
        c = cmd("return1","player",Kind::ReturnItem); c.loan = "loan/o1"; run(core,c);
        c = cmd("refund1","lan",Kind::Refund); c.loan = "loan/o1"; c.amount = 10; run(core,c);
        c = cmd("practice1","player",Kind::UsePowder); c.item = "powder/process1"; run(core,c);
        const auto& w = core.state(); const auto& player = w.actors.at("player");
        const bool correct = player.money == 18 && player.sessions == 1 && player.progress == 10 &&
            w.items.at("furnace").condition == 99 && w.items.at("furnace").container == "bag_lan" && w.loans.at("loan/o1").complete();
        std::cout << "S01: " << (correct ? "PASS" : "FAIL") << "\nMoney: " << player.money
            << "\nPractice sessions: " << player.sessions << "\nPractice progress: " << player.progress
            << "\nFurnace condition: " << w.items.at("furnace").condition
            << "\nLoan settled: " << w.loans.at("loan/o1").complete() << "\nSimulated seconds: " << w.now
            << "\nResumed from mid-processing save: yes\n";
        return correct ? 0 : 1;
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
