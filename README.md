# 物理修仙沙盒

完全离线的单机修仙沙盒开发项目。目标为同一世界至少500名具有独立状态、认识、目标和自主行动的NPC；第三人称探索、回合制战斗和长期行动分阶段实现。

2026-11-05：**模型训练已按用户要求暂停，先完善游戏其他方面。** [模型阶段总结与恢复训练说明](docs/technical/models/NPC_POLICY_MODEL_SUMMARY.md)是当前模型入口；[分类实测记录](docs/technical/validation/README.md)保存各版本证据。旧计划中的“下一步”保留历史语境，不自动继续训练。

| 阅读目的 | 入口 |
|---|---|
| 查文档、区分设计与具体内容 | [文档总导航](docs/README.md) |
| 了解游戏整体进度与范围 | [阶段复盘](docs/product/STAGE_REVIEW.md) |
| 继续完善世界与人物机制 | [系统设计](docs/product/systems/README.md)、[具体内容与实例](docs/game_content/README.md) |
| 继续场景/美术自动化制作 | **[最新进度与新对话交接](docs/art/ART_HANDOFF.md)** → [美术规范与生产管线](docs/art/README.md) |
| 了解当前决策模型与以后恢复训练 | [模型阶段总结](docs/technical/models/NPC_POLICY_MODEL_SUMMARY.md) |
| 查看不同版本的行为、性能和失败记录 | [分类实测索引](docs/technical/validation/README.md) |
| 查现有原型的使用方法 | [共享世界](prototype/shared_world/README.md)、[策略网络与历史SP1入口](prototype/npc_policy/README.md) |
| 追溯当时的实施路线 | [计划与账本索引](docs/superpowers/plans/README.md) |

## 仓库与本机原件

仓库保存源码、设计/内容配置、测试、版本化摘要和轻量报告。最新511的完整权重、课程、模拟轨迹/存档和日志在本机npc_policy的checkpoints/datasets/runs目录，按现有规则忽略；不能仅凭克隆仓库复现完整历史训练。保存位置、摘要与恢复条件统一见模型阶段总结。

虚拟环境、依赖安装包、编译产物与原著全文也不随此次整理上传。原著研究保留于文献目录；跨机器恢复须安装依赖、准备原生组件，并通过相应版本的严格来源检查。
