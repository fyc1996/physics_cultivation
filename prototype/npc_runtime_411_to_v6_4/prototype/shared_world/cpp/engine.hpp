#pragma once
#include "cultivation/core.hpp"
#include "history.hpp"
#include <array>
#include <map>
#include <set>

namespace shared {
using I = std::int64_t;
using Bag = std::array<I, 4>;
inline constexpr Bag recipe{1000,100,1,0};
struct Person { I money=0; Bag inventory{}; bool ink=false; };
struct Offer {
    int id=0, maker=0, item=0, taker=-1;
    std::string kind, status="open";
    I quantity=0, price=0, expires=0;
    Bag escrow{};
    std::set<int> declined;
};
struct Job { int actor=0, owner=0, item=0, reference=-1; std::string kind; I quantity=0, due=0; std::string command_id; I commit_sequence=0, progress_before=0; };
struct Request {
    int actor=0, target=-1, item=0; std::string verb; I quantity=0, price=0;
    bool operator==(const Request&) const = default;
};
struct Receipt { bool accepted=false; std::string reason; int reference=-1; };
struct Event { I sequence=0, at=0; std::string kind; int actor=-1, other=-1, reference=-1, item=-1; I quantity=0, money=0; };
class World {
public:
    World(int count, int seed, int scarcity);
    Receipt command(const std::string&, const Request&);
    void advance(I seconds);
    std::string json() const;
    std::string dump() const;
    void restore(const std::string&);
    void validate() const;
    std::string diagnostics() const;
    void seal_history();
    std::string history_counts() const;
private:
    struct Diagnostics { cultivation::TimingCounter backup,validation,state_export,snapshot_export; };
    std::shared_ptr<Diagnostics> diagnostics_=std::make_shared<Diagnostics>();
    cultivation::ContentCatalog catalog_;
    cultivation::Core growth_;
    std::vector<Person> people_;
    Bag stock_{}, initial_{}, consumed_{}, produced_{};
    I money_initial_=0, sequence_=0;
    int seed_=0, scarcity_=1, next_offer_=0;
    std::map<int, Offer> offers_;
    std::map<int, Job> jobs_;
    HistoryMap<std::string, std::pair<Request, Receipt>> receipts_;
    HistoryLog<Event> events_;
    // Derived validation cache: never serialized or exposed to K.
    mutable std::size_t checked_events_=0;
    mutable I checked_at_=0, checked_batches_=0, checked_products_=0;
    World history_free_backup();
    void restore_transaction(World&&, std::size_t, const std::string* = nullptr) noexcept;
    I now() const { return growth_.state().now; }
    bool busy(int) const;
    bool workstation() const;
    Receipt apply(const Request&);
    void refund(Offer&);
    void record_progress(const Job&);
    void emit(std::string kind, int actor, int other=-1, int ref=-1, int item=-1, I quantity=0, I money=0);
};
std::string receipt_json(const Receipt&);
}
