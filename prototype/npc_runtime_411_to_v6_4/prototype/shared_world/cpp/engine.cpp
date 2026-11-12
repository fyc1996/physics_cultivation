#include "engine.hpp"
#include "cultivation/save.hpp"
#include <algorithm>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <random>
#include <type_traits>
#include <cassert>

namespace shared {
namespace {
void need(bool ok, const char* why) { if (!ok) throw std::invalid_argument(why); }
std::string aid(int i) { return "npc-"+std::to_string(i); }
cultivation::World initial_growth(int count, int seed) {
    need(count>=2 && count<=2000, "population_range_2_2000");
    auto w=cultivation::make_growth_fixture(); auto base=w.actors.begin()->second;
    w.actors.clear(); w.environments.clear(); w.random_seed=static_cast<std::uint64_t>(seed);
    cultivation::Environment e; e.id="env.shared_e1"; e.location=base.location; e.capacity=std::min(210,count/2);
    for(int i=0;i<count;++i) {
        auto a=base; a.id=aid(i); a.method_id=i%3==0 ? "method.red_furnace" : "method.clear_balance";
        a.history_ref="INITIAL_HISTORY/shared-test-0.1/chapter-control-before-T0";
        a.birth_at=w.now-(16+i%30)*cultivation::year; a.roots={50,50,50,50,50};
        w.actors.emplace(a.id,a); e.access.insert(a.id);
    }
    w.environments.emplace(e.id,e); return w;
}
void bag_out(std::ostream& o,const Bag& b) { o<<'['; for(int i=0;i<4;++i) { if(i)o<<','; o<<b[i]; } o<<']'; }
bool inputs(const Bag& b) { for(int i=0;i<3;++i) if(b[i]<recipe[i]) return false; return true; }
void subtract(Bag& b) { for(int i=0;i<3;++i)b[i]-=recipe[i]; }
}
World::World(int count,int seed,int scarcity):catalog_(cultivation::compiled_catalog()),growth_(initial_growth(count,seed),catalog_),seed_(seed),scarcity_(scarcity) {
    need(scarcity>=1 && scarcity<=20,"scarcity_range_1_20");
    std::mt19937 rng(static_cast<unsigned int>(seed));
    for(int i=0;i<count;++i) {
        Person p; p.money=20+rng()%21; p.ink=i%2==0;
        if(i%4==0)p.inventory=recipe;
        else if(i%4==1)p.inventory[0]=2000;
        else if(i%4==2)p.inventory[1]=200;
        else p.inventory[2]=2;
        money_initial_+=p.money; people_.push_back(p);
        for(int j=0;j<4;++j)initial_[j]+=p.inventory[j];
    }
    stock_={static_cast<I>(count)*1000/scarcity,static_cast<I>(count)*100/scarcity,static_cast<I>(count)/scarcity,0};
    for(int j=0;j<4;++j)initial_[j]+=stock_[j]; validate();
}
bool World::busy(int a) const {
    if(!growth_.state().actors.at(aid(a)).active_action.empty())return true;
    for(const auto& [id,j]:jobs_) { (void)id; if(j.actor==a || (j.kind=="learn" && j.owner==a))return true; }
    return false;
}
bool World::workstation() const {
    return std::any_of(jobs_.begin(),jobs_.end(),[](const auto& v){return v.second.kind=="process";});
}
void World::emit(std::string kind,int actor,int other,int ref,int item,I quantity,I money) {
    need(events_.size()<100000,"event_limit");
    events_.push_back({++sequence_,now(),std::move(kind),actor,other,ref,item,quantity,money});
}
void World::refund(Offer& o) {
    if(o.kind=="commission") {
        auto& p=people_.at(o.maker); p.money+=o.price;
        for(int j=0;j<4;++j) {p.inventory[j]+=o.escrow[j]; o.escrow[j]=0;}
    }
}
void World::record_progress(const Job& j) {
    if(j.kind!="cultivate" || j.commit_sequence<=0)return;
    const auto delta=growth_.state().actors.at(aid(j.actor)).progress.progress-j.progress_before;
    if(delta>0)emit("CultivationProgress",j.actor,-1,static_cast<int>(j.commit_sequence),-1,delta);
}
Receipt World::apply(const Request& r) {
    need(r.actor>=0 && static_cast<std::size_t>(r.actor)<people_.size(),"unknown_actor");
    need(r.item>=0 && r.item<4 && r.quantity>=0 && r.quantity<=1000000 && r.price>=0 && r.price<=10000,"argument_range");
    auto& p=people_.at(r.actor);
    need(growth_.state().actors.at(aid(r.actor)).alive,"actor_dead");
    if(r.verb=="continue") {need(busy(r.actor),"no_running_plan");emit("Continued",r.actor);return {true,{},-1};}
    if(r.verb=="accept" || r.verb=="decline" || r.verb=="withdraw") {
        need(offers_.contains(r.target),"unknown_offer"); auto& o=offers_.at(r.target);
        need(o.status=="open" && o.expires>now(),"offer_closed");
        if(r.verb=="withdraw") {
            need(o.maker==r.actor,"not_maker"); refund(o); o.status="withdrawn";
            emit("Withdrawn",r.actor,-1,o.id); return {true,{},o.id};
        }
        need(o.maker!=r.actor && !o.declined.contains(r.actor),"not_counterparty");
        if(r.verb=="decline") {
            o.declined.insert(r.actor); emit("Declined",r.actor,o.maker,o.id); return {true,{},o.id};
        }
        need(!busy(r.actor),"actor_busy");
        auto& maker=people_.at(o.maker);
        need(growth_.state().actors.at(aid(o.maker)).alive,"counterparty_dead");
        if(o.kind=="sell") {
            need(maker.inventory[o.item]>=o.quantity,"seller_stock_changed"); need(p.money>=o.price,"insufficient_money");
            maker.inventory[o.item]-=o.quantity; p.inventory[o.item]+=o.quantity; p.money-=o.price; maker.money+=o.price;
            o.status="done"; o.taker=r.actor; emit("Traded",r.actor,o.maker,o.id,o.item,o.quantity,o.price);
        } else if(o.kind=="commission") {
            need(p.ink,"recipe_unknown"); need(!workstation(),"workstation_full");
            for(int j=0;j<4;++j) {consumed_[j]+=o.escrow[j];o.escrow[j]=0;}
            o.status="running"; o.taker=r.actor;
            jobs_.emplace(r.actor,Job{r.actor,o.maker,0,o.id,"process",0,now()+3600});
            emit("InputsCommitted",r.actor,o.maker,o.id);jobs_.at(r.actor).commit_sequence=sequence_;
            emit("CommissionAccepted",r.actor,o.maker,o.id);
        } else {
            need(o.kind=="teach" && maker.ink && !p.ink,"lesson_inapplicable");
            need(!busy(o.maker),"teacher_busy"); need(p.money>=o.price,"insufficient_money");
            p.money-=o.price; maker.money+=o.price; o.status="running";o.taker=r.actor;
            jobs_.emplace(r.actor,Job{r.actor,o.maker,0,o.id,"learn",0,now()+8*3600});
            emit("LessonAccepted",r.actor,o.maker,o.id,-1,0,o.price);
        }
        return {true,{},o.id};
    }
    if(r.verb=="cancel") {
        int operator_id=r.actor;
        if(!jobs_.contains(operator_id))for(const auto& [a,j]:jobs_)if(j.kind=="learn" && j.owner==r.actor){operator_id=a;break;}
        need(jobs_.contains(operator_id),"no_own_job"); auto j=jobs_.at(operator_id);
        record_progress(j);
        if(j.kind=="cultivate") {
            auto action=growth_.state().actors.at(aid(r.actor)).active_action;
            if(!action.empty()) {cultivation::Command c; c.id="cancel-"+std::to_string(sequence_);c.actor=aid(r.actor);c.kind=cultivation::Kind::Cancel;c.target_action=action;need(growth_.submit(c).accepted,"growth_cancel_failed");}
        }
        if(j.kind=="gather")stock_[j.item]+=j.quantity;
        if(j.reference>=0) {
            auto& o=offers_.at(j.reference);o.status="failed";
            if(o.kind=="commission") {people_[o.maker].money+=o.price;emit("CommissionFailed",r.actor,o.maker,o.id);}
        }
        const int outcome_ref=j.reference>=0?j.reference:static_cast<int>(j.commit_sequence>0?j.commit_sequence:-1);
        jobs_.erase(operator_id);emit("Cancelled",r.actor,r.actor==j.actor?j.owner:j.actor,outcome_ref);return {true,{},outcome_ref};
    }
    need(!busy(r.actor),"actor_busy");
    if(r.verb=="sell" || r.verb=="commission" || r.verb=="teach") {
        for(const auto& [id,o]:offers_) { (void)id;need(!(o.maker==r.actor && o.kind==r.verb && o.item==r.item && o.status=="open"),"duplicate_open_offer"); }
        if(r.verb=="sell")need(r.quantity>0 && p.inventory[r.item]>=r.quantity,"insufficient_stock");
        if(r.verb=="commission")need(inputs(p.inventory) && p.money>=r.price,"commission_inputs_or_money");
        if(r.verb=="teach")need(p.ink,"recipe_unknown");
        Offer o; o.id=next_offer_++;o.maker=r.actor;o.kind=r.verb;o.item=r.item;o.quantity=r.quantity;o.price=r.price;o.expires=now()+2*cultivation::day;
        if(r.verb=="commission") {subtract(p.inventory);o.escrow=recipe;p.money-=r.price;}
        offers_.emplace(o.id,o);emit("Posted",r.actor,-1,o.id,r.item,r.quantity,r.price);return {true,{},o.id};
    }
    Job j; j.actor=r.actor;j.owner=r.actor;j.due=now()+3600;j.kind=r.verb;
    if(r.verb=="gather") {
        need(r.item<3 && r.quantity>0 && stock_[r.item]>=r.quantity,"stock_depleted");
        stock_[r.item]-=r.quantity;j.item=r.item;j.quantity=r.quantity;
    } else if(r.verb=="process") {
        need(p.ink,"recipe_unknown");need(!workstation(),"workstation_full");need(inputs(p.inventory),"missing_inputs");
        subtract(p.inventory);for(int k=0;k<4;++k)consumed_[k]+=recipe[k];
        emit("InputsCommitted",r.actor,r.actor);j.commit_sequence=sequence_;
    } else if(r.verb=="cultivate") {
        j.progress_before=growth_.state().actors.at(aid(r.actor)).progress.progress;
        cultivation::Command c;c.id="growth-"+std::to_string(sequence_);c.actor=aid(r.actor);c.kind=cultivation::Kind::BeginCultivation;c.environment="env.shared_e1";
        auto result=growth_.submit(c);need(result.accepted,result.reason.c_str());j.due=now()+cultivation::day;
    } else if(r.verb=="wait") {need(r.quantity>=3600 && r.quantity<=2*cultivation::day,"wait_range");j.due=now()+r.quantity;}
    else throw std::invalid_argument("unsupported_action");
    jobs_.emplace(r.actor,j);emit("Started",r.actor,-1,-1,r.item,r.verb=="cultivate"?j.progress_before:r.quantity);
    if(r.verb=="cultivate")jobs_.at(r.actor).commit_sequence=sequence_;
    const int result_ref=(r.verb=="cultivate" || r.verb=="process")?static_cast<int>(jobs_.at(r.actor).commit_sequence):-1;
    return {true,{},result_ref};
}
World World::history_free_backup() {
    cultivation::ScopedTiming measured(diagnostics_->backup);
    // Past events and command receipts are append-only during command/advance.
    // Keep their original containers instead of copying every historical row.
    // MSVC map move construction can allocate its sentinel. Allocate empty
    // containers before detaching live history; every subsequent swap is noexcept.
    decltype(events_) events;decltype(receipts_) receipts;
    static_assert(noexcept(events.swap(events_)) && noexcept(receipts.swap(receipts_)));
    events.swap(events_);receipts.swap(receipts_);
    auto backup=[&]() -> World {
        try {return *this;}
        catch(...) {events_.swap(events);receipts_.swap(receipts);throw;}
    }();
    events_.swap(events);receipts_.swap(receipts);
    // If a non-elided return move allocates, live history is already restored.
    return backup;
}
void World::restore_transaction(World&& backup,std::size_t event_count,const std::string* command_id) noexcept {
    static_assert(std::is_nothrow_move_assignable_v<World>);
    assert(event_count<=events_.size());events_.resize(event_count);
    if(command_id)receipts_.erase(*command_id); // This ID was absent before the transaction.
    backup.events_.swap(events_);backup.receipts_.swap(receipts_);
    *this=std::move(backup);
}
Receipt World::command(const std::string& id,const Request& r) {
    need(!id.empty() && id.size()<=128,"command_id_range");
    if(auto it=receipts_.find(id);it!=receipts_.end())return it->second.first==r ? it->second.second : Receipt{false,"command_id_reused",-1};
    need(receipts_.size()<100000,"command_limit");const auto event_count=events_.size();auto backup=history_free_backup(); Receipt result;
    try {
        result=apply(r);receipts_.emplace(id,std::make_pair(r,result));
        if(jobs_.contains(r.actor) && jobs_.at(r.actor).command_id.empty())jobs_.at(r.actor).command_id=id;
        validate();
    } catch(const std::invalid_argument& e) {
        restore_transaction(std::move(backup),event_count,&id);result={false,e.what(),-1};emit("Rejected",r.actor,-1,r.target);
        receipts_.emplace(id,std::make_pair(r,result));
    } catch(...) {restore_transaction(std::move(backup),event_count,&id);throw;}
    return result;
}
void World::advance(I seconds) {
    need(seconds>=0 && seconds<=360*cultivation::day,"advance_range");const auto event_count=events_.size();auto backup=history_free_backup();
    try {
        const I end=now()+seconds;
        while(now()<end) {
            I next=end;for(const auto& [a,j]:jobs_){(void)a;next=std::min(next,j.due);}
            for(const auto& [id,o]:offers_) { (void)id;if(o.status=="open")next=std::min(next,o.expires); }
            // Shared tasks must stop at the same exact lifespan/growth boundaries as Core.
            for(const auto& [id,a]:growth_.state().actors) {
                (void)id;if(!a.alive)continue;
                const auto& stage=catalog_.stage(a.stage_id);
                next=std::min(next,cultivation::life_deadline(a.birth_at,stage.life_years,a.constitution_permille));
                if(a.active_action.empty())continue;
                const auto& action=growth_.state().actions.at(a.active_action);
                if(action.kind!=cultivation::Kind::BeginCultivation)continue;
                const auto& env=growth_.state().environments.at(action.environment);
                cultivation::GrowthFactors f{catalog_.method(a.method_id).fit_permille(a.roots),env.tier==stage.min_environment?1000:1250,1000};
                const auto finish=cultivation::time_to_full(stage,f,a.progress);
                if(finish && *finish<=next-now())next=now()+*finish;
            }
            growth_.advance_to(next);
            std::vector<int> done,interrupted;
            for(const auto& [a,j]:jobs_) {
                if(!growth_.state().actors.at(aid(a)).alive || (j.kind=="learn" && !growth_.state().actors.at(aid(j.owner)).alive))interrupted.push_back(a);
                else if(j.due<=now() || (j.kind=="cultivate" && growth_.state().actors.at(aid(a)).active_action.empty()))done.push_back(a);
            }
            for(int a:interrupted) {
                const auto j=jobs_.at(a);
                record_progress(j);
                if(j.kind=="gather")stock_[j.item]+=j.quantity;
                if(j.reference>=0) {
                    auto& o=offers_.at(j.reference);o.status="failed";
                    if(o.kind=="commission") {people_[o.maker].money+=o.price;emit("CommissionFailed",a,j.owner,o.id);}
                }
                jobs_.erase(a);emit("Interrupted",a,j.owner,j.reference);
            }
            for(int a:done) {
                const auto j=jobs_.at(a); auto& p=people_[a];
                record_progress(j);
                if(j.kind=="gather")p.inventory[j.item]+=j.quantity;
                else if(j.kind=="process") {
                    people_[j.owner].inventory[3]+=200;produced_[3]+=200;emit("ProcessProduced",a,j.owner,j.reference,3,200);
                    if(j.reference>=0) {auto& o=offers_.at(j.reference);o.status="done";p.money+=o.price;emit("CommissionSettled",a,j.owner,o.id,3,200,o.price);}
                } else if(j.kind=="learn") {p.ink=true;offers_.at(j.reference).status="done";emit("Learned",a,j.owner,j.reference);}
                else if(j.kind=="cultivate") {
                    const auto action=growth_.state().actors.at(aid(a)).active_action;
                    if(!action.empty()) {cultivation::Command c;c.id="end-"+std::to_string(sequence_)+"-"+std::to_string(a);c.actor=aid(a);c.kind=cultivation::Kind::Cancel;c.target_action=action;need(growth_.submit(c).accepted,"growth_end_failed");}
                }
                jobs_.erase(a);emit("Completed",a,j.owner,j.reference,j.item,j.quantity);
            }
            for(auto& [id,o]:offers_)if(o.status=="open" && o.expires<=now()) {refund(o);o.status="expired";emit("Expired",o.maker,-1,id);}
        }
        validate();
    } catch(...) {restore_transaction(std::move(backup),event_count);throw;}
}
void World::validate() const {
    cultivation::ScopedTiming measured(diagnostics_->validation);
    // Core owns its state privately and validates construction, submit and
    // advance before publishing. Its const state cannot change here; retain
    // shared job/resource/consent checks below without rescanning Core history.
    need(people_.size()==growth_.state().actors.size() && people_.size()>=2,"population_binding");
    for(std::size_t i=0;i<people_.size();++i)need(growth_.state().actors.contains(aid(static_cast<int>(i))),"growth_person_id_binding");
    auto person=[&](int a){return a>=0 && static_cast<std::size_t>(a)<people_.size();};
    need(sequence_>=0 && next_offer_>=0 && money_initial_>=0,"invalid_counters");
    for(int k=0;k<4;++k)need(initial_[k]>=0 && consumed_[k]>=0 && produced_[k]>=0,"invalid_ledger");
    Bag total=stock_;I money=0;std::set<int> occupied;std::set<I> commits;int benches=0;
    for(const auto& p:people_) {
        need(p.money>=0 && p.money<=1000000000,"money_range");money+=p.money;
        for(int k=0;k<4;++k){need(p.inventory[k]>=0,"negative_inventory");total[k]+=p.inventory[k];}
    }
    for(const auto& [a,j]:jobs_) {
        need(a==j.actor && person(a) && person(j.owner) && j.due>now() && j.due<=now()+2*cultivation::day && j.item>=0 && j.item<4 && j.quantity>=0 && j.quantity<=1000000,"invalid_job");
        need(j.kind=="gather" || j.kind=="process" || j.kind=="learn" || j.kind=="cultivate" || j.kind=="wait","unknown_job_kind");
        need(receipts_.contains(j.command_id) && receipts_.at(j.command_id).second.accepted,"job_command_missing");
        const auto& source=receipts_.at(j.command_id).first;
        need(source.actor==a && (source.verb==j.kind || (source.verb=="accept" && source.target==j.reference)),"job_command_binding");
        if(j.kind=="process") {
            need(j.commit_sequence>0 && static_cast<std::size_t>(j.commit_sequence)<=events_.size() && commits.insert(j.commit_sequence).second,"job_inputs_missing");
            const auto& e=events_.at(static_cast<std::size_t>(j.commit_sequence-1));
            need(e.kind=="InputsCommitted" && e.actor==a && e.reference==j.reference,"job_inputs_binding");
        } else if(j.kind=="cultivate") {
            need(j.progress_before>=0 && j.progress_before<=growth_.state().actors.at(aid(a)).progress.progress,"invalid_progress_baseline");
            // v2 imported jobs have unknown source (zero), never fabricated progress evidence.
            if(j.commit_sequence>0) {
                need(static_cast<std::size_t>(j.commit_sequence)<=events_.size(),"cultivation_source_missing");
                const auto& e=events_.at(static_cast<std::size_t>(j.commit_sequence-1));
                need(e.kind=="Started" && e.actor==a && e.quantity==j.progress_before &&
                     receipts_.at(j.command_id).second.reference==j.commit_sequence,"cultivation_source_binding");
            }
        } else need(j.commit_sequence==0 && j.progress_before==0,"unexpected_job_inputs");
        if(j.kind=="gather")need(source.item==j.item && source.quantity==j.quantity,"gather_command_binding");
        if(j.reference>=0) {
            need(offers_.contains(j.reference),"job_offer_missing");const auto& offer=offers_.at(j.reference);
            need(offer.status=="running" && offer.maker==j.owner && offer.taker==a &&
                ((j.kind=="process" && offer.kind=="commission") || (j.kind=="learn" && offer.kind=="teach")),"job_consent_binding");
        } else need(j.kind!="learn","lesson_without_consent");
        if(j.kind=="cultivate")need(!growth_.state().actors.at(aid(a)).active_action.empty(),"growth_job_binding");
        need(occupied.insert(a).second,"duplicate_person_time");
        if(j.kind=="gather")total[j.item]+=j.quantity;
        if(j.kind=="process")++benches;
        if(j.kind=="learn")need(occupied.insert(j.owner).second,"teacher_double_booked");
    }
    need(benches<=1,"workstation_overbooked");
    for(const auto& [id,o]:offers_) {
        need(id==o.id && id>=0 && id<next_offer_ && person(o.maker) && o.item>=0 && o.item<4 && o.quantity>=0 && o.quantity<=1000000 && o.price>=0 && o.price<=10000,"invalid_offer");
        need(o.kind=="sell" || o.kind=="commission" || o.kind=="teach","unknown_offer_kind");
        need(o.status=="open" || o.status=="running" || o.status=="done" || o.status=="failed" || o.status=="expired" || o.status=="withdrawn","unknown_offer_status");
        if(o.status=="open")need(o.expires>now() && o.taker==-1,"invalid_open_offer");
        if(o.status=="running" || o.status=="done")need(person(o.taker) && o.taker!=o.maker,"missing_counterparty_consent");
        if(o.status=="running")need(jobs_.contains(o.taker) && jobs_.at(o.taker).reference==id,"offer_job_binding");
        for(int a:o.declined)need(person(a) && a!=o.maker,"invalid_decline");
        const Bag expected=(o.kind=="commission" && o.status=="open")?recipe:Bag{};
        need(o.escrow==expected,"invalid_escrow");
        if(o.kind=="commission" && (o.status=="open" || o.status=="running"))money+=o.price;
        for(int k=0;k<4;++k)total[k]+=o.escrow[k];
    }
    need(money==money_initial_,"money_not_conserved");
    for(int k=0;k<4;++k)need(stock_[k]>=0 && total[k]+consumed_[k]==initial_[k]+produced_[k],"item_not_conserved");
    need(checked_events_<=events_.size(),"event_cache_range");
    I seq=static_cast<I>(checked_events_),at=checked_at_,batches=checked_batches_,products=checked_products_;
    for(std::size_t i=checked_events_;i<events_.size();++i) {
        const auto& e=events_[i];need(e.sequence==seq+1 && e.at>=at && e.at<=now(),"event_order");
        seq=e.sequence;at=e.at;if(e.kind=="InputsCommitted")++batches;if(e.kind=="ProcessProduced")++products;
    }
    need(seq==sequence_,"missing_events");
    for(int k=0;k<4;++k)need(consumed_[k]==batches*recipe[k] && produced_[k]==(k==3?products*200:0),"process_ledger_causality");
    checked_events_=events_.size();checked_at_=at;checked_batches_=batches;checked_products_=products;
}
std::string receipt_json(const Receipt& r) {
    std::ostringstream o;o<<"{\"accepted\":"<<(r.accepted?"true":"false")<<",\"reason\":"<<std::quoted(r.reason)<<",\"reference\":"<<r.reference<<'}';return o.str();
}
std::string World::json() const {
    cultivation::ScopedTiming measured(diagnostics_->state_export);
    std::ostringstream o;o<<"{\"schema\":\"shared-world/0.3\",\"content_binding\":"<<std::quoted(catalog_.binding_hash)<<",\"now\":"<<now()<<",\"sequence\":"<<sequence_<<",\"stock\":";bag_out(o,stock_);
    o<<",\"initial\":";bag_out(o,initial_);o<<",\"consumed\":";bag_out(o,consumed_);o<<",\"produced\":";bag_out(o,produced_);
    o<<",\"money_initial\":"<<money_initial_<<",\"workstation_busy\":"<<(workstation()?"true":"false")<<",\"actors\":[";
    for(std::size_t i=0;i<people_.size();++i) {
        if(i)o<<',';const auto& p=people_[i];const auto& a=growth_.state().actors.at(aid(static_cast<int>(i)));
        o<<"{\"id\":"<<i<<",\"entity_id\":"<<std::quoted(a.id)<<",\"money\":"<<p.money<<",\"inventory\":";bag_out(o,p.inventory);
        o<<",\"knows_ink\":"<<(p.ink?"true":"false")<<",\"busy\":"<<(busy(static_cast<int>(i))?"true":"false")<<",\"alive\":"<<(a.alive?"true":"false")<<",\"progress\":"<<a.progress.progress<<",\"remainder\":["<<a.progress.remainder_numerator<<','<<a.progress.remainder_denominator<<"]}";
    }
    const auto& env=growth_.state().environments.begin()->second;
    o<<"],\"seats\":{\"capacity\":"<<env.capacity<<",\"occupied\":"<<env.occupancy.size()<<"},\"offers\":[";
    bool comma=false;for(const auto& [id,v]:offers_) {
        if(comma)o<<',';comma=true;
        o<<"{\"id\":"<<id<<",\"maker\":"<<v.maker<<",\"kind\":"<<std::quoted(v.kind)<<",\"item\":"<<v.item<<",\"quantity\":"<<v.quantity<<",\"price\":"<<v.price<<",\"status\":"<<std::quoted(v.status)<<",\"expires\":"<<v.expires<<",\"taker\":"<<v.taker<<",\"escrow\":";bag_out(o,v.escrow);
        o<<",\"declined\":[";bool c=false;for(int a:v.declined){if(c)o<<',';c=true;o<<a;}o<<"]}";
    }
    o<<"],\"jobs\":[";comma=false;for(const auto& [a,j]:jobs_) {
        if(comma)o<<',';comma=true;o<<"{\"actor\":"<<a<<",\"owner\":"<<j.owner<<",\"kind\":"<<std::quoted(j.kind)<<",\"item\":"<<j.item<<",\"quantity\":"<<j.quantity<<",\"reference\":"<<j.reference<<",\"due\":"<<j.due<<",\"command_id\":"<<std::quoted(j.command_id)<<",\"commit_sequence\":"<<j.commit_sequence<<",\"progress_before\":"<<j.progress_before<<'}';
    }
    o<<"],\"events\":[";comma=false;for(const auto& e:events_) {
        if(comma)o<<',';comma=true;o<<"{\"sequence\":"<<e.sequence<<",\"at\":"<<e.at<<",\"kind\":"<<std::quoted(e.kind)<<",\"actor\":"<<e.actor<<",\"other\":"<<e.other<<",\"reference\":"<<e.reference<<",\"item\":"<<e.item<<",\"quantity\":"<<e.quantity<<",\"money\":"<<e.money<<'}';
    }
    o<<"]}";return o.str();
}
std::string World::dump() const {
    cultivation::ScopedTiming measured(diagnostics_->snapshot_export);
    validate();std::ostringstream o;o<<"SHARED 3 "<<seed_<<' '<<scarcity_<<' '<<sequence_<<' '<<next_offer_<<' '<<money_initial_<<' '<<people_.size()<<'\n';
    o<<std::quoted(cultivation::encode_snapshot(growth_.state(),catalog_))<<'\n';
    for(const auto& b:{stock_,initial_,consumed_,produced_})for(I x:b)o<<x<<' ';o<<'\n';
    for(const auto& p:people_){o<<p.money<<' '<<p.ink<<' ';for(I x:p.inventory)o<<x<<' ';o<<'\n';}
    o<<offers_.size()<<'\n';for(const auto& [id,v]:offers_){o<<id<<' '<<v.maker<<' '<<v.item<<' '<<v.taker<<' '<<std::quoted(v.kind)<<' '<<std::quoted(v.status)<<' '<<v.quantity<<' '<<v.price<<' '<<v.expires<<' ';for(I x:v.escrow)o<<x<<' ';o<<v.declined.size()<<' ';for(int a:v.declined)o<<a<<' ';o<<'\n';}
    o<<jobs_.size()<<'\n';for(const auto& [a,j]:jobs_)o<<a<<' '<<j.owner<<' '<<j.item<<' '<<j.reference<<' '<<std::quoted(j.kind)<<' '<<j.quantity<<' '<<j.due<<' '<<std::quoted(j.command_id)<<' '<<j.commit_sequence<<' '<<j.progress_before<<'\n';
    o<<receipts_.size()<<'\n';for(const auto& [id,p]:receipts_){const auto& [r,s]=p;o<<std::quoted(id)<<' '<<r.actor<<' '<<r.target<<' '<<r.item<<' '<<std::quoted(r.verb)<<' '<<r.quantity<<' '<<r.price<<' '<<s.accepted<<' '<<std::quoted(s.reason)<<' '<<s.reference<<'\n';}
    o<<events_.size()<<'\n';for(const auto& e:events_)o<<e.sequence<<' '<<e.at<<' '<<std::quoted(e.kind)<<' '<<e.actor<<' '<<e.other<<' '<<e.reference<<' '<<e.item<<' '<<e.quantity<<' '<<e.money<<'\n';
    o<<"END\n";need(o.str().size()<=32*1024*1024,"snapshot_limit");return o.str();
}
std::string World::diagnostics() const {
    const auto& core=growth_.diagnostics();
    std::ostringstream o;
    o<<"{\"schema\":\"native-timing/0.1\",\"unit\":\"milliseconds\"";
    auto row=[&](const char* name,const cultivation::TimingCounter& value) {
        o<<",\""<<name<<"\":{\"count\":"<<value.count<<",\"total_ms\":"<<std::setprecision(17)<<value.total_ms<<'}';
    };
    row("shared_backup",diagnostics_->backup);row("shared_validation",diagnostics_->validation);
    row("state_export",diagnostics_->state_export);row("snapshot_export",diagnostics_->snapshot_export);
    row("core_backup",core.backup);row("core_validation",core.validation);
    return o.str()+"}";
}
void World::seal_history() {
    auto events=events_;auto receipts=receipts_;
    events.seal();receipts.seal();
    events_.swap(events);receipts_.swap(receipts);
}
std::string World::history_counts() const {
    std::ostringstream o;
    o<<"{\"sealed_events\":"<<events_.sealed_size()<<",\"hot_events\":"<<events_.size()-events_.sealed_size()
     <<",\"sealed_receipts\":"<<receipts_.sealed_size()<<",\"hot_receipts\":"<<receipts_.size()-receipts_.sealed_size()<<'}';
    return o.str();
}
void World::restore(const std::string& bytes) {
    need(bytes.size()<=32*1024*1024,"snapshot_limit");std::istringstream in(bytes);in.exceptions(std::ios::badbit|std::ios::failbit);
    std::string magic,growth;int version,seed,scarcity,next;I seq,money;std::size_t count;
    in>>magic>>version>>seed>>scarcity>>seq>>next>>money>>count;need(magic=="SHARED" && (version==2 || version==3) && count>=2 && count<=2000,"snapshot_header");
    World w(static_cast<int>(count),seed,scarcity);in>>std::quoted(growth);w.growth_=cultivation::Core(cultivation::decode_snapshot(growth,catalog_),catalog_);
    w.sequence_=seq;w.next_offer_=next;w.money_initial_=money;
    for(auto* b:{&w.stock_,&w.initial_,&w.consumed_,&w.produced_})for(auto& x:*b)in>>x;
    for(auto& p:w.people_){int known;in>>p.money>>known;need(known==0||known==1,"invalid_bool");p.ink=known!=0;for(auto& x:p.inventory)in>>x;}
    auto size=[&](){std::size_t n;in>>n;need(n<=100000,"collection_limit");return n;};
    for(std::size_t i=0,n=size();i<n;++i){Offer v;in>>v.id>>v.maker>>v.item>>v.taker>>std::quoted(v.kind)>>std::quoted(v.status)>>v.quantity>>v.price>>v.expires;for(auto& x:v.escrow)in>>x;for(std::size_t j=0,m=size();j<m;++j){int a;in>>a;need(v.declined.insert(a).second,"duplicate_decline");}need(w.offers_.emplace(v.id,v).second,"duplicate_offer");}
    for(std::size_t i=0,n=size();i<n;++i){Job j;in>>j.actor>>j.owner>>j.item>>j.reference>>std::quoted(j.kind)>>j.quantity>>j.due>>std::quoted(j.command_id)>>j.commit_sequence;if(version>=3)in>>j.progress_before;need(w.jobs_.emplace(j.actor,j).second,"duplicate_job");}
    for(std::size_t i=0,n=size();i<n;++i){std::string id;Request r;Receipt s;in>>std::quoted(id)>>r.actor>>r.target>>r.item>>std::quoted(r.verb)>>r.quantity>>r.price>>s.accepted>>std::quoted(s.reason)>>s.reference;need(w.receipts_.emplace(id,std::make_pair(r,s)).second,"duplicate_receipt");}
    for(std::size_t i=0,n=size();i<n;++i){Event e;in>>e.sequence>>e.at>>std::quoted(e.kind)>>e.actor>>e.other>>e.reference>>e.item>>e.quantity>>e.money;w.events_.push_back(e);}
    in>>magic;need(magic=="END","missing_end");in.exceptions(std::ios::badbit);in>>std::ws;need(in.eof(),"trailing_data");w.validate();*this=std::move(w);
}
}
