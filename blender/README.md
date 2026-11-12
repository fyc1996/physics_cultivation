# Blender：美术资产制作

Blender 负责建模、雕刻、UV、贴图制作、绑定与动画，以及单件资产检查；最终场景组装、地形、灯光和游戏内效果在 UE5 完成。

| 目录 | 内容 |
|---|---|
| `assets/characters/` | 人物、服装、骨骼和动画源文件 |
| `assets/architecture/` | 建筑、屋顶、梁柱、门窗等模块源文件 |
| `assets/props/` | 家具、器物、武器和生活道具源文件 |
| `assets/nature/` | 岩石、植物等自然资产源文件 |
| `textures/` | 贴图源文件和输出贴图，按资产名建子目录 |
| `exports/` | 交给 UE5 的 FBX、GLB 等文件，按资产名建子目录 |
| `previews/` | 单件资产预览图，按资产名建子目录 |

每件资产使用稳定的英文标识，例如 `shop_wood_01`，源文件可保存为 `assets/architecture/shop_wood_01/shop_wood_01.blend`，贴图、导出和预览沿用同一标识。开始制作后先将 Blender 文件保存到对应目录；MCP 启动脚本只加载插件，不自动保存资产。

公共参考放在 `../art/references/`，正式美术检查记录放在 `../art/validation/`；风格依据为 `../docs/art/STYLE_GUIDE.md`。工具脚本统一放在 `../tools/`。

交付流程：Blender 源文件 → `exports/` 和 `textures/` → UE 内容浏览器导入 `PhysicsCultivation/Art/` → 在 `PhysicsCultivation/Maps/` 中组装场景。不要直接把 FBX 当作 UE 已导入的资产，也不要用文件管理器移动 UE 的 `.uasset`、`.umap` 或外部 Actor 文件。
