#include "interaction/npc.hpp"
#include <functional>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace interaction;
namespace {
void check(bool ok,const char* why) { if (!ok) throw std::runtime_error(why); }
template<class F> void rejects(F f) { bool rejected=false; try { f(); } catch (const std::exception&) { rejected=true; } check(rejected,"invalid state must be rejected"); }
Command cmd(const std::string& id,const std::string& actor,Kind kind) { Command c; c.id=id; c.actor=actor; c.kind=kind; return c; }
void finish(Core& c,const Command& command) {
    const auto r=c.submit(command); check(r.status==Status::Running,r.reason.c_str());
    c.advance_to(c.state().actions.at(r.action_id).completes_at);
    check(c.state().receipts.at(command.id).status==Status::Succeeded,"action must complete");
}
void make_offer(Core& c) {
    auto m=cmd("move","player",Kind::Move); m.destination={-2,0}; finish(c,m);
    auto o=cmd("offer","player",Kind::MakeLoanOffer); o.other="lan"; o.item="furnace"; o.offer="o1"; finish(c,o);
}
World fixture() { auto w=make_sf0(); w.npcs["lan"]={"lan","furnace",80,120,1}; return w; }
}
int main() {
    const std::vector<std::pair<const char*,std::function<void()>>> tests{
        {"counter_requires_new_consent",[] {
            Core c(fixture()); make_offer(c);
            auto counter=cmd("counter","lan",Kind::CounterLoanOffer); counter.offer="o1"; counter.replacement_offer="o2"; counter.deposit=12; counter.response_code="DEPOSIT";
            finish(c,counter);
            check(c.state().offers.at("o1").status==OfferStatus::Superseded,"old terms must be terminal");
            check(c.state().offers.at("o2").proposer=="lan" && c.state().offers.at("o2").recipient=="player" && c.state().offers.at("o2").revision==2,"new terms need opposite party consent");
            check(c.state().actors.at("player").money==20 && c.state().loans.empty(),"counter must not pay or deliver");
            auto old=cmd("old_accept","lan",Kind::AcceptLoanOffer); old.offer="o1";
            check(c.submit(old).status==Status::Failed,"superseded offer cannot execute");
            auto accept=cmd("new_accept","player",Kind::AcceptLoanOffer); accept.offer="o2"; accept.offer_revision=2; finish(c,accept);
            check(c.state().actors.at("player").money==6 && c.state().loans.at("loan/o2").deposit_paid==12,"only agreed revised amount is paid");
            c.submit(counter); check(c.state().offers.size()==2,"duplicate counter cannot create another revision");
        }},
        {"declining_an_offer_has_no_transfer",[] {
            Core c(fixture()); make_offer(c); auto d=cmd("decline","lan",Kind::DeclineLoanOffer); d.offer="o1"; finish(c,d);
            check(c.state().offers.at("o1").status==OfferStatus::Declined && c.state().actors.at("player").money==20,"refusal must close without transfer");
            auto a=cmd("accept_after_decline","lan",Kind::AcceptLoanOffer); a.offer="o1"; check(c.submit(a).status==Status::Failed,"declined offer cannot revive");
        }},
        {"counter_and_profile_roundtrip",[] {
            Core c(fixture()); make_offer(c); auto counter=cmd("counter","lan",Kind::CounterLoanOffer); counter.offer="o1"; counter.replacement_offer="o2"; counter.deposit=12;
            const auto r=c.submit(counter); check(r.status==Status::Running,"counter must start"); save_atomic(c.state(),"test_saves/npc_counter.save");
            Core restored(load_snapshot("test_saves/npc_counter.save")); restored.advance_to(restored.state().actions.at(r.action_id).completes_at);
            check(restored.state().npcs.contains("lan") && restored.state().npcs.at("lan").caution==80,"own NPC configuration must persist");
            check(restored.state().offers.at("o2").supersedes=="o1","counter lineage must survive mid-action save");
        }},
        {"legacy_v1_preserves_pending_processing",[] {
            Core c(load_snapshot("../tests/fixtures/m1_v1.save"));
            check(c.state().npcs.contains("lan"),"old scene must acquire default NPC configuration");
            check(c.state().now==22 && c.state().actors.at("player").money==8,"legacy clock and funds must remain exact");
            c.advance_to(37); check(c.state().items.contains("powder/process1") && c.state().items.at("furnace").condition==99,"legacy pending processing must finish once");
        }},
        {"caution_changes_lending_conditions",[] {
            auto w=fixture(); auto r=choose_loan_reply(build_loan_view(w,"lan",{}));
            check(r.kind==ReplyKind::Counter && r.terms.deposit==12,"cautious owner should request more collateral");
            w.npcs.at("lan").caution=20; r=choose_loan_reply(build_loan_view(w,"lan",{}));
            check(r.kind==ReplyKind::Accept && r.terms.deposit==10,"less cautious owner should accept same proposal");
        }},
        {"schedule_shortens_or_refuses_long_loan",[] {
            auto w=fixture(); auto r=choose_loan_reply(build_loan_view(w,"lan",{2,14,180}));
            check(r.kind==ReplyKind::Counter && r.terms.duration==107,"owner should reserve time for own work");
            w.now=80; r=choose_loan_reply(build_loan_view(w,"lan",{2,14,180}));
            check(r.kind==ReplyKind::Decline,"owner should refuse when no useful counter fits");
        }},
        {"other_people_secrets_do_not_change_view",[] {
            auto w=fixture(); const auto before=build_loan_view(w,"lan",{});
            w.actors.at("player").money=0; w.items.at("raw_yan_bad").spoiled=false; w.items.at("raw_yan_bad").quality=Quality::Fine;
            const auto after=build_loan_view(w,"lan",{});
            check(before==after && choose_loan_reply(before)==choose_loan_reply(after),"lender cannot inspect unrelated private state");
        }},
        {"npc_works_while_player_waits",[] {
            Core c(fixture()); const auto notices=advance_with_npcs(c,160);
            check(c.state().actors.at("lan").sessions==1 && c.state().actors.at("lan").progress==10,"NPC must complete its own actual practice");
            check(c.state().items.at("furnace").condition==99 && !c.state().items.contains("raw_lan"),"NPC work must consume real resources");
            check(c.state().actors.at("player").money==20 && !notices.empty(),"waiting must not pay or conceal visible activities");
            advance_with_npcs(c,240); check(c.state().items.at("furnace").condition==99,"completed goal must not refill materials or loop");
        }},
        {"borrower_control_blocks_npc_work_until_return",[] {
            Core c(fixture()); make_offer(c); auto a=cmd("accept","lan",Kind::AcceptLoanOffer); a.offer="o1"; finish(c,a);
            advance_with_npcs(c,160);
            check(c.state().actors.at("lan").sessions==0 && c.state().items.at("furnace").container=="bag_player","NPC cannot duplicate or remotely reclaim its tool");
            auto ret=cmd("return","player",Kind::ReturnItem); ret.loan="loan/o1"; const auto r=c.submit(ret); check(r.status==Status::Running,"return should start");
            advance_with_npcs(c,202);
            check(c.state().actors.at("lan").sessions==1 && c.state().items.at("furnace").condition==99,"actual return should unblock work");
        }},
        {"npc_profile_validation_rejects_invalid_owner",[] {
            auto w=fixture(); w.npcs.at("lan").tool="raw_player"; rejects([&] { Core bad(w); });
        }},
        {"expired_offer_unblocks_work_independently_of_step_size",[] {
            auto w=fixture(); w.actors.at("player").position={-2,0}; Core pending(w);
            auto offer=cmd("pending","player",Kind::MakeLoanOffer); offer.other="lan"; offer.item="furnace"; offer.offer="unanswered"; finish(pending,offer);
            Core large(pending.snapshot()),small(pending.snapshot());
            advance_with_npcs(large,200);
            for (SimTime t=2;t<=200;++t) advance_with_npcs(small,t);
            check(large.state().actors.at("lan").sessions==1 && small.state().actors.at("lan").sessions==1,"offer expiry must unblock work during large and small time steps");
            for (const auto* state : {&large.state(),&small.state()}) {
                bool found=false;
                for (const auto& [id,a] : state->actions) {
                    (void)id;
                    if (a.command.actor=="lan" && a.command.kind==Kind::Process) { found=true; check(a.starts_at==122,"work must start on the first expired-offer second"); }
                }
                check(found && state->items.at("furnace").condition==99,"one real processing action must occur");
            }
        }}
    };
    int failed=0;
    for (const auto& [name,run]:tests) {
        try { run(); std::cout<<"PASS "<<name<<'\n'; }
        catch(const std::exception& e) { ++failed; std::cout<<"FAIL "<<name<<": "<<e.what()<<'\n'; }
    }
    std::cout<<tests.size()-failed<<'/'<<tests.size()<<" NPC tests passed\n"; return failed==0?0:1;
}
