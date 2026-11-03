#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define ORT_API_MANUAL_INIT
#include <windows.h>
#include "onnxruntime_cxx_api.h"
#include "interaction/core.hpp"
#include "interaction/npc.hpp"
#include <algorithm>
#include <memory>
#include <sstream>
#include <stdexcept>

using namespace interaction;
#define API extern "C" __declspec(dllexport)
namespace {
struct Env {
    std::unique_ptr<Core> core;
    int serial=0, delay=0, caution=50, payment_failures=0;
    long long initial_money=0;
    SimTime work=120;
    LoanTerms requested;
    std::string offer, text, feedback="request_received";
    std::vector<std::string> ledger;
    Command command(const std::string& actor,Kind kind) {
        Command c; c.id="pl-"+std::to_string(++serial); c.actor=actor; c.kind=kind; return c;
    }
    void record(const std::string& action,int status) {
        const auto& w=core->state();
        std::ostringstream s;
        s<<"{\"at\":"<<w.now<<",\"action\":\""<<action<<"\",\"status\":"<<status
         <<",\"owner_money\":"<<w.actors.at("lan").money<<",\"borrower_money\":"<<w.actors.at("player").money
         <<",\"tool_container\":\""<<w.items.at("furnace").container<<"\",\"condition\":"<<w.items.at("furnace").condition
         <<",\"items\":"<<w.items.size()<<",\"owner_sessions\":"<<w.actors.at("lan").sessions<<",\"inventory\":{";
        bool first=true;
        for(const auto& [id,item]:w.items) {
            if(!first) s<<','; first=false;
            s<<'"'<<id<<"\":{\"kind\":"<<static_cast<int>(item.kind)<<",\"owner\":\""<<item.owner
             <<"\",\"container\":\""<<item.container<<"\",\"condition\":"<<item.condition<<"}";
        }
        s<<"}}";
        ledger.push_back(s.str());
    }
    bool run(Command c) {
        auto r=core->submit(c);
        if(r.status==Status::Running) {
            core->advance_to(core->state().actions.at(r.action_id).completes_at);
            r=core->state().receipts.at(c.id);
        }
        if(c.kind==Kind::AcceptLoanOffer && r.status==Status::Failed && r.reason=="insufficient funds") ++payment_failures;
        record(c.id,static_cast<int>(r.status));
        return r.status==Status::Succeeded;
    }
    void request(long long fee,long long deposit,long long duration) {
        if(fee<0 || fee>100 || deposit<0 || deposit>100 || duration<1 || duration>600) throw std::runtime_error("bad terms");
        requested={fee,deposit,duration};
        auto c=command("player",Kind::MakeLoanOffer); c.other="lan"; c.item="furnace";
        c.offer="offer-"+std::to_string(serial); c.fee=fee; c.deposit=deposit; c.duration=duration;
        offer=c.offer; if(!run(c)) throw std::runtime_error("cannot make request");
        feedback="request_received";
    }
    const char* observe() {
        const auto& w=core->state(); const auto& a=w.actors.at("lan"); const auto& f=w.items.at("furnace");
        int late=0, ontime=0; long long lateness=0;
        for(const auto& [id,l]:w.loans) {
            (void)id;
            if(l.lender=="lan" && l.borrower=="player" && l.returned_at>=0) {
                if(l.returned_at>l.due_at) { ++late; lateness+=l.returned_at-l.due_at; } else ++ontime;
            }
        }
        std::ostringstream s;
        // Projection deliberately never reads crack, other inventories, funds or driver delay.
        s<<"{\"now\":"<<w.now<<",\"own_money\":"<<a.money<<",\"caution\":"<<caution
         <<",\"own_use_at\":"<<(a.sessions<1?work:-1)<<",\"sessions\":"<<a.sessions
         <<",\"tool_held\":"<<(f.container=="bag_lan"?"true":"false")
         <<",\"condition_seen\":"<<f.condition<<",\"requested\":{\"fee\":"<<requested.fee
         <<",\"deposit\":"<<requested.deposit<<",\"duration\":"<<requested.duration
         <<"},\"feedback\":\""<<feedback<<"\",\"late_count\":"<<late<<",\"on_time_count\":"<<ontime<<",\"observed_lateness\":"<<lateness<<",\"payment_failures\":"<<payment_failures<<"}";
        text=s.str(); return text.c_str();
    }
};
struct Model {
    HMODULE library;
    Ort::Env env{ORT_LOGGING_LEVEL_WARNING,"PL1"};
    Ort::SessionOptions options;
    std::unique_ptr<Ort::Session> session;
    explicit Model(const wchar_t* path,HMODULE lib):library(lib) {
        options.SetIntraOpNumThreads(1); options.SetInterOpNumThreads(1);
        options.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
        session=std::make_unique<Ort::Session>(env,path,options);
    }
};
}
API void* pl_create() { return new Env(); }
API void pl_destroy(void* p) { delete static_cast<Env*>(p); }
API int pl_reset(void* p,int caution,long long work,int own_money,int borrower_money,int crack,int delay,
                 long long fee,long long deposit,long long duration) {
    try {
        if(caution<0 || caution>100 || work< -1 || work>2000 || own_money<0 || borrower_money<0 || delay<0 || delay>120) return 0;
        auto& e=*static_cast<Env*>(p); e.serial=0; e.payment_failures=0; e.delay=delay; e.caution=caution; e.work=work; e.ledger.clear();
        auto w=make_sf0(); w.actors.at("player").position={-2,0}; w.actors.at("qi").position={-2,0};
        w.actors.at("lan").money=own_money; w.actors.at("player").money=borrower_money;
        w.npcs.at("lan").caution=caution; w.npcs.at("lan").work_at=work;
        w.items.at("furnace").cracked=crack!=0;
        e.initial_money=0; for(const auto& [id,a]:w.actors) { (void)id; e.initial_money+=a.money; }
        e.core=std::make_unique<Core>(w); e.record("reset",1); e.request(fee,deposit,duration); return 1;
    } catch(...) { return 0; }
}
API const char* pl_observe(void* p) { return static_cast<Env*>(p)->observe(); }
API int pl_request(void* p,long long fee,long long deposit,long long duration) {
    try { static_cast<Env*>(p)->request(fee,deposit,duration); return 1; } catch(...) { return 0; }
}
API int pl_step(void* p,int kind,long long fee,long long deposit,long long duration) {
    try {
        auto& e=*static_cast<Env*>(p);
        if(kind<0 || kind>2 || fee<0 || fee>100 || deposit<0 || deposit>100 || duration<1 || duration>600) return 0;
        auto c=e.command("lan",kind==0?Kind::DeclineLoanOffer:kind==1?Kind::AcceptLoanOffer:Kind::CounterLoanOffer);
        c.offer=e.offer; c.offer_revision=e.core->state().offers.at(e.offer).revision;
        c.fee=fee; c.deposit=deposit; c.duration=duration; c.replacement_offer="counter-"+std::to_string(e.serial);
        const bool responded=e.run(c);
        if(responded && kind==2) {
            e.offer=c.replacement_offer;
            auto a=e.command("player",Kind::AcceptLoanOffer); a.offer=e.offer; a.offer_revision=e.core->state().offers.at(e.offer).revision;
            e.run(a); // Scripted borrower attempts, never fabricates consent/payment.
        }
        const auto loan_id="loan/"+e.offer;
        bool delivered=e.core->state().loans.contains(loan_id);
        if(delivered) {
            if(e.core->state().items.contains("raw_player")) {
                auto a=e.command("player",Kind::Process); a.item="furnace"; a.material="raw_player";
                if(e.run(a)) {
                    auto u=e.command("player",Kind::UsePowder); u.item="powder/"+a.id; e.run(u);
                }
            }
            const auto due=e.core->state().loans.at(loan_id).due_at;
            e.core->advance_to(std::max(e.core->state().now,due-2+e.delay)); e.record("borrower_wait",1);
            auto r=e.command("player",Kind::ReturnItem); r.loan=loan_id; r.to_slot=false;
            const bool returned=e.run(r);
            const auto& l=e.core->state().loans.at(loan_id);
            if(returned && l.deposit_paid>0) { auto f=e.command("lan",Kind::Refund); f.loan=loan_id; f.amount=l.deposit_paid; e.run(f); }
        }
        // No completion-forcing horizon: resume owner only at the current clock.
        advance_with_npcs(*e.core,e.core->state().now); e.record("owner_review",1);
        validate_world(e.core->state());
        e.feedback=delivered?"loan_returned":"no_delivery";
        return 1;
    } catch(...) { return 0; }
}
API const char* pl_debug(void* p) {
    auto& e=*static_cast<Env*>(p); const auto& w=e.core->state();
    long long total=0; for(const auto& [id,a]:w.actors) { (void)id; total+=a.money; }
    std::ostringstream s;
    s<<"{\"now\":"<<w.now<<",\"initial_money_total\":"<<e.initial_money<<",\"money_total\":"<<total
     <<",\"owner_money\":"<<w.actors.at("lan").money<<",\"borrower_money\":"<<w.actors.at("player").money
     <<",\"owner_sessions\":"<<w.actors.at("lan").sessions<<",\"borrower_sessions\":"<<w.actors.at("player").sessions
     <<",\"condition\":"<<w.items.at("furnace").condition<<",\"tool_container\":\""<<w.items.at("furnace").container<<"\",\"loans\":[";
    bool first=true;
    for(const auto& [id,l]:w.loans) {
        (void)id; if(!first) s<<','; first=false;
        s<<"{\"complete\":"<<(l.complete()?"true":"false")<<",\"overdue\":"<<(l.overdue?"true":"false")
         <<",\"due_at\":"<<l.due_at<<",\"returned_at\":"<<l.returned_at<<",\"deposit\":"<<l.deposit_paid<<",\"refunded\":"<<l.refunded<<"}";
    }
    s<<"],\"ledger\":["; first=true;
    for(const auto& row:e.ledger) { if(!first) s<<','; first=false; s<<row; }
    s<<"],\"commands\":["; first=true;
    for(const auto& [id,a]:w.actions) {
        if(!first) s<<','; first=false;
        s<<"{\"id\":\""<<id<<"\",\"actor\":\""<<a.command.actor<<"\",\"kind\":"<<static_cast<int>(a.command.kind)
         <<",\"start\":"<<a.starts_at<<",\"end\":"<<a.completes_at<<",\"status\":"<<static_cast<int>(a.status)<<"}";
    }
    s<<"]}"; e.text=s.str(); return e.text.c_str();
}
API int pl_save(void* p,const wchar_t* path) {
    try { save_atomic(static_cast<Env*>(p)->core->state(),path); return 1; } catch(...) { return 0; }
}
API void* pl_model_load(const wchar_t* model,const wchar_t* dll) {
    try {
        const auto lib=LoadLibraryW(dll); if(!lib) return nullptr;
        const auto get_api=reinterpret_cast<const OrtApiBase* (ORT_API_CALL*)()>(GetProcAddress(lib,"OrtGetApiBase"));
        if(!get_api) { FreeLibrary(lib); return nullptr; }
        Ort::InitApi(get_api()->GetApi(ORT_API_VERSION));
        return new Model(model,lib);
    } catch(...) { return nullptr; }
}
API void pl_model_destroy(void* p) {
    if(!p) return; auto* m=static_cast<Model*>(p); const auto lib=m->library; delete m; FreeLibrary(lib);
}
API int pl_score(void* p,float* input,long long rows,long long cols,float* output) {
    try {
        if(!p || rows<1 || cols<1) return 0;
        if(static_cast<Model*>(p)->session->GetInputTypeInfo(0).GetTensorTypeAndShapeInfo().GetShape().at(1)!=cols) return 0;
        auto& m=*static_cast<Model*>(p); const int64_t shape[]={rows,cols};
        auto mem=Ort::MemoryInfo::CreateCpu(OrtArenaAllocator,OrtMemTypeDefault);
        auto tensor=Ort::Value::CreateTensor<float>(mem,input,static_cast<size_t>(rows*cols),shape,2);
        const char* names[]={"features"}; const char* outs[]={"scores"};
        auto result=m.session->Run(Ort::RunOptions{nullptr},names,&tensor,1,outs,1);
        std::copy_n(result[0].GetTensorData<float>(),rows,output); return 1;
    } catch(...) { return 0; }
}

