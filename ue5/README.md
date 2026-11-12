# UE5：场景与游戏内呈现

工程入口：`我的项目/我的项目.uproject`（UE 5.8）。工程目录名称保持不变，MCP 启动脚本仍指向此处。

UE5 负责地形、关卡布局、资产组装、材质实例、灯光、水体、植被布置、碰撞、交互和游戏内效果。Blender 资产源文件放在根目录的 `blender/`。

项目自有内容统一使用内容浏览器中的 `/Game/PhysicsCultivation/`：

| 内容目录 | 用途 |
|---|---|
| `Maps/` | 项目关卡与场景 |
| `Art/Meshes/` | 导入的模型，按资产或资产组建子目录 |
| `Art/Materials/` | 材质与材质实例 |
| `Art/Textures/` | 导入的贴图 |
| `Blueprints/` | 场景交互与可复用蓝图 |

已有 `DemoTemplate`、`FirstPerson`、`Characters` 等模板目录保留原位，新项目内容放在上述命名空间。现有地图的 World Partition 外部 Actor / Object 目录保持原位；以后迁移资源需在 UE 内容浏览器操作并修复重定向器。

`Config/`、`Content/` 与 `.uproject` 是工程数据；`Saved/`、`Intermediate/`、`DerivedDataCache/`、`Binaries/` 等是本机运行或构建产物，已配置为 Git 忽略。它们此次保留在磁盘上。

从项目根目录运行 `powershell -ExecutionPolicy Bypass -File .\tools\mcp\start.ps1` 可启动两个编辑器的 MCP 服务。美术验收截图与记录统一归档到根目录 `art/validation/`。

离线人物世界使用本机回环适配器。原生世界入口为 `python -B -m prototype.shared_world.ue_world_transport`，v6.4 扩展使用 `python -B -m prototype.shared_world.ue_expansion_transport --manifest <基础模型清单>` 并按需传入各训练权重。使用服务打印的端口和令牌构造 UE 项目 `Content/Python` 中的 `WorldTransportClient`。扩展命令使用客户端的 `world_action`，参数来自玩家可见操作。切换存档后使用服务器返回的新会话标识。[联调报告](../docs/technical/validation/INTERACTION_V64_EXPANSION.md)
