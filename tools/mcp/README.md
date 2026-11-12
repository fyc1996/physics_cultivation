# Blender / UE5 MCP（本机配置）

在项目根目录运行：

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\mcp\start.ps1
```

脚本启动 Blender 5.2 并加载项目内插件，以及 UE 5.8 的 `ue5/我的项目/我的项目.uproject`。已监听的端口会复用。请只在一个编辑器实例中编辑同一个 UE 工程；此前已打开的实例需要重启才能加载新启用的插件。

Codex 项目配置位于 `.codex/config.toml`（已按仓库规则忽略），Blender MCP 依赖位于 `.venv-mcp`。Blender 的全局偏好设置无需修改；每次通过此脚本加载插件。关闭编辑器会停止对应服务。

- Blender 插件：`127.0.0.1:9876`，MCP stdio 桥接包 `mcp-for-blender==2.2.7`。
- UE：原生 ModelContextProtocol、EditorToolset、PythonScriptPlugin，HTTP 地址 `http://127.0.0.1:8000/mcp`。
- 插件源码：<https://github.com/ahujasid/mcp-for-blender>，下载日期 2026-11-11，许可证见 `BLENDER_MCP_LICENSE`。
- Codex 配置说明：<https://learn.chatgpt.com/docs/extend/mcp>。

连接验证（握手、列出 UE 工具集、读取 Blender 场景）：

```powershell
.\.venv-mcp\Scripts\python.exe .\tools\mcp\verify.py
```

更换机器时需要调整启动脚本中的软件路径、重新安装独立 Python 环境及依赖，并重建项目的 `.codex/config.toml`。如当前 Codex 聊天仍持有已退出编辑器的旧连接，请重新打开此项目的聊天。
