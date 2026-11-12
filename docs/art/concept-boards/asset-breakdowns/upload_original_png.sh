#!/usr/bin/env bash
set -euo pipefail
# 从已克隆的 fyc1996/physics_cultivation 仓库根目录运行：
# 先把“岚川山宗资产结构分解图全集”解压并将 docs/ 合并到仓库。
root="$(git rev-parse --show-toplevel)"
cd "$root"
remote="$(git remote get-url origin)"
case "$remote" in
  *fyc1996/physics_cultivation*) ;;
  *) echo "仓库不匹配: $remote" >&2; exit 1;;
esac
asset_dir=docs/art/concept-boards/asset-breakdowns
files=(
  01_main_hall_structure.png
  02_south_main_gate_structure.png
  03_scripture_pavilion_pine.png
  04_disciple_residential_courtyard.png
  05_northeast_production_workshops.png
  06_terrain_roads_bridge_kit.png
  07_martial_training_defense.png
  08_herb_valley_farming.png
  09_northern_cultivation_caves.png
  10_market_and_warehouses.png
)
for filename in "${files[@]}"; do
  [[ -s "$asset_dir/$filename" ]] || { echo "缺少原图: $asset_dir/$filename" >&2; exit 1; }
done
git add -- "$asset_dir"
if git diff --cached --quiet -- "$asset_dir"; then
  echo "图片已在仓库中，无需重复提交。"
  exit 0
fi
git commit -m "docs(art): add ten Lanchuan sect asset breakdown PNG sheets"
git push origin HEAD
echo "成功提交十张 PNG 到: $asset_dir"
