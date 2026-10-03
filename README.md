# Dao of AI 本地原型

## 项目进度与协作

- [项目日志](PROJECT_LOG.md)：已确认方向、当前进度、未决问题和小目标完成记录。接续开发前先阅读，每完成一个小目标更新一次。
- [协作约定](AGENTS.md)：agent 接续工作、记录进度与团队协作规则。
- [开发机制](docs/DEVELOPMENT_WORKFLOW.md)：规格、任务拆分、模块边界、验收和版本管理的初版建议。
- [任务表](docs/BACKLOG.md)：任务状态、依赖与远期候选。
- [Git 与备份](docs/BACKUP.md)：提交、远端同步、本地备份及恢复方法。
- [机制落实检查](docs/MECHANISM_AUDIT.md)：已有机制、尚未落实项与建议优先级。
- [当前接续摘要](docs/HANDOFF.md)：新对话快速接续入口。
- [AI 协作方法](docs/AI_WORKFLOW.md)：任务卡、上下文、文件分工与自动检查。
- [下一版本规格](docs/specs/NEXT_VERSION.md)：检测、入门、突破、暂停与存档的实现范围。

## 检查与环境

当前本地验证环境为 Windows / Python 3.12.4；程序与检查仅使用 Python 标准库。首次 GitHub CI 已通过 Windows/Ubuntu × Python 3.11/3.12 四个组合；这是后端和工程检查的范围，画面与操作仍需浏览器试玩。

```powershell
python scripts/check.py
```

该命令校验配置和项目记录，再运行世界规则、HTTP 与非法配置等回归测试。失败返回非零码；CI 使用相同入口。单独检查配置可运行 `python -m backend.data_loader`。

推送后可在已完成 GitHub 登录的 Windows 环境查看当前提交的 CI：`powershell -NoProfile -ExecutionPolicy Bypass -File scripts/github_ci_status.ps1`。成功退出 0，失败退出 1，尚未创建或完成退出 2；凭据只在内存中使用，不输出或存入项目。该查询脚本固定用于本仓库，不是测试运行所必需的依赖。

这是《Dao of AI》的第一版本地单机 MVP。当前实现目标很窄：

- 像素风 Canvas 地图
- 角色居中视角
- 无名山谷小区域
- 凡人玩家开局
- NPC 实时游荡
- 世界时间实时推进
- 玩家可原地吐纳并积累修为
- 不依赖云端模型
- 不依赖第三方 Python 包

## 运行

在项目根目录执行：

```powershell
python -m backend.main
```

然后打开：

```text
http://127.0.0.1:8765
```

## 操作

- `WASD` 或方向键移动。
- `C` 或右侧按钮开始/停止吐纳。
- 玩家处于画面中心。
- 右侧面板显示时间、玩家信息、附近 NPC 和日志。

## 当前架构

当前版本使用 Python 标准库实现本地 HTTP 服务。规划中的 FastAPI 仍然适合后续阶段，但 MVP 先避免安装依赖，保证项目在本机直接可运行。

后续迁移 FastAPI 时，保留现有 API 路径即可：

- `GET /api/world`
- `POST /api/player/move`
- `POST /api/player/cultivate`
- `POST /api/world/tick`
