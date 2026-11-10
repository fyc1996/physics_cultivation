# 美术与资产制作

> **2026-11-10 当前有效状态：** 用户已提供并确认**山谷坊市目标渲染图 A001**。P0 40 款已具技术占位原型，但**与目标渲染质量差距显著，最终美术未验收**。下一阶段先以该图建立同机位 Hero Shot 白盒、提升近景建筑/石板路/木桥/山石/老松及材质，并逐轮同镜头对照。此前“第三类做木箱”等路线仅是历史记录。请以 [最新交接](ART_HANDOFF.md)、[风格规范](STYLE_GUIDE.md)、[资产清单](ENVIRONMENT_ASSETS.md)、[生产线设计](ART_PIPELINE_DESIGN.md) 中当前章节为准；UE5 尚未实测验收。用户已要求**仅更新现有文档，不再创建新方案文档**。


更新：2026-11-06。此目录保存从远程同步的美术规范和开发期资产生产方案。游戏体验与范围仍以[产品定义](../product/PRODUCT_DEFINITION.md)为准。

## 阅读顺序

| 顺序 | 文档 | 解决的问题 |
|---|---|---|
| 1 | [美术风格规范](STYLE_GUIDE.md) | 半写实国风3D修仙的视觉定位、材质、色彩和一致性要求 |
| 2 | [第一批场景资产](ENVIRONMENT_ASSETS.md) | 山谷坊市所需建筑、自然和修炼场所资产及首批制作范围 |
| 3 | [资产生产管线](ART_PIPELINE_DESIGN.md) | 原技术流程，以及当前同镜头 Hero Shot 品质闭环与分层验收 |
| 4 | [当前美术交接](ART_HANDOFF.md) | 当前有效决策、下一场景制作顺序与技术/艺术验收边界 |

## 与游戏设计和实际资源的关系

地点的用途、权限、资源与危险见[地点和组织规则](../product/systems/PLACES_ORGANIZATIONS.md)，具体地区配置见[地图与族群](../game_content/packages/content/REGIONS_PEOPLES.md)。美术场景与可执行规则需要后续按稳定对象标识对应，资产清单不代表地点玩法已经接入。

实际资源登记目录为仓库根[art](../../art)，登记目录保留[占位说明](../../art/manifests/.gitkeep)，生产工具已同步到[tools/art_pipeline](../../tools/art_pipeline/README.md)。本目录是制作规范和方案；产物质量、工具可运行性和UE游戏内表现需各自验证，不能仅根据文档中的实施状态判断已端到端完成。

开发期生成工具和外部服务不改变游戏完全离线运行的产品要求。新增风格和基准图验收规则归 STYLE_GUIDE，具体 Hero Shot 资产优先级归 ENVIRONMENT_ASSETS，流程与接口归 ART_PIPELINE_DESIGN，当前交接归 ART_HANDOFF；已存在的 TARGET_QUALITY_GAP 继续保留修订记录。本页仅维护导航，**不得为阶段进度再新建一份平行方案文档**。

本地已完成登记/语法测试和Blender 5.0.0的OBJ校准流程，详细能力与不足见[资源生产验证](PIPELINE_VALIDATION.md)。

返回[文档总导航](../README.md)。
