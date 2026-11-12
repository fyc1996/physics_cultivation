#pragma once
#include "interaction/core.hpp"

namespace interaction {
struct LoanTerms {
    Money fee = 2, deposit = 10;
    SimTime duration = 60;
    bool operator==(const LoanTerms&) const = default;
};
struct LoanView {
    LoanTerms requested;
    int caution = 50;
    bool busy = false, controls_tool = false;
    SimTime now = 0, expected_delivery = 0, own_use_at = -1;
    bool operator==(const LoanView&) const = default;
};
enum class ReplyKind { Accept, Counter, Decline };
struct LoanReply {
    ReplyKind kind = ReplyKind::Decline;
    LoanTerms terms;
    std::string reason;
    bool operator==(const LoanReply&) const = default;
};
struct NpcNotice { std::string actor; Kind activity = Kind::Process; bool started = false; SimTime time = 0; };
LoanView build_loan_view(const World& world, const std::string& npc, LoanTerms requested,
                         SimTime approach_seconds = 0);
std::vector<LoanReply> loan_candidates(const LoanView& view);
LoanReply choose_loan_reply(const LoanView& view);
std::vector<NpcNotice> advance_with_npcs(Core& core, SimTime target);
}
