# 具体游戏内容与实例数据

返回[实例包](../README.md)／[规则设计](../../../product/systems/README.md)。这些JSON供阅读、静态核对和后续接口设计，不是当前C++可直接加载的正式存档，也不是训练标签。

当前采用与任务效力见[阶段复盘](../../../development/STAGE_REVIEW.md)。按用途读取：v0.1—v0.3为独立夹具，v0.4字段登记另存设计侧schemas目录；v0.5—v0.8为原计划首批参数，v0.9为首轮联合核算，v0.10部分转为历史，v0.12/v0.13为已有追加成果；v0.14固定当前采用/依赖并给出静态收尾。文件中的next_content/next_content_priority只保存当时建议，不是自动生效的当前任务；新采用文件不改写旧JSON或依赖哈希。

**采用状态纠正（2026-10-31）：**见[日常生活边界v0.11.1](../../../product/systems/SIMULATION_SCOPE.md)。简化只针对基本生活负担，撤回合并学习/控制及暂缓人物维度的决定。v0.5/v0.6继续保留原字段和参数语义，v0.8灵药/修仙材料/重要工艺继续采用其设计；v0.9成长学习算术保留原前提，v0.9/v0.10全人口吃喝、普通粮运和生活排班只作历史参考，不能决定修士长期生计压力。以下JSON未改写，旧样例不与新采用范围自动混算。

| 文件 | 性质、范围与配套说明 |
|---|---|
| [foundation_practice_v0.1.json](foundation_practice_v0.1.json) | D7.2B有界原创实操规程；复用v0.6的160/480h及日8h，补三个实际脉冲/路线校验任务。仅新PracticeWorld显式绑定，缺实际规程/器具的世界不开启；不是免费库存或v0.14全部内容升级，见[执行契约](../../../technical/prototype/FOUNDATION_PRACTICE_CONTRACT.md) |
| [representative_v0.1.json](representative_v0.1.json) | 独立W1：借炉、加工、功法阶段与闭关；见[W1情境](../validation/SCENARIOS.md) |
| [breakthrough_v0.2.json](breakthrough_v0.2.json) | 独立W2：个人需求和一次炼气至筑基；见[W2情境](../validation/BREAKTHROUGH_CASES.md) |
| [cooperation_v0.3.json](cooperation_v0.3.json) | 独立W3：合伙、委托、分配和追索；见[W3情境](../validation/COOPERATION_CASES.md) |
| [realm_lifespan_v0.5.json](realm_lifespan_v0.5.json) | 人族境界与成长参数：9种状态／境界、34阶段、7关口、3组算术基准；见[成长基准](../content/REALM_LIFESPAN_BASELINE.md)，不是可直接运行的世界夹具 |
| [ability_library_v0.6.json](ability_library_v0.6.json) | 首批20项功法能力、26个知识单元、6条改修映射与8组算术检查；见[能力内容库](../content/ABILITY_LIBRARY.md)。显式依赖v0.5成长预算，材料、地图与战斗依赖未绑定前不作运行包 |
| [regions_peoples_v0.7.json](regions_peoples_v0.7.json) | 原创地区的布局与生成参数：11地点、15通路、5组织及参考540人分布；见[地图族群内容](../content/REGIONS_PEOPLES.md)。槽ID绑定真实实体时另生成EntityId，资料与人口配置不等于已生成可运行世界 |
| [resources_processes_v0.8.json](resources_processes_v0.8.json) | 首批物料、工艺、植物与妖兽生态，见[资源工艺配置](../content/RESOURCES_PROCESSES.md)。灵药/修仙材料/重要工艺继续复用；基本食水、备餐与日用维护参数不作为全体修士的生活负担，JSON保留原版 |
| [joint_calibration_v0.9.json](joint_calibration_v0.9.json) | 见[联合校准](../content/JOINT_CALIBRATION.md)。成长学习算术按原前提参考；全人口吃喝、普通粮运和日常岗位预算不作修仙约束，保留原JSON作来源研究 |
| [initial_supply_v0.10.json](initial_supply_v0.10.json) | 见[开局排程历史资料](../content/INITIAL_SUPPLY_SCHEDULING.md)。普通生活物流/取水/器具流水停止推进，不再以其费用迫使修士谋生；重要炼制连续性、药材货龄和履约可单独参考 |
| [foundation_routes_v0.12.json](foundation_routes_v0.12.json) | [早期修行与筑基辅助](../content/FOUNDATION_ROUTES.md)：两种G1辅助、两配方/知识单元/来源槽、5组功法及8组控制/用药比较、积累药和突破材料供需前沿；沿明确版本扩展，不是实际已生成世界或策略正确答案 |
| [foundation_applications_v0.13.json](foundation_applications_v0.13.json) | [筑基能力与机会接入](../content/FOUNDATION_APPLICATIONS.md)：三路线学习及恢复/控焰/敛息比较，便携炼药炉/配方/来源、三类机会模板与时间/知识边界；不自动生成资源、任务或奖励，不将未绑定的空间、感知和战斗过程伪装为已支持 |
| [content_adoption_v0.14.json](content_adoption_v0.14.json) | [内容联合校准收尾](../content/JOINT_CALIBRATION_CLOSURE.md)：七来源版本/哈希、23依赖采用状态、15成长/45寿限筛查、容量/服务与整数药物预算、信息责任链及运行准入；作者清单而非世界存档，未把全部条目设为可执行 |

W1—W3初始条件、时间基准、人物、配方及参数各自独立。不得直接合并ID、资产、偏好维度或成长进度。采用新规则需要显式迁移；目录整理只修正文档定位，内容参数另建文件，不改写旧样例的资金、资源与事件。

expected、world_only、检查答案和真实隐藏状态仅供作者核算／执行调试，不能进入角色决策视图。未列的外部事实不等于不存在；局部夹具未覆盖的生理或生态机制也不能被当作免费供给。字段登记不是完整生产Schema，正式加载验证与迁移代码属于后续实现。

共用字段登记不属于本目录，见[设计Schema登记](../../../product/systems/schemas/README.md)。十二份JSON保持原版字节与内部相对定位，整理未更改内容绑定。
