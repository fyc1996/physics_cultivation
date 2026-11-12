# 项目协作与制作工具

本文件供在此项目工作的各个 Codex 聊天使用。项目根目录为 `D:\AI\physics_cultivation`。开始任务时阅读根目录 `README.md`，按需查看对应目录说明。历史计划中的下一步按当时的记录理解。NPC 模型训练按当前开发任务及数据和验收结果推进。

NPC 开发优先把交互能力和体验做扎实，再优化 500 人运行速度。交互质量与规模性能分别验收，阶段顺序见[产品定义](docs/product/PRODUCT_DEFINITION.md)。

## 工具分工与文件归档

- **ComfyUI**：用于参考图、概念图、贴图及用户指定的生成工作流。生成内容需要检查后再用于资产制作或场景。公共参考保存至 `art/references/`，资产贴图保存至 `blender/textures/<资产标识>/`；可复用工作流及调用脚本放在 `tools/comfyui/`，需要时创建。
- **Blender**：负责模型、雕刻、UV、贴图制作、绑定、动画及单件资产检查。源文件按人物、建筑、道具、自然资产分类保存至 `blender/assets/{characters,architecture,props,nature}/<资产标识>/`。导出至 `blender/exports/<资产标识>/`，预览至 `blender/previews/<资产标识>/`。
- **UE5**：负责地形、场景布局、资产组装、材质实例、灯光、水体、植被、碰撞、交互与游戏内呈现。唯一指定工程为 `D:\AI\physics_cultivation\ue5\我的项目\我的项目.uproject`；不要使用旧位置 `D:\physics_cultivation\demo`。
- UE 自有内容使用 `/Game/PhysicsCultivation/` 下的 `Maps/`、`Art/Meshes/`、`Art/Materials/`、`Art/Textures/`、`Blueprints/`。已有模板资源与 World Partition 外部 Actor/Object 保留原位；资源移动应通过 UE 内容浏览器或编辑器 API 操作，不能直接移动 `.uasset`、`.umap`。
- 美术遵循 `docs/art/STYLE_GUIDE.md` 的半写实国风标准。验收记录及场景对比截图保存至 `art/validation/`；单件资产检查通过不等于最终场景美术达标。

## 连接入口

以下是本机配置记录，不代表服务当前在线。每次任务只检查需要使用的工具。

| 工具 | 连接方式 | 本机位置 |
|---|---|---|
| Blender 5.2 | MCP stdio 桥接，插件监听 `127.0.0.1:9876` | `D:\Blender Foundation\Blender 5.2\blender.exe` |
| UE 5.8 | 原生 MCP HTTP：`http://127.0.0.1:8000/mcp` | `D:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe` |
| ComfyUI | HTTP API：`http://127.0.0.1:8188`，当前未配置为 MCP | `D:\AI\ComfyUI-aki-v1.4` |

### Blender 与 UE5

- MCP 配置在项目 `.codex/config.toml`；Blender 桥接程序在项目 `.venv-mcp\Scripts\mcp-for-blender.exe`。不要把该环境用于 ComfyUI。
- 先检查当前聊天是否暴露对应 MCP 工具，并做只读调用；工具未暴露不等于服务未启动。必要时从宿主环境检查本机 API，区分沙箱网络限制和服务故障。
- 启动入口为 `powershell -ExecutionPolicy Bypass -File .\tools\mcp\start.ps1`；只在确需启动且确认没有对应运行实例时使用，避免同一 UE 工程打开多个编辑器。此脚本只负责 Blender 与 UE，不启动 ComfyUI。
- `tools/mcp/verify.py` 使用项目 `.venv-mcp\Scripts\python.exe`，检查 UE MCP 和 Blender 场景读取；不检查 ComfyUI。
- 如当前聊天持有已退出实例的旧连接，重新建立连接或提示重开项目聊天；不能凭历史验证宣称当前已连接。不要为了排查而重装软件或覆盖现有配置。

### ComfyUI：必须使用既有环境

- 正确 Python 为 **`D:\anaconda3\envs\therock312\python.exe`**，已与绘世配置 `.launcher/preference.json` 中的 `expert_settings.python_path_override` 核对。
- 用户曾口头称它为 `therockpy312`，本机实际目录名为 `therock312`。不要据此新建同名环境，也不要误用 `comfy312`、Anaconda base 或项目 `.venv-mcp`。
- `D:\AI\ComfyUI-aki-v1.4\run_comfy_amd_safe.ps1` 是指向 **comfy312 的旧脚本**，不能作为此项目的正确 ComfyUI 启动入口。
- 优先连接现有服务。只读检查 `GET /system_stats`、`GET /object_info`、`GET /queue`，确认设备、节点及队列。API 正常不代表所有工作流都能运行，实际生成需使用现有模型和可用节点验证。
- 如需启动，使用上述 `therock312` Python，在 `D:\AI\ComfyUI-aki-v1.4` 工作目录运行 `main.py`。为启动进程设置 `PYTHONIOENCODING=utf-8` 和 `PYTHONUTF8=1`，避免重定向日志时发生 GBK 表情字符编码错误；日志写入当前项目 `logs/`。不要改动系统全局环境变量。
- 保留用户已配置的依赖、GPU 后端和工作流；不因连接检查自动升级、重装、换环境或下载模型。
- 经用户要求执行生成任务后，保留工作流、关键参数、种子和输出位置；等待队列结果并检查实际文件，再汇报成功。不要把只提交任务当作生成完成。

## 多聊天协作与交付

- 修改前确认当前 `.blend` 文件、UE 工程和地图确实属于本任务。涉及已有内容时先读取状态，保留无关对象和用户未保存的工作。
- 多聊天可分别制作不同资产，但不要同时修改同一 `.blend`、UE 地图或资产包；复用正在运行的 ComfyUI 服务，不清空他人的队列。
- 不随意终止已有进程；排障时只处理确认由本任务启动且空闲的实例。启动服务、生成内容和保存文件均应遵守当前会话的权限边界。
- Blender 资产完成后保存 `.blend` 源文件及所需贴图；导出到 UE 后确认导入结果、比例、材质和场景呈现。MCP 启动成功不会自动保存资产。
- 汇报时明确实际修改、验证结果及产物路径。区分已连接、已执行、已保存和已验收，不把参考图、自动检查或历史成功当作本次成品证据。

更多目录说明见 `blender/README.md`、`ue5/README.md`、`art/README.md`；Blender/UE MCP 说明见 `tools/mcp/README.md`。
