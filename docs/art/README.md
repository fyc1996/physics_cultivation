# 美术与资产制作

> **2026-11-10 当前进度 / 新对话交接：** 优先阅读 [美术生产线进度与交接](ART_HANDOFF.md)。已完成山石三型、石阶 A001/A003 的外观原型审核；第三类准备制作木箱。正式 UE5 导入/碰撞验收仍未完成。以下设计规范、资产预算与历史验证记录继续有效。


更新：2026-11-06。此目录保存从远程同步的美术规范和开发期资产生产方案。游戏体验与范围仍以[产品定义](../product/PRODUCT_DEFINITION.md)为准。

## 阅读顺序

| 顺序 | 文档 | 解决的问题 |
|---|---|---|
| 1 | [美术风格规范](STYLE_GUIDE.md) | 半写实国风3D修仙的视觉定位、材质、色彩和一致性要求 |
| 2 | [第一批场景资产](ENVIRONMENT_ASSETS.md) | 山谷坊市所需建筑、自然和修炼场所资产及首批制作范围 |
| 3 | [资产生产管线](ART_PIPELINE_DESIGN.md) | 需求登记、概念/3D初稿、Blender加工、检查、人工审核和UE导入流程 |

## 与游戏设计和实际资源的关系

地点的用途、权限、资源与危险见[地点和组织规则](../product/systems/PLACES_ORGANIZATIONS.md)，具体地区配置见[地图与族群](../game_content/packages/content/REGIONS_PEOPLES.md)。美术场景与可执行规则需要后续按稳定对象标识对应，资产清单不代表地点玩法已经接入。

实际资源登记目录为仓库根[art](../../art)，登记目录保留[占位说明](../../art/manifests/.gitkeep)，生产工具已同步到[tools/art_pipeline](../../tools/art_pipeline/README.md)。本目录是制作规范和方案；产物质量、工具可运行性和UE游戏内表现需各自验证，不能仅根据文档中的实施状态判断已端到端完成。

开发期生成工具和外部服务不改变游戏完全离线运行的产品要求。新增风格规则归STYLE_GUIDE、具体制作需求归ENVIRONMENT_ASSETS、流程和接口归ART_PIPELINE_DESIGN；本页维护导航，不重复三份正文。

本地已完成登记/语法测试和Blender 5.0.0的OBJ校准流程，详细能力与不足见[资源生产验证](PIPELINE_VALIDATION.md)。

返回[文档总导航](../README.md)。
