#include "interaction/console.hpp"
#include <iostream>
#include <sstream>
#include <stdexcept>
using namespace interaction;
namespace {
void check(bool value,const char* message) { if (!value) throw std::runtime_error(message); }
const ModelTransport decline=[](const LoanView&,const std::vector<LoanReply>&) {
    return ModelSelection{0,"",123,7};
};
std::string play(Core& core,const std::string& input,const ModelTransport& transport) {
    std::istringstream in(input); std::ostringstream out;
    run_interactive(core,in,out,"test_saves/model.save",[&](const LoanView& view) { return model_loan_decision(view,transport); });
    return out.str();
}
}
int main() {
    const std::vector<std::pair<const char*,std::function<void()>>> tests{
        {"model_choice_overrides_rule_preference",[] {
            const auto view=build_loan_view(make_sf0(),"lan",{});
            check(choose_loan_reply(view).kind==ReplyKind::Counter,"fixture must prefer counter in rule mode");
            const auto decision=model_loan_decision(view,decline);
            check(decision.used_model && decision.reply.kind==ReplyKind::Decline,"actual model selection must win over rule preference");
            check(decision.prompt_tokens==123 && decision.completion_tokens==7,"report actual usage");
        }},
        {"invalid_selection_falls_back",[] {
            const auto view=build_loan_view(make_sf0(),"lan",{});
            const auto decision=model_loan_decision(view,[](const LoanView&,const std::vector<LoanReply>&) { return ModelSelection{99,"",0,0}; });
            check(!decision.used_model && decision.reply==choose_loan_reply(view) && decision.fallback_reason=="invalid_candidate","out-of-range model output must be rejected explicitly");
        }},
        {"transport_failure_is_visible_and_safe",[] {
            Core core(make_sf0());
            const auto text=play(core,"1\n1\n0\n0\n",[](const LoanView&,const std::vector<LoanReply>&) -> ModelSelection { throw std::runtime_error("offline"); });
            check(text.find("[规则回退]")!=std::string::npos,"failure cannot pretend to be model decision");
            check(core.state().now==0 && core.state().loans.empty() && core.state().actors.at("player").money==20,"decision failure alone must not transfer assets or advance time");
        }},
        {"model_decline_reaches_actual_custom_offer",[] {
            Core core(make_sf0()); const auto text=play(core,"1\n1\n2\n2\n14\n60\n1\n0\n",decline);
            check(text.find("[模型决策]")!=std::string::npos && text.find("[规则回退]")==std::string::npos,"real model source must be shown");
            check(core.state().offers.size()==1 && core.state().offers.begin()->second.status==OfferStatus::Declined,"model refusal must execute rather than rule accept");
            check(core.state().loans.empty() && core.state().actors.at("player").money==20,"refusal cannot lend or charge");
        }}
    };
    int failed=0;
    for (const auto& [name,test] : tests) {
        try { test(); std::cout<<"PASS "<<name<<'\n'; }
        catch (const std::exception& e) { ++failed; std::cout<<"FAIL "<<name<<": "<<e.what()<<'\n'; }
    }
    std::cout<<tests.size()-failed<<'/'<<tests.size()<<" model tests passed\n"; return failed==0?0:1;
}
