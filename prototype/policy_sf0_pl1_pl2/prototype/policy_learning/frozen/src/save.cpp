#include "interaction/core.hpp"
#include <charconv>
#include <fstream>
#include <iomanip>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <type_traits>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif
namespace interaction {
namespace {
constexpr std::uintmax_t max_file = 16 * 1024 * 1024;
constexpr std::size_t max_count = snapshot_collection_limit;
void need(bool ok, const char* message) { if (!ok) throw std::runtime_error(message); }
template<class T> void write_atom(std::ostream& out, const T& v) {
    if constexpr (std::is_same_v<T,std::string>) out << std::quoted(v);
    else if constexpr (std::is_enum_v<T>) out << static_cast<int>(v);
    else out << v;
    out << ' ';
}
template<class... T> void put(std::ostream& out, const T&... fields) { (write_atom(out,fields),...); out << '\n'; }
template<class T> void read_atom(std::istream& in, T& v) {
    if constexpr (std::is_same_v<T,std::string>) { in >> std::quoted(v); need(v.size() <= snapshot_string_limit,"snapshot string too long"); }
    else if constexpr (std::is_enum_v<T>) { int n = 0; in >> n; v = static_cast<T>(n); }
    else in >> v;
    need(static_cast<bool>(in),"invalid snapshot field");
}
template<class... T> void get(std::istream& in, T&... fields) { (read_atom(in,fields),...); }
std::size_t count(std::istream& in) { std::size_t n = 0; get(in,n); need(n <= max_count,"snapshot collection too large"); return n; }
template<class T> const std::string& key(const T& value) {
    if constexpr (std::is_same_v<T,Receipt>) return value.command_id; else return value.id;
}
template<class T,class F> void section(std::ostream& out, const std::string& tag, const std::map<std::string,T>& values, F write) {
    put(out,tag,values.size()); for (const auto& [id,value] : values) { (void)id; write(out,value); }
}
template<class T,class F> std::map<std::string,T> section(std::istream& in, const std::string& expected, F read) {
    std::string tag; get(in,tag); need(tag == expected,"wrong snapshot section"); const auto n = count(in);
    std::map<std::string,T> result;
    for (std::size_t i=0;i<n;++i) { T value = read(in); const auto id = key(value); need(!id.empty() && result.emplace(id,std::move(value)).second,"duplicate or empty snapshot key"); }
    return result;
}
void strings(std::ostream& out, const std::vector<std::string>& values) { put(out,values.size()); for (const auto& v : values) put(out,v); }
std::vector<std::string> strings(std::istream& in) {
    std::vector<std::string> result; const auto n = count(in); result.reserve(n);
    for (std::size_t i=0;i<n;++i) { std::string v; get(in,v); result.push_back(std::move(v)); } return result;
}
void write_command(std::ostream& o, const Command& c) {
    put(o,c.id,c.actor,c.kind,c.item,c.material,c.other,c.offer,c.loan,c.target_action,c.amount,c.fee,c.deposit,c.duration,c.offer_revision,c.destination.x,c.destination.y,c.to_slot);
    put(o,c.replacement_offer,c.response_code);
}
Command read_command(std::istream& i, int version) {
    Command c; get(i,c.id,c.actor,c.kind,c.item,c.material,c.other,c.offer,c.loan,c.target_action,c.amount,c.fee,c.deposit,c.duration,c.offer_revision,c.destination.x,c.destination.y,c.to_slot);
    if (version >= 2) get(i,c.replacement_offer,c.response_code);
    return c;
}
std::string encode(const World& w) {
    std::ostringstream out; out << std::setprecision(std::numeric_limits<double>::max_digits10);
    put(out,w.now,w.epoch,w.sequence);
    section(out,"ACTORS",w.actors,[](auto& o,const Actor& a) { put(o,a.id,a.money,a.position.x,a.position.y,a.processing,a.knows_recipe,a.sessions,a.progress); });
    section(out,"NPCS",w.npcs,[](auto& o,const NpcProfile& n) { put(o,n.id,n.tool,n.caution,n.work_at,n.goal_sessions); });
    section(out,"CONTAINERS",w.containers,[](auto& o,const Container& c) { put(o,c.id,c.owner,c.return_slot,c.position.x,c.position.y); });
    section(out,"ITEMS",w.items,[](auto& o,const Item& i) { put(o,i.id,i.owner,i.container,i.kind,i.quality,i.condition,i.spoiled,i.cracked); });
    section(out,"OFFERS",w.offers,[](auto& o,const Offer& x) { put(o,x.id,x.proposer,x.recipient,x.lender,x.borrower,x.item,x.fee,x.deposit,x.duration,x.expires_at,x.revision,x.status,x.supersedes); });
    section(out,"LOANS",w.loans,[](auto& o,const Loan& x) { put(o,x.id,x.lender,x.borrower,x.item,x.deposit_paid,x.refunded,x.delivered_at,x.due_at,x.returned_at,x.refund_due_at,x.condition_at_delivery,x.normal_wear,x.overdue,x.refund_overdue,x.disputed); });
    section(out,"ACTIONS",w.actions,[](auto& o,const Action& a) {
        put(o,a.id,a.order,a.status,a.starts_at,a.completes_at,a.start_position.x,a.start_position.y); write_command(o,a.command);
        strings(o,a.participants); strings(o,a.reserved_items); put(o,a.reserved_money.size());
        for (const auto& [id,money] : a.reserved_money) put(o,id,money);
    });
    section(out,"RECEIPTS",w.receipts,[](auto& o,const Receipt& r) { put(o,r.command_id,r.action_id,r.status,r.reason); });
    put(out,std::string("EVENTS"),w.events.size());
    for (const auto& e : w.events) put(out,e.sequence,e.time,e.kind,e.subject);
    return out.str();
}
World decode(const std::string& text, int version) {
    std::istringstream in(text); World w; get(in,w.now,w.epoch,w.sequence);
    w.actors = section<Actor>(in,"ACTORS",[](auto& i) { Actor a; get(i,a.id,a.money,a.position.x,a.position.y,a.processing,a.knows_recipe,a.sessions,a.progress); return a; });
    if (version >= 2) w.npcs = section<NpcProfile>(in,"NPCS",[](auto& i) { NpcProfile n; get(i,n.id,n.tool,n.caution,n.work_at,n.goal_sessions); return n; });
    w.containers = section<Container>(in,"CONTAINERS",[](auto& i) { Container c; get(i,c.id,c.owner,c.return_slot,c.position.x,c.position.y); return c; });
    w.items = section<Item>(in,"ITEMS",[](auto& i) { Item x; get(i,x.id,x.owner,x.container,x.kind,x.quality,x.condition,x.spoiled,x.cracked); return x; });
    w.offers = section<Offer>(in,"OFFERS",[version](auto& i) { Offer x; get(i,x.id,x.proposer,x.recipient,x.lender,x.borrower,x.item,x.fee,x.deposit,x.duration,x.expires_at,x.revision,x.status); if (version >= 2) get(i,x.supersedes); return x; });
    w.loans = section<Loan>(in,"LOANS",[](auto& i) { Loan x; get(i,x.id,x.lender,x.borrower,x.item,x.deposit_paid,x.refunded,x.delivered_at,x.due_at,x.returned_at,x.refund_due_at,x.condition_at_delivery,x.normal_wear,x.overdue,x.refund_overdue,x.disputed); return x; });
    w.actions = section<Action>(in,"ACTIONS",[version](auto& i) {
        Action a; get(i,a.id,a.order,a.status,a.starts_at,a.completes_at,a.start_position.x,a.start_position.y); a.command = read_command(i,version);
        a.participants = strings(i); a.reserved_items = strings(i); const auto n = count(i);
        for (std::size_t k=0;k<n;++k) { std::string id; Money money = 0; get(i,id,money); need(a.reserved_money.emplace(id,money).second,"duplicate money lock"); }
        return a;
    });
    w.receipts = section<Receipt>(in,"RECEIPTS",[](auto& i) { Receipt r; get(i,r.command_id,r.action_id,r.status,r.reason); return r; });
    std::string tag; get(in,tag); need(tag == "EVENTS","missing event section"); const auto n = count(in); w.events.reserve(n);
    for (std::size_t k=0;k<n;++k) { Event e; get(in,e.sequence,e.time,e.kind,e.subject); w.events.push_back(std::move(e)); }
    in >> std::ws; need(in.eof(),"unexpected snapshot data");
    if (version == 1 && w.actors.contains("lan") && w.items.contains("furnace") && w.items.at("furnace").owner == "lan")
        w.npcs.emplace("lan",default_lan_profile());
    validate_world(w); return w;
}
std::uint64_t checksum(const std::string& body) {
    std::uint64_t result = 14695981039346656037ULL;
    for (const unsigned char byte : body) { result ^= byte; result *= 1099511628211ULL; }
    return result;
}
}
void save_atomic(const World& world, const std::filesystem::path& path) {
    validate_world(world); const auto body = encode(world); need(body.size()+100 <= max_file,"snapshot too large");
    need(world.epoch < std::numeric_limits<std::uint64_t>::max(),"runtime epoch exhausted");
    (void)decode(body,2); // Prove the exact payload meets all reader limits before touching existing files.
    need(!path.empty(),"empty save path"); if (!path.parent_path().empty()) std::filesystem::create_directories(path.parent_path());
    const auto temp = std::filesystem::path(path.wstring()+L".tmp");
    const auto backup = std::filesystem::path(path.wstring()+L".bak");
    {
        std::ofstream out(temp,std::ios::binary|std::ios::trunc); need(static_cast<bool>(out),"cannot open temporary save");
        out << "CULTIVATION_CORE 2\n" << checksum(body) << '\n' << body;
        out.flush(); need(static_cast<bool>(out),"cannot write temporary save"); out.close(); need(!out.fail(),"cannot close temporary save");
    }
    if (std::filesystem::exists(path)) {
        bool readable = false;
        try { (void)load_snapshot(path); readable = true; } catch (const std::exception&) {}
        if (readable) std::filesystem::copy_file(path,backup,std::filesystem::copy_options::overwrite_existing);
    }
#ifdef _WIN32
    if (!MoveFileExW(temp.c_str(),path.c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))
        throw std::runtime_error("atomic save replacement failed: "+std::to_string(GetLastError()));
#else
    std::filesystem::rename(temp,path);
#endif
}
World load_snapshot(const std::filesystem::path& path) {
    const auto size = std::filesystem::file_size(path); need(size <= max_file,"snapshot too large");
    std::ifstream file(path,std::ios::binary); need(static_cast<bool>(file),"cannot open snapshot");
    std::string data(static_cast<std::size_t>(size),'\0'); file.read(data.data(),static_cast<std::streamsize>(size));
    need(file.gcount() == static_cast<std::streamsize>(size) && file.peek() == std::char_traits<char>::eof(),"snapshot changed while reading");
    const auto first = data.find('\n'); const auto second = first == std::string::npos ? first : data.find('\n',first+1);
    need(first != std::string::npos && second != std::string::npos,"unsupported or corrupt save version");
    const auto header = data.substr(0,first);
    const int version = header == "CULTIVATION_CORE 1" ? 1 : header == "CULTIVATION_CORE 2" ? 2 : 0;
    need(version != 0,"unsupported or corrupt save version");
    std::uint64_t expected = 0; const auto hash_text = data.substr(first+1,second-first-1);
    const auto parsed = std::from_chars(hash_text.data(),hash_text.data()+hash_text.size(),expected);
    need(!hash_text.empty() && parsed.ec == std::errc{} && parsed.ptr == hash_text.data()+hash_text.size(),"invalid save checksum");
    const auto body = data.substr(second+1); need(checksum(body) == expected,"save checksum mismatch");
    auto world = decode(body,version); need(world.epoch < std::numeric_limits<std::uint64_t>::max(),"runtime epoch exhausted"); ++world.epoch;
    return world;
}
}
