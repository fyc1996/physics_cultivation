#pragma once
#include "cultivation/content.hpp"
#include "cultivation/diagnostics.hpp"
#include <map>
#include <memory>
#include <set>

namespace cultivation {
inline constexpr std::size_t string_limit = 4096;
inline constexpr std::size_t collection_limit = 100000;
enum class Kind { BeginCultivation, Wait, Cancel };
enum class ActionStatus { Running, Completed, Cancelled, Interrupted };
struct Command {
    std::string id, actor;
    Kind kind = Kind::Wait;
    std::string environment, target_action;
    Duration duration = 0;
    bool operator==(const Command&) const = default;
};
struct Receipt {
    std::string command_id, action_id, reason;
    bool accepted = false;
    bool operator==(const Receipt&) const = default;
};
struct Actor {
    std::string id, stage_id, method_id, history_ref, location, active_action;
    SimTime birth_at = 0;
    int constitution_permille = 1000, method_control = 0;
    bool root_eligible = true, chapter_learned = false, body_allows_cultivation = true, alive = true;
    Aptitudes roots;
    ProgressState progress;
    bool operator==(const Actor&) const = default;
};
struct Environment {
    std::string id, location;
    int tier = 1, capacity = 0;
    bool operating = true;
    std::set<std::string> access;
    std::map<std::string, std::string> occupancy;
    bool operator==(const Environment&) const = default;
};
struct Action {
    std::string id, command_id, actor, environment;
    Kind kind = Kind::Wait;
    ActionStatus status = ActionStatus::Running;
    std::uint64_t order = 0;
    SimTime start_at = 0;
    std::optional<SimTime> due_at, ended_at;
    bool operator==(const Action&) const = default;
};
struct Event {
    std::uint64_t sequence = 0;
    SimTime at = 0;
    std::string kind, subject;
    bool operator==(const Event&) const = default;
};
struct World {
    std::string schema_version = "cultivation-save/0.1.0", content_version, binding_hash;
    SimTime now = 0;
    std::uint64_t sequence = 0, random_seed = 0;
    std::map<std::string, Actor> actors;
    std::map<std::string, Environment> environments;
    std::map<std::string, Action> actions;
    std::map<std::string, Command> commands;
    std::map<std::string, Receipt> receipts;
    std::vector<Event> events;
    bool operator==(const World&) const = default;
};
World make_growth_fixture();
void validate_world(const World&, const ContentCatalog&);
class Core {
public:
    Core(World world, ContentCatalog catalog);
    Receipt submit(const Command& command);
    void advance_to(SimTime time);
    const World& state() const { return *world_; }
    const CoreDiagnostics& diagnostics() const { return *diagnostics_; }
private:
    std::shared_ptr<const World> world_;
    ContentCatalog catalog_;
    std::shared_ptr<CoreDiagnostics> diagnostics_=std::make_shared<CoreDiagnostics>();
    World copy_state() const;
};
}
