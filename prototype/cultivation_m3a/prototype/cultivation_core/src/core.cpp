#include "cultivation/core.hpp"
#include <algorithm>
#include <limits>
#include <stdexcept>
#include <utility>

namespace cultivation {
namespace {
void require(bool condition, const char* reason) { if (!condition) throw std::invalid_argument(reason); }
void text(const std::string& value, bool nonempty = true) {
    require(value.size() <= string_limit && (!nonempty || !value.empty()) && value.find('\0') == std::string::npos, "invalid string");
}
SimTime after(SimTime at, Duration duration) {
    require(at >= 0 && duration >= 0 && at <= std::numeric_limits<SimTime>::max() - duration, "time overflow");
    return at + duration;
}
bool supported(Kind kind) { return kind == Kind::BeginCultivation || kind == Kind::Wait || kind == Kind::Cancel; }
bool supported(ActionStatus status) {
    return status == ActionStatus::Running || status == ActionStatus::Completed || status == ActionStatus::Cancelled || status == ActionStatus::Interrupted;
}
void emit(World& w, const std::string& kind, const std::string& subject) {
    if (w.sequence == std::numeric_limits<std::uint64_t>::max() || w.events.size() >= collection_limit)
        throw std::overflow_error("event budget exceeded");
    w.events.push_back({++w.sequence, w.now, kind, subject});
}
GrowthFactors factors(const Actor& actor, const Environment& env, const ContentCatalog& catalog) {
    const auto& stage = catalog.stage(actor.stage_id);
    return {catalog.method(actor.method_id).fit_permille(actor.roots),
            !env.operating || env.tier < stage.min_environment ? 0 : env.tier == stage.min_environment ? 1000 : 1250, 1000};
}
void stop(World& w, Action& action, ActionStatus status, const std::string& kind) {
    action.status = status; action.ended_at = w.now;
    w.actors.at(action.actor).active_action.clear();
    if (action.kind == Kind::BeginCultivation) w.environments.at(action.environment).occupancy.erase(action.actor);
    emit(w, kind, action.id);
}
std::string block(const Actor& actor, const Environment& env, const ContentCatalog& catalog) {
    if (!actor.root_eligible) return "root_ineligible";
    if (!actor.chapter_learned) return "chapter_not_learned";
    if (actor.method_control < catalog.method(actor.method_id).control_min) return "control_below_minimum";
    if (!actor.body_allows_cultivation) return "body_not_usable";
    if (actor.progress.progress == 10000) return "stage_full";
    if (!env.operating || env.tier < catalog.stage(actor.stage_id).min_environment) return "environment_unusable";
    if (actor.location != env.location) return "not_at_location";
    if (!env.access.contains(actor.id)) return "no_actual_access";
    if (env.occupancy.size() >= static_cast<std::size_t>(env.capacity)) return "environment_full";
    return {};
}
void command_shape(const Command& c) {
    text(c.id); text(c.actor); text(c.environment, false); text(c.target_action, false);
    require(c.id.size() <= string_limit - 7 && c.duration >= 0 && supported(c.kind), "invalid command");
}
}

void validate_world(const World& w, const ContentCatalog& catalog) {
    require(w.schema_version == "cultivation-save/0.1.0" && w.content_version == catalog.content_version &&
            w.binding_hash == catalog.binding_hash && w.now >= 0, "world version/binding/time mismatch");
    for (auto count : {w.actors.size(), w.environments.size(), w.actions.size(), w.commands.size(), w.receipts.size(), w.events.size()})
        require(count <= collection_limit, "collection limit");
    for (const auto& [id, actor] : w.actors) {
        text(id); text(actor.history_ref); text(actor.location); text(actor.active_action, false);
        require(id == actor.id && actor.birth_at >= 0 && actor.birth_at <= w.now && actor.method_control >= 0 && actor.method_control <= 100, "invalid actor");
        const auto& stage = catalog.stage(actor.stage_id);
        (void)catalog.method(actor.method_id).fit_permille(actor.roots);
        validate_progress(actor.progress);
        const auto expires = life_deadline(actor.birth_at, stage.life_years, actor.constitution_permille);
        require(!actor.alive || expires > w.now, "alive actor beyond lifespan");
        if (!actor.active_action.empty()) {
            require(actor.alive && w.actions.contains(actor.active_action), "missing active action");
            const auto& action = w.actions.at(actor.active_action);
            require(action.actor == id && action.status == ActionStatus::Running, "bad active binding");
        }
    }
    for (const auto& [id, env] : w.environments) {
        text(id); text(env.location);
        require(id == env.id && env.tier >= 0 && env.tier <= 7 && env.capacity >= 0 && env.capacity <= static_cast<int>(collection_limit) && env.occupancy.size() <= static_cast<std::size_t>(env.capacity), "invalid environment");
        require(env.access.size() <= collection_limit, "access limit");
        for (const auto& person : env.access) require(w.actors.contains(person), "unknown access actor");
        for (const auto& [person, action_id] : env.occupancy) {
            require(w.actions.contains(action_id) && w.actors.contains(person), "unknown occupancy");
            const auto& action = w.actions.at(action_id);
            require(action.actor == person && action.environment == id && action.kind == Kind::BeginCultivation && action.status == ActionStatus::Running, "inconsistent occupancy");
        }
    }
    require(w.commands.size() == w.receipts.size(), "missing command receipts");
    std::map<std::string, std::string> cancel_commands;
    for (const auto& [id, c] : w.commands) {
        command_shape(c); require(id == c.id && w.receipts.contains(id) && w.actors.contains(c.actor), "bad command record");
        const auto& r = w.receipts.at(id); text(r.action_id, false); text(r.reason, false);
        require(r.command_id == id && (!r.accepted || w.actions.contains(r.action_id)), "bad receipt");
        if (!r.accepted) require(r.action_id.empty() && !r.reason.empty(), "invalid rejected receipt");
        else {
            const auto& action = w.actions.at(r.action_id);
            require(r.reason.empty() && action.actor == c.actor, "receipt actor/reason mismatch");
            if (c.kind == Kind::Cancel) {
                require(c.target_action == action.id && action.status == ActionStatus::Cancelled && action.ended_at.has_value(), "invalid accepted cancellation");
                require(cancel_commands.emplace(action.id, id).second, "duplicate accepted cancellation");
            } else require(action.command_id == id && action.kind == c.kind && action.environment == c.environment, "receipt action mismatch");
        }
    }
    for (const auto& [id, action] : w.actions) {
        text(id); text(action.environment, false);
        require(id == action.id && w.actors.contains(action.actor) && w.commands.contains(action.command_id) &&
                action.kind != Kind::Cancel && supported(action.kind) && supported(action.status) &&
                action.start_at >= 0 && action.start_at <= w.now && action.order > 0 && action.order <= w.sequence, "invalid action");
        const auto& command = w.commands.at(action.command_id);
        require(command.actor == action.actor && command.kind == action.kind && command.environment == action.environment &&
                w.receipts.at(action.command_id).accepted && w.receipts.at(action.command_id).action_id == id, "bad action command");
        require(action.kind != Kind::Wait || action.due_at == after(action.start_at, command.duration), "bad wait boundary");
        require(action.kind != Kind::BeginCultivation || !action.due_at, "bad growth boundary");
        if (action.status == ActionStatus::Running) {
            const auto& actor = w.actors.at(action.actor);
            require(!action.ended_at && actor.alive && actor.active_action == id, "running action mismatch");
            if (action.kind == Kind::Wait) require(action.due_at && *action.due_at > w.now, "expired running wait");
            else {
                require(w.environments.contains(action.environment), "missing growth environment");
                auto env = w.environments.at(action.environment);
                require(env.occupancy.contains(action.actor) && env.occupancy.at(action.actor) == id, "missing growth occupancy");
                env.occupancy.erase(action.actor);
                require(block(actor, env, catalog).empty(), "invalid running prerequisites");
                (void)time_to_full(catalog.stage(actor.stage_id), factors(actor, env, catalog), actor.progress);
            }
        } else require(action.ended_at && *action.ended_at >= action.start_at && *action.ended_at <= w.now, "bad ended action");
        if (action.status == ActionStatus::Cancelled) require(cancel_commands.contains(id), "cancelled action without accepted command");
    }
    std::uint64_t sequence = 0;
    SimTime at = 0;
    const std::set<std::string> kinds{"ActionStarted", "CommandRejected", "ActionCancelled", "StageFull", "WaitCompleted", "Died", "ActionInterrupted"};
    for (const auto& event : w.events) {
        text(event.subject); require(kinds.contains(event.kind) && event.sequence > sequence && event.sequence <= w.sequence && event.at >= at && event.at <= w.now, "invalid event order");
        sequence = event.sequence; at = event.at;
    }
    require(sequence == w.sequence, "missing event sequence");
}
World make_growth_fixture() {
    const auto catalog = compiled_catalog();
    World w; w.content_version = catalog.content_version; w.binding_hash = catalog.binding_hash; w.now = 1000 * year;
    for (const auto* id : {"person-0", "person-1"}) {
        Actor actor; actor.id = id; actor.stage_id = "realm.qi.layer_01"; actor.method_id = "method.clear_balance";
        actor.history_ref = "INITIAL_HISTORY/v0.6.0/chapter160h/control160h/verified-before-T0";
        actor.location = "loc.stone_academy"; actor.birth_at = w.now - 16 * year;
        actor.chapter_learned = true; actor.method_control = 20; actor.roots = {50, 50, 50, 50, 50};
        w.actors.emplace(actor.id, actor);
    }
    Environment env; env.id = "room-0"; env.location = "loc.stone_academy"; env.capacity = 1;
    env.access = {"person-0", "person-1"}; w.environments.emplace(env.id, env);
    return w;
}
Core::Core(World world, ContentCatalog catalog) : world_(std::make_shared<const World>(std::move(world))), catalog_(std::move(catalog)) { validate_world(*world_, catalog_); }
Receipt Core::submit(const Command& command) {
    command_shape(command);
    if (const auto found = world_->commands.find(command.id); found != world_->commands.end())
        return found->second == command ? world_->receipts.at(command.id) : Receipt{command.id, {}, "command_id_reused", false};
    auto w = copy_state();
    Receipt receipt{command.id, {}, {}, false};
    auto reject = [&](const std::string& reason) {
        receipt.reason = reason; w.commands.emplace(command.id, command); w.receipts.emplace(command.id, receipt);
        emit(w, "CommandRejected", command.id);
    };
    require(w.actors.contains(command.actor), "unknown actor");
    auto& actor = w.actors.at(command.actor);
    std::string reason;
    if (!actor.alive) reason = "actor_dead";
    else if (command.kind == Kind::Cancel) {
        if (!w.actions.contains(command.target_action)) reason = "unknown_action";
        else {
            auto& action = w.actions.at(command.target_action);
            if (action.actor != command.actor || action.status != ActionStatus::Running) reason = "action_not_owned_or_running";
            else { stop(w, action, ActionStatus::Cancelled, "ActionCancelled"); receipt.action_id = action.id; receipt.accepted = true; }
        }
    } else if (!actor.active_action.empty()) reason = "actor_busy";
    else if (command.kind == Kind::Wait && command.duration == 0) reason = "wait_requires_positive_duration";
    else if (command.kind == Kind::BeginCultivation) {
        if (!w.environments.contains(command.environment)) reason = "unknown_environment";
        else reason = block(actor, w.environments.at(command.environment), catalog_);
    }
    if (!reason.empty()) reject(reason);
    else {
        if (command.kind != Kind::Cancel) {
            Action action; action.id = "action:" + command.id; action.command_id = command.id;
            action.actor = command.actor; action.environment = command.environment; action.kind = command.kind; action.start_at = w.now;
            if (command.kind == Kind::Wait) action.due_at = after(w.now, command.duration);
            else (void)time_to_full(catalog_.stage(actor.stage_id), factors(actor, w.environments.at(command.environment), catalog_), actor.progress);
            emit(w, "ActionStarted", action.id); action.order = w.sequence;
            actor.active_action = action.id;
            if (command.kind == Kind::BeginCultivation) w.environments.at(command.environment).occupancy.emplace(actor.id, action.id);
            receipt.action_id = action.id; receipt.accepted = true; w.actions.emplace(action.id, action);
        }
        w.commands.emplace(command.id, command); w.receipts.emplace(command.id, receipt);
    }
    { ScopedTiming measured(diagnostics_->validation); validate_world(w, catalog_); }
    world_ = std::make_shared<const World>(std::move(w)); return receipt;
}
void Core::advance_to(SimTime time) {
    require(time >= world_->now, "cannot reverse time");
    auto w = copy_state();
    while (w.now < time) {
        SimTime next = time;
        for (const auto& [id, actor] : w.actors) {
            (void)id;
            if (actor.alive) next = std::min(next, life_deadline(actor.birth_at, catalog_.stage(actor.stage_id).life_years, actor.constitution_permille));
        }
        for (const auto& [id, action] : w.actions) {
            (void)id; if (action.status != ActionStatus::Running) continue;
            if (action.kind == Kind::Wait) next = std::min(next, *action.due_at);
            else {
                const auto& actor = w.actors.at(action.actor);
                auto finish = time_to_full(catalog_.stage(actor.stage_id), factors(actor, w.environments.at(action.environment), catalog_), actor.progress);
                if (finish && *finish <= next - w.now) next = w.now + *finish;
            }
        }
        require(next > w.now, "invalid zero-time running boundary");
        for (const auto& [id, action] : w.actions) {
            (void)id; if (action.status != ActionStatus::Running || action.kind != Kind::BeginCultivation) continue;
            auto& actor = w.actors.at(action.actor);
            actor.progress = integrate_growth(catalog_.stage(actor.stage_id), factors(actor, w.environments.at(action.environment), catalog_), next - w.now, actor.progress).state;
        }
        w.now = next;
        for (auto& [id, actor] : w.actors) {
            if (actor.alive && w.now >= life_deadline(actor.birth_at, catalog_.stage(actor.stage_id).life_years, actor.constitution_permille)) {
                actor.alive = false; emit(w, "Died", id);
                if (!actor.active_action.empty()) stop(w, w.actions.at(actor.active_action), ActionStatus::Interrupted, "ActionInterrupted");
            }
        }
        std::vector<std::string> order;
        for (const auto& [id, action] : w.actions) if (action.status == ActionStatus::Running) order.push_back(id);
        std::sort(order.begin(), order.end(), [&](const auto& a, const auto& b) { return w.actions.at(a).order < w.actions.at(b).order; });
        for (const auto& id : order) {
            auto& action = w.actions.at(id);
            if (action.kind == Kind::Wait && *action.due_at <= w.now) stop(w, action, ActionStatus::Completed, "WaitCompleted");
            else if (action.kind == Kind::BeginCultivation && w.actors.at(action.actor).progress.progress == 10000)
                stop(w, action, ActionStatus::Completed, "StageFull");
        }
    }
    { ScopedTiming measured(diagnostics_->validation); validate_world(w, catalog_); }
    world_ = std::make_shared<const World>(std::move(w));
}
World Core::copy_state() const {
    ScopedTiming measured(diagnostics_->backup);
    return *world_;
}
}
