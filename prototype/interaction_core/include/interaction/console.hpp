#pragma once
#include "interaction/core.hpp"
#include "interaction/model.hpp"
#include <iosfwd>

namespace interaction {
int run_interactive(Core& core, std::istream& input, std::ostream& output,
                    const std::filesystem::path& save_path,const LoanChooser& chooser = {});
}
