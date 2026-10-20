# Dao of AI

目标产品：以个人修士为主角的 **3D开放世界沙盒角色扮演游戏**。产品方向为单机PC、第三人称，支持键鼠与手柄。当前代码仍是0.3二维本地技术原型；3D版本尚未实现，引擎尚未确定。

从[产品整体定义](docs/PRODUCT_DEFINITION.md)阅读十项产品共识与待细化边界。下文运行说明对应现有0.3。

[产品定义补充草案](docs/PRODUCT_BRIEF.md)正在完善受众、代表体验、制作约束与验证计划，新增建议待确认。

当前先进行整体游戏设计讨论，用户认可后再编写新功能代码。入口：[设计讨论总目录](docs/design/README.md)。

**当前整体玩法基线：[整体玩法整合](docs/design/GAMEPLAY_INTEGRATION_REVIEW.md)。** M069按用户要求回到长期人生、玩法联系、成长变化和整体缺口，四步成稿后用户于M070明确审核通过GI-01—10及相应整体衔接，后续据此继续设计；正式内容/参数/技术与实测后置。下方M061—M068的卡片/局部纸面检查作为前轮参考，不继续扩写或作为设计进展门槛；功能性测试待相应代码实现后进行。

当前[代表玩法详细设计](docs/design/REPRESENTATIVE_PLAY.md)及对应方法/研究/合作、成长与连续联动细则已于M060通过统一审核，入口见[RR-01—09审核登记](docs/design/REPRESENTATIVE_REVIEW.md)。长期愿景保留，案例参数与实测仍后置，不是已实现玩法或首版。

已完成[玩家视角纸面走读](docs/design/validation/PLAY_WALKTHROUGH_20261019.md)并修订代表玩法，[修炼与突破](docs/design/CULTIVATION_BREAKTHROUGH.md)的相应细则也已通过；纸面核对及设计审核不等于试玩通过。

[连续经历与节奏设计](docs/design/CONTINUOUS_PLAY.md)按同一人物/库存/时间接续两组玩法，联动细则M060已通过，L0数字/时段与事件仍是检查输入；无新游戏代码。

M061已完成[资源/时间/操作条件检查](docs/design/validation/CONDITION_COMPARISON_20261020.md)并澄清案例，提出[三项关键交互验证范围](docs/design/INTERACTION_VALIDATION.md)。纸面结论与新规格建议不代表试玩通过，未制作新原型。

M062已将三项操作细化为[纸面操作脚本](docs/design/INTERACTION_SCRIPTS.md)，含异常/停止/成果与消息分支，配18项作者走查；尚无参与者测试或新交互原型。

M063已补齐[独立玩家卡](docs/design/interaction/PLAYER_CARDS.md)与[主持手册](docs/design/interaction/HOST_GUIDE.md)：固定起点/反馈/状态账，逐张呈现，尚未开始文字观察。M062完成的是脚本结构，本轮补齐实际使用材料。

上述设计文档已按用户指令同步GitHub：[设计包442c774](https://github.com/fyc1996/physics_cultivation/commit/442c7748df7b8f24724098995285dbb82b7b736d)，远端CI与恢复核对通过。文字观察停在首张卡、尚无场景选择；接续见[暂停记录](docs/design/validation/INTERACTION_OBSERVATION_20261020.md)与[同步任务卡](docs/tasks/DOC_SYNC_002.md)。

M066已按[修真叙述规范](docs/design/NARRATIVE_STYLE.md)调整现行世界解释与玩家描述，卡片版本M063-2；保留规则/数值与旧首卡观察记录，尚未重新呈现或产生理解结论。

M067已由agent完成[三片段作者纸面自查](docs/design/validation/INTERACTION_SELF_REVIEW_20261020.md)，修正读数说明、已有器具信息与记录计划反馈；当前材料M063-3，共36卡，实际理解/手感/乐趣仍待验证，用户无需为这轮自查逐卡作答。

完整入口：[资料目录](docs/README.md)。新对话研究大量NPC请先读[研究接续](docs/research/NPC_SCALE.md)；可复跑的[人物评价实验](research/experiments/appraisal/README.md)也已入库。旧设计与世界观移至[历史资料](docs/archive/README.md)。

## 项目进度与协作

- [项目日志](PROJECT_LOG.md)：已确认方向、当前进度、未决问题和小目标完成记录。接续开发前先阅读，每完成一个小目标更新一次。
- [协作约定](AGENTS.md)：agent 接续工作、记录进度与团队协作规则。
- [开发机制](docs/DEVELOPMENT_WORKFLOW.md)：规格、任务拆分、模块边界、验收和版本管理的初版建议。
- [任务表](docs/BACKLOG.md)：任务状态、依赖与远期候选。
- [Git 与备份](docs/BACKUP.md)：提交、远端同步、本地备份及恢复方法。
- [当前接续摘要](docs/HANDOFF.md)：新对话快速接续入口。
- [0.2成长原型规格](docs/specs/NEXT_VERSION.md)：检测、入门、突破、暂停与存档的实现范围。
- [0.3战斗规格](docs/specs/SMALL_COMBAT.md)：自动交战、撤退、奖励和恢复闭环。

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

[0.3试玩说明与验证边界](docs/releases/0.3.md)、[0.2历史说明](docs/releases/0.2.md)。0.2版本1存档可迁移加载，当前写入版本2，旧程序不能读取。运行存档不纳入Git及源码备份，请自行保留需要的存档文件。

## 浏览器验收

Python回归检查跨平台运行。可选真实页面检查使用已安装的Node24与Edge：

```powershell
node scripts/browser_smoke.mjs
```

默认Edge路径适用于Windows，可用`BROWSER_PATH`指定浏览器。测试使用独立临时世界、存档和浏览器配置，产物留在忽略的`.backups/browser-qa-*`；普通服务不开放手动tick，测试专用服务显式开启以快速验证突破。

## 当前架构

Python标准库HTTP服务 + HTML/CSS/JavaScript Canvas，接口见[API契约](docs/contracts/API.md)。当前规则和状态集中于game_state，存储模块独立编码与校验。功能扩大时按任务规格评估拆分。
