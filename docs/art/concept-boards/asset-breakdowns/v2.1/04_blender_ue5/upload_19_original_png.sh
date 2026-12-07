#!/usr/bin/env bash
set -euo pipefail
DIR="docs/art/concept-boards/asset-breakdowns/v2.1/01_original_reference_sheets"
if [[ ! -d .git ]] && ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "请在仓库根目录执行"; exit 1; fi
if ! git remote get-url origin | grep -q "fyc1996/physics_cultivation"; then echo "仓库与预期不同"; exit 1; fi
count=$(find "$DIR" -maxdepth 1 -type f -name '*.png' | wc -l | tr -d ' ')
if [[ "$count" -ne 19 ]]; then echo "期望19张PNG, 实际$count"; exit 1; fi
git add -- "$DIR"
git commit -m "docs(art): add 19 original Lanchuan asset reference PNGs"
git push origin HEAD
