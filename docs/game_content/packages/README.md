# 具体内容与独立实例包

返回[游戏内容索引](../README.md)／[设计索引](../../product/systems/README.md)。本目录集中具体配置和验证实例，版本与原有参数保持独立。

## 独立实例

| 实例 | 配置说明 | 完整情境 | 原版数据 |
|---|---|---|---|
| W1：借炉、制药与功法阶段 | [功法/药材/地区具体配置](validation/W1_CONTENT_DETAILS.md) | [W1情境](validation/SCENARIOS.md) | [v0.1](data/representative_v0.1.json) |
| W2：需求与一次炼气至筑基 | [突破配置](BREAKTHROUGH_LOOP.md)、[人物模板](validation/PERSONAL_TEMPLATES.md) | [W2分支](validation/BREAKTHROUGH_CASES.md) | [v0.2](data/breakthrough_v0.2.json) |
| W3：合作、加工与失约追索 | [合作条款与配置](COOPERATION_SETTLEMENT.md) | [W3分支](validation/COOPERATION_CASES.md) | [v0.3](data/cooperation_v0.3.json) |

W1—W3的资产、人物、时钟和数值分别绑定旧版，不与后续内容自动混算。W3中可复用的共同财产/委托分账/案件字段已迁回[通用行动设计](../../product/systems/ACTIONS_INFORMATION_OBLIGATIONS.md#10-多人共有委托与受理的扩展字段)；此处只保留实例条款和引用入口。

## 具体内容与校准

[内容配置目录](content/README.md)维护境界寿元、功法技艺、地图族群、资源工艺及联合校准；[数据目录](data/README.md)维护机器可读文件。v0.10基本生活排班只作历史参考，当前采用范围由v0.14与设计中的生活边界决定。

## 冻结文件的相对定位

本次从`docs/product/systems`迁入，保留`content/data/validation`相对层级。十二份JSON未改字节，原引用的`../content`、`../validation`和W3配置仍可直接定位；[生活边界引用页](SIMULATION_SCOPE.md)只转到唯一设计来源，不复制规则。共用字段登记移到设计侧的schemas目录。

这次整理只更新Markdown与两个原型内容输入路径，没有更改参数、版本、对象ID、概率、训练样例或存档绑定。
