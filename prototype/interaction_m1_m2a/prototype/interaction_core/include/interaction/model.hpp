#pragma once
#include "interaction/npc.hpp"
#include <functional>

namespace interaction {
struct ModelSelection {
    int candidate = -1;
    std::string error;
    int prompt_tokens = 0, completion_tokens = 0;
};
struct LoanDecision {
    LoanReply reply;
    bool used_model = false;
    std::string fallback_reason;
    std::int64_t elapsed_ms = 0;
    int prompt_tokens = 0, completion_tokens = 0;
};
using ModelTransport = std::function<ModelSelection(const LoanView&,const std::vector<LoanReply>&)>;
using LoanChooser = std::function<LoanDecision(const LoanView&)>;
LoanDecision model_loan_decision(const LoanView& view,const ModelTransport& transport);
class LocalLoanModel {
public:
    LocalLoanModel(std::filesystem::path bridge,std::filesystem::path session,int port);
    LoanDecision decide(const LoanView& view);
private:
    std::filesystem::path bridge_,session_;
    int port_;
    std::uint64_t request_ = 0;
};
}
