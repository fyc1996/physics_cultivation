#include "interaction/console.hpp"
#include "interaction/npc.hpp"
#include <algorithm>
#include <charconv>
#include <cmath>
#include <istream>
#include <limits>
#include <optional>
#include <ostream>
#include <stdexcept>
#include <string_view>
#include <utility>
namespace interaction {
namespace {
struct View {
    Money money = 0, refund_due = 0;
    SimTime time = 0;
    int raw = 0, powder = 0, furnace_condition = -1;
    std::int64_t sessions = 0, progress = 0;
};
View player_view(const World& w) {
    View v; const auto& p = w.actors.at("player");
    v.money = p.money; v.time = w.now; v.sessions = p.sessions; v.progress = p.progress;
    for (const auto& [id,item] : w.items) {
        (void)id; if (item.container != "bag_player") continue;
        if (item.kind == ItemKind::Furnace) v.furnace_condition = item.condition;
        if (item.owner != "player") continue;
        if (item.kind == ItemKind::Raw) ++v.raw;
        if (item.kind == ItemKind::Powder) ++v.powder;
    }
    for (const auto& [id,l] : w.loans) { (void)id; if (l.borrower == "player") v.refund_due += l.deposit_paid-l.refunded; }
    return v;
}
std::optional<Action> current_action(const World& w) {
    for (const auto& [id,a] : w.actions) {
        (void)id;
        if (a.status == Status::Running &&
            (a.command.actor == "player" || std::find(a.participants.begin(),a.participants.end(),"player") != a.participants.end())) return a;
    }
    return std::nullopt;
}
const char* activity(Kind kind) {
    switch (kind) {
    case Kind::Process: return "加工药粉";
    case Kind::UsePowder: return "使用药粉研习";
    case Kind::Move: return "移动";
    default: return "交付或交谈";
    }
}
void show_npc_notices(const std::vector<NpcNotice>& notices,std::ostream& out) {
    for (const auto& n : notices) {
        const char* name=n.actor=="lan"?"林岚":"一名修士";
        out << "第 " << n.time << " 秒，你看到" << name << (n.started?"开始":"结束")
            << (n.activity==Kind::Process?"加工":"研习") << "。\n";
    }
}
void show_state(const Core& c, std::ostream& out) {
    const auto v = player_view(c.state());
    out << "\n=== 你的当前状态 ===\n第 " << v.time << " 模拟秒 | 灵石 " << v.money
        << " | 原料 " << v.raw << " | 药粉 " << v.powder << '\n';
    out << "丹炉：";
    if (v.furnace_condition < 0) out << "未持有"; else out << "持有中，耐用程度 " << v.furnace_condition;
    out << " | 研习 " << v.sessions << " 次，进度 " << v.progress << '\n';
    if (const auto a = current_action(c.state())) out << "进行中：" << activity(a->command.kind)
        << "，还需 " << a->completes_at-c.state().now << " 模拟秒。可等待、中止或存档。\n";
    const auto player_position=c.state().actors.at("player").position;
    for (const auto& [id,a] : c.state().actions) {
        (void)id;
        if (a.status!=Status::Running || a.command.actor!="lan" || (a.command.kind!=Kind::Process && a.command.kind!=Kind::UsePowder)) continue;
        const auto p=c.state().actors.at("lan").position;
        if (std::hypot(p.x-player_position.x,p.y-player_position.y)<=18.0) out << "你看到林岚正在" << activity(a.command.kind) << "。\n";
    }
    for (const auto& [id,l] : c.state().loans) {
        (void)id; if (l.borrower != "player") continue;
        out << "你的借约：";
        if (l.complete()) out << "丹炉已归还，押金已退清。\n";
        else {
            if (l.returned_at < 0) {
                out << "应在第 " << l.due_at << " 秒归还";
                if (c.state().now > l.due_at) out << "，已过期 " << c.state().now-l.due_at << " 秒";
            } else out << "丹炉已归还";
            out << "；押金待退 " << l.deposit_paid-l.refunded << " 灵石。\n";
        }
    }
}
void changes(const View& before, const Core& c, std::ostream& out) {
    const auto after = player_view(c.state());
    if (after.time > before.time) out << "经过 " << after.time-before.time << " 模拟秒。\n";
    else if (after.time < before.time) out << "恢复存档，模拟时间：" << before.time << " -> " << after.time << '\n';
    if (before.money != after.money) out << "灵石：" << before.money << " -> " << after.money << '\n';
    if (before.raw != after.raw) out << "自有原料：" << before.raw << " -> " << after.raw << '\n';
    if (before.powder != after.powder) out << "自有药粉：" << before.powder << " -> " << after.powder << '\n';
    if (before.furnace_condition < 0 && after.furnace_condition >= 0) out << "丹炉已实际交到你手中。\n";
    else if (before.furnace_condition >= 0 && after.furnace_condition < 0) out << "丹炉已离开你的随身物品。\n";
    else if (before.furnace_condition >= 0 && before.furnace_condition != after.furnace_condition)
        out << "丹炉耐用程度：" << before.furnace_condition << " -> " << after.furnace_condition << '\n';
    if (before.refund_due != after.refund_due) out << "待退押金：" << before.refund_due << " -> " << after.refund_due << '\n';
    if (before.sessions != after.sessions) out << "研习次数：" << before.sessions << " -> " << after.sessions << '\n';
    if (before.progress != after.progress) out << "研习进度：" << before.progress << " -> " << after.progress << '\n';
}
std::optional<int> choice(std::istream& in, std::ostream& out) {
    std::string line;
    while (true) {
        out << "请选择数字：" << std::flush;
        if (!std::getline(in,line)) return std::nullopt;
        const auto first = line.find_first_not_of(" \t\r");
        if (first != std::string::npos) {
            const auto last = line.find_last_not_of(" \t\r"); const std::string_view text(line.data()+first,last-first+1);
            int n = 0; const auto parsed = std::from_chars(text.data(),text.data()+text.size(),n);
            if (parsed.ec == std::errc{} && parsed.ptr == text.data()+text.size() && n >= 0) return n;
        }
        out << "请输入有效的非负整数。菜单中的 0 用于返回。\n";
    }
}
std::string next_id(const World& w, const std::string& prefix) {
    for (std::uint64_t n=1;;++n) {
        const auto id = prefix+std::to_string(n);
        if (!w.receipts.contains(id) && !w.offers.contains(id) && !w.actions.contains("action/"+id)) return id;
    }
}
Command make_command(const Core& c, const std::string& actor, Kind kind) {
    Command cmd; cmd.id = next_id(c.state(),"play-command-"); cmd.actor = actor; cmd.kind = kind; return cmd;
}
void explain_failure(const std::string& reason, std::ostream& out) {
    if (reason == "actor busy" || reason == "participant busy") out << "有人正在忙碌，请先等待；你也可以中止自己的动作。\n";
    else if (reason == "insufficient funds") out << "灵石不足，费用与押金尚未支付，物品没有交付。\n";
    else if (reason == "lender lacks custody") out << "林岚目前没有实际持有丹炉，这次借用未能交付。\n";
    else if (reason == "not reachable") out << "距离太远，暂时无法当面交付。\n";
    else out << "这次操作的条件尚未满足，请查看持有物品、借约和进行中的动作。\n";
}
bool execute(Core& c, const Command& cmd, std::ostream& out, bool finish_now) {
    auto r = c.submit(cmd);
    if (r.status == Status::Failed || r.status == Status::Cancelled) { explain_failure(r.reason,out); return false; }
    if (r.status == Status::Running && finish_now) {
        const auto end = c.state().actions.at(r.action_id).completes_at;
        show_npc_notices(advance_with_npcs(c,end),out); r = c.state().receipts.at(cmd.id);
        if (r.status != Status::Succeeded) { explain_failure(r.reason,out); return false; }
    }
    return true;
}
bool can_act(const Core& c, std::ostream& out) {
    if (current_action(c.state())) { out << "你正有一个进行中的动作，请先等待完成或中止。\n"; return false; }
    return true;
}
bool approach_lan(Core& c, std::ostream& out) {
    const auto p = c.state().actors.at("player").position; const auto lan = c.state().actors.at("lan").position;
    if (std::hypot(p.x-lan.x,p.y-lan.y) <= 3.0) return true;
    auto cmd = make_command(c,"player",Kind::Move); cmd.destination = {lan.x-2,lan.y};
    out << "你走近林岚。\n"; return execute(c,cmd,out,true);
}
std::optional<std::string> player_loan(const World& w, bool item_out) {
    for (const auto& [id,l] : w.loans) {
        if (l.borrower == "player" && (item_out ? l.returned_at < 0 : l.refunded < l.deposit_paid)) return id;
    }
    return std::nullopt;
}
SimTime approach_seconds(const Core& c) {
    const auto p=c.state().actors.at("player").position, lan=c.state().actors.at("lan").position;
    if (std::hypot(p.x-lan.x,p.y-lan.y)<=3.0) return 0;
    const double seconds=std::ceil(std::hypot(p.x-(lan.x-2),p.y-lan.y)/2.0);
    if (!std::isfinite(seconds) || seconds>=static_cast<double>(std::numeric_limits<SimTime>::max())) throw std::runtime_error("approach too long");
    return static_cast<SimTime>(seconds);
}
void show_terms(LoanTerms t,std::ostream& out) {
    out << "租费 " << t.fee << " 灵石，押金 " << t.deposit << " 灵石，借期 " << t.duration
        << " 模拟秒；交付时共支付 " << t.fee+t.deposit << " 灵石。\n";
}
void explain_reply(const LoanReply& reply,std::ostream& out) {
    if (reply.reason=="BUSY") out << "林岚正在忙碌，暂时无法商量借用，可以先等待。\n";
    else if (reply.reason=="NO_TOOL") out << "林岚：丹炉现在不方便外借。\n";
    else if (reply.reason=="OWN_USE") out << "林岚：我稍后还要自己用炉，借期不能这么长。\n";
    else if (reply.reason=="DEPOSIT") out << "林岚：这点押金不够，我希望提高担保。\n";
    else if (reply.reason=="FEE") out << "林岚：租费需要调整。\n";
    else out << "林岚：这些条件不合适，我不接受。\n";
}
bool accept_offer(Core& c,const std::string& id,std::ostream& out) {
    const auto o=c.state().offers.at(id);
    auto accept=make_command(c,o.recipient,Kind::AcceptLoanOffer); accept.offer=id; accept.offer_revision=o.revision;
    if (!execute(c,accept,out,true)) return false;
    out << "双方同意了这版条件。费用与押金已交付，丹炉实际交到你手中。\n"; return true;
}
LoanReply decide_reply(const LoanView& view,const LoanChooser& chooser,std::ostream& out) {
    if (!chooser) return choose_loan_reply(view);
    out << "林岚正在考虑你的提议……" << std::flush;
    const auto decision=chooser(view);
    out << '\n' << (decision.used_model?"[模型决策] ":"[规则回退] ")
        << (decision.reply.kind==ReplyKind::Accept?"接受":decision.reply.kind==ReplyKind::Counter?"改条件":"拒绝")
        << " | " << decision.elapsed_ms << " ms";
    if (decision.used_model) out << " | 输入 " << decision.prompt_tokens << " / 输出 " << decision.completion_tokens << " token";
    else out << " | " << decision.fallback_reason;
    out << '\n'; return decision.reply;
}
void resolve_lan_response(Core& c,const std::string& id,std::istream& in,std::ostream& out,const LoanChooser& chooser) {
    const auto offered=c.state().offers.at(id);
    const auto reply=decide_reply(build_loan_view(c.state(),"lan",{offered.fee,offered.deposit,offered.duration}),chooser,out);
    if (reply.kind==ReplyKind::Accept) {
        out << "林岚：我接受你提出的条件。\n"; (void)accept_offer(c,id,out); return;
    }
    auto response=make_command(c,"lan",reply.kind==ReplyKind::Counter?Kind::CounterLoanOffer:Kind::DeclineLoanOffer);
    response.offer=id; response.offer_revision=offered.revision; response.response_code=reply.reason;
    response.fee=reply.terms.fee; response.deposit=reply.terms.deposit; response.duration=reply.terms.duration;
    if (reply.kind==ReplyKind::Counter) response.replacement_offer=next_id(c.state(),"play-counter-");
    if (!execute(c,response,out,true)) return;
    explain_reply(reply,out);
    if (reply.kind==ReplyKind::Decline) { out << "提议已被拒绝，没有交付钱款或丹炉。\n"; return; }
    out << "林岚提出新的条件：\n"; show_terms(reply.terms,out);
    out << "[1] 接受这版条件\n[0] 拒绝\n";
    const auto n=choice(in,out); if (!n) return;
    if (*n==1) { (void)accept_offer(c,response.replacement_offer,out); return; }
    if (*n==0) {
        auto decline=make_command(c,"player",Kind::DeclineLoanOffer); decline.offer=response.replacement_offer;
        decline.offer_revision=c.state().offers.at(decline.offer).revision;
        if (execute(c,decline,out,true)) out << "你拒绝了新条件，钱款与丹炉没有交付。\n";
    } else out << "新条件尚未接受，本次没有交付。\n";
}
void borrow_furnace(Core& c, std::istream& in, std::ostream& out,const LoanChooser& chooser) {
    if (!can_act(c,out)) return;
    if (player_loan(c.state(),true)) { out << "你已经借着丹炉，可以先加工或归还。\n"; return; }
    auto quote=decide_reply(build_loan_view(c.state(),"lan",{},approach_seconds(c)),chooser,out);
    if (quote.reason=="BUSY" || quote.reason=="NO_TOOL") { explain_reply(quote,out); return; }
    if (quote.kind==ReplyKind::Decline) explain_reply(quote,out);
    else { out << "\n林岚当前愿意出借的条件：\n"; show_terms(quote.terms,out); }
    out << "[1] 接受当前报价\n[2] 提出自定条件\n[0] 返回\n";
    const auto n=choice(in,out); if (!n || *n==0) return;
    if (*n==1) {
        if (quote.kind==ReplyKind::Decline) { out << "当前没有这份报价，可以另提条件或等待。\n"; return; }
        if (!approach_lan(c,out)) return;
        const auto fresh=build_loan_view(c.state(),"lan",quote.terms);
        const auto candidates=loan_candidates(fresh);
        const bool still_available=std::any_of(candidates.begin(),candidates.end(),[&](const LoanReply& r) { return r.kind==ReplyKind::Accept && r.terms==quote.terms; });
        // Validate the chosen quote after moving; never replace a still valid model choice with a rule preference.
        const auto current=still_available?quote:decide_reply(fresh,chooser,out);
        if (current.kind==ReplyKind::Decline) { explain_reply(current,out); return; }
        if (current.terms!=quote.terms) {
            out << "当前安排发生变化，请重新确认：\n"; show_terms(current.terms,out); out << "[1] 同意\n[0] 返回\n";
            const auto confirmed=choice(in,out); if (!confirmed || *confirmed!=1) return;
        }
        auto offer=make_command(c,"lan",Kind::MakeLoanOffer); offer.other="player"; offer.item="furnace";
        offer.offer=next_id(c.state(),"play-offer-"); offer.fee=current.terms.fee; offer.deposit=current.terms.deposit; offer.duration=current.terms.duration;
        if (execute(c,offer,out,true)) (void)accept_offer(c,offer.offer,out);
    } else if (*n==2) {
        out << "租费（可为 0）：\n"; const auto fee=choice(in,out); if (!fee) return;
        out << "押金（可为 0）：\n"; const auto deposit=choice(in,out); if (!deposit) return;
        out << "借期（正整数模拟秒）：\n"; const auto duration=choice(in,out); if (!duration) return;
        if (*duration==0) { out << "借期必须大于 0，提议尚未提交。\n"; return; }
        const LoanTerms terms{*fee,*deposit,*duration}; show_terms(terms,out);
        out << "[1] 提交提议\n[0] 返回\n"; const auto submit=choice(in,out); if (!submit || *submit!=1) return;
        if (!approach_lan(c,out)) return;
        if (build_loan_view(c.state(),"lan",terms).busy) { out << "林岚正在忙碌，请稍后再提。\n"; return; }
        auto offer=make_command(c,"player",Kind::MakeLoanOffer); offer.other="lan"; offer.item="furnace";
        offer.offer=next_id(c.state(),"play-offer-"); offer.fee=terms.fee; offer.deposit=terms.deposit; offer.duration=terms.duration;
        if (execute(c,offer,out,true)) resolve_lan_response(c,offer.offer,in,out,chooser);
    } else out << "未选择有效操作，借用尚未提交。\n";
}
void talk_menu(Core& c, std::istream& in, std::ostream& out,const LoanChooser& chooser) {
    out << "\n[1] 向林岚借丹炉\n[2] 当面归还丹炉\n[3] 要求退还押金\n[0] 返回\n";
    const auto n = choice(in,out); if (!n || *n == 0) return;
    if (*n == 1) { borrow_furnace(c,in,out,chooser); return; }
    if (*n == 2) {
        if (!can_act(c,out)) return;
        const auto loan = player_loan(c.state(),true);
        if (!loan) { out << "你没有尚未归还的借物。\n"; return; }
        if (!approach_lan(c,out)) return;
        auto cmd = make_command(c,"player",Kind::ReturnItem); cmd.loan = *loan;
        if (execute(c,cmd,out,true)) out << "你把丹炉交回林岚。物品已归还，押金仍需另行退还。\n";
    } else if (*n == 3) {
        if (!can_act(c,out)) return;
        const auto loan = player_loan(c.state(),false);
        if (!loan) { out << "目前没有待退押金。\n"; return; }
        const auto amount = c.state().loans.at(*loan).deposit_paid-c.state().loans.at(*loan).refunded;
        if (c.state().loans.at(*loan).returned_at < 0) { out << "你还拿着借来的丹炉；本场景可在归还后要求退押金。\n"; return; }
        if (!approach_lan(c,out)) return;
        auto cmd = make_command(c,"lan",Kind::Refund); cmd.loan = *loan; cmd.amount = amount;
        if (execute(c,cmd,out,true)) out << "林岚：丹炉收到了，退还你 " << amount << " 灵石押金。\n";
    } else out << "请选择菜单中的数字。\n";
}
std::optional<std::string> own_item(const World& w, ItemKind kind) {
    for (const auto& [id,item] : w.items)
        if (item.owner == "player" && item.container == "bag_player" && item.kind == kind) return id;
    return std::nullopt;
}
void item_menu(Core& c, std::istream& in, std::ostream& out) {
    out << "\n[1] 用丹炉和原料加工药粉\n[2] 使用一份药粉研习\n[3] 中止当前动作\n[0] 返回\n";
    const auto n = choice(in,out); if (!n || *n == 0) return;
    if (*n == 3) {
        const auto a = current_action(c.state());
        if (!a) { out << "当前没有需要中止的动作。\n"; return; }
        auto cmd = make_command(c,"player",Kind::CancelAction); cmd.target_action = a->id;
        if (execute(c,cmd,out,false)) out << "你中止了" << activity(a->command.kind) << "。已过去的时间保留；未完成的加工或研习不会消耗物品、产生收益。\n";
        return;
    }
    if (*n != 1 && *n != 2) { out << "请选择菜单中的数字。\n"; return; }
    if (!can_act(c,out)) return;
    if (*n == 1) {
        const auto raw = own_item(c.state(),ItemKind::Raw);
        if (player_view(c.state()).furnace_condition < 0) { out << "你还没有实际拿到丹炉，请先向林岚借用。\n"; return; }
        if (!raw) { out << "你没有可用的自有原料。\n"; return; }
        auto cmd = make_command(c,"player",Kind::Process); cmd.item = "furnace"; cmd.material = *raw;
        if (execute(c,cmd,out,false)) out << "你开始加工药粉，需要 30 模拟秒。现在可选择等待、中止或存档。\n";
    } else {
        const auto powder = own_item(c.state(),ItemKind::Powder);
        if (!powder) { out << "你没有可使用的自有药粉，可以先加工。\n"; return; }
        auto cmd = make_command(c,"player",Kind::UsePowder); cmd.item = *powder;
        if (execute(c,cmd,out,false)) out << "你开始使用药粉研习，需要 10 模拟秒。完成后才会消耗药粉并获得进度。\n";
    }
}
void wait_menu(Core& c, std::istream& in, std::ostream& out) {
    out << "\n[1] 等待当前动作完成\n[2] 推进 15 模拟秒\n[3] 推进 60 模拟秒\n[0] 返回\n";
    const auto n = choice(in,out); if (!n || *n == 0) return;
    const auto before_action = current_action(c.state()); const auto before = player_view(c.state());
    SimTime end = c.state().now;
    if (*n == 1) {
        if (!before_action) { out << "当前没有进行中的动作；你可以选择推进一段时间。\n"; return; }
        end = before_action->completes_at;
    } else if (*n == 2 || *n == 3) {
        const SimTime seconds = *n == 2 ? 15 : 60;
        if (c.state().now > std::numeric_limits<SimTime>::max()-seconds) { out << "无法再推进这么长的时间。\n"; return; }
        end += seconds;
    } else { out << "请选择菜单中的数字。\n"; return; }
    const auto notices=advance_with_npcs(c,end); out << "你等待了一段时间。\n"; show_npc_notices(notices,out);
    if (before_action && c.state().actions.at(before_action->id).status == Status::Succeeded) {
        if (before_action->command.kind == Kind::Process) out << (player_view(c.state()).powder > before.powder ? "加工完成，制成一份药粉。\n" : "加工结束，但这次未制成药粉。\n");
        if (before_action->command.kind == Kind::UsePowder) out << "研习完成，药粉已消耗，研习成果已记录。\n";
    }
}
void save_menu(Core& c, std::istream& in, std::ostream& out, const std::filesystem::path& path) {
    out << "\n[1] 保存当前进度\n[2] 读取上次保存\n[0] 返回\n";
    const auto n = choice(in,out); if (!n || *n == 0) return;
    if (*n == 1) {
        try { save_atomic(c.state(),path); out << "已保存当前进度，进行中的动作也会保留。\n"; }
        catch (const std::exception&) { out << "存档失败，请检查保存目录；当前进度仍保留。\n"; }
    } else if (*n == 2) {
        try { Core loaded(load_snapshot(path)); c = std::move(loaded); out << "已读取存档，回到第 " << c.state().now << " 模拟秒。\n"; }
        catch (const std::exception&) { out << "读档失败：没有可用存档或文件已损坏，当前进度保留。\n"; }
    } else out << "请选择菜单中的数字。\n";
}
}
int run_interactive(Core& c, std::istream& in, std::ostream& out, const std::filesystem::path& path,const LoanChooser& chooser) {
    show_npc_notices(advance_with_npcs(c,c.state().now),out);
    const auto initial = player_view(c.state());
    out << "欢迎来到借炉炼药交互演示。\n你现在有 " << initial.money << " 灵石和 " << initial.raw << " 份原料，可向林岚借炉，制成药粉并研习。\n"
        << "林岚会根据自己的安排与提议条件回应，也会在等待时做自己的事。读菜单不耗时；退出前可手动存档。\n"
        << "建议顺序：借炉 -> 加工 -> 等待 -> 归还 -> 退押金 -> 使用药粉 -> 等待。\n";
    out << (chooser?"协商模式：本地语言模型；请求失败时会明确显示规则回退。\n":"协商模式：规则，未调用语言模型。\n");
    while (true) {
        show_state(c,out);
        out << "\n[1] 与林岚交谈、借还\n[2] 加工、研习、中止\n[3] 等待与进度\n[4] 存档与读档\n[0] 退出演示\n";
        const auto n = choice(in,out); if (!n || *n == 0) break;
        const auto before = player_view(c.state());
        try {
            if (*n == 1) talk_menu(c,in,out,chooser);
            else if (*n == 2) item_menu(c,in,out);
            else if (*n == 3) wait_menu(c,in,out);
            else if (*n == 4) save_menu(c,in,out,path);
            else out << "请选择菜单中的数字。\n";
        } catch (const std::exception&) { out << "这次操作未能完成，当前状态如下。\n"; }
        changes(before,c,out);
    }
    out << "演示结束。下次可通过存档继续，未保存的操作不会自动保留。\n";
    return 0;
}
}
