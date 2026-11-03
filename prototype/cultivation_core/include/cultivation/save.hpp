#pragma once
#include "cultivation/core.hpp"
#include <filesystem>
namespace cultivation {
inline constexpr std::size_t snapshot_file_limit = 16 * 1024 * 1024;
void save_atomic(const World&, const ContentCatalog&, const std::filesystem::path&);
World load_snapshot(const std::filesystem::path&, const ContentCatalog&);
std::string encode_snapshot(const World&, const ContentCatalog&);
World decode_snapshot(const std::string&, const ContentCatalog&);
}
