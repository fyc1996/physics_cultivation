#include "interaction/npc.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <optional>
#include <stdexcept>
namespace interaction {
namespace {
bool busy(const World& w,const std::string& actor) {
    for (const auto& [id,a] : w.actions) {
        (void)id;
        if (a.status==Status::Running && std::find(a.participants.begin(),a.participants.end(),actor)!=a.participants.end()) return true;
    }
    return false;
}
std::optional<std::string> own_item(const World& w,const std::string& owner,ItemKind kind) {
    for (const auto& [id,item] : w.items)
        if (item.owner==owner && item.container=="bag_"+owner && item.kind==kind && !item.spoiled) return id;
    return std::nullopt;
}
SimTime add(SimTime time,SimTime amount) {
    if (time<0 || amount<0 || time>std::numeric_limits<SimTime>::max()-amount) throw std::runtime_error("NPC time overflow");
    return time+amount;
}
SimTime loan_limit(const LoanView& v) {
    if (v.own_use_at<0) return std::numeric_limits<SimTime>::max();
    if (v.own_use_at<=v.expected_delivery || v.own_use_at-v.expected_delivery<=10) return 0;
    return v.own_use_at-v.expected_delivery-10;
}
bool acceptable(LoanTerms t,Money deposit,SimTime limit) {
    return t.fee>=2 && t.deposit>=deposit && t.duration>0 && t.duration<=limit;
}
bool visible(const World& w,const std::string& actor) {
    if (!w.actors.contains("player")) return false;
    const auto a=w.actors.at(actor).position, p=w.actors.at("player").position;
    return std::hypot(a.x-p.x,a.y-p.y)<=18.0;
}
std::string next_command(const World& w) {
    for (std::uint64_t n=1;;++n) {
        const auto id="npc-command-"+std::to_string(n);
        if (!w.receipts.contains(id) && !w.actions.contains("action/"+id)) return id;
    }
}
void review_jobs(Core& c,std::vector<NpcNotice>& notices) {
    std::vector<std::string> ids;
    for (const auto& [id,p] : c.state().npcs) { (void)p; ids.push_back(id); }
    for (const auto& id : ids) {
        const auto profile=c.state().npcs.at(id); const auto actor=c.state().actors.at(id);
        if (profile.work_at<0 || c.state().now<profile.work_at || actor.sessions>=profile.goal_sessions || busy(c.state(),id)) continue;
        bool answering=false;
        for (const auto& [key,o] : c.state().offers) {
            (void)key; if (o.status==OfferStatus::Open && o.recipient==id) answering=true;
        }
        if (answering) continue; // The synchronous interaction adapter resolves this reply before beginning personal work.
        Command command; command.id=next_command(c.state()); command.actor=id;
        if (const auto powder=own_item(c.state(),id,ItemKind::Powder)) {
            const auto quality=c.state().items.at(*powder).quality;
            const int gain=quality==Quality::Low?3:quality==Quality::Fine?15:10;
            if (actor.progress>std::numeric_limits<std::int64_t>::max()-gain) continue;
            command.kind=Kind::UsePowder; command.item=*powder;
        } else {
            const auto raw=own_item(c.state(),id,ItemKind::Raw); const auto& tool=c.state().items.at(profile.tool);
            if (!raw || !actor.knows_recipe || actor.processing<30 || tool.container!="bag_"+id || tool.condition<1 || tool.cracked) continue;
            command.kind=Kind::Process; command.item=profile.tool; command.material=*raw;
        }
        const SimTime duration=command.kind==Kind::Process?30:10;
        if (c.state().now>std::numeric_limits<SimTime>::max()-duration) continue;
        const auto receipt=c.submit(command);
        if (receipt.status==Status::Running && visible(c.state(),id)) notices.push_back({id,command.kind,true,c.state().now});
    }
}
}
LoanView build_loan_view(const World& w,const std::string& npc,LoanTerms requested,SimTime approach_seconds) {
    const auto& profile=w.npcs.at(npc); const auto& self=w.actors.at(npc); const auto& tool=w.items.at(profile.tool);
    LoanView view; view.requested=requested; view.caution=profile.caution; view.now=w.now;
    view.expected_delivery=add(add(w.now,approach_seconds),3); view.busy=busy(w,npc);
    view.controls_tool=tool.owner==npc && tool.container=="bag_"+npc && tool.condition>0 && !tool.cracked;
    if (self.sessions<profile.goal_sessions && profile.work_at>=0 && own_item(w,npc,ItemKind::Raw)) view.own_use_at=profile.work_at;
    return view;
}
std::vector<LoanReply> loan_candidates(const LoanView& v) {
    std::vector<LoanReply> result{{ReplyKind::Decline,v.requested,"TERMS"}};
    if (v.busy) { result.front().reason="BUSY"; return result; }
    if (!v.controls_tool) { result.front().reason="NO_TOOL"; return result; }
    if (v.caution<0 || v.caution>100 || v.requested.fee<0 || v.requested.deposit<0 || v.requested.duration<=0) return result;
    const Money deposit=static_cast<Money>(std::llround(10.0+6.0*(v.caution/100.0-0.5)));
    const SimTime limit=loan_limit(v);
    if (acceptable(v.requested,deposit,limit)) result.push_back({ReplyKind::Accept,v.requested,"ACCEPT"});
    else {
        if (v.requested.duration>limit) result.front().reason="OWN_USE";
        auto add_counter=[&](LoanTerms terms,const char* reason) {
            if (terms!=v.requested && acceptable(terms,deposit,limit)) result.push_back({ReplyKind::Counter,terms,reason});
        };
        auto terms=v.requested;
        if (terms.duration>limit && limit>=40) { terms.duration=limit; add_counter(terms,"OWN_USE"); }
        terms=v.requested; if (terms.deposit<deposit) { terms.deposit=deposit; add_counter(terms,"DEPOSIT"); }
        terms=v.requested; if (terms.fee<2) { terms.fee=2; add_counter(terms,"FEE"); }
    }
    return result;
}
LoanReply choose_loan_reply(const LoanView& v) {
    const auto candidates=loan_candidates(v);
    for (const auto& candidate : candidates) if (candidate.kind==ReplyKind::Accept) return candidate;
    for (const auto& candidate : candidates) if (candidate.kind==ReplyKind::Counter) return candidate;
    return candidates.front();
}
std::vector<NpcNotice> advance_with_npcs(Core& c,SimTime target) {
    if (target<c.state().now) throw std::runtime_error("cannot move NPC time backwards");
    std::vector<NpcNotice> notices;
    c.advance_to(c.state().now); review_jobs(c,notices);
    while (c.state().now<target) {
        SimTime next=target;
        for (const auto& [id,a] : c.state().actions) {
            (void)id; if (a.status==Status::Running && a.completes_at>c.state().now) next=std::min(next,a.completes_at);
        }
        for (const auto& [id,p] : c.state().npcs) {
            if (c.state().actors.at(id).sessions<p.goal_sessions && p.work_at>c.state().now) next=std::min(next,p.work_at);
        }
        for (const auto& [id,o] : c.state().offers) {
            (void)id;
            if (o.status==OfferStatus::Open && o.expires_at>=c.state().now)
                next=std::min(next,o.expires_at+1);
        }
        std::vector<Action> finishing;
        for (const auto& [id,a] : c.state().actions) {
            (void)id;
            if (a.status==Status::Running && a.completes_at==next && c.state().npcs.contains(a.command.actor) &&
                (a.command.kind==Kind::Process || a.command.kind==Kind::UsePowder)) finishing.push_back(a);
        }
        c.advance_to(next);
        for (const auto& action : finishing)
            if (c.state().actions.at(action.id).status==Status::Succeeded && visible(c.state(),action.command.actor))
                notices.push_back({action.command.actor,action.command.kind,false,c.state().now});
        review_jobs(c,notices);
    }
    return notices;
}
}
