#include "interaction/model.hpp"
#include <chrono>
#include <fstream>
#include <sstream>
#include <stdexcept>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif
namespace interaction {
LoanDecision model_loan_decision(const LoanView& view,const ModelTransport& transport) {
    const auto start=std::chrono::steady_clock::now();
    LoanDecision result;
    try {
        const auto candidates=loan_candidates(view);
        const auto selected=transport(view,candidates);
        if (!selected.error.empty()) result.fallback_reason=selected.error;
        else if (selected.candidate<0 || static_cast<std::size_t>(selected.candidate)>=candidates.size()) result.fallback_reason="invalid_candidate";
        else {
            result.reply=candidates.at(static_cast<std::size_t>(selected.candidate)); result.used_model=true;
            result.prompt_tokens=selected.prompt_tokens; result.completion_tokens=selected.completion_tokens;
        }
    } catch (const std::exception&) { result.fallback_reason="transport_error"; }
    if (!result.used_model) result.reply=choose_loan_reply(view);
    result.elapsed_ms=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-start).count();
    return result;
}
namespace {
const char* reply_name(ReplyKind kind) {
    switch (kind) { case ReplyKind::Accept: return "accept"; case ReplyKind::Counter: return "counter"; default: return "decline"; }
}
void write_terms(std::ostream& out,LoanTerms t) {
    out<<"{\"fee\":"<<t.fee<<",\"deposit\":"<<t.deposit<<",\"duration\":"<<t.duration<<'}';
}
void write_request(const std::filesystem::path& path,const LoanView& v,const std::vector<LoanReply>& candidates) {
    std::ofstream out(path,std::ios::binary|std::ios::trunc); out.exceptions(std::ios::badbit|std::ios::failbit);
    out<<"{\"npc\":\"Lan\",\"caution\":"<<v.caution<<",\"busy\":"<<(v.busy?"true":"false")
       <<",\"controls_tool\":"<<(v.controls_tool?"true":"false")<<",\"now\":"<<v.now
       <<",\"expected_delivery\":"<<v.expected_delivery<<",\"own_use_at\":"<<v.own_use_at<<",\"requested\":";
    write_terms(out,v.requested); out<<",\"candidates\":[";
    for (std::size_t i=0;i<candidates.size();++i) {
        if (i) out<<',';
        out<<"{\"id\":"<<i<<",\"action\":\""<<reply_name(candidates[i].kind)<<"\",\"terms\":";
        write_terms(out,candidates[i].terms); out<<'}';
    }
    out<<"]}"; out.close();
}
bool run_bridge(const std::filesystem::path& bridge,const std::filesystem::path& request,
                const std::filesystem::path& response,int port) {
#ifdef _WIN32
    wchar_t system[MAX_PATH]{};
    if (!GetSystemDirectoryW(system,MAX_PATH)) return false;
    const auto executable=std::filesystem::path(system)/L"WindowsPowerShell/v1.0/powershell.exe";
    // File paths cannot contain quotes on Windows. Pass directly to CreateProcess, never through cmd.exe.
    const auto quote=[](const std::filesystem::path& path) { return L"\""+path.wstring()+L"\""; };
    auto command=quote(executable)+L" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "+quote(bridge)
        +L" -RequestPath "+quote(request)+L" -ResponsePath "+quote(response)+L" -Port "+std::to_wstring(port);
    STARTUPINFOW startup{}; startup.cb=sizeof(startup); PROCESS_INFORMATION process{};
    if (!CreateProcessW(executable.c_str(),command.data(),nullptr,nullptr,FALSE,CREATE_NO_WINDOW,nullptr,nullptr,&startup,&process)) return false;
    CloseHandle(process.hThread);
    const auto status=WaitForSingleObject(process.hProcess,15000);
    if (status!=WAIT_OBJECT_0) {
        TerminateProcess(process.hProcess,1); WaitForSingleObject(process.hProcess,1000); CloseHandle(process.hProcess); return false;
    }
    DWORD code=1; GetExitCodeProcess(process.hProcess,&code); CloseHandle(process.hProcess); return code==0;
#else
    (void)bridge; (void)request; (void)response; (void)port; return false;
#endif
}
}
LocalLoanModel::LocalLoanModel(std::filesystem::path bridge,std::filesystem::path session,int port)
    :bridge_(std::filesystem::absolute(bridge)),session_(std::filesystem::absolute(session)),port_(port) {
    if (!std::filesystem::is_regular_file(bridge_) || port_<1 || port_>65535) throw std::runtime_error("invalid local model configuration");
    std::filesystem::create_directories(session_);
}
LoanDecision LocalLoanModel::decide(const LoanView& view) {
    return model_loan_decision(view,[&](const LoanView& v,const std::vector<LoanReply>& candidates) {
        const auto name="decision-"+std::to_string(++request_);
        const auto request=session_/(name+".request.json"),response=session_/(name+".reply.txt");
        if (std::filesystem::exists(request) || std::filesystem::exists(response)) throw std::runtime_error("request already exists");
        write_request(request,v,candidates);
        if (!run_bridge(bridge_,request,response,port_)) return ModelSelection{-1,"bridge_timeout_or_exit",0,0};
        if (!std::filesystem::is_regular_file(response) || std::filesystem::file_size(response)>1024) return ModelSelection{-1,"missing_or_large_reply",0,0};
        std::ifstream in(response,std::ios::binary); std::string status; in>>status;
        ModelSelection selected;
        if (status!="ok") { selected.error="http_or_format_error"; return selected; }
        if (!(in>>selected.candidate>>selected.prompt_tokens>>selected.completion_tokens) || selected.prompt_tokens<0 || selected.completion_tokens<0)
            return ModelSelection{-1,"invalid_reply",0,0};
        std::string extra; if (in>>extra) return ModelSelection{-1,"invalid_reply",0,0};
        return selected;
    });
}
}
