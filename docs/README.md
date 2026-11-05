# 项目文档导航

2026-11-04最新收口：[D6信息行动与真实材料投入实测](technical/validation/G1_INFORMATION_REPORT.md)。三次GPU训练、三组500人400日旧/新网配对及实际恢复均完成；下一包接SP1/G1单World多目标。下方旧日期的“进行中/下一步”保留历史语境。

2026-11-03最新执行：[D6材料认识与明确投入](technical/validation/G1_INFORMATION_REPORT.md)、[当前训练主计划§16](superpowers/plans/2026-11-01-npc-policy-training-master.md#16-d6当前执行与后续2026-11-03)。设计、实例内容和实际运行证据仍分别维护。

**当前核心验证目标：**[同一世界中至少500名NPC的个人目标、自主计划与相互往来](technical/validation/SHARED_NPC_AUTONOMY.md)。已有[共享运行入口](../prototype/shared_world/README.md)和[首轮实测报告](technical/validation/SHARED_NPC_REPORT.md)；旧Qwen两组500人及新[GPU训练专网的三个未见500人日级实测](technical/validation/NPC_POLICY_REPORT.md)均有独立证据，长期有效行为与离线快进承载尚未整体通过，不以借炉或独立样本替代。

更新：2026-11-01。[内容联合校准v0.14](game_content/packages/content/JOINT_CALIBRATION_CLOSURE.md)已按生活背景化要求静态收尾；后续已进入[长期领域原型](technical/prototype/LONG_TERM_CORE_SCOPE.md)分段实现，M3a正常成长/在途恢复模块见[运行入口](../prototype/cultivation_core/README.md)。原计划、采用状态及下一任务统一见[阶段复盘](product/STAGE_REVIEW.md)；独立策略实验、当前领域实现与共享500人验证分别评价。

## 美术资产生产

| 入口 | 负责什么／效力边界 |
|---|---|
| [美术风格规范](art/STYLE_GUIDE.md) | 所有游戏美术共同遵守的视觉基线 |
| [第一批场景资产清单](art/ENVIRONMENT_ASSETS.md) | 山谷坊市首批资产范围与制作优先级 |
| [AI 3D 资产生产线设计](art/ART_PIPELINE_DESIGN.md) | 资产登记、Blender 自动处理、质量门禁、AI provider 与 UE5 集成边界 |
| [生产线工具入口](../tools/art_pipeline/README.md) | 本地 CLI、Blender 处理器、测试与运行方式 |

## 按问题找文档

| 分类 | 入口 | 负责什么／效力边界 |
|---|---|---|
| 当前进度与下一任务 | [阶段复盘与任务评估](product/STAGE_REVIEW.md) | 原计划五项、追加/历史分类、当前联合校准收尾条件、后续设计/实现/验证的依赖；唯一当前任务队列 |
| 产品体验与范围 | [产品与设计导航](product/README.md)、[产品定义](product/PRODUCT_DEFINITION.md) | 单机离线、至少500名自主NPC、每局生成、3D探索、回合战斗、长期行动及低操作负担 |
| 游戏世界规则 | [游戏世界观](product/GAME_WORLDVIEW.md) | 采用的原著基础、游戏取舍与原创边界；不存字段表和程序细节 |
| 核心系统设计 | [系统索引](product/systems/README.md)、[原始清单审查](product/DESIGN_AUDIT.md) | 对象、属性、状态变化、行动、信息、资源、责任与时间；当前设计基线 |
| 游戏具体内容与实例 | [独立内容入口](game_content/README.md)、[实例包](game_content/packages/README.md) | 具体功法/物品/地区参数、人物模板、W1—W3及校准；实际文件已与设计目录分开 |
| 内容与参数 | [内容索引](game_content/packages/content/README.md) | 原计划首批配置与联合校准、追加能力/辅助成果及部分停用的生活排程；版本独立，不自动拼包 |
| 代表情境与数据 | 系统目录的[验证资料](product/systems/README.md#3-代表验证与数据)、[数据说明](game_content/packages/data/README.md) | W1—W3纸面轨迹和核算、字段登记；不是完整存档或训练正确答案 |
| 技术研究、原型与实测 | [技术资料导航](technical/README.md) | 研究提案、现有原型契约、接入方案和有边界的实测；不等于已实现全部长期设计 |
| 原著研究 | [原著研究导航](literature/fanren/README.md) | 总纲、论证、证据与覆盖范围；原著事实和人物判断不由游戏样例改写 |
| 实施计划与历史 | [计划记录导航](superpowers/plans/README.md)、[设计迭代记录](product/systems/DESIGN_HISTORY.md) | 保留当时范围及证据；不是自动生效的当前执行指令 |

## 推荐阅读顺序

先看阶段复盘确认当前任务，再看产品定义及系统索引中的相关专题；需要核算时查内容/验证资料，需要追溯原著时查研究。准备改程序时再读原型契约、独立实验及历史实施记录。不要把所有材料拼成一份无边界的“总设计”。

## 本次目录整理

设计与具体内容分开：`product/`保存产品/世界规则、系统契约、共用字段和阶段状态；`game_content/`保存具体内容条目、数值、地区/人物实例、独立情境和校准。核心专题原有W1数值、W2人物模板以及整篇W2/W3配置已迁入实例包，W3的通用字段则保留在设计。

实例包保留原版JSON的内部相对层级，十三份JSON（含设计侧字段登记）均不改字节；文档链接及两个活跃原型内容输入路径同步更新。唯一生活边界仍在设计侧，实例包内只留一个引用兼容页，没有第二份规则。技术资料、原著研究和历史工程记录保持原分类。

没有恢复此前删除的旧设计体系，也未修改原著正文、游戏数值或程序行为。
