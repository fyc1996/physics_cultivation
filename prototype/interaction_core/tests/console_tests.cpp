#include "interaction/console.hpp"
#include "interaction/npc.hpp"
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>
using namespace interaction;
namespace {
void check(bool ok, const char* why) { if (!ok) throw std::runtime_error(why); }
const std::string borrow_input = "1\n1\n1\n";
const std::string process_input = "2\n1\n";
const std::string finish_input = "3\n1\n";
const std::string settle_input = "1\n2\n1\n3\n2\n2\n3\n1\n0\n";
std::string play(Core& core, const std::string& choices, const std::string& file = "test_saves/interactive.save") {
    std::istringstream in(choices); std::ostringstream out;
    check(run_interactive(core,in,out,file) == 0,"interactive session must terminate cleanly"); return out.str();
}
}
int main() {
    const std::vector<std::pair<const char*,std::function<void()>>> tests{
        {"interactive_complete_s01",[] {
            Core c(make_sf0()); const auto transcript = play(c,borrow_input+process_input+finish_input+settle_input);
            const auto& player = c.state().actors.at("player");
            check(player.money == 18 && player.sessions == 1 && player.progress == 10,"player menu choices must complete actual S01");
            check(c.state().items.at("furnace").container == "bag_lan" && c.state().items.at("furnace").condition == 99,"tool must actually return after use");
            check(c.state().loans.size() == 1 && c.state().loans.begin()->second.complete(),"loan and refund must settle");
            check(transcript.find("押金") != std::string::npos && transcript.find("归还") != std::string::npos,"player needs visible terms and outcomes");
        }},
        {"cancel_terms_has_no_side_effects",[] {
            Core c(make_sf0()); play(c,"1\n1\n0\n0\n");
            check(c.state().now == 0 && c.state().offers.empty() && c.state().actors.at("player").money == 20,"terms must be confirmed before movement or payment");
        }},
        {"processing_without_custody_preserves_material",[] {
            Core c(make_sf0()); const auto transcript = play(c,"2\n1\n0\n");
            check(c.state().items.contains("raw_player") && c.state().now == 0,"unavailable processing cannot consume material or time");
            check(transcript.find("丹炉") != std::string::npos,"unavailable tool needs understandable feedback");
        }},
        {"invalid_input_and_eof_do_not_advance_time",[] {
            Core c(make_sf0()); const auto transcript = play(c,"wrong\n\n999\n");
            check(c.state().now == 0 && c.state().actions.empty(),"reading or invalid choices cannot advance world");
            check(!transcript.empty(),"menu must be visible before input");
        }},
        {"interactive_cancel_processing_preserves_input",[] {
            Core c(make_sf0()); play(c,borrow_input+process_input+"3\n2\n2\n3\n3\n3\n0\n");
            check(c.state().items.contains("raw_player") && c.state().items.at("furnace").condition == 100,"cancelled processing must have no yield or wear");
            check(c.state().loans.size() == 1,"borrowing must create an actual loan before cancellation");
            check(c.state().actors.at("player").sessions == 0 && c.state().loans.begin()->second.overdue,"waiting after cancellation should still advance real obligations");
        }},
        {"interactive_save_restore_finishes_once",[] {
            Core c(make_sf0());
            play(c,borrow_input+process_input+"3\n2\n4\n1\n3\n1\n4\n2\n"+finish_input+settle_input,"test_saves/interactive_mid.save");
            check(c.state().actors.at("player").money == 18 && c.state().actors.at("player").sessions == 1,"resumed choices must settle exactly once");
            check(c.state().items.at("furnace").condition == 99 && !c.state().items.contains("raw_player"),"restored process must only consume once");
        }},
        {"eof_during_processing_preserves_pending_action",[] {
            Core c(make_sf0()); play(c,borrow_input+process_input);
            check(c.state().items.contains("raw_player") && c.state().items.at("furnace").condition == 100,"EOF cannot silently complete recipe");
            bool pending = false;
            for (const auto& [id,a] : c.state().actions) { (void)id; if (a.status == Status::Running && a.command.kind == Kind::Process) pending = true; }
            check(pending,"processing should remain pending when input ends");
        }},
        {"failed_console_load_keeps_current_state",[] {
            std::filesystem::create_directories("test_saves");
            { std::ofstream file("test_saves/interactive_broken.save"); file << "broken"; }
            Core c(make_sf0()); const auto transcript = play(c,"4\n2\n0\n","test_saves/interactive_broken.save");
            check(c.state().actors.at("player").money == 20 && c.state().now == 0,"failed load must not replace current world");
            check(transcript.find("读档失败") != std::string::npos,"failed load needs visible feedback");
        }},
        {"requesting_refund_while_busy_has_no_side_effects",[] {
            Core c(make_sf0());
            play(c,borrow_input+process_input+finish_input+"1\n2\n2\n2\n1\n3\n0\n");
            check(c.state().actors.at("player").money == 6,"active practice must block initiating a refund request");
            check(c.state().loans.size() == 1 && c.state().now == 36 && c.state().loans.begin()->second.refunded == 0,"blocked request must not advance time or refund");
            bool pending = false;
            for (const auto& [id,a] : c.state().actions) {
                (void)id;
                if (a.status == Status::Running && a.command.kind == Kind::UsePowder) {
                    pending = true; check(a.completes_at-c.state().now == 10,"blocked request must preserve practice duration");
                }
            }
            check(pending,"practice must remain pending");
        }},
        {"initial_quote_uses_npc_caution",[] {
            Core c(make_sf0()); play(c,borrow_input+"0\n");
            check(c.state().loans.size()==1 && c.state().loans.begin()->second.deposit_paid==12,"initial quote should reflect the lender's caution");
            check(c.state().actors.at("player").money==6,"only the displayed revised quote should be paid");
        }},
        {"custom_counter_can_be_declined_without_payment",[] {
            Core c(make_sf0()); play(c,"1\n1\n2\n2\n0\n60\n1\n0\n0\n");
            bool counter=false,declined=false;
            for (const auto& [id,o]:c.state().offers) { (void)id; counter=counter || o.status==OfferStatus::Superseded; declined=declined || o.status==OfferStatus::Declined; }
            check(counter && declined,"NPC counter and player refusal must be actual offer states");
            check(c.state().actors.at("player").money==20 && c.state().loans.empty(),"declining new terms cannot pay or deliver");
        }},
        {"custom_acceptable_terms_are_accepted",[] {
            Core c(make_sf0()); play(c,"1\n1\n2\n2\n14\n60\n1\n0\n");
            check(c.state().loans.size()==1 && c.state().loans.begin()->second.deposit_paid==14,"NPC should accept adequate offered collateral");
            check(c.state().actors.at("player").money==4,"custom accepted fee and deposit must be real payments");
        }},
        {"custom_long_loan_gets_explicit_shorter_counter",[] {
            Core c(make_sf0()); play(c,"1\n1\n2\n2\n14\n180\n1\n1\n0\n");
            check(c.state().loans.size()==1,"agreed shorter proposal must deliver a real loan");
            check(c.state().loans.begin()->second.due_at==110 && c.state().loans.begin()->second.delivered_at==5,"counter must preserve own-work safety margin");
        }},
        {"waiting_shows_npc_work_and_releases_schedule",[] {
            Core c(make_sf0()); const auto text=play(c,"3\n3\n3\n3\n3\n3\n"+borrow_input+"0\n");
            check(c.state().actors.at("lan").sessions==1,"NPC should actually work during menu waiting");
            check(c.state().items.at("furnace").container=="bag_player" && c.state().items.at("furnace").condition==99,"finished own work should release tool for a later loan");
            check(text.find("开始加工")!=std::string::npos && text.find("结束研习")!=std::string::npos,"visible NPC activities must be explained");
        }},
        {"late_request_can_be_refused_without_transfer",[] {
            Core c(make_sf0()); c.advance_to(90); play(c,borrow_input+"0\n");
            check(c.state().actors.at("player").money==20 && c.state().loans.empty(),"conflicting long request must not be auto-accepted");
        }}
    };
    int failed = 0;
    for (const auto& [name,run] : tests) {
        try { run(); std::cout << "PASS " << name << '\n'; }
        catch (const std::exception& e) { ++failed; std::cout << "FAIL " << name << ": " << e.what() << '\n'; }
    }
    std::cout << tests.size()-failed << '/' << tests.size() << " console tests passed\n";
    return failed == 0 ? 0 : 1;
}
