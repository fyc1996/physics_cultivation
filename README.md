# 物理修仙沙盒

完全离线的单机修仙沙盒开发项目。目标为同一世界至少500名具有独立状态、认识、目标和自主行动的NPC；第三人称探索、回合制战斗和长期行动分阶段实现。

**当前开发优先级是人物交互质量。** 先在小规模开放世界验证 NPC 能自主发起、协商、拒绝、改换路线，并根据真实结果调整后续判断。500 人模拟的速度是下一阶段的优化目标，按独立的性能口径记录。[产品定义](docs/product/PRODUCT_DEFINITION.md)

**v6.5 交互决策**按 v1.2 方案独立开发。P0-02 至 P0-05 的特征、世界、情境及验收契约均已冻结。[v6.5 开发入口](prototype/npc_v6_5/README.md)

**人格与价值观决策实验**从独立权重训练候选排序和结果预测，在 20 人离线世界比较纯规则及混合策略。[运行与训练入口](prototype/npc_personality_g1/prototype/personality_decision/README.md)

**v6.2 交互实验**比较个人目标下的多个方案，估算已有责任、可用时间、履约和代价，接入同行、付费教学及证据争议。[v6.2 实现与验收](docs/technical/validation/interaction/INTERACTION_V62_REPORT.md)。

**v6.3 后续决策实验**接通教学赴约与结算、核验后针对具体约定的应对，并提供独立旁观与玩家入口。继承 v6.2 已训练权重，新增方案评分由代码实现。[产品能力评估、实施与验证](docs/technical/validation/interaction/INTERACTION_V63_REPORT.md)。

**v6.4 首轮继承训练**产出两份可加载的实验检查点。训练版在预核验诊断中自主追问和拒绝借款，普通开放世界的长期效果仍待验证。[训练与行为验证](docs/technical/validation/interaction/INTERACTION_V64_FIRST_TRAINING.md)。

**v6.1 交互试验**将亲历的回应和履约带入个人评分，支持可修改来源、数量和期限的同行协议，并接通真实供给、地方通行和公告档案。[v6.1 实现与验收](docs/technical/validation/interaction/INTERACTION_V61_REPORT.md)。

**v6.0 交互试验**加入个人目标的实际缺口、在途事务和结算依据，并接入同行、地方任职、闭关、继承与回合切磋。小规模开放世界、训练数据及 2D 入口见 [v6.0 交互验收](docs/technical/validation/interaction/INTERACTION_V60_REPORT.md)。

**v5.9 交互试验**接入批次鉴定、定向披露与核验、履约补偿及会馆调停的个人认识和结算。已完成两轮继承训练，开放世界对照与 2D 入口见 [v5.9 交互验收](docs/technical/validation/interaction/INTERACTION_V59_REPORT.md)。

**v5.8 NPC 计划试验**在 2D 时间线分别显示个人目标、行动针对的条件与真实结果。NPC 可以保留未决计划，同时处理来信或执行兼容的其他行动。启动方式、历史重算和当前行为验收见 [v5.8 目标与计划报告](docs/technical/validation/interaction/PLANNING_V58_REPORT.md)。

**v5.7 交互试验**接入修仙传承、鉴定、委托、炉位及会馆职责，并提供按真实结果与独立经历标注的训练数据。开放世界行为验收和 2D 旁观入口见 [v5.7 验收记录](docs/technical/validation/interaction/CULTIVATION_V57_REPORT.md)。

2026-11-23定稿（训练／验收实际运行于2026-11-22）：最新 **v5.5** 工程／训练实验采用504维、先选目标再选动作，已接通实际教学／双人合作、三地点旅行、有限采集及组织加入／贡献／退出。七份GPU权重（4份R1、2份纠正、1份100次更新的新鲜经历重放）身份／加载有效；仅选中 **R1/64/619** 作实验观察模型，旧默认保留。100次回放候选退步，两份成功模仿纠正模型均退化为全等待，均未采用。已执行验收但能力／性能未达标：真实Edge、同一8人终档在两个全新进程中的精确接续，以及500人终档跨进程精确接续通过；500人预算内仅推进8模拟秒，8天目标失败；人格反事实0/56对改变语义选择，本次预算内自主教学／合作完成均为0。500人终档恢复在预算测试后另行核验通过，不计入600秒测试耗时。训练／工程检查有效不等于产品能力通过；完整治理、战斗与高阶技能未实现。见[v5.5架构与范围](docs/technical/prototype/NPC_DECISION_V55.md)、[训练与验收结果](docs/technical/validation/MIND_V55_TRAINING_REPORT.md)。

| 阅读目的 | 入口 |
|---|---|
| 查看有独立人格的 NPC 决策 | [个体心智设计](docs/product/systems/NPC_MIND.md)、[v5.5架构](docs/technical/prototype/NPC_DECISION_V55.md)、[v5.5训练与验收记录](docs/technical/validation/MIND_V55_TRAINING_REPORT.md)；R1/64/619实验观察，验收已执行但未达标 |
| 查文档、区分设计与具体内容 | [文档总导航](docs/README.md) |
| 查看开发进度与实施历史 | [开发记录索引](docs/development/README.md) |
| 继续完善世界与人物机制 | [系统设计](docs/product/systems/README.md)、[具体内容与实例](docs/game_content/README.md) |
| 查阅美术风格基准 | [半写实国风美术风格规范](docs/art/STYLE_GUIDE.md) |
| 按版本查模型开发、训练和验收文件 | [NPC 模型版本索引](docs/technical/models/NPC_MODEL_VERSIONS.md) |
| 查看不同版本的行为、性能和失败记录 | [分类实测索引](docs/technical/validation/README.md) |
| 按开发阶段查现有原型 | [原型目录](prototype/README.md) |
| 追溯当时的实施路线 | [计划与账本索引](docs/development/plans/README.md) |

## 制作目录与工具分工

| 目录 | 用途 |
|---|---|
| [blender/](blender/README.md) | 美术资产源文件、贴图、导出和单件预览 |
| [ue5/](ue5/README.md) | UE5 工程、场景搭建与游戏内呈现；入口为 `ue5/我的项目/我的项目.uproject` |
| [art/](art/README.md) | 公共参考资料与美术验收记录 |
| [tools/mcp/](tools/mcp/README.md) | Blender、UE5 的 MCP 启动与连接检查 |
| `tools/art_pipeline/` | 美术处理工具 |
| `docs/`、`prototype/` | 项目文档与现有原型 |

## 仓库与本机原件

仓库保存源码、设计/内容配置、测试、版本化摘要和轻量报告。511及v5—v5.5的完整权重、课程、模拟轨迹/存档和日志保存在本机，按现有规则忽略；不能仅凭克隆仓库复现完整历史训练。各版本保存位置与恢复条件见模型总结及对应训练报告。

虚拟环境、依赖安装包、编译产物与原著全文也不随此次整理上传。原著研究保留于文献目录；跨机器恢复须安装依赖、准备原生组件，并通过相应版本的严格来源检查。
