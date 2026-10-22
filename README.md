# Dao of AI

一款以个人修仙人生、自由探索、功法成长和自主世界为核心的3D开放世界沙盒RPG，面向单机PC，第三人称，支持键鼠与手柄。

当前为第2阶段规则设计。M110已登记用户对M108具体内容与M109数据库方案的整体批准，DESIGN-029/030完成设计审核层；43项CN及创建/占用配套内容已拆分为84个实体迁入SQLite。规则相对稳定，具体设计可频繁调整；工作修订、批准快照和规则基线分别保存。[内容目录](content/CATALOG.md)与[维护说明](content/README.md)为具体设计入口，[世界规则](docs/design/world/README.md)与[系统设计](docs/design/systems/README.md)继续文档维护。程序仍为下文的0.3二维原型。

## 仓库结构与分工

- `docs/`：产品、世界规则、系统设计、原著研究、审核基线与历史索引；正式规则以批准正文为准。
- `content/` 与 `content_catalog/`：SQLite 具体内容设计库及维护工具；保留现有维护源、生成 SQL 与目录。
- `prototype/frontend/` 与 `prototype/data/`：0.3 二维原型的页面和专属运行配置，**不等于正式 3D 实现及正式内容库**。
- `backend/`：0.3 原型 Python 包，保留 `python -m backend.main` 兼容入口，避免本次整理改动 API、测试和存档导入路径。
- `scripts/` 与 `tests/`：项目级检查、独立浏览器验收和回归测试；`research/` 保存实验。
- [迁移说明与后续边界](docs/project/REPOSITORY_LAYOUT.md)。

## 文档入口

- [产品定义](docs/product/PRODUCT_DEFINITION.md)：游戏定位、体验与长期愿景。
- [世界规则总览](docs/design/world/README.md)：当前采用规则、完整编号、术语与跨题导航。
- [设计索引](docs/design/README.md)：第2阶段规则、原著研究与其它游戏设计分流。
- [全部资料](docs/README.md)：研究、项目协作、原型与历史归档。
- [当前接续](docs/HANDOFF.md) · [任务状态](docs/BACKLOG.md) · [历史日志](PROJECT_LOG.md)。

整体设计继续沿用修真叙述，功能性测试在相应代码实现后开展；旧卡片和局部走查已归档。

## 检查与环境

当前本地验证环境为 Windows / Python 3.12.4；程序与检查仅使用 Python 标准库。首次 GitHub CI 已通过 Windows/Ubuntu × Python 3.11/3.12 四个组合；这是后端和工程检查的范围，当前成长流程另经Edge浏览器验收，证据见发布说明。

```powershell
python scripts/check.py
```

该命令校验配置和项目记录，再运行世界规则、HTTP 与非法配置等回归测试。失败返回非零码；CI 使用相同入口。单独检查配置可运行 `python -m backend.data_loader`。

推送后可在已完成 GitHub 登录的 Windows 环境查看当前提交的 CI：`powershell -NoProfile -ExecutionPolicy Bypass -File scripts/github_ci_status.ps1`。成功退出 0，失败退出 1，尚未创建或完成退出 2；凭据只在内存中使用，不输出或存入项目。该查询脚本固定用于本仓库，不是测试运行所必需的依赖。

这是《Dao of AI》的0.3本地战斗原型：48×48像素山谷、6个规则NPC、随机隐藏灵根、测灵石与入门功法、首次突破、赤尾兽自动交战/撤退、灵草与营地恢复、实时推进/暂停、单槽保存加载。只开放炼气一层。无云端模型或第三方Python包。

## 运行与试玩

在项目根目录执行：

```powershell
python -m backend.main
```

打开 http://127.0.0.1:8765 。向右走一步接近测灵石，检测获得入门吐纳法，开始吐纳，修为达到100后手动突破。

- `WASD`/方向键或界面方向按钮移动，成功移动停止吐纳。
- `E`检测，`C`吐纳，`B`突破，`P`暂停/继续；也可点击对应按钮。
- 修为在凡人100/炼气一层240瓶颈后停止增长；仍需手动突破。
- 炼气一层靠近赤尾兽，点击敌人或`F`挑战；`R`撤退回营地，`T`营地休息，`H`使用胜利获得的灵草。交战中不能移动，可暂停/保存。
- 暂停停止整个世界，保存/加载仍可用。
- 保存到`saves/slot01.json`，上一个合法主档保留为`.bak`。加载需要确认，替换当前世界。
- 启动生成新世界；已有存档需要手动加载。没有自动保存，关闭前请保存。

[0.3试玩说明与验证边界](docs/prototype/releases/0.3.md)、[0.2历史说明](docs/prototype/releases/0.2.md)。0.2版本1存档可迁移加载，当前写入版本2，旧程序不能读取。运行存档不纳入Git及源码备份，请自行保留需要的存档文件。

## 浏览器验收

Python回归检查跨平台运行。可选真实页面检查使用已安装的Node24与Edge：

```powershell
node scripts/browser_smoke.mjs
```

默认Edge路径适用于Windows，可用`BROWSER_PATH`指定浏览器。测试使用独立临时世界、存档和浏览器配置，产物留在忽略的`.backups/browser-qa-*`；普通服务不开放手动tick，测试专用服务显式开启以快速验证突破。

## 当前架构

Python标准库HTTP服务 + HTML/CSS/JavaScript Canvas，接口见[API契约](docs/prototype/contracts/API.md)。当前规则和状态集中于game_state，存储模块独立编码与校验。功能扩大时按任务规格评估拆分。
