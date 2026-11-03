#include "cultivation/save.hpp"
#include <atomic>
#include <charconv>
#include <cctype>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <streambuf>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#endif

namespace cultivation {
namespace {
void ensure(bool value, const char* message) { if (!value) throw std::runtime_error(message); }
class BoundedBuffer : public std::streambuf {
public:
    std::string data;
    std::streamsize xsputn(const char* text, std::streamsize count) override {
        ensure(count >= 0 && static_cast<std::size_t>(count) <= snapshot_file_limit - data.size(), "snapshot file limit");
        data.append(text, static_cast<std::size_t>(count)); return count;
    }
    int_type overflow(int_type ch) override {
        if (traits_type::eq_int_type(ch, traits_type::eof())) return traits_type::not_eof(ch);
        ensure(data.size() < snapshot_file_limit, "snapshot file limit");
        data.push_back(traits_type::to_char_type(ch)); return ch;
    }
};
class Reader {
public:
    explicit Reader(const std::string& data) : in(data) {}
    std::string token() {
        in >> std::ws; std::string result;
        while (in.peek() != std::char_traits<char>::eof() && !std::isspace(static_cast<unsigned char>(in.peek()))) {
            ensure(result.size() < 64, "numeric/token limit"); result.push_back(static_cast<char>(in.get()));
        }
        ensure(!result.empty(), "missing token"); return result;
    }
    void word(const char* expected) { ensure(token() == expected, "unexpected snapshot section"); }
    template<class T> T number() {
        const auto source = token(); T value{};
        const auto result = std::from_chars(source.data(), source.data() + source.size(), value);
        ensure(result.ec == std::errc{} && result.ptr == source.data() + source.size(), "invalid number"); return value;
    }
    bool boolean() { const int value = number<int>(); ensure(value == 0 || value == 1, "invalid boolean"); return value != 0; }
    std::size_t count() { const auto value = number<std::size_t>(); ensure(value <= collection_limit, "collection limit"); return value; }
    std::string string() {
        in >> std::ws; ensure(in.get() == '"', "expected quoted string"); std::string result;
        while (true) {
            int c = in.get(); ensure(c != std::char_traits<char>::eof(), "unterminated string");
            if (c == '"') return result;
            if (c == '\\') { c = in.get(); ensure(c == '\\' || c == '"', "invalid quoted escape"); }
            ensure(result.size() < string_limit && c != 0, "string limit/embedded NUL"); result.push_back(static_cast<char>(c));
        }
    }
    std::optional<SimTime> optional_time() {
        const bool has = boolean(); const auto value = number<SimTime>();
        ensure(has || value == 0, "invalid absent time");
        return has ? std::optional<SimTime>{value} : std::nullopt;
    }
    void end() { word("END"); in >> std::ws; ensure(in.peek() == std::char_traits<char>::eof(), "trailing snapshot data"); }
private:
    std::istringstream in;
};
template<class Map, class Value> void insert(Map& map, const std::string& id, Value value) {
    ensure(map.emplace(id, std::move(value)).second, "duplicate record ID");
}
void time(std::ostream& out, std::optional<SimTime> value) { out << value.has_value() << ' ' << value.value_or(0) << ' '; }
std::string serialize(const World& w) {
    BoundedBuffer buffer; std::ostream out(&buffer); out.exceptions(std::ios::badbit | std::ios::failbit);
    out << "CULTIVATION_SAVE 1\n" << std::quoted(w.schema_version) << ' ' << std::quoted(w.content_version) << ' ' << std::quoted(w.binding_hash) << '\n';
    out << w.now << ' ' << w.sequence << ' ' << w.random_seed << "\nACTORS " << w.actors.size() << '\n';
    for (const auto& [id, a] : w.actors) {
        out << std::quoted(id) << ' ' << std::quoted(a.stage_id) << ' ' << std::quoted(a.method_id) << ' ' << std::quoted(a.history_ref) << ' ' << std::quoted(a.location) << ' ' << std::quoted(a.active_action) << ' '
            << a.birth_at << ' ' << a.constitution_permille << ' ' << a.method_control << ' ' << a.root_eligible << ' ' << a.chapter_learned << ' ' << a.body_allows_cultivation << ' ' << a.alive << ' '
            << a.roots.metal << ' ' << a.roots.wood << ' ' << a.roots.fire << ' ' << a.roots.water << ' ' << a.roots.earth << ' '
            << a.progress.progress << ' ' << a.progress.remainder_numerator << ' ' << a.progress.remainder_denominator << '\n';
    }
    out << "ENVIRONMENTS " << w.environments.size() << '\n';
    for (const auto& [id, e] : w.environments) {
        out << std::quoted(id) << ' ' << std::quoted(e.location) << ' ' << e.tier << ' ' << e.capacity << ' ' << e.operating << "\nACCESS " << e.access.size();
        for (const auto& actor : e.access) out << ' ' << std::quoted(actor);
        out << "\nOCCUPANCY " << e.occupancy.size() << '\n';
        for (const auto& [actor, action] : e.occupancy) out << std::quoted(actor) << ' ' << std::quoted(action) << '\n';
    }
    out << "COMMANDS " << w.commands.size() << '\n';
    for (const auto& [id, c] : w.commands)
        out << std::quoted(id) << ' ' << std::quoted(c.actor) << ' ' << static_cast<int>(c.kind) << ' ' << std::quoted(c.environment) << ' ' << std::quoted(c.target_action) << ' ' << c.duration << '\n';
    out << "ACTIONS " << w.actions.size() << '\n';
    for (const auto& [id, a] : w.actions) {
        out << std::quoted(id) << ' ' << std::quoted(a.command_id) << ' ' << std::quoted(a.actor) << ' ' << std::quoted(a.environment) << ' ' << static_cast<int>(a.kind) << ' ' << static_cast<int>(a.status) << ' ' << a.order << ' ' << a.start_at << ' ';
        time(out, a.due_at); time(out, a.ended_at); out << '\n';
    }
    out << "RECEIPTS " << w.receipts.size() << '\n';
    for (const auto& [id, r] : w.receipts) out << std::quoted(id) << ' ' << std::quoted(r.action_id) << ' ' << std::quoted(r.reason) << ' ' << r.accepted << '\n';
    out << "EVENTS " << w.events.size() << '\n';
    for (const auto& e : w.events) out << e.sequence << ' ' << e.at << ' ' << std::quoted(e.kind) << ' ' << std::quoted(e.subject) << '\n';
    out << "END\n"; return buffer.data;
}
std::atomic<std::uint64_t> temporary_sequence{0};
void replace_file(const std::filesystem::path& path, const std::string& bytes) {
#ifdef _WIN32
    std::filesystem::path temporary;
    HANDLE file = INVALID_HANDLE_VALUE;
    for (int attempt = 0; attempt < 16 && file == INVALID_HANDLE_VALUE; ++attempt) {
        temporary = path.wstring() + L".tmp." + std::to_wstring(GetCurrentProcessId()) + L"." + std::to_wstring(++temporary_sequence);
        file = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (file == INVALID_HANDLE_VALUE && GetLastError() != ERROR_FILE_EXISTS) throw std::runtime_error("cannot create snapshot temporary");
    }
    ensure(file != INVALID_HANDLE_VALUE, "temporary name collision limit");
    DWORD written = 0;
    DWORD io_error = ERROR_SUCCESS;
    if (!WriteFile(file, bytes.data(), static_cast<DWORD>(bytes.size()), &written, nullptr)) io_error = GetLastError();
    else if (written != bytes.size()) io_error = ERROR_WRITE_FAULT;
    else if (!FlushFileBuffers(file)) io_error = GetLastError();
    if (!CloseHandle(file) && io_error == ERROR_SUCCESS) io_error = GetLastError();
    if (io_error != ERROR_SUCCESS) {
        DeleteFileW(temporary.c_str());
        throw std::runtime_error("snapshot write/flush/close failed, Win32=" + std::to_string(io_error));
    }
    DWORD move_error = ERROR_SUCCESS;
    for (int attempt = 0; attempt < 12; ++attempt) {
        if (MoveFileExW(temporary.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) return;
        move_error = GetLastError();
        const auto attributes = GetFileAttributesW(path.c_str());
        const bool directory = attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY);
        const bool transient_class = move_error == ERROR_ACCESS_DENIED || move_error == ERROR_SHARING_VIOLATION || move_error == ERROR_LOCK_VIOLATION;
        if (directory || !transient_class || attempt == 11) break;
        Sleep(20);
    }
    const bool cleaned = DeleteFileW(temporary.c_str()) != 0;
    const auto cleanup_error = cleaned ? ERROR_SUCCESS : GetLastError();
    throw std::runtime_error("snapshot atomic replacement failed, Win32=" + std::to_string(move_error) +
                             " cleanup=" + std::to_string(cleanup_error));
#else
    const auto temporary = std::filesystem::path(path.string() + ".tmp." + std::to_string(++temporary_sequence));
    { std::ofstream out(temporary, std::ios::binary | std::ios::trunc); out.exceptions(std::ios::badbit | std::ios::failbit); out << bytes; out.flush(); }
    std::filesystem::rename(temporary, path);
#endif
}
}
void save_atomic(const World& world, const ContentCatalog& catalog, const std::filesystem::path& path) {
    validate_world(world, catalog); replace_file(path, serialize(world));
}
std::string encode_snapshot(const World& world, const ContentCatalog& catalog) {
    validate_world(world, catalog); return serialize(world);
}
World load_snapshot(const std::filesystem::path& path, const ContentCatalog& catalog) {
    const auto size = std::filesystem::file_size(path); ensure(size <= snapshot_file_limit, "snapshot file limit");
    std::ifstream file(path, std::ios::binary); ensure(file.is_open(), "cannot open snapshot");
    std::string bytes(static_cast<std::size_t>(size) + 1, '\0'); file.read(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    ensure(file.gcount() == static_cast<std::streamsize>(size), "snapshot size changed or read failed"); bytes.resize(static_cast<std::size_t>(size));
    return decode_snapshot(bytes, catalog);
}
World decode_snapshot(const std::string& bytes, const ContentCatalog& catalog) {
    ensure(bytes.size() <= snapshot_file_limit, "snapshot file limit");
    Reader r(bytes); r.word("CULTIVATION_SAVE"); ensure(r.number<int>() == 1, "unsupported snapshot transport version");
    World w; w.schema_version = r.string(); w.content_version = r.string(); w.binding_hash = r.string();
    w.now = r.number<SimTime>(); w.sequence = r.number<std::uint64_t>(); w.random_seed = r.number<std::uint64_t>();
    r.word("ACTORS"); const auto actor_count = r.count();
    for (std::size_t i = 0; i < actor_count; ++i) {
        Actor a; a.id = r.string(); a.stage_id = r.string(); a.method_id = r.string(); a.history_ref = r.string(); a.location = r.string(); a.active_action = r.string();
        a.birth_at = r.number<SimTime>(); a.constitution_permille = r.number<int>(); a.method_control = r.number<int>();
        a.root_eligible = r.boolean(); a.chapter_learned = r.boolean(); a.body_allows_cultivation = r.boolean(); a.alive = r.boolean();
        a.roots.metal = r.number<int>(); a.roots.wood = r.number<int>(); a.roots.fire = r.number<int>(); a.roots.water = r.number<int>(); a.roots.earth = r.number<int>();
        a.progress.progress = r.number<int>(); a.progress.remainder_numerator = r.number<std::int64_t>(); a.progress.remainder_denominator = r.number<std::int64_t>();
        const auto id = a.id; insert(w.actors, id, std::move(a));
    }
    r.word("ENVIRONMENTS"); const auto environment_count = r.count();
    for (std::size_t i = 0; i < environment_count; ++i) {
        Environment e; e.id = r.string(); e.location = r.string(); e.tier = r.number<int>(); e.capacity = r.number<int>(); e.operating = r.boolean();
        r.word("ACCESS"); const auto access = r.count();
        for (std::size_t j = 0; j < access; ++j) ensure(e.access.insert(r.string()).second, "duplicate access ID");
        r.word("OCCUPANCY"); const auto occupancy = r.count();
        for (std::size_t j = 0; j < occupancy; ++j) { const auto actor = r.string(); const auto action = r.string(); insert(e.occupancy, actor, action); }
        const auto id = e.id; insert(w.environments, id, std::move(e));
    }
    r.word("COMMANDS"); const auto command_count = r.count();
    for (std::size_t i = 0; i < command_count; ++i) {
        Command c; c.id = r.string(); c.actor = r.string(); const int kind = r.number<int>(); ensure(kind >= 0 && kind <= 2, "invalid command kind"); c.kind = static_cast<Kind>(kind);
        c.environment = r.string(); c.target_action = r.string(); c.duration = r.number<Duration>(); const auto id = c.id; insert(w.commands, id, std::move(c));
    }
    r.word("ACTIONS"); const auto action_count = r.count();
    for (std::size_t i = 0; i < action_count; ++i) {
        Action a; a.id = r.string(); a.command_id = r.string(); a.actor = r.string(); a.environment = r.string();
        const int kind = r.number<int>(), status = r.number<int>(); ensure(kind >= 0 && kind < 2 && status >= 0 && status <= 3, "invalid action enum");
        a.kind = static_cast<Kind>(kind); a.status = static_cast<ActionStatus>(status); a.order = r.number<std::uint64_t>(); a.start_at = r.number<SimTime>(); a.due_at = r.optional_time(); a.ended_at = r.optional_time();
        const auto id = a.id; insert(w.actions, id, std::move(a));
    }
    r.word("RECEIPTS"); const auto receipt_count = r.count();
    for (std::size_t i = 0; i < receipt_count; ++i) {
        Receipt receipt; receipt.command_id = r.string(); receipt.action_id = r.string(); receipt.reason = r.string(); receipt.accepted = r.boolean(); const auto id = receipt.command_id; insert(w.receipts, id, std::move(receipt));
    }
    r.word("EVENTS"); const auto event_count = r.count();
    for (std::size_t i = 0; i < event_count; ++i) {
        Event e; e.sequence = r.number<std::uint64_t>(); e.at = r.number<SimTime>(); e.kind = r.string(); e.subject = r.string(); w.events.push_back(std::move(e));
    }
    r.end(); validate_world(w, catalog); return w;
}
}
