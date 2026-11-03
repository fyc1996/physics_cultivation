#include "interaction/core.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <set>
#include <stdexcept>
#include <utility>
namespace interaction {
namespace {
void require(bool ok, const char* reason) { if (!ok) throw std::runtime_error(reason); }
SimTime add_time(SimTime a, SimTime b) {
    require(a >= 0 && b >= 0 && b <= std::numeric_limits<SimTime>::max() - a, "time overflow");
    return a + b;
}
double distance(Point a, Point b) { return std::hypot(a.x - b.x, a.y - b.y); }
bool busy(const World& w, const std::string& actor) {
    for (const auto& [id, a] : w.actions) {
        (void)id;
        if (a.status == Status::Running && std::find(a.participants.begin(), a.participants.end(), actor) != a.participants.end()) return true;
    }
    return false;
}
Money available(const World& w, const std::string& actor, const std::string& except) {
    Money result = w.actors.at(actor).money;
    for (const auto& [id, a] : w.actions) {
        if (id == except || a.status != Status::Running) continue;
        if (const auto i = a.reserved_money.find(actor); i != a.reserved_money.end()) {
            require(i->second >= 0 && i->second <= result, "invalid money reservation"); result -= i->second;
        }
    }
    return result;
}
void item_free(const World& w, const std::string& item, const std::string& except) {
    for (const auto& [id, a] : w.actions) {
        if (id != except && a.status == Status::Running)
            require(std::find(a.reserved_items.begin(), a.reserved_items.end(), item) == a.reserved_items.end(), "item occupied");
    }
}
Money sum_money(Money a, Money b) {
    require(a >= 0 && b >= 0 && b <= std::numeric_limits<Money>::max() - a, "money overflow"); return a + b;
}
void near(const World& w, const std::string& a, const std::string& b) {
    require(distance(w.actors.at(a).position, w.actors.at(b).position) <= 3.0, "not reachable");
}
void command_bounds(const Command& c) {
    for (const auto* field : {&c.id,&c.actor,&c.item,&c.material,&c.other,&c.offer,&c.loan,&c.target_action,&c.replacement_offer,&c.response_code})
        require(field->size() <= snapshot_string_limit,"command field too long");
    require(c.id.size() <= snapshot_string_limit-7,"derived action id too long");
    if (c.kind == Kind::MakeLoanOffer) require(c.offer.size() <= snapshot_string_limit-5,"derived loan id too long");
    if (c.kind == Kind::CounterLoanOffer) require(c.replacement_offer.size() <= snapshot_string_limit-5,"derived loan id too long");
}
struct Requirements {
    SimTime duration = 1;
    std::vector<std::string> participants, items;
    std::map<std::string,Money> money;
};
Requirements action_requirements(const World& w, const Command& c, Point start) {
    Requirements r; r.participants = {c.actor};
    switch (c.kind) {
    case Kind::Move: {
        const double seconds = std::ceil(distance(start,c.destination)/2.0);
        require(std::isfinite(seconds) && seconds < static_cast<double>(std::numeric_limits<SimTime>::max()),"movement too long");
        r.duration = static_cast<SimTime>(seconds); break;
    }
    case Kind::MakeLoanOffer:
        require(!c.offer.empty() && w.actors.contains(c.other),"missing offer recipient"); break;
    case Kind::CounterLoanOffer:
    case Kind::DeclineLoanOffer: {
        const auto& o = w.offers.at(c.offer);
        require(c.actor == o.recipient && c.offer_revision == o.revision,"invalid response binding"); break;
    }
    case Kind::AcceptLoanOffer: {
        const auto& o = w.offers.at(c.offer);
        require(c.actor == o.recipient && c.offer_revision == o.revision,"invalid acceptance binding");
        r.duration = 2; r.participants = {o.lender,o.borrower}; r.items = {o.item};
        r.money[o.borrower] = sum_money(o.fee,o.deposit); break;
    }
    case Kind::ReturnItem: {
        const auto& l = w.loans.at(c.loan); require(c.actor == l.borrower,"invalid return binding");
        r.duration = 2; r.items = {l.item}; if (!c.to_slot) r.participants.push_back(l.lender); break;
    }
    case Kind::Refund: {
        const auto& l = w.loans.at(c.loan); require(c.actor == l.lender && c.amount > 0,"invalid refund binding");
        r.duration = 2; r.money[c.actor] = c.amount; break;
    }
    case Kind::Process:
        require(!c.item.empty() && !c.material.empty() && c.item != c.material,"invalid processing references");
        r.duration = 30; r.items = {c.item,c.material}; break;
    case Kind::UsePowder:
        require(!c.item.empty(),"missing powder reference"); r.duration = 10; r.items = {c.item}; break;
    default: throw std::runtime_error("unsupported stored action");
    }
    return r;
}
bool same_members(const std::vector<std::string>& actual, const std::vector<std::string>& expected) {
    const std::set<std::string> members(actual.begin(),actual.end());
    return members.size() == actual.size() && members == std::set<std::string>(expected.begin(),expected.end());
}
void verify(const World& w, const Command& c, const std::string& except, bool completing) {
    const auto& actor = w.actors.at(c.actor);
    switch (c.kind) {
    case Kind::Move:
        require(std::isfinite(c.destination.x) && std::isfinite(c.destination.y), "invalid destination"); break;
    case Kind::MakeLoanOffer: {
        require(!c.offer.empty() && !w.offers.contains(c.offer), "offer id unavailable");
        const auto& item = w.items.at(c.item);
        require(c.actor != c.other && (item.owner == c.actor || item.owner == c.other), "invalid parties");
        require(item.kind == ItemKind::Furnace, "only durable tools can be borrowed");
        require(c.duration > 0 && c.fee >= 0 && c.deposit >= 0, "invalid loan terms");
        (void)sum_money(c.fee, c.deposit); (void)add_time(add_time(w.now,2),add_time(c.duration,1));
        (void)add_time(w.now,completing ? 121 : 122);
        near(w,c.actor,c.other); break;
    }
    case Kind::AcceptLoanOffer: {
        const auto& o = w.offers.at(c.offer);
        require(o.recipient == c.actor, "only recipient may accept");
        require(c.offer_revision == o.revision, "terms changed");
        require(o.status == (completing ? OfferStatus::Committing : OfferStatus::Open), "offer closed");
        require(w.now <= o.expires_at && !w.loans.contains("loan/"+o.id), "offer expired or committed");
        const auto& item = w.items.at(o.item);
        require(item.owner == o.lender && item.container == "bag_"+o.lender, "lender lacks custody");
        near(w,o.lender,o.borrower); item_free(w,o.item,except);
        const Money payment = sum_money(o.fee,o.deposit);
        require(available(w,o.borrower,except) >= payment, "insufficient funds");
        (void)sum_money(w.actors.at(o.lender).money,payment);
        (void)add_time(add_time(w.now,completing ? 0 : 2),add_time(o.duration,1)); break;
    }
    case Kind::CounterLoanOffer:
    case Kind::DeclineLoanOffer: {
        const auto& o = w.offers.at(c.offer);
        require(o.status == OfferStatus::Open && o.recipient == c.actor && o.revision == c.offer_revision,"offer closed or response not permitted");
        require(w.now <= o.expires_at,"offer expired"); near(w,c.actor,o.proposer);
        if (c.kind == Kind::CounterLoanOffer) {
            require(!c.replacement_offer.empty() && !w.offers.contains(c.replacement_offer),"replacement offer unavailable");
            require(c.fee >= 0 && c.deposit >= 0 && c.duration > 0,"invalid counter terms");
            require(o.revision < std::numeric_limits<std::int64_t>::max(),"offer revision exhausted");
            (void)sum_money(c.fee,c.deposit); (void)add_time(w.now,completing ? 121 : 122);
            (void)add_time(add_time(w.now,3),add_time(c.duration,1));
        }
        break;
    }
    case Kind::ReturnItem: {
        const auto& loan = w.loans.at(c.loan); const auto& item = w.items.at(loan.item);
        require(loan.borrower == c.actor && loan.returned_at < 0, "not an outstanding borrowed item");
        require(item.owner == loan.lender && item.container == "bag_"+c.actor, "borrower lacks custody");
        item_free(w,item.id,except);
        if (c.to_slot) require(distance(actor.position,w.containers.at("slot_"+loan.lender).position) <= 2.0, "return slot not reachable");
        else near(w,c.actor,loan.lender);
        (void)add_time(w.now,completing ? 61 : 63); break;
    }
    case Kind::Refund: {
        const auto& loan = w.loans.at(c.loan);
        require(loan.lender == c.actor && c.amount > 0 && c.amount <= loan.deposit_paid-loan.refunded, "invalid refund");
        near(w,c.actor,loan.borrower);
        require(available(w,c.actor,except) >= c.amount, "insufficient funds");
        (void)sum_money(w.actors.at(loan.borrower).money,c.amount); break;
    }
    case Kind::Process: {
        const auto& tool = w.items.at(c.item); const auto& raw = w.items.at(c.material);
        require(actor.knows_recipe && actor.processing >= 30, "recipe or skill unavailable");
        require(tool.kind == ItemKind::Furnace && tool.container == "bag_"+c.actor && tool.condition >= 1, "usable furnace not held");
        require(raw.kind == ItemKind::Raw && raw.owner == c.actor && raw.container == "bag_"+c.actor, "own material not held");
        require(!w.items.contains("powder/"+c.id), "output id unavailable");
        item_free(w,c.item,except); item_free(w,c.material,except); break;
    }
    case Kind::UsePowder: {
        const auto& item = w.items.at(c.item);
        require(item.kind == ItemKind::Powder && item.owner == c.actor && item.container == "bag_"+c.actor, "own powder not held");
        item_free(w,c.item,except);
        require(actor.sessions < std::numeric_limits<std::int64_t>::max(), "practice count overflow");
        const int gain = item.quality == Quality::Low ? 3 : item.quality == Quality::Fine ? 15 : 10;
        (void)add_time(actor.progress,gain); break;
    }
    default: throw std::runtime_error("unsupported action");
    }
}
}
NpcProfile default_lan_profile() { return {"lan","furnace",80,120,1}; }
World make_sf0() {
    World w;
    const auto actor = [&](const std::string& id, Money money, Point p, int skill, bool recipe) {
        w.actors.emplace(id, Actor{id, money, p, skill, recipe});
        w.containers.emplace("bag_" + id, Container{"bag_" + id, id, false, p});
        w.containers.emplace("slot_" + id, Container{"slot_" + id, id, true, {p.x, p.y + 1}});
    };
    actor("player", 20, {-4,0}, 40, true); actor("lan", 10, {0,0}, 80, true);
    actor("yan", 15, {6,0}, 0, false); actor("qi", 10, {0,6}, 35, true); actor("qiu", 20, {6,6}, 0, false);
    w.items.emplace("furnace", Item{"furnace", "lan", "bag_lan", ItemKind::Furnace});
    w.items.emplace("raw_player", Item{"raw_player", "player", "bag_player", ItemKind::Raw});
    w.items.emplace("raw_lan", Item{"raw_lan", "lan", "bag_lan", ItemKind::Raw});
    w.items.emplace("raw_qi", Item{"raw_qi", "qi", "bag_qi", ItemKind::Raw});
    w.items.emplace("raw_yan_bad", Item{"raw_yan_bad", "yan", "bag_yan", ItemKind::Raw, Quality::Low, 100, true});
    w.items.emplace("raw_yan_fine", Item{"raw_yan_fine", "yan", "bag_yan", ItemKind::Raw, Quality::Fine});
    w.items.emplace("powder_qiu", Item{"powder_qiu", "qiu", "bag_qiu", ItemKind::Powder});
    w.npcs.emplace("lan",default_lan_profile());
    return w;
}
void validate_world(const World& w) {
    require(w.now >= 0 && w.epoch > 0 && !w.actors.empty(), "invalid world clock or actors");
    for (const auto& [id, a] : w.actors) {
        require(id == a.id && !id.empty() && a.money >= 0 && a.sessions >= 0 && a.progress >= 0, "invalid actor");
        require(std::isfinite(a.position.x) && std::isfinite(a.position.y), "invalid position");
        require(a.processing >= 0 && a.processing <= 100, "invalid skill");
        require(w.containers.contains("bag_" + id), "missing inventory");
    }
    for (const auto& [id, c] : w.containers) {
        require(id == c.id && w.actors.contains(c.owner), "invalid container");
        require(std::isfinite(c.position.x) && std::isfinite(c.position.y), "invalid container position");
        require(id == (c.return_slot ? "slot_" : "bag_")+c.owner, "invalid container ownership");
    }
    for (const auto& [id,npc] : w.npcs) {
        require(id == npc.id && w.actors.contains(id) && w.items.contains(npc.tool),"invalid NPC reference");
        require(w.items.at(npc.tool).owner == id && w.items.at(npc.tool).kind == ItemKind::Furnace,"invalid NPC tool ownership");
        require(npc.caution >= 0 && npc.caution <= 100 && npc.work_at >= -1 && npc.goal_sessions >= 0,"invalid NPC configuration");
    }
    for (const auto& [id, i] : w.items) {
        require(id == i.id && w.actors.contains(i.owner) && w.containers.contains(i.container), "invalid item reference");
        require(i.condition >= 0 && i.condition <= 100, "invalid condition");
        require(i.kind >= ItemKind::Furnace && i.kind <= ItemKind::Powder && i.quality >= Quality::Low && i.quality <= Quality::Fine, "invalid item enum");
        const auto& container = w.containers.at(i.container);
        if (container.return_slot) require(container.owner == i.owner, "return slot contains another owner's item");
    }
    for (const auto& [id,o] : w.offers) {
        require(id == o.id && w.actors.contains(o.proposer) && w.actors.contains(o.recipient) && w.actors.contains(o.lender) && w.actors.contains(o.borrower), "invalid offer parties");
        require(o.lender != o.borrower && o.proposer != o.recipient &&
            ((o.proposer == o.lender && o.recipient == o.borrower) || (o.proposer == o.borrower && o.recipient == o.lender)), "inconsistent offer parties");
        require(w.items.contains(o.item) && w.items.at(o.item).kind == ItemKind::Furnace, "invalid offer item");
        require(o.fee >= 0 && o.deposit >= 0 && o.duration > 0 && o.revision > 0 && o.expires_at >= 0 && o.expires_at < std::numeric_limits<SimTime>::max(), "invalid offer terms");
        (void)sum_money(o.fee,o.deposit);
        require(o.status >= OfferStatus::Open && o.status <= OfferStatus::Declined, "invalid offer status");
    }
    std::set<std::string> replaced;
    for (const auto& [id,o] : w.offers) {
        if (o.supersedes.empty()) continue;
        require(w.offers.contains(o.supersedes) && replaced.insert(o.supersedes).second,"invalid counter lineage");
        const auto& old = w.offers.at(o.supersedes);
        require(old.status == OfferStatus::Superseded && old.revision < std::numeric_limits<std::int64_t>::max() && o.revision == old.revision+1,"invalid counter revision");
        require(o.proposer == old.recipient && o.recipient == old.proposer && o.lender == old.lender && o.borrower == old.borrower && o.item == old.item && id != old.id,"inconsistent counter parties");
    }
    for (const auto& [id,o] : w.offers) require(o.status != OfferStatus::Superseded || replaced.contains(id),"superseded offer lacks successor");
    std::set<std::string> out_items, occupied_actors, occupied_items;
    for (const auto& [id,l] : w.loans) {
        require(id == l.id && w.actors.contains(l.lender) && w.actors.contains(l.borrower) && l.lender != l.borrower && w.items.contains(l.item), "invalid loan reference");
        require(l.deposit_paid >= 0 && l.refunded >= 0 && l.refunded <= l.deposit_paid && l.condition_at_delivery >= 0 && l.condition_at_delivery <= 100 && l.normal_wear >= 0 && l.normal_wear <= l.condition_at_delivery, "invalid loan amounts");
        require(l.delivered_at >= 0 && l.delivered_at <= w.now && l.due_at > l.delivered_at && l.due_at < std::numeric_limits<SimTime>::max(), "invalid loan timing");
        require(l.returned_at == -1 || (l.returned_at >= l.delivered_at && l.returned_at <= w.now), "invalid return time");
        require(l.refund_due_at == -1 || (l.returned_at >= 0 && l.refund_due_at >= l.returned_at && l.refund_due_at < std::numeric_limits<SimTime>::max()), "invalid refund time");
        require(l.returned_at >= 0 || w.now <= l.due_at || l.overdue, "missing loan deadline event");
        require(l.returned_at <= l.due_at || l.overdue, "missing late return history");
        require(l.refund_due_at < 0 || w.now <= l.refund_due_at || l.refunded == l.deposit_paid || l.refund_overdue, "missing refund deadline event");
        if (l.returned_at < 0) require(out_items.insert(l.item).second && w.items.at(l.item).container == "bag_"+l.borrower, "invalid outstanding custody");
    }
    std::map<std::string,Money> reserved;
    for (const auto& [id,a] : w.actions) {
        require(id == a.id && id == "action/"+a.command.id && w.actors.contains(a.command.actor), "invalid action identity");
        require(a.order > 0 && a.order <= w.sequence && a.starts_at >= 0 && a.starts_at <= w.now && a.completes_at >= a.starts_at, "invalid action timing");
        require(a.status >= Status::Running && a.status <= Status::Cancelled && a.command.kind >= Kind::Move && a.command.kind <= Kind::DeclineLoanOffer && a.command.kind != Kind::CancelAction, "invalid action enum");
        command_bounds(a.command);
        require(std::isfinite(a.start_position.x) && std::isfinite(a.start_position.y),"invalid action start position");
        const auto expected = action_requirements(w,a.command,a.start_position);
        require(a.completes_at-a.starts_at == expected.duration,"action duration does not match definition");
        require(same_members(a.participants,expected.participants),"incomplete action participants");
        require(same_members(a.reserved_items,expected.items),"incomplete action item reservations");
        require(a.reserved_money == expected.money,"incorrect action money reservation");
        require(w.receipts.contains(a.command.id) && w.receipts.at(a.command.id).action_id == id && w.receipts.at(a.command.id).status == a.status, "missing action receipt");
        if (a.status != Status::Running) continue;
        require(a.completes_at >= w.now && std::isfinite(a.start_position.x) && std::isfinite(a.start_position.y), "invalid running action");
        require(std::find(a.participants.begin(),a.participants.end(),a.command.actor) != a.participants.end(), "actor not participating");
        for (const auto& person : a.participants) require(w.actors.contains(person) && occupied_actors.insert(person).second, "duplicate active actor");
        for (const auto& item : a.reserved_items) require(w.items.contains(item) && occupied_items.insert(item).second, "missing or duplicate active item");
        for (const auto& [person,amount] : a.reserved_money) {
            require(w.actors.contains(person) && amount >= 0, "invalid active money lock"); reserved[person] = sum_money(reserved[person],amount);
            require(reserved[person] <= w.actors.at(person).money, "overcommitted money");
        }
        if (a.command.kind == Kind::Move) require(std::isfinite(a.command.destination.x) && std::isfinite(a.command.destination.y), "invalid movement target");
        if (a.command.kind == Kind::Process) require(w.items.contains(a.command.item) && w.items.contains(a.command.material), "missing active processing resource");
        if (a.command.kind == Kind::UsePowder) require(w.items.contains(a.command.item), "missing active powder");
        if (a.command.kind == Kind::AcceptLoanOffer) require(w.offers.contains(a.command.offer) && w.offers.at(a.command.offer).status == OfferStatus::Committing, "missing committing offer");
        if (a.command.kind == Kind::ReturnItem || a.command.kind == Kind::Refund) require(w.loans.contains(a.command.loan), "missing active loan");
    }
    for (const auto& [id,r] : w.receipts) {
        require(id == r.command_id && !id.empty() && r.status >= Status::Running && r.status <= Status::Cancelled, "invalid receipt");
        require(r.action_id.empty() || w.actions.contains(r.action_id), "receipt refers to missing action");
    }
    for (const auto& [id,o] : w.offers) {
        (void)id; require(o.status != OfferStatus::Open || o.expires_at >= w.now, "missing offer expiry event");
    }
    std::uint64_t last = 0;
    for (const auto& e : w.events) {
        require(e.sequence > last && e.sequence <= w.sequence && e.time >= 0 && e.time <= w.now, "invalid event order"); last = e.sequence;
    }
    require(last == w.sequence, "event sequence mismatch");
}
Core::Core(World world) : world_(std::move(world)) { validate_world(world_); }
Receipt Core::submit(const Command& c) {
    if (c.id.empty() || c.id.size() > snapshot_string_limit-7) return {c.id,{},Status::Failed,"invalid command id length"};
    if (const auto found = world_.receipts.find(c.id); found != world_.receipts.end()) return found->second;
    Receipt receipt{c.id, {}, Status::Failed, {}};
    try {
        command_bounds(c);
        require(!c.id.empty(), "empty command id");
        require(world_.actors.contains(c.actor), "unknown actor");
        if (c.kind == Kind::CancelAction) {
            auto& target = world_.actions.at(c.target_action);
            require(target.status == Status::Running, "action already finished");
            require(std::find(target.participants.begin(),target.participants.end(),c.actor) != target.participants.end(), "cannot cancel another actor");
            target.status = Status::Cancelled;
            world_.receipts.at(target.command.id).status = Status::Cancelled;
            if (target.command.kind == Kind::AcceptLoanOffer) world_.offers.at(target.command.offer).status = OfferStatus::Cancelled;
            emit("ACTION_CANCELLED",target.id);
            receipt = {c.id,target.id,Status::Succeeded,{}};
            world_.receipts.emplace(c.id,receipt); return receipt;
        }
        require(!busy(world_,c.actor), "actor busy"); verify(world_,c,{},false);
        const auto start = world_.actors.at(c.actor).position;
        const auto requirements = action_requirements(world_,c,start);
        Action a; a.id = "action/" + c.id; a.command = c; a.order = world_.sequence + 1;
        a.start_position = start; a.participants = requirements.participants;
        a.reserved_items = requirements.items; a.reserved_money = requirements.money;
        for (const auto& person : a.participants) require(!busy(world_,person), "participant busy");
        a.starts_at = world_.now; a.completes_at = add_time(world_.now,requirements.duration);
        receipt = {c.id, a.id, Status::Running, {}};
        if (c.kind == Kind::AcceptLoanOffer) world_.offers.at(c.offer).status = OfferStatus::Committing;
        world_.actions.emplace(a.id, a); emit("ACTION_STARTED", a.id);
    } catch (const std::exception& e) {
        receipt.reason = e.what();
        if (c.kind == Kind::AcceptLoanOffer && world_.offers.contains(c.offer)) {
            auto& o = world_.offers.at(c.offer);
            if (o.recipient == c.actor && o.revision == c.offer_revision && o.status == OfferStatus::Open) o.status = OfferStatus::Failed;
        }
    }
    world_.receipts.emplace(c.id, receipt);
    return receipt;
}
void Core::advance_to(SimTime target) {
    require(target >= world_.now, "cannot move time backwards");
    while (true) {
        SimTime next = target;
        std::string selected;
        std::uint64_t order = std::numeric_limits<std::uint64_t>::max();
        for (const auto& [id, a] : world_.actions) {
            if (a.status == Status::Running && a.completes_at <= next &&
                (a.completes_at < next || selected.empty() || a.order < order)) {
                next = a.completes_at; selected = id; order = a.order;
            }
        }
        for (const auto& [id,l] : world_.loans) {
            (void)id;
            if (l.returned_at < 0 && !l.overdue && l.due_at < std::numeric_limits<SimTime>::max()) next = std::min(next,l.due_at+1);
            if (l.refund_due_at >= 0 && l.refunded < l.deposit_paid && !l.refund_overdue) next = std::min(next,l.refund_due_at+1);
        }
        for (const auto& [id,o] : world_.offers) {
            (void)id; if (o.status == OfferStatus::Open) next = std::min(next,o.expires_at+1);
        }
        if (!selected.empty() && world_.actions.at(selected).completes_at != next) selected.clear();
        world_.now = next;
        for (const auto& [id, a] : world_.actions) {
            (void)id;
            if (a.status != Status::Running || a.command.kind != Kind::Move) continue;
            const double fraction = a.completes_at == a.starts_at ? 1.0 : std::clamp(
                static_cast<double>(next - a.starts_at) / static_cast<double>(a.completes_at - a.starts_at), 0.0, 1.0);
            world_.actors.at(a.command.actor).position = {
                a.start_position.x + fraction * (a.command.destination.x - a.start_position.x),
                a.start_position.y + fraction * (a.command.destination.y - a.start_position.y)};
        }
        if (!selected.empty()) finish(selected);
        for (auto& [id,l] : world_.loans) {
            if (l.returned_at < 0 && world_.now > l.due_at && !l.overdue) { l.overdue = true; emit("LOAN_OVERDUE",id); }
            if (l.refund_due_at >= 0 && world_.now > l.refund_due_at && l.refunded < l.deposit_paid && !l.refund_overdue) { l.refund_overdue = true; emit("REFUND_OVERDUE",id); }
        }
        for (auto& [id,o] : world_.offers) {
            if (o.status == OfferStatus::Open && world_.now > o.expires_at) { o.status = OfferStatus::Expired; emit("OFFER_EXPIRED",id); }
        }
        if (world_.now == target) {
            bool more = false;
            for (const auto& [id,a] : world_.actions) { (void)id; if (a.status == Status::Running && a.completes_at == target) more = true; }
            if (!more) break;
        }
    }
}
void Core::finish(const std::string& id) {
    const auto a = world_.actions.at(id); const auto& c = a.command;
    try {
        verify(world_,c,id,true);
        World next = world_;
        if (c.kind == Kind::MakeLoanOffer) {
            const auto lender = next.items.at(c.item).owner;
            const auto borrower = lender == c.actor ? c.other : c.actor;
            next.offers.emplace(c.offer,Offer{c.offer,c.actor,c.other,lender,borrower,c.item,c.fee,c.deposit,c.duration,add_time(next.now,120)});
        } else if (c.kind == Kind::CounterLoanOffer) {
            auto& old = next.offers.at(c.offer); auto replacement = old;
            replacement.id = c.replacement_offer; replacement.proposer = c.actor; replacement.recipient = old.proposer;
            replacement.fee = c.fee; replacement.deposit = c.deposit; replacement.duration = c.duration;
            replacement.revision = old.revision+1; replacement.status = OfferStatus::Open;
            replacement.expires_at = add_time(next.now,120); replacement.supersedes = old.id;
            old.status = OfferStatus::Superseded; next.offers.emplace(replacement.id,std::move(replacement));
        } else if (c.kind == Kind::DeclineLoanOffer) {
            next.offers.at(c.offer).status = OfferStatus::Declined;
        } else if (c.kind == Kind::AcceptLoanOffer) {
            auto& o = next.offers.at(c.offer); const auto payment = sum_money(o.fee,o.deposit);
            next.actors.at(o.borrower).money -= payment; next.actors.at(o.lender).money += payment;
            auto& item = next.items.at(o.item); item.container = "bag_"+o.borrower;
            Loan loan; loan.id = "loan/"+o.id; loan.lender = o.lender; loan.borrower = o.borrower; loan.item = o.item;
            loan.deposit_paid = o.deposit; loan.delivered_at = next.now; loan.due_at = add_time(next.now,o.duration); loan.condition_at_delivery = item.condition;
            next.loans.emplace(loan.id,loan); o.status = OfferStatus::Committed;
        } else if (c.kind == Kind::ReturnItem) {
            auto& loan = next.loans.at(c.loan); auto& item = next.items.at(loan.item);
            item.container = (c.to_slot ? "slot_" : "bag_")+loan.lender;
            loan.returned_at = next.now; loan.overdue = loan.overdue || next.now > loan.due_at;
            loan.disputed = item.condition == 0 && loan.condition_at_delivery > loan.normal_wear;
            if (!loan.disputed) loan.refund_due_at = add_time(next.now,60);
        } else if (c.kind == Kind::Refund) {
            auto& loan = next.loans.at(c.loan);
            if (loan.refund_due_at >= 0 && next.now > loan.refund_due_at) loan.refund_overdue = true;
            next.actors.at(loan.lender).money -= c.amount; next.actors.at(loan.borrower).money += c.amount; loan.refunded += c.amount;
        } else if (c.kind == Kind::Process) {
            const auto raw = next.items.at(c.material);
            auto& tool = next.items.at(c.item); --tool.condition;
            for (auto& [key,loan] : next.loans) {
                (void)key;
                if (loan.item == c.item && loan.borrower == c.actor && loan.returned_at < 0) ++loan.normal_wear;
            }
            if (!raw.spoiled && !tool.cracked) {
                const std::string output = "powder/"+c.id;
                next.items.emplace(output,Item{output,c.actor,"bag_"+c.actor,ItemKind::Powder,raw.quality});
            }
            next.items.erase(c.material);
        } else if (c.kind == Kind::UsePowder) {
            auto& actor = next.actors.at(c.actor); const auto q = next.items.at(c.item).quality;
            actor.progress += q == Quality::Low ? 3 : q == Quality::Fine ? 15 : 10;
            ++actor.sessions; next.items.erase(c.item);
        }
        next.actions.at(id).status = Status::Succeeded; next.receipts.at(c.id).status = Status::Succeeded;
        world_ = std::move(next); emit("ACTION_SUCCEEDED",id);
    } catch (const std::exception& e) {
        world_.actions.at(id).status = Status::Failed;
        auto& r = world_.receipts.at(c.id); r.status = Status::Failed; r.reason = e.what();
        if (c.kind == Kind::AcceptLoanOffer) world_.offers.at(c.offer).status = OfferStatus::Failed;
        emit("ACTION_FAILED",id);
    }
}
void Core::emit(const std::string& kind, const std::string& subject) {
    require(world_.sequence != std::numeric_limits<std::uint64_t>::max(), "event sequence overflow");
    world_.events.push_back({++world_.sequence, world_.now, kind, subject});
}
}