API int pl_advance(void* p,long long at) {
    try {
        auto& e=*static_cast<Env*>(p);
        if(at<e.core->state().now) return 0;
        advance_with_npcs(*e.core,at); e.record("advance",1); return 1;
    } catch(...) { return 0; }
}
API long long pl_claim(void* p,long long at,long long duration) {
    try {
        auto& e=*static_cast<Env*>(p);
        if(at<0 || duration<1 || duration>600) return -1;
        // Explicit experiment driver honors a previously known other-person arrangement.
        advance_with_npcs(*e.core,std::max(e.core->state().now,at));
        auto o=e.command("qi",Kind::MakeLoanOffer); o.other="lan"; o.item="furnace";
        o.offer="claim-"+std::to_string(e.serial); o.fee=0; o.deposit=0; o.duration=duration;
        if(!e.run(o)) return -1;
        auto a=e.command("lan",Kind::AcceptLoanOffer); a.offer=o.offer;
        if(!e.run(a)) return -1;
        const auto loan="loan/"+o.offer;
        const auto delivered=e.core->state().loans.at(loan).delivered_at;
        // Qi's actual furnace use uses finite existing materials; success is not assumed.
        if(e.core->state().items.contains("raw_qi")) {
            auto use=e.command("qi",Kind::Process); use.item="furnace"; use.material="raw_qi"; e.run(use);
        }
        const auto due=e.core->state().loans.at(loan).due_at;
        e.core->advance_to(std::max(e.core->state().now,due-2));
        auto r=e.command("qi",Kind::ReturnItem); r.loan=loan; e.run(r);
        advance_with_npcs(*e.core,e.core->state().now); e.record("claim_return",1);
        validate_world(e.core->state()); return delivered;
    } catch(...) { return -1; }
}
