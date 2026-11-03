#include "interaction/core.hpp"
#include <functional>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

using namespace interaction;
void check(bool value, const char* message) {
    if (!value) throw std::runtime_error(message);
}
template<class F> void rejects(F operation) {
    bool rejected = false;
    try { operation(); } catch (const std::exception&) { rejected = true; }
    check(rejected, "invalid operation should be rejected");
}
Command command(const std::string& id, const std::string& actor, Kind kind) {
    Command c; c.id = id; c.actor = actor; c.kind = kind; return c;
}
void complete(Core& core, const Command& c) {
    const auto r = core.submit(c);
    check(r.status == Status::Running, r.reason.c_str());
    core.advance_to(core.state().actions.at(r.action_id).completes_at);
    check(core.state().receipts.at(c.id).status == Status::Succeeded, "action should complete successfully");
}
Command offer_command() {
    auto c = command("offer1", "player", Kind::MakeLoanOffer);
    c.other = "lan"; c.item = "furnace"; c.offer = "o1"; return c;
}
Command accept_command() { auto c = command("accept1", "lan", Kind::AcceptLoanOffer); c.offer = "o1"; return c; }
void approach(Core& c) { auto m = command("approach", "player", Kind::Move); m.destination = {-2,0}; complete(c,m); }
void borrow(Core& c) { approach(c); complete(c,offer_command()); complete(c,accept_command()); }
Command return_command() { auto c = command("return1", "player", Kind::ReturnItem); c.loan = "loan/o1"; return c; }
Command process_command() { auto c = command("process1", "player", Kind::Process); c.item = "furnace"; c.material = "raw_player"; return c; }
int main() {
    const std::vector<std::pair<const char*, std::function<void()>>> tests{
        {"sf0_has_finite_assets", [] {
            const auto w = make_sf0();
            check(w.actors.size() == 5, "SF0 must contain five actors");
            check(w.actors.at("player").money == 20, "player should start with 20");
            check(w.items.at("furnace").container == "bag_lan", "furnace must have actual custody");
            Money total = 0;
            for (const auto& [id, a] : w.actors) { (void)id; total += a.money; }
            check(total == 75, "finite starting money must total 75");
        }},
        {"move_consumes_simulated_time", [] {
            Core c(make_sf0());
            Command move; move.id = "m1"; move.actor = "player";
            move.kind = Kind::Move; move.destination = {-2, 0};
            check(c.submit(move).status == Status::Running, "movement should start");
            c.advance_to(1);
            check(c.state().actors.at("player").position.x == -2, "movement must finish after one second");
            check(c.state().receipts.at("m1").status == Status::Succeeded, "move receipt must complete");
            rejects([&] { c.advance_to(0); });
        }},
        {"loan_moves_custody_not_ownership", [] {
            Core c(make_sf0()); borrow(c);
            check(c.state().actors.at("player").money == 8, "fee and deposit should be paid");
            check(c.state().actors.at("lan").money == 22, "lender should receive real money");
            check(c.state().items.at("furnace").owner == "lan", "ownership must stay with lender");
            check(c.state().items.at("furnace").container == "bag_player", "custody must transfer");
            complete(c,return_command());
            check(c.state().actors.at("player").money == 8, "return alone must not refund");
            auto refund = command("refund1", "lan", Kind::Refund); refund.loan = "loan/o1"; refund.amount = 10;
            complete(c,refund);
            check(c.state().actors.at("player").money == 18, "player should retain 18 after refund");
            check(c.state().actors.at("lan").money == 12, "lender retains only fee");
            check(c.state().loans.at("loan/o1").complete(), "loan should be fully settled");
        }},
        {"duplicate_command_is_idempotent", [] {
            Core c(make_sf0()); borrow(c);
            const auto r = c.submit(accept_command());
            check(r.status == Status::Succeeded, "duplicate must return completed receipt");
            check(c.state().loans.size() == 1 && c.state().actors.at("player").money == 8, "must not pay twice");
        }},
        {"insufficient_funds_transfer_nothing", [] {
            auto w = make_sf0(); w.actors.at("player").money = 9;
            Core c(w); approach(c); complete(c,offer_command());
            check(c.submit(accept_command()).status == Status::Failed, "unfunded acceptance should fail");
            check(c.state().actors.at("player").money == 9 && c.state().actors.at("lan").money == 10, "failure must transfer zero");
            check(c.state().items.at("furnace").container == "bag_lan", "failure must not move item");
        }},
        {"cancel_transfer_releases_resources", [] {
            Core c(make_sf0()); approach(c); complete(c,offer_command());
            const auto r = c.submit(accept_command()); check(r.status == Status::Running, "transfer should start");
            auto cancel = command("cancel1", "player", Kind::CancelAction); cancel.target_action = r.action_id;
            check(c.submit(cancel).status == Status::Succeeded, "participant must be able to withdraw");
            c.advance_to(20);
            check(c.state().actors.at("player").money == 20 && c.state().loans.empty(), "cancelled transfer must not settle later");
            auto move = command("after_cancel", "player", Kind::Move); move.destination = {-1,0};
            complete(c,move);
        }},
        {"deadline_is_inclusive", [] {
            for (const int delay : {0,1}) {
                Core c(make_sf0()); borrow(c); const auto due = c.state().loans.at("loan/o1").due_at;
                c.advance_to(due-2+delay); complete(c,return_command());
                check(c.state().loans.at("loan/o1").overdue == (delay == 1), "only return after deadline is overdue");
            }
        }},
        {"refund_debt_survives_nonpayment", [] {
            Core c(make_sf0()); borrow(c); complete(c,return_command());
            c.advance_to(c.state().loans.at("loan/o1").refund_due_at+1);
            check(c.state().loans.at("loan/o1").refund_overdue, "unpaid refund should become overdue");
            check(c.state().loans.at("loan/o1").refunded == 0 && c.state().actors.at("player").money == 8, "no automatic refund");
            auto refund = command("partial", "lan", Kind::Refund); refund.loan = "loan/o1"; refund.amount = 4; complete(c,refund);
            check(c.state().loans.at("loan/o1").refunded == 4 && !c.state().loans.at("loan/o1").complete(), "partial payment preserves debt");
        }},
        {"cannot_use_someone_elses_furnace", [] {
            Core c(make_sf0()); approach(c);
            check(c.submit(process_command()).status == Status::Failed, "standing near another person's furnace is insufficient");
            check(c.state().items.contains("raw_player"), "failed start must preserve material");
        }},
        {"processing_finishes_once", [] {
            Core c(make_sf0()); borrow(c); const auto started = c.state().now;
            check(c.submit(process_command()).status == Status::Running, "processing should start");
            c.advance_to(started+29);
            check(c.state().items.contains("raw_player") && !c.state().items.contains("powder/process1"), "no early consumption or output");
            c.advance_to(started+30); c.submit(process_command());
            check(!c.state().items.contains("raw_player") && c.state().items.contains("powder/process1"), "one material becomes one powder");
            check(c.state().items.at("furnace").condition == 99, "furnace should lose one durability");
            check(c.state().items.at("powder/process1").quality == Quality::Ordinary, "powder should inherit material quality");
        }},
        {"spoiled_material_has_no_output", [] {
            auto w = make_sf0(); w.items.at("raw_player").spoiled = true;
            Core c(w); borrow(c); complete(c,process_command());
            check(!c.state().items.contains("raw_player") && !c.state().items.contains("powder/process1"), "spoiled input must be consumed without output");
            check(c.state().items.at("furnace").condition == 99, "failed recipe still wears tool");
        }},
        {"cancel_processing_has_no_yield", [] {
            Core c(make_sf0()); borrow(c); const auto r = c.submit(process_command());
            check(r.status == Status::Running, "processing must start before interruption");
            c.advance_to(c.state().now+15);
            auto stop = command("stop", "player", Kind::CancelAction); stop.target_action = r.action_id;
            check(c.submit(stop).status == Status::Succeeded, "processing should cancel"); c.advance_to(c.state().now+30);
            check(c.state().items.contains("raw_player") && !c.state().items.contains("powder/process1"), "cancelled recipe has no conversion");
            check(c.state().items.at("furnace").condition == 100, "cancelled recipe does not wear tool");
        }},
        {"powder_use_consumes_once", [] {
            for (const auto [quality, expected] : std::vector<std::pair<Quality,int>>{{Quality::Low,3},{Quality::Ordinary,10},{Quality::Fine,15}}) {
                auto w = make_sf0(); w.items.at("powder_qiu").quality = quality;
                Core c(w); auto use = command("use", "qiu", Kind::UsePowder); use.item = "powder_qiu";
                complete(c,use); c.submit(use);
                check(c.state().actors.at("qiu").sessions == 1 && c.state().actors.at("qiu").progress == expected, "one powder yields one quality-dependent practice");
                check(!c.state().items.contains("powder_qiu"), "used powder must be consumed");
            }
        }},
        {"normal_wear_to_zero_keeps_refund_due", [] {
            auto w = make_sf0(); w.items.at("furnace").condition = 1;
            Core c(w); borrow(c); complete(c,process_command()); complete(c,return_command());
            const auto& loan = c.state().loans.at("loan/o1");
            check(c.state().items.at("furnace").condition == 0 && !loan.disputed && loan.refund_due_at >= 0, "agreed normal wear must not forfeit refund");
        }},
        {"late_full_refund_keeps_overdue_history", [] {
            Core c(make_sf0()); borrow(c); complete(c,return_command());
            c.advance_to(c.state().loans.at("loan/o1").refund_due_at-1);
            auto refund = command("late_refund", "lan", Kind::Refund); refund.loan = "loan/o1"; refund.amount = 10; complete(c,refund);
            check(c.state().loans.at("loan/o1").complete() && c.state().loans.at("loan/o1").refund_overdue, "late settlement must retain historical lateness");
        }},
        {"save_mid_processing_resumes_once", [] {
            Core c(make_sf0()); borrow(c); complete(c,command("noop", "qi", Kind::Move));
            const auto r = c.submit(process_command()); check(r.status == Status::Running, "recipe must start");
            c.advance_to(c.state().now+15);
            const auto path = std::filesystem::path("test_saves/mid.save"); save_atomic(c.state(),path);
            Core restored(load_snapshot(path));
            check(restored.state().epoch != c.state().epoch, "load must change runtime epoch");
            check(restored.submit(process_command()).status == Status::Running, "pending receipt must restore");
            restored.advance_to(restored.state().now+15);
            check(restored.state().items.contains("powder/process1") && !restored.state().items.contains("raw_player"), "restored processing must finish once");
            check(restored.state().items.at("furnace").condition == 99, "restored wear must occur once");
            complete(restored,return_command());
            auto refund = command("refund1", "lan", Kind::Refund); refund.loan = "loan/o1"; refund.amount = 10; complete(restored,refund);
            auto use = command("use", "player", Kind::UsePowder); use.item = "powder/process1"; complete(restored,use);
            check(restored.state().actors.at("player").money == 18 && restored.state().actors.at("player").progress == 10, "restored flow must preserve S01 result");
        }},
        {"loaded_receipt_blocks_duplicate", [] {
            Core c(make_sf0()); borrow(c); const auto path = std::filesystem::path("test_saves/receipt.save");
            save_atomic(c.state(),path); Core restored(load_snapshot(path)); restored.submit(accept_command());
            check(restored.state().actors.at("player").money == 8 && restored.state().loans.size() == 1, "loaded duplicate cannot transfer again");
        }},
        {"corrupt_save_preserves_existing_world", [] {
            Core c(make_sf0()); const auto path = std::filesystem::path("test_saves/corrupt.save"); save_atomic(c.state(),path);
            { std::ofstream file(path,std::ios::binary|std::ios::trunc); file << "broken snapshot"; }
            rejects([&] { const auto ignored = load_snapshot(path); (void)ignored; });
            check(c.state().now == 0 && c.state().actors.at("player").money == 20, "load error must leave live state intact");
        }},
        {"previous_save_is_retained", [] {
            Core c(make_sf0()); const auto path = std::filesystem::path("test_saves/backup.save"); save_atomic(c.state(),path);
            approach(c); save_atomic(c.state(),path);
            check(load_snapshot(path).now == 1 && load_snapshot(path.string()+".bak").now == 0, "last readable snapshot must be retained");
            auto invalid = c.snapshot(); invalid.actors.at("player").money = -1;
            rejects([&] { save_atomic(invalid,path); });
            check(load_snapshot(path).now == 1, "invalid write must not replace good file");
        }},
        {"invalid_snapshot_rejects_dangling_active_resources", [] {
            Core c(make_sf0()); borrow(c); check(c.submit(process_command()).status == Status::Running, "recipe should reserve input");
            auto w = c.snapshot(); w.items.erase("raw_player");
            rejects([&] { Core invalid(w); });
        }},
        {"empty_command_does_not_poison_snapshot", [] {
            Core c(make_sf0()); auto bad = command("", "player", Kind::Move);
            check(c.submit(bad).status == Status::Failed, "empty command must fail");
            check(!c.state().receipts.contains(""), "unidentified input must not become persistent state");
            save_atomic(c.state(),"test_saves/empty_command.save");
        }},
        {"inconsistent_deadlines_cannot_reverse_loaded_clock", [] {
            Core c(make_sf0()); borrow(c); auto w = c.snapshot(); w.now = 100;
            rejects([&] { Core invalid(w); });
        }},
        {"modified_payload_fails_checksum", [] {
            Core c(make_sf0()); const auto path = std::filesystem::path("test_saves/checksum.save"); save_atomic(c.state(),path);
            std::ifstream input(path,std::ios::binary); std::string data((std::istreambuf_iterator<char>(input)),{}); input.close();
            check(!data.empty(), "test save must exist"); data.back() = 'x';
            { std::ofstream output(path,std::ios::binary|std::ios::trunc); output << data; }
            rejects([&] { (void)load_snapshot(path); });
        }},
        {"command_id_boundaries_remain_loadable", [] {
            Core c(make_sf0()); auto too_long = command(std::string(4096,'x'),"player",Kind::Move);
            check(c.submit(too_long).status == Status::Failed && c.state().receipts.empty(), "oversized derived identifiers must not enter persistent state");
            auto allowed = command(std::string(4089,'a'),"player",Kind::Move); allowed.destination = {-2,0}; complete(c,allowed);
            save_atomic(c.state(),"test_saves/id_boundary.save");
            check(load_snapshot("test_saves/id_boundary.save").receipts.at(allowed.id).status == Status::Succeeded, "maximum accepted command must roundtrip");
        }},
        {"oversized_unused_command_fields_are_rejected", [] {
            Core c(make_sf0()); auto bad = command("long_field","player",Kind::Move); bad.other = std::string(4097,'x');
            check(c.submit(bad).status == Status::Failed, "unused command fields still need persistence bounds");
            save_atomic(c.state(),"test_saves/field_boundary.save"); (void)load_snapshot("test_saves/field_boundary.save");
        }},
        {"oversized_collection_preserves_good_save", [] {
            const auto path = std::filesystem::path("test_saves/count_boundary.save"); const auto baseline = make_sf0(); save_atomic(baseline,path);
            auto excessive = baseline;
            for (std::uint64_t n = 1; n <= 100001; ++n) excessive.events.push_back({n,0,"test",""});
            excessive.sequence = 100001;
            rejects([&] { save_atomic(excessive,path); });
            check(load_snapshot(path).events.empty(), "rejected oversized save must preserve previous readable file");
        }},
        {"processing_reservations_must_be_complete", [] {
            Core c(make_sf0()); borrow(c); c.submit(process_command());
            auto w = c.snapshot(); w.actions.at("action/process1").reserved_items.clear();
            rejects([&] { Core invalid(w); });
            rejects([&] { save_atomic(w,"test_saves/missing_locks.save"); });
        }},
        {"transfer_participants_must_be_complete", [] {
            Core c(make_sf0()); approach(c); complete(c,offer_command()); c.submit(accept_command());
            auto w = c.snapshot(); w.actions.at("action/accept1").participants = {"lan"};
            rejects([&] { Core invalid(w); });
        }},
        {"transfer_money_reservations_must_match", [] {
            Core c(make_sf0()); approach(c); complete(c,offer_command()); c.submit(accept_command());
            auto w = c.snapshot(); w.actions.at("action/accept1").reserved_money.clear();
            rejects([&] { Core invalid(w); });
        }},
        {"running_action_duration_must_match", [] {
            Core c(make_sf0()); borrow(c); c.submit(process_command());
            auto w = c.snapshot(); w.actions.at("action/process1").completes_at = w.now;
            rejects([&] { Core invalid(w); });
        }},
        {"invalid_terms_and_wrong_actor_are_rejected", [] {
            Core c(make_sf0()); approach(c);
            auto bad = offer_command(); bad.id = "negative"; bad.deposit = -1;
            check(c.submit(bad).status == Status::Failed, "negative deposit must fail");
            complete(c,offer_command());
            auto wrong = accept_command(); wrong.id = "impostor"; wrong.actor = "qi";
            check(c.submit(wrong).status == Status::Failed && c.state().loans.empty(), "third party cannot accept");
            wrong = accept_command(); wrong.id = "wrong_version"; wrong.offer_revision = 2;
            check(c.submit(wrong).status == Status::Failed, "wrong terms version cannot be accepted");
            complete(c,accept_command());
        }}
    };
    int failures = 0;
    for (const auto& [name, run] : tests) {
        try { run(); std::cout << "PASS " << name << '\n'; }
        catch (const std::exception& e) { ++failures; std::cout << "FAIL " << name << ": " << e.what() << '\n'; }
    }
    std::cout << tests.size() - failures << '/' << tests.size() << " tests passed\n";
    return failures == 0 ? 0 : 1;
}
