#pragma once
#include <cstdint>
#include <filesystem>
#include <map>
#include <string>
#include <vector>

namespace interaction {
inline constexpr std::size_t snapshot_string_limit = 4096;
inline constexpr std::size_t snapshot_collection_limit = 100000;
using Money = std::int64_t;
using SimTime = std::int64_t;
struct Point { double x = 0, y = 0; };
enum class Kind { Move, MakeLoanOffer, AcceptLoanOffer, Process, ReturnItem, Refund, UsePowder, CancelAction, CounterLoanOffer, DeclineLoanOffer };
enum class Status { Running, Succeeded, Failed, Cancelled };
enum class ItemKind { Furnace, Raw, Powder };
enum class Quality { Low, Ordinary, Fine };
enum class OfferStatus { Open, Committing, Committed, Cancelled, Failed, Expired, Superseded, Declined };
struct NpcProfile {
    std::string id, tool;
    int caution = 50;
    SimTime work_at = -1;
    std::int64_t goal_sessions = 1;
};
struct Actor {
    std::string id;
    Money money = 0;
    Point position;
    int processing = 0;
    bool knows_recipe = false;
    std::int64_t sessions = 0, progress = 0;
};
struct Container { std::string id, owner; bool return_slot = false; Point position; };
struct Item {
    std::string id, owner, container;
    ItemKind kind = ItemKind::Raw;
    Quality quality = Quality::Ordinary;
    int condition = 100;
    bool spoiled = false, cracked = false;
};
struct Command {
    std::string id, actor;
    Kind kind = Kind::Move;
    std::string item, material, other, offer, loan, target_action;
    Money amount = 0, fee = 2, deposit = 10;
    SimTime duration = 60;
    std::int64_t offer_revision = 1;
    Point destination;
    bool to_slot = false;
    std::string replacement_offer, response_code;
};
struct Receipt { std::string command_id, action_id; Status status = Status::Failed; std::string reason; };
struct Offer {
    std::string id, proposer, recipient, lender, borrower, item;
    Money fee = 0, deposit = 0;
    SimTime duration = 0, expires_at = 0;
    std::int64_t revision = 1;
    OfferStatus status = OfferStatus::Open;
    std::string supersedes;
};
struct Loan {
    std::string id, lender, borrower, item;
    Money deposit_paid = 0, refunded = 0;
    SimTime delivered_at = 0, due_at = 0, returned_at = -1, refund_due_at = -1;
    int condition_at_delivery = 0, normal_wear = 0;
    bool overdue = false, refund_overdue = false, disputed = false;
    bool complete() const { return returned_at >= 0 && refunded == deposit_paid && !disputed; }
};
struct Action {
    std::string id;
    std::uint64_t order = 0;
    Command command;
    Status status = Status::Running;
    SimTime starts_at = 0, completes_at = 0;
    Point start_position;
    std::vector<std::string> participants, reserved_items;
    std::map<std::string, Money> reserved_money;
};
struct Event { std::uint64_t sequence = 0; SimTime time = 0; std::string kind, subject; };
struct World {
    SimTime now = 0;
    std::uint64_t epoch = 1, sequence = 0;
    std::map<std::string, Actor> actors;
    std::map<std::string, NpcProfile> npcs;
    std::map<std::string, Container> containers;
    std::map<std::string, Item> items;
    std::map<std::string, Offer> offers;
    std::map<std::string, Loan> loans;
    std::map<std::string, Action> actions;
    std::map<std::string, Receipt> receipts;
    std::vector<Event> events;
};
World make_sf0();
NpcProfile default_lan_profile();
void validate_world(const World& world);
class Core {
public:
    explicit Core(World world);
    Receipt submit(const Command& command);
    void advance_to(SimTime time);
    const World& state() const { return world_; }
    World snapshot() const { return world_; }
private:
    World world_;
    void finish(const std::string& action_id);
    void emit(const std::string& kind, const std::string& subject);
};
void save_atomic(const World& world, const std::filesystem::path& path);
World load_snapshot(const std::filesystem::path& path);
}
