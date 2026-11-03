#include "cultivation/core.hpp"
#include "cultivation/save.hpp"
#include "test_support.hpp"
#include <fstream>
#include <iterator>
#include <limits>
#include <thread>
#include <chrono>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#endif
using namespace cultivation;
namespace fs = std::filesystem;
std::string read(const fs::path& p) { std::ifstream f(p, std::ios::binary); return {std::istreambuf_iterator<char>(f), {}}; }
void write(const fs::path& p, const std::string& s) { std::ofstream f(p, std::ios::binary); f << s; }
void replace_once(std::string& s, const std::string& from, const std::string& to) {
    auto at = s.find(from); CHECK(at != std::string::npos); s.replace(at, from.size(), to);
}
int main() { return suite([] {
    const auto catalog = compiled_catalog();
    fs::create_directories("save-tests"); const fs::path path = "save-tests/checkpoint.save";
    Core core(make_growth_fixture(), catalog); auto start = core.state().now;
    Command c; c.id = "grow"; c.actor = "person-0"; c.kind = Kind::BeginCultivation; c.environment = "room-0";
    core.submit(c); core.advance_to(start + 997);
    run("in-flight round trip includes all rational state and receipts", [&] {
        save_atomic(core.state(), catalog, path);
        CHECK(load_snapshot(path, catalog) == core.state());
        Core resumed(load_snapshot(path, catalog), catalog), uninterrupted(core.state(), catalog);
        auto before = resumed.state(); CHECK(resumed.submit(c).accepted); CHECK(resumed.state() == before);
        resumed.advance_to(start + 181 * day); uninterrupted.advance_to(start + 181 * day);
        CHECK(resumed.state() == uninterrupted.state());
    });
    run("truncation trailing data old formats and versions reject", [&] {
        save_atomic(core.state(), catalog, path); const auto good = read(path);
        for (const auto& bad : {good.substr(0, good.size() - 4), good + "garbage", std::string{"SF0 2\n"}, std::string{}}) {
            write(path, bad); auto before = core.state(); rejects([&] { (void)load_snapshot(path, catalog); }); CHECK(core.state() == before);
        }
        auto bad = good; replace_once(bad, "cultivation-save/0.1.0", "cultivation-save/9.9.9"); write(path, bad);
        rejects([&] { (void)load_snapshot(path, catalog); });
        bad = good; replace_once(bad, catalog.binding_hash, std::string(64, '0')); write(path, bad);
        rejects([&] { (void)load_snapshot(path, catalog); });
    });
    run("duplicate IDs collection/string limits and invalid rational reject", [&] {
        save_atomic(core.state(), catalog, path); const auto good = read(path);
        auto bad = good; replace_once(bad, "\"person-1\" \"realm.qi.layer_01\"", "\"person-0\" \"realm.qi.layer_01\""); write(path, bad);
        rejects([&] { (void)load_snapshot(path, catalog); });
        bad = good; replace_once(bad, "ACTORS 2", "ACTORS 100001"); write(path, bad);
        rejects([&] { (void)load_snapshot(path, catalog); });
        bad = good; replace_once(bad, core.state().actors.at("person-0").history_ref, std::string(4097, 'x')); write(path, bad);
        rejects([&] { (void)load_snapshot(path, catalog); });
        auto invalid = core.state(); invalid.actors.at("person-0").progress.remainder_denominator = 0;
        rejects([&] { save_atomic(invalid, catalog, path); });
    });
    run("failed save preserves prior readable file", [&] {
        save_atomic(core.state(), catalog, path); const auto before = read(path);
        auto bad = core.state(); bad.actors.at("person-0").method_control = -1;
        rejects([&] { save_atomic(bad, catalog, path); }); CHECK(read(path) == before);
        CHECK(load_snapshot(path, catalog) == core.state());
        fs::create_directories("save-tests/directory-target");
        rejects([&] { save_atomic(core.state(), catalog, "save-tests/directory-target"); });
        CHECK(fs::is_directory("save-tests/directory-target"));
    });
    run("file cap rejects before parsing", [&] {
        const fs::path large = "save-tests/oversized.save";
        { std::ofstream file(large, std::ios::binary); file.seekp(16 * 1024 * 1024); file.put('x'); }
        rejects([&] { (void)load_snapshot(large, catalog); });
    });
    run("out-of-range in-flight fraction is rejected on load and save", [&] {
        save_atomic(core.state(), catalog, path); auto bad = read(path);
        const auto& p = core.state().actors.at("person-0").progress;
        const auto text = std::to_string(p.progress) + " " + std::to_string(p.remainder_numerator) + " " + std::to_string(p.remainder_denominator) + "\n";
        replace_once(bad, text, "0 1 9223372036854775807\n"); write(path, bad);
        rejects([&] { (void)load_snapshot(path, catalog); });
        auto invalid = core.state(); invalid.actors.at("person-0").progress = {0, 1, std::numeric_limits<std::int64_t>::max()};
        rejects([&] { save_atomic(invalid, catalog, path); });
    });
#ifdef _WIN32
    run("persistent delete-sharing lock preserves old file", [&] {
        save_atomic(core.state(), catalog, path); const auto before = read(path);
        HANDLE lock = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                  nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        CHECK(lock != INVALID_HANDLE_VALUE);
        rejects([&] { save_atomic(core.state(), catalog, path); });
        CHECK(read(path) == before); CHECK(CloseHandle(lock) != 0);
        save_atomic(core.state(), catalog, path);
    });
    run("short delete-sharing lock is retried without copy or target deletion", [&] {
        save_atomic(core.state(), catalog, path);
        HANDLE lock = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                  nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        CHECK(lock != INVALID_HANDLE_VALUE);
        std::jthread release([lock] { std::this_thread::sleep_for(std::chrono::milliseconds(60)); CloseHandle(lock); });
        auto updated = core.state(); updated.random_seed = 1234;
        save_atomic(updated, catalog, path);
        CHECK(load_snapshot(path, catalog) == updated);
    });
#endif
}); }
