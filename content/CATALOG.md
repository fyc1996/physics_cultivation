# 具体设计内容目录

> 自动生成自 `content/catalog.sqlite3`，请通过维护工具修改数据库，再运行 `python -m content_catalog export`。

工作修订允许频繁调整；已采用修订、M110快照和规则基线独立保存。批准游戏内容不代表其中的原著参照已成为小说事实。

[维护说明](README.md) · [数据库职责](../docs/design/CONTENT_DATABASE.md) · [跨题解释](../docs/design/CONTENT_DESIGN.md)

## species

<a id="human"></a>
### 人族 · `human`

修订 `human@1` · 状态 `adopted` · 规则基线 `rules-m107`

人族：山乡与坊市的两种背景

**body**：血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。

**formation**：血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。

**life_cycle**：按正文所述生命阶段；未规定寿元数值

**perception**：依身体中已说明的感知途径，不自动获得额外神通

**action**：山乡出身可学采药、辨路或耕作，选择与实际师长相符的一项熟悉技艺；坊市匠户出身可识别常用材料、保养工具并接触工艺用语。两者都可选择未测资质；前者不固定贫苦善良，后者不免费继承法门、店铺和人脉。家中物资须扣除已使用/共有部分，家人仍有自己的生活。

**supply**：血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。

**limitations**：会采药不等于会炼丹，会读账不等于懂符文。初次引灵按CN-M01学习；无适配条件时可学习CN-M02、工艺或灵具使用，能否入道看实际机会。参照[第7、127、128章](../docs/literature/fanren/EVIDENCE.md#e-0127)，背景内容与取舍为游戏设计。

字段性质：`action`=original（M108游戏设计；M110整体采用，非原著事实）；`body`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`life_cycle`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`perception`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0127](../docs/literature/fanren/EVIDENCE.md#e-0127) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="lamp_spirit"></a>
### 灯芯寄身族 · `lamp_spirit`

修订 `lamp_spirit@1` · 状态 `adopted` · 规则基线 `rules-m107`

灯芯寄身族：器物承托的新生主体

**body**：已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。

**formation**：已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。

**life_cycle**：按正文所述生命阶段；未规定寿元数值

**perception**：依身体中已说明的感知途径，不自动获得额外神通

**action**：灯座的感光/触振部件提供有限认识，钩足与吊索提供缓慢位移，表达靠灯面符号及已学节奏，不能凭“器灵”控制整间屋。相容储灵件承担主体日常维持，照明另耗灯油；熄掉照明不等于主体死亡，卸下主体供给却可能使其失能。初始储备、工具、照料关系与续供来源须列入背景。

**supply**：已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。

**limitations**：本人存在、灯座产权、房屋归属和对外操持权限分开。修复感光片可恢复感知，换灯油不能重建已毁主体；转移要有接收结构与实际过程。参照[NE-09/12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-09)，银月特殊经历不普及；本族形成工艺及低能起点是原创提案。

字段性质：`action`=original（M108游戏设计；M110整体采用，非原著事实）；`body`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`life_cycle`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`perception`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-09](../docs/literature/fanren/GAP_EVIDENCE.md#ne-09) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="marsh_fin"></a>
### 泽鳍族 · `marsh_fin`

修订 `marsh_fin@1` · 状态 `adopted` · 规则基线 `rules-m107`

泽鳍族：有肢水栖生命

**body**：亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。

**formation**：亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。

**life_cycle**：按正文所述生命阶段；未规定寿元数值

**perception**：依身体中已说明的感知途径，不自动获得额外神通

**action**：可有养殖、渡口水下检修或浅水采集经历，已学当地交流方式和基本工具使用。陆上学习、交易可经水槽接待处或真实通信安排；水栖不等于天生会控水、能承受任意水压或能在所有毒水生活。

**supply**：亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。

**limitations**：鳃部受堵先影响交换，及时清理和洁净水供养可能救治，不能仅加灵力恢复。练法须适配水中换气和动作；借陆行器物不自动长出肺。参照[NE-01/03/23](../docs/literature/fanren/GAP_EVIDENCE.md#ne-01)的生命史、形体与共同社会方向，具体生理全部是游戏扩展。

字段性质：`action`=original（M108游戏设计；M110整体采用，非原著事实）；`body`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`life_cycle`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`perception`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-01](../docs/literature/fanren/GAP_EVIDENCE.md#ne-01) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="qinglin_lizard"></a>
### 青鳞蜥族 · `qinglin_lizard`

修订 `qinglin_lizard@1` · 状态 `adopted` · 规则基线 `rules-m107`

青鳞蜥族：岩谷行走的血肉生命

**body**：卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。

**formation**：卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。

**life_cycle**：按正文所述生命阶段；未规定寿元数值

**perception**：依身体中已说明的感知途径，不自动获得额外神通

**action**：可选择崖道巡护学徒或石料搬运背景，已有抓握攀附与当地路线经验；身体尺寸、爪形、工具把手和狭窄通路共同限制搬运。用已有发声和标记沟通，学习人类语言需要接触；鳞皮不自带御火、毒液或全身免疫。

**supply**：卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。

**limitations**：初期采用适配四肢/尾根的CN-M02或有对应承灵组织的CN-M01变体。化形可作为后天研究目标，不是获得人格或进入社会的前提。参照[NE-03](../docs/literature/fanren/GAP_EVIDENCE.md#ne-03)与[NE-05](../docs/literature/fanren/GAP_EVIDENCE.md#ne-05)的变化/适配问题；本族生理、孵育和文化均为原创。

字段性质：`action`=original（M108游戏设计；M110整体采用，非原著事实）；`body`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`life_cycle`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`perception`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-03](../docs/literature/fanren/GAP_EVIDENCE.md#ne-03) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-05](../docs/literature/fanren/GAP_EVIDENCE.md#ne-05) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="rootwood"></a>
### 移根木髓族 · `rootwood`

修订 `rootwood@1` · 状态 `adopted` · 规则基线 `rules-m107`

移根木髓族：能缓慢迁移的植生生命

**body**：由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。

**formation**：由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。

**life_cycle**：按正文所述生命阶段；未规定寿元数值

**perception**：依身体中已说明的感知途径，不自动获得额外神通

**action**：光照、土水与可吸收营养维持生长，主体依托活髓与相应有序结构，微振/接触和有限表面感光提供日常所得。缺光可先耗储备、减活动，不统一瞬间消亡。可有苗圃照料、土壤观察经历，沟通依学过的触振、符号或发声器，不自动读懂所有植物。

**supply**：由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。

**limitations**：换土、分离病组织与支架搬运都可有用，但伤及核心活髓不能靠补水保证复原；新建迁移器需要图样、装配与自身可学的操持。参照[NE-12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-12)只借非血肉主体方向；本族的繁育、感知与移动并非原著已证设定。

字段性质：`action`=original（M108游戏设计；M110整体采用，非原著事实）；`body`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`life_cycle`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`perception`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-12) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

## background

<a id="market_background"></a>
### 坊市匠户背景 · `market_background`

修订 `market_background@1` · 状态 `adopted` · 规则基线 `rules-m107`

人族：山乡与坊市的两种背景

**experience**：坊市匠户经历与实际教习

**skills**：识别常用材料、保养工具、接触工艺用语

**assets**：不免费继承店铺、法门和人脉

**obligations**：工具和物资来源须有背景说明

**limitations**：会读账不等于懂符文；熟人不永久配合

关联：

- `applies_to` → [human](#human)，固定修订 `human@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`assets`=original（M108游戏设计；M110整体采用，非原著事实）；`experience`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`obligations`=original（M108游戏设计；M110整体采用，非原著事实）；`skills`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0127](../docs/literature/fanren/EVIDENCE.md#e-0127) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="mountain_background"></a>
### 山乡背景 · `mountain_background`

修订 `mountain_background@1` · 状态 `adopted` · 规则基线 `rules-m107`

人族：山乡与坊市的两种背景

**experience**：山乡家庭/照料者供养；经历占实际时间

**skills**：按实际师长学习采药、辨路或耕作的一项熟悉技艺

**assets**：家中物资扣除已使用及共有部分

**obligations**：背景家人有自己的生活，不保证永续帮助

**limitations**：会采药不等于会炼丹；资质可自愿未知

关联：

- `applies_to` → [human](#human)，固定修订 `human@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`assets`=original（M108游戏设计；M110整体采用，非原著事实）；`experience`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`obligations`=original（M108游戏设计；M110整体采用，非原著事实）；`skills`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0127](../docs/literature/fanren/EVIDENCE.md#e-0127) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

## realm

<a id="core_formation"></a>
### 结丹 · `core_formation`

修订 `core_formation@1` · 状态 `adopted` · 规则基线 `rules-m107`

结丹：形成更集中而可长期维持的力量核心

**conditions**：已有稳定循环后，按法门把部分储备与运转组织成可承受更高输出的核心；本路线可呈凝丹形态，其他身体须另作承托转译。

**formation**：已有稳定循环后，按法门把部分储备与运转组织成可承受更高输出的核心；本路线可呈凝丹形态，其他身体须另作承托转译。

**abilities**：凝成、未稳和能熟用分别处理，不因出现核心立即精通本命器物。核心可以支持更持续的炼制或作用，余量用尽仍需补给，核心受损则须修复结构。

**stabilization**：参照[第398章](../docs/literature/fanren/EVIDENCE.md#e-0398)，不普及金丹颜色、辅助药物或韩立成丹经过。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0398](../docs/literature/fanren/EVIDENCE.md#e-0398) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="foundation"></a>
### 筑基 · `foundation`

修订 `foundation@1` · 状态 `adopted` · 规则基线 `rules-m107`

筑基：形成能稳定承接的内在循环

**conditions**：在身体适应、运转已熟与来源可控时，尝试把反复主动校正的部分固定为相互支持的承接结构。

**formation**：在身体适应、运转已熟与来源可控时，尝试把反复主动校正的部分固定为相互支持的承接结构。

**abilities**：成功后日常姿态变化较易维持熟悉运转，腾出注意学习新操持；尚未稳固时仍需调养。稳基丹可辅助适配与形成，但不能代替未会操持，也不定为所有人唯一门票。

**stabilization**：参照[第215—216章](../docs/literature/fanren/EVIDENCE.md#e-0216)，结构解释及丹药职能为游戏改写。

关联：

- `occupancy` → [occupancy_1](#occupancy_1)，固定修订 `occupancy_1@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0216](../docs/literature/fanren/EVIDENCE.md#e-0216) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="great_completion"></a>
### 大乘 · `great_completion`

修订 `great_completion@1` · 状态 `adopted` · 规则基线 `rules-m107`

大乘：成熟重构自身并承担更大范围的持续作用

**conditions**：当身魂、来源接续与精密控制足以支撑重构，可尝试更成熟的形体/载体重整与大范围护持；实际要能保存本人可恢复主体状态，不能先毁净再凭外貌重生。

**formation**：当身魂、来源接续与精密控制足以支撑重构，可尝试更成熟的形体/载体重整与大范围护持；实际要能保存本人可恢复主体状态，不能先毁净再凭外貌重生。

**abilities**：高阶可主持环境工程、传授、研究或远行，也可长期安居。离体神游、跨界与空间干预仍各学其法，不赠无限分身、无限距离或无来源再生。

**stabilization**：参照[第十一卷2186、2189章](../docs/literature/fanren/EVIDENCE.md#e-2186)，重构范围、稳定长生与社会位置分别判断。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-2186](../docs/literature/fanren/EVIDENCE.md#e-2186) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="integration"></a>
### 合体 · `integration`

修订 `integration@1` · 状态 `adopted` · 规则基线 `rules-m107`

合体：身体、灵体与外部运转能协调承受变化

**conditions**：形成更充分的身魂与力量协同，在已知负荷、运动和环境变化下维持精细作用，减少先前必须停身调整的部分。

**formation**：形成更充分的身魂与力量协同，在已知负荷、运动和环境变化下维持精细作用，减少先前必须停身调整的部分。

**abilities**：可承担更复杂工艺、护持或协作，但手段、练习和信息仍分别取得。全身协同损伤可能牵连多处，不能把同源伤势再次按境界跌落重复处罚；对同伴的协同也不授予所有权。

**stabilization**：参照[第1757章](../docs/literature/fanren/EVIDENCE.md#e-1757)，阶段的具体判据是游戏选择。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1757](../docs/literature/fanren/EVIDENCE.md#e-1757) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="mortal"></a>
### 未入道 · `mortal`

修订 `mortal@1` · 状态 `adopted` · 规则基线 `rules-m107`

未入道：日常本领已有，修行结构尚未形成

**conditions**：五类起点都可谋生、交往、学习和使用符合条件的普通工具。

**formation**：五类起点都可谋生、交往、学习和使用符合条件的普通工具。

**abilities**：学习文字、听过法诀、天然感灵或使用外供器物，不等于已完成内修。首次主动引纳能否形成可用法力，须经CN-M01；没有共同经验条把搬货、交谈直接累计成炼气。

**stabilization**：参照[第7、67章](../docs/literature/fanren/EVIDENCE.md#e-0067)，本条是共同起点的游戏定义。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0067](../docs/literature/fanren/EVIDENCE.md#e-0067) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="nascent_spirit"></a>
### 元婴 · `nascent_spirit`

修订 `nascent_spirit@1` · 状态 `adopted` · 规则基线 `rules-m107`

元婴：建立可承托自身部分活动的内在灵体

**conditions**：在精密承接核心与神魂组织实际形成后，训练内在灵体的感知、维持与相互接续。

**formation**：在精密承接核心与神魂组织实际形成后，训练内在灵体的感知、维持与相互接续。

**abilities**：具备相应方法时才可离体、带出必要主体状态并维持原身体；内在形态不必复制人类婴儿。离体后的来源、防护和可回接结构都须安排，未准备者仍可被困或终结。

**stabilization**：参照[第488章](../docs/literature/fanren/EVIDENCE.md#e-0488)及[第十一卷2189章](../docs/literature/fanren/EVIDENCE.md#e-2189)，不把普通神念遥控当本人迁移；器物生命先天有主体也不因此直授元婴称号。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0488](../docs/literature/fanren/EVIDENCE.md#e-0488) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-2189](../docs/literature/fanren/EVIDENCE.md#e-2189) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="qi_refining"></a>
### 炼气 · `qi_refining`

修订 `qi_refining@1` · 状态 `adopted` · 规则基线 `rules-m107`

炼气：取得并学会使用自身炼化的力量

**conditions**：适配组织能感应、引入、炼化并保留可用力量，学会低负荷起止；形成后可分别学习火弹、御器等具体术法。

**formation**：适配组织能感应、引入、炼化并保留可用力量，学会低负荷起止；形成后可分别学习火弹、御器等具体术法。

**abilities**：此阶段的控制仍常需主动校正，移动或分心可能影响稳定。储备耗尽先使施用受限，知识保留；盲目继续引入可伤承接组织。

**stabilization**：参照[第7、67章](../docs/literature/fanren/EVIDENCE.md#e-0007)，不移植原著层数或所有法术准入表。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0007](../docs/literature/fanren/EVIDENCE.md#e-0007) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="spirit_transformation"></a>
### 化神 · `spirit_transformation`

修订 `spirit_transformation@1` · 状态 `adopted` · 规则基线 `rules-m107`

化神：神魂组织与外界灵气形成稳定协同

**conditions**：训练从自身储备主导的施用，扩展到可辨认外界来源并协同调动；感知、筛选、控制和身体承接均要成长。

**formation**：训练从自身储备主导的施用，扩展到可辨认外界来源并协同调动；感知、筛选、控制和身体承接均要成长。

**abilities**：可借环境承担部分持续负荷，贫灵、污染或封禁会改变能借多少，但自身已成结构不随地名清零。扩大探察不等于搜魂必成、无视屏蔽或得知所有人的真实想法。

**stabilization**：参照[第1257章](../docs/literature/fanren/EVIDENCE.md#e-1257)，具体协同模型为游戏解释。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1257](../docs/literature/fanren/EVIDENCE.md#e-1257) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="void_refining"></a>
### 炼虚 · `void_refining`

修订 `void_refining@1` · 状态 `adopted` · 规则基线 `rules-m107`

炼虚：把内外供给与多处作用组织为可维持整体

**conditions**：本游戏拟将此阶段落实为内在组织可与更复杂的外部灵场循环接续，在移动、换来源或多处操持时保持已学关系。

**formation**：本游戏拟将此阶段落实为内在组织可与更复杂的外部灵场循环接续，在移动、换来源或多处操持时保持已学关系。

**abilities**：外界来源实际进入、转换和散失，不能凭境界无限取能；能接续多个对象也不等于有多个独立意识。五行整合可是一类稳态方案，专精道路须另有成立条件。

**stabilization**：参照[第1529章](../docs/literature/fanren/EVIDENCE.md#e-1529)，不是小说已明言的统一结构或必修五行规则。

字段性质：`abilities`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`formation`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`stabilization`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1529](../docs/literature/fanren/EVIDENCE.md#e-1529) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

## path

<a id="artifact_path"></a>
### 器物寄身修行道路 · `artifact_path`

修订 `artifact_path@1` · 状态 `adopted` · 规则基线 `rules-m107`

植生与器物道路：按自己的载体建立对应变化

**conditions**：主体供给、感知、控制接口与寄身结构分开

**development**：CN-L04从活髓、营养运输与灵能承接形成稳定组织，不复制人类经脉；CN-L05从主体供给、感知、控制接口与寄身结构分别学习改造，不把换昂贵灯座等同本人突破。两者可以形成承接核心与有条件脱离原载体的能力，认定阶段看实际形成的条件，名称可按传承另称并附已知对应。

**limitations**：照抄人族丹方、搬入灵池或更换工具都可能无效。血肉转植生、植生变器物、化形与主体迁移各是另有过程的改变，不能免费互换模板。参照[NE-09/12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-12)，具体道路及跨族对照由游戏原创，不声称小说已有完整对应表。

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`development`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-12) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="body_path"></a>
### 炼体道路 · `body_path`

修订 `body_path@1` · 状态 `adopted` · 规则基线 `rules-m107`

炼体道路：从已有身体训练到承灵重塑

**conditions**：参照[第9章](../docs/literature/fanren/EVIDENCE.md#e-0009)和[第1196、1267章](../docs/literature/fanren/EVIDENCE.md#e-1196)，先区分普通出力/技艺、相容外供下的组织适应、全身协同与真实可修复/重塑条件；本批用这些变化描述道路，不另套一个同倍率等级条。CN-M02先从负荷、动作与恢复入门；灵具提供外部作用，不能替人长出全部承灵组织。

**development**：没有常见灵根者可以依实际途径发展身体或借器物；是否最终延寿、生成新承接结构，要找到并学会相应方法。原著人物关于凡人上限与后天灵根机缘保留人物说明性质，本游戏不规定无根者永远不得长生，也不保证每个开局已有通往全部高阶的路线。

**limitations**：本游戏具体道路；不自动替代其他身体的条件或形成统一等级倍率

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`development`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0009](../docs/literature/fanren/EVIDENCE.md#e-0009) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-1196](../docs/literature/fanren/EVIDENCE.md#e-1196) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="external_path"></a>
### 外物精修道路 · `external_path`

修订 `external_path@1` · 状态 `adopted` · 规则基线 `rules-m107`

外物精修与飞升：能力来源和地域事件分别承接

**conditions**：符师、炼器者、阵师和灵具使用者可以靠技艺、设施及外供改变生活；器物高阶不自动提高操持者境界。大规模协作或设施能提供部分强效条件，不能保证任何境界差都能用数量补齐。本人修行、已会工艺、设施规模与职位分别记录，允许低内修而高工艺，也允许高修为尚不懂炼丹。

**development**：飞升是有条件的跨界通行，不列成每条道路必刷的额外等级；本传终章只提供一次抵达事件，独立续作的后续阶梯不由此补入。准备要覆盖通路、防护、人和物的适应、随行者供养与落点认识；可以选择留下。参照[第1267章](../docs/literature/fanren/EVIDENCE.md#e-1267)、[第十一卷2445—2446章](../docs/literature/fanren/EVIDENCE.md#e-2446)，不移植韩立秘术、飞升劫参数或仙界后续制度。

**limitations**：本游戏具体道路；不自动替代其他身体的条件或形成统一等级倍率

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`development`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1267](../docs/literature/fanren/EVIDENCE.md#e-1267) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-2446](../docs/literature/fanren/EVIDENCE.md#e-2446) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="inner_path"></a>
### 内修道路 · `inner_path`

修订 `inner_path@1` · 状态 `adopted` · 规则基线 `rules-m107`

炼气：取得并学会使用自身炼化的力量

**conditions**：适合有相应承灵组织者，法门/身体/来源与维持实际成立

**development**：未入道、炼气、筑基、结丹、元婴、化神、炼虚、合体、大乘的本游戏功能对应

**limitations**：不强制全族群同一器官/阶梯；称谓不自动授予全部能力

阶段（顺序只是资料展示，不是战力数值）：

- [mortal](#mortal) · `mortal@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [qi_refining](#qi_refining) · `qi_refining@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [foundation](#foundation) · `foundation@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [core_formation](#core_formation) · `core_formation@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [nascent_spirit](#nascent_spirit) · `nascent_spirit@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [spirit_transformation](#spirit_transformation) · `spirit_transformation@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [void_refining](#void_refining) · `void_refining@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [integration](#integration) · `integration@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命
- [great_completion](#great_completion) · `great_completion@1`；按本游戏内修路线的实际形成与稳固条件，不约束全部生命

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`development`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0007](../docs/literature/fanren/EVIDENCE.md#e-0007) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="plant_path"></a>
### 植生修行道路 · `plant_path`

修订 `plant_path@1` · 状态 `adopted` · 规则基线 `rules-m107`

植生与器物道路：按自己的载体建立对应变化

**conditions**：活髓、营养运输与灵能承接

**development**：CN-L04从活髓、营养运输与灵能承接形成稳定组织，不复制人类经脉；CN-L05从主体供给、感知、控制接口与寄身结构分别学习改造，不把换昂贵灯座等同本人突破。两者可以形成承接核心与有条件脱离原载体的能力，认定阶段看实际形成的条件，名称可按传承另称并附已知对应。

**limitations**：照抄人族丹方、搬入灵池或更换工具都可能无效。血肉转植生、植生变器物、化形与主体迁移各是另有过程的改变，不能免费互换模板。参照[NE-09/12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-12)，具体道路及跨族对照由游戏原创，不声称小说已有完整对应表。

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`development`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-12) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

## method

<a id="ascension"></a>
### 飞升与跨界通行 · `ascension`

修订 `ascension@1` · 状态 `adopted` · 规则基线 `rules-m107`

外物精修与飞升：能力来源和地域事件分别承接

**conditions**：实际通路、防护、人和物的适应及落点认识

**learning**：须取得可用跨界方法和准备

**target**：真实界域通路与随行人、物

**effect**：有条件跨界通行

**maintenance**：同伴供养、运输和联络须实际安排

**stop**：可选择留下；过程后果按通路与已付准备

**research**：具体跨界方法的继续扩展

**limitations**：不是所有道路必刷的新境界，不推独立续作后续制度

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1267](../docs/literature/fanren/EVIDENCE.md#e-1267) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-2446](../docs/literature/fanren/EVIDENCE.md#e-2446) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-02](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02) · [GW-03](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03) · [GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-10](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10) · [GW-16](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16) · [GW-17](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17) · [GW-19](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="blood_adaptation"></a>
### 炼血适形法 · `blood_adaptation`

修订 `blood_adaptation@1` · 状态 `adopted` · 规则基线 `rules-m107`

炼血适形法：材料适配与稳定激发分别完成

**conditions**：名称原创。取得来源可查的血脉材料后，先辨认可用部分与宿体相容性，以能隔离/观察的试制学习处理，再把目标结构或暂时作用接入本人已有承托。材料带来特定适配机会，不能以喝血获得对方完整记忆、文化与修为。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：名称原创。取得来源可查的血脉材料后，先辨认可用部分与宿体相容性，以能隔离/观察的试制学习处理，再把目标结构或暂时作用接入本人已有承托。材料带来特定适配机会，不能以喝血获得对方完整记忆、文化与修为。

**maintenance**：按所述供给/维持与控制条件

**stop**：未接入可停止处理并封存，已形成的依赖须逐项稳固、解除或修复；出现排斥先按真实身体变化救治，不另加“血脉冲突值”统一罚。可研究替代材料或跨族改法，一次成功只支持当次身体/工艺。参照[NE-05/06](../docs/literature/fanren/GAP_EVIDENCE.md#ne-05)，不给韩立真血改法套全族通用成功率。

**research**：未接入可停止处理并封存，已形成的依赖须逐项稳固、解除或修复；出现排斥先按真实身体变化救治，不另加“血脉冲突值”统一罚。可研究替代材料或跨族改法，一次成功只支持当次身体/工艺。参照[NE-05/06](../docs/literature/fanren/GAP_EVIDENCE.md#ne-05)，不给韩立真血改法套全族通用成功率。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-05](../docs/literature/fanren/GAP_EVIDENCE.md#ne-05) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="breeding"></a>
### 虫兽饲育与培育 · `breeding`

修订 `breeding@1` · 状态 `adopted` · 规则基线 `rules-m107`

洞府、虫室与协作工坊：一处住所的不同条件

**conditions**：已选生灵的繁殖来源、食物/介质、环境和不中断要求

**learning**：按对象实际生命史学习饲育

**target**：所选虫兽的生长和培育条件

**effect**：改变实际生长条件，成熟、灵智与训练分别发展

**maintenance**：真实喂养与环境维护

**stop**：失养/中断按具体过程承接，不统一即死

**research**：按已知材料和条件研究培育，成功可以扩大供给

**limitations**：不普及噬金虫成本、年限与催熟法

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1326](../docs/literature/fanren/EVIDENCE.md#e-1326) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-02](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="dual_anchor"></a>
### 双锚护阵 · `dual_anchor`

修订 `dual_anchor@1` · 状态 `adopted` · 规则基线 `rules-m107`

双锚护阵：有限场地的持续遮挡

**conditions**：名称、结构原创。两处锚器固定遮挡区边界，一处供给件沿已接续通路维持对指定来向实物/对应灵力作用的偏转；支撑地基与适配纹路共同承载。须携器、固定、接续并检查方向，部署完成与启用分开；阵器可降低布置门槛，不能让使用者自动学会阵理。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：名称、结构原创。两处锚器固定遮挡区边界，一处供给件沿已接续通路维持对指定来向实物/对应灵力作用的偏转；支撑地基与适配纹路共同承载。须携器、固定、接续并检查方向，部署完成与启用分开；阵器可降低布置门槛，不能让使用者自动学会阵理。

**maintenance**：按所述供给/维持与控制条件

**stop**：锚器松脱先改变所依覆盖，供给断开使持续作用消退，已偏转物仍继续运动。开放缺口、改变朝向或改拦截对象需要对应可改结构，不能拿同一按钮同时禁空、遮识和困魂。可收束后拆迁，已损地基不自动恢复。参照[第226、271章](../docs/literature/fanren/EVIDENCE.md#e-0226)，不冒称小说阵法的完整构造或万能防御。

**research**：锚器松脱先改变所依覆盖，供给断开使持续作用消退，已偏转物仍继续运动。开放缺口、改变朝向或改拦截对象需要对应可改结构，不能拿同一按钮同时禁空、遮识和困魂。可收束后拆迁，已损地基不自动恢复。参照[第226、271章](../docs/literature/fanren/EVIDENCE.md#e-0226)，不冒称小说阵法的完整构造或万能防御。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `depends_on` → [anchor_device](#anchor_device)，固定修订 `anchor_device@1`；仅在原提案说明的适配、供给、操持与权限条件下成立
- `occupancy` → [occupancy_6](#occupancy_6)，固定修订 `occupancy_6@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0226](../docs/literature/fanren/EVIDENCE.md#e-0226) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="fireball"></a>
### 火弹术 · `fireball`

修订 `fireball@1` · 状态 `adopted` · 规则基线 `rules-m107`

火弹术：成形、投出与余火分开

**conditions**：学会将自身可用力量转为受控热作用，建立能承载并传出的火团；先练成形和停止，再练投出与有限引导。点燃普通燃料需实际可燃物和条件，离开供给后没有燃料的部分消退，已点燃的物件继续燃烧；能否在水中维持由已会结构决定，不设见水必熄或万物必燃。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：学会将自身可用力量转为受控热作用，建立能承载并传出的火团；先练成形和停止，再练投出与有限引导。点燃普通燃料需实际可燃物和条件，离开供给后没有燃料的部分消退，已点燃的物件继续燃烧；能否在水中维持由已会结构决定，不设见水必熄或万物必燃。

**maintenance**：按所述供给/维持与控制条件

**stop**：可试成形稳定、投出方向、释放方式以及自己已会的持续供给，改变后仍需实际成形与传递。尚在手边可收束所控供给，已经投出的作用不能按取消回到手中；掩体只按其实际耐受/遮挡保护。先观察热、光与目标变化，失败不免费透露全部抗性。参照[第67章](../docs/literature/fanren/EVIDENCE.md#e-0067)，不普及其强描述、温度或威力。

**research**：可试成形稳定、投出方向、释放方式以及自己已会的持续供给，改变后仍需实际成形与传递。尚在手边可收束所控供给，已经投出的作用不能按取消回到手中；掩体只按其实际耐受/遮挡保护。先观察热、光与目标变化，失败不免费透露全部抗性。参照[第67章](../docs/literature/fanren/EVIDENCE.md#e-0067)，不普及其强描述、温度或威力。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `occupancy` → [occupancy_2](#occupancy_2)，固定修订 `occupancy_2@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0067](../docs/literature/fanren/EVIDENCE.md#e-0067) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="object_control"></a>
### 控物与御器 · `object_control`

修订 `object_control@1` · 状态 `adopted` · 规则基线 `rules-m107`

控物与御器：对象联系先于远处执行

**conditions**：先能辨认并接触建立联系的对象，学会相应驱动；普通控物侧重位置/受力，法器还检查内部结构与权限，飞行载具另要实际承重和防护。先练低负荷起止和回收，再练移动与不同对象；仅看见宝物不解旧禁制，会举石头也不等于会驱全部飞剑。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：先能辨认并接触建立联系的对象，学会相应驱动；普通控物侧重位置/受力，法器还检查内部结构与权限，飞行载具另要实际承重和防护。先练低负荷起止和回收，再练移动与不同对象；仅看见宝物不解旧禁制，会举石头也不等于会驱全部飞剑。

**maintenance**：按所述供给/维持与控制条件

**stop**：断联后，惯性、支撑和器内自稳分别承接；能安全落下的安排须事先具备，不统一瞬间入背包。可研究已会对象的轨迹、持位与供给接续，精细多物仍增加实际操持负担；换器物、修复和祭炼不是改名字。参照[第67、148、872章](../docs/literature/fanren/EVIDENCE.md#e-0148)，不推广虚天鼎专属口诀或低阶器物规则到全部器物。

**research**：断联后，惯性、支撑和器内自稳分别承接；能安全落下的安排须事先具备，不统一瞬间入背包。可研究已会对象的轨迹、持位与供给接续，精细多物仍增加实际操持负担；换器物、修复和祭炼不是改名字。参照[第67、148、872章](../docs/literature/fanren/EVIDENCE.md#e-0148)，不推广虚天鼎专属口诀或低阶器物规则到全部器物。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `occupancy` → [occupancy_4](#occupancy_4)，固定修订 `occupancy_4@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0148](../docs/literature/fanren/EVIDENCE.md#e-0148) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="shape_change"></a>
### 定形化形法 · `shape_change`

修订 `shape_change@1` · 状态 `adopted` · 规则基线 `rules-m107`

定形化形法：逐部分重塑并保持维持

**conditions**：名称原创。先以可感知且能维持的小范围形体改变训练，身体材料、承灵路径、感官与支撑都要相容，再研究较大形体变化。伪装表面、临时变形和永久组织重塑各留对应记录，不因人形出现便改族属、语言或身份。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：名称原创。先以可感知且能维持的小范围形体改变训练，身体材料、承灵路径、感官与支撑都要相容，再研究较大形体变化。伪装表面、临时变形和永久组织重塑各留对应记录，不因人形出现便改族属、语言或身份。

**maintenance**：按所述供给/维持与控制条件

**stop**：临时变化结束时沿已学恢复过程重组；永久改变不靠取消直接撤销。若原材料另有寄存，要有真实承托与回接路径，不能把质量藏进未定义空间。器物/植生生命不能照抄血肉法，受损或材料不足可中止并修复已成部分。参照[NE-03](../docs/literature/fanren/GAP_EVIDENCE.md#ne-03)，不采用全族同一化形阶级或每次化形必渡统一雷劫。

**research**：临时变化结束时沿已学恢复过程重组；永久改变不靠取消直接撤销。若原材料另有寄存，要有真实承托与回接路径，不能把质量藏进未定义空间。器物/植生生命不能照抄血肉法，受损或材料不足可中止并修复已成部分。参照[NE-03](../docs/literature/fanren/GAP_EVIDENCE.md#ne-03)，不采用全族同一化形阶级或每次化形必渡统一雷劫。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `occupancy` → [occupancy_7](#occupancy_7)，固定修订 `occupancy_7@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-03](../docs/literature/fanren/GAP_EVIDENCE.md#ne-03) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="shared_breath"></a>
### 同息合修法 · `shared_breath`

修订 `shared_breath@1` · 状态 `adopted` · 规则基线 `rules-m107`

同息合修法：协作工作与授权保持分明

**conditions**：名称原创。参与者各自会对应运转，通过一条可控制的外部接续共同稳住供给，一方承担引入/平整，一方承担自身炼化，或按已学方式交换；各自必须具备实际可做部分。开始前说明投入、可接触对象、警兆与停止办法，关系身份不代替同意。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：名称原创。参与者各自会对应运转，通过一条可控制的外部接续共同稳住供给，一方承担引入/平整，一方承担自身炼化，或按已学方式交换；各自必须具备实际可做部分。开始前说明投入、可接触对象、警兆与停止办法，关系身份不代替同意。

**maintenance**：按所述供给/维持与控制条件

**stop**：可先减共同供给再各自收归，断联后处理本人的余能与已成结构；不会收束者不能以“取消合作”安全退出所有后果。协调熟练与各自身体成长分别积累，亲密、结婚或领灵契不自动加修为。强制夺取是另有作用和伤害的办法，不混称共同授权。参照[NE-08](../docs/literature/fanren/GAP_EVIDENCE.md#ne-08)，特定体质赠予的条件不推广为所有合修。

**research**：可先减共同供给再各自收归，断联后处理本人的余能与已成结构；不会收束者不能以“取消合作”安全退出所有后果。协调熟练与各自身体成长分别积累，亲密、结婚或领灵契不自动加修为。强制夺取是另有作用和伤害的办法，不混称共同授权。参照[NE-08](../docs/literature/fanren/GAP_EVIDENCE.md#ne-08)，特定体质赠予的条件不推广为所有合修。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `occupancy` → [occupancy_7](#occupancy_7)，固定修订 `occupancy_7@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-08](../docs/literature/fanren/GAP_EVIDENCE.md#ne-08) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="spirit_gathering"></a>
### 养元引灵法 · `spirit_gathering`

修订 `spirit_gathering@1` · 状态 `adopted` · 规则基线 `rules-m107`

养元引灵法：从辨认相容来源到稳定收纳

**conditions**：先有能感应和承接所用灵气的组织、可理解的口诀/示范与低负荷来源。初学依次辨认所感、试引入、炼化和收归，教师可纠偏与断开外供；自学者须有可用说明和自己能感知的警兆。未能辨认来源时，不能用面板选项替代感应。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：先有能感应和承接所用灵气的组织、可理解的口诀/示范与低负荷来源。初学依次辨认所感、试引入、炼化和收归，教师可纠偏与断开外供；自学者须有可用说明和自己能感知的警兆。未能辨认来源时，不能用面板选项替代感应。

**maintenance**：按所述供给/维持与控制条件

**stop**：初次形成只得到对应运转，不自动学会火弹。失稳时先减引入并收归已炼化部分，无法安全继续的实际残留须照料；耗力、刺痛和外供中断的可感表现分别反馈。研究可改变取样、引入与收归顺序或借用已会的稳定器物，但本人不会的内在操持须先学。参照[第7、67、235章](../docs/literature/fanren/EVIDENCE.md#e-0235)，具体练习结构为游戏设计。

**research**：初次形成只得到对应运转，不自动学会火弹。失稳时先减引入并收归已炼化部分，无法安全继续的实际残留须照料；耗力、刺痛和外供中断的可感表现分别反馈。研究可改变取样、引入与收归顺序或借用已会的稳定器物，但本人不会的内在操持须先学。参照[第7、67、235章](../docs/literature/fanren/EVIDENCE.md#e-0235)，具体练习结构为游戏设计。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `occupancy` → [occupancy_1](#occupancy_1)，固定修订 `occupancy_1@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0235](../docs/literature/fanren/EVIDENCE.md#e-0235) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="spirit_sensing"></a>
### 敛神探察法 · `spirit_sensing`

修订 `spirit_sensing@1` · 状态 `adopted` · 规则基线 `rules-m107`

敛神探察法：主动取样和收敛各有代价

**conditions**：依已有神识组织训练向可到达部分取样，辨认可感的灵气变化、器物响应或异常干扰；一次取样保留来源、时间和判断。屏蔽、伪装与对抗可能限制所得，探不到不等于空无一物；对方也可能察觉探查。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：依已有神识组织训练向可到达部分取样，辨认可感的灵气变化、器物响应或异常干扰；一次取样保留来源、时间和判断。屏蔽、伪装与对抗可能限制所得，探不到不等于空无一物；对方也可能察觉探查。

**maintenance**：按所述供给/维持与控制条件

**stop**：扩大范围、延长观察、提高辨别和维持隐蔽可能争用本领，先按实际条件选择。收敛减少自身暴露，同时失去对应预警，不免费两全。神识疲劳可休整，实际魂伤另治；本法不包含搜魂、读心、远程诊断全部器官或命牌定位。参照[第891、1098章](../docs/literature/fanren/EVIDENCE.md#e-0891)及[第676章](../docs/literature/fanren/EVIDENCE.md#e-0676)，不把对手猜测当真实功法。

**research**：扩大范围、延长观察、提高辨别和维持隐蔽可能争用本领，先按实际条件选择。收敛减少自身暴露，同时失去对应预警，不免费两全。神识疲劳可休整，实际魂伤另治；本法不包含搜魂、读心、远程诊断全部器官或命牌定位。参照[第891、1098章](../docs/literature/fanren/EVIDENCE.md#e-0891)及[第676章](../docs/literature/fanren/EVIDENCE.md#e-0676)，不把对手猜测当真实功法。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `occupancy` → [occupancy_5](#occupancy_5)，固定修订 `occupancy_5@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0676](../docs/literature/fanren/EVIDENCE.md#e-0676) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-0891](../docs/literature/fanren/EVIDENCE.md#e-0891) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="stone_body"></a>
### 石衣锻体法 · `stone_body`

修订 `stone_body@1` · 状态 `adopted` · 规则基线 `rules-m107`

石衣锻体法：外供与身体负荷共同训练

**conditions**：名称原创。按本人骨、腱、鳞或相应承重组织选择姿态，先以可承受负荷练动作与恢复，再用适配外供辅助组织改变。普通食物提供生长材料，辅助药物依已识药性使用，不能用灵石直接补齐血肉或把疼痛当必然有效。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：名称原创。按本人骨、腱、鳞或相应承重组织选择姿态，先以可承受负荷练动作与恢复，再用适配外供辅助组织改变。普通食物提供生长材料，辅助药物依已识药性使用，不能用灵石直接补齐血肉或把疼痛当必然有效。

**maintenance**：按所述供给/维持与控制条件

**stop**：练成的承受与动作只作用于实际训练部分；能搬重物不等于会精密御器。过载前可卸重、降供，已发生撕裂需CN-H02处理。陌生身体须重新选择接触与支撑，熟练者可研究更省力姿态/供给接续，不能跳过身体适应。参照[第9、1196章](../docs/literature/fanren/EVIDENCE.md#e-0009)，不复制金刚诀层数、极限与普遍痛苦门槛。

**research**：练成的承受与动作只作用于实际训练部分；能搬重物不等于会精密御器。过载前可卸重、降供，已发生撕裂需CN-H02处理。陌生身体须重新选择接触与支撑，熟练者可研究更省力姿态/供给接续，不能跳过身体适应。参照[第9、1196章](../docs/literature/fanren/EVIDENCE.md#e-0009)，不复制金刚诀层数、极限与普遍痛苦门槛。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0009](../docs/literature/fanren/EVIDENCE.md#e-0009) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

<a id="wind_step"></a>
### 御风诀 · `wind_step`

修订 `wind_step@1` · 状态 `adopted` · 规则基线 `rules-m107`

御风诀：对自身建立陆行辅助

**conditions**：已有能在行动时维持的供给与相应控制，以灵能作用减轻或辅助身体行进；落脚、平衡和制动仍依自身动作。不同身体分别训练转向，不能由学会口诀直接得空中悬停、载人或穿墙。本方法只作用本人，帮助同伴要有另一种已定义手段。

**learning**：按条件与学习段的实际已会/未会范围

**target**：依本方法所述实际对象与接触途径

**effect**：已有能在行动时维持的供给与相应控制，以灵能作用减轻或辅助身体行进；落脚、平衡和制动仍依自身动作。不同身体分别训练转向，不能由学会口诀直接得空中悬停、载人或穿墙。本方法只作用本人，帮助同伴要有另一种已定义手段。

**maintenance**：按所述供给/维持与控制条件

**stop**：可减供并回到原有行进，已经形成的速度不凭停止瞬间归零；失供后脚下地形与实际支撑决定后果。研究可围绕已会范围调整推助方向与步态配合，不能免费生成飞行器。参照[第74章](../docs/literature/fanren/EVIDENCE.md#e-0074)，保留陆行与持续耗法力的区别，原著对体力的强描述不照搬为无限耐受。

**research**：可减供并回到原有行进，已经形成的速度不凭停止瞬间归零；失供后脚下地形与实际支撑决定后果。研究可围绕已会范围调整推助方向与步态配合，不能免费生成飞行器。参照[第74章](../docs/literature/fanren/EVIDENCE.md#e-0074)，保留陆行与持续耗法力的区别，原著对体力的强描述不照搬为无限耐受。

**limitations**：未具备的操持不能由意图补齐；具体限制见条件与停止段

关联：

- `occupancy` → [occupancy_3](#occupancy_3)，固定修订 `occupancy_3@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`learning`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`research`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`target`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0074](../docs/literature/fanren/EVIDENCE.md#e-0074) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-04](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04) · [GW-05](../docs/design/world/WORLD_FOUNDATIONS.md#gw-05) · [GW-06](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06) · [GW-11](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-23](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23) · [GW-24](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24) · [GW-26](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26) · [NS-04](../docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08)

## material

<a id="compatible_medium"></a>
### 相容基质（材料类别） · `compatible_medium`

修订 `compatible_medium@1` · 状态 `adopted` · 规则基线 `rules-m107`

养脉散与稳基丹：日常调养和突破辅助分工

**properties**：与目标调养工艺及宿体相容的基质类别

**source**：具体材料尚未确定，不虚构供应

**renewal**：依以后实际所选材料

**storage**：依实际材料

**limitations**：材料类别不是已完成配方

字段性质：`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`properties`=original（M108游戏设计；M110整体采用，非原著事实）；`renewal`=original（M108游戏设计；M110整体采用，非原著事实）；`source`=original（M108游戏设计；M110整体采用，非原著事实）；`storage`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0235](../docs/literature/fanren/EVIDENCE.md#e-0235) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="conducting_ink"></a>
### 导引墨材（材料类别） · `conducting_ink`

修订 `conducting_ink@1` · 状态 `adopted` · 规则基线 `rules-m107`

封术符与符宝：储存、激发和实际损耗

**properties**：用于相应纹路导引的墨材类别

**source**：具体材料来源未定

**renewal**：依实际材料

**storage**：保存条件依实际墨材

**limitations**：名字不保证已形成可用符纹

字段性质：`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`properties`=original（M108游戏设计；M110整体采用，非原著事实）；`renewal`=original（M108游戏设计；M110整体采用，非原著事实）；`source`=original（M108游戏设计；M110整体采用，非原著事实）；`storage`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0164](../docs/literature/fanren/EVIDENCE.md#e-0164) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-26](../docs/literature/fanren/GAP_EVIDENCE.md#ne-26) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="fiber_substrate"></a>
### 适配纤维载体（材料类别） · `fiber_substrate`

修订 `fiber_substrate@1` · 状态 `adopted` · 规则基线 `rules-m107`

封术符与符宝：储存、激发和实际损耗

**properties**：适配封术符承托要求的纤维载体类别

**source**：具体原料来源未定

**renewal**：依实际纤维来源

**storage**：保存条件依所选载体

**limitations**：不是已定材质或完整配方

字段性质：`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`properties`=original（M108游戏设计；M110整体采用，非原著事实）；`renewal`=original（M108游戏设计；M110整体采用，非原著事实）；`source`=original（M108游戏设计；M110整体采用，非原著事实）；`storage`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0164](../docs/literature/fanren/EVIDENCE.md#e-0164) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-26](../docs/literature/fanren/GAP_EVIDENCE.md#ne-26) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="greenbud"></a>
### 青芽草 · `greenbud`

修订 `greenbud@1` · 状态 `adopted` · 规则基线 `rules-m107`

药园：青芽草的采种、养护与检验

**properties**：拟青芽草为需含灵土水和适当光照的药材，根部可提供某种组织调养成分；成分形成、体积增长和种子成熟分别发生。取得种苗、检查来源与地力、安排水路和除病后才能持续生长，拔根采收会改变活株，留种须等真实成熟。表观长大不保证药性或繁殖能力齐全。

**source**：需含灵土水和适当光照；取得种苗并检查来源/地力

**renewal**：留种须真实成熟，拔根采收改变活株

**storage**：检验已知成熟表现及杂质；保存的具体条件继续按材料定义

**limitations**：检验可辨某些成熟表现与已知杂质，不能凭年份标签知全部药性。普通农艺与灵能辅助各补其能补的条件，人工繁育真实成功后可扩大供给；土水需续供，不凭小瓶特例普遍瞬时催药。参照[第25—26、220章](../docs/literature/fanren/EVIDENCE.md#e-0026)与[NE-01](../docs/literature/fanren/GAP_EVIDENCE.md#ne-01)，本草名称和药用方向为原创。

字段性质：`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`properties`=original（M108游戏设计；M110整体采用，非原著事实）；`renewal`=original（M108游戏设计；M110整体采用，非原著事实）；`source`=original（M108游戏设计；M110整体采用，非原著事实）；`storage`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0026](../docs/literature/fanren/EVIDENCE.md#e-0026) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-01](../docs/literature/fanren/GAP_EVIDENCE.md#ne-01) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

## item

<a id="anchor_device"></a>
### 阵器锚器 · `anchor_device`

修订 `anchor_device@1` · 状态 `adopted` · 规则基线 `rules-m107`

阵器与搬运傀儡：固定控制和现场判断的区别

**subtype**：formation_device

**effect**：固定护阵覆盖边界并承接供给/偏转

**usage**：为CN-M07制作锚器、接续件与供给架，须选适配承力与导通材料，装配后检验方向、松脱和断供响应。

**limitations**：松脱影响相应覆盖，不自动兼具禁空/遮识/困魂

**maintenance**：支撑、导通、限供和实际损坏分别处理

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0226](../docs/literature/fanren/EVIDENCE.md#e-0226) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-10](../docs/literature/fanren/GAP_EVIDENCE.md#ne-10) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="hauling_puppet"></a>
### 搬运傀儡 · `hauling_puppet`

修订 `hauling_puppet@1` · 状态 `adopted` · 规则基线 `rules-m107`

阵器与搬运傀儡：固定控制和现场判断的区别

**subtype**：non_subject_puppet

**effect**：按可识别路径完成已定义搬运

**usage**：另拟搬运傀儡以关节、抓持件、承重骨架、储灵件和可识别路径完成已定义搬运；须真实提供物资并具备可用装卸点，借用仓位另查权限，物体超出识别/承载就按条件受阻，不现场发明新工艺。

**limitations**：本参照傀儡没有自主主体，暂停、检修、拆解针对实际部件；加入器灵是新增主体与关系问题，不因放入魂石就默认完成。断联可沿预设已成立的限供/停机安排收束，余载仍须支撑；断供不能把重物安全传回仓库。参照[第226章](../docs/literature/fanren/EVIDENCE.md#e-0226)、[NE-10/11](../docs/literature/fanren/GAP_EVIDENCE.md#ne-10)，具体器件与搬运行为是游戏原创。

**maintenance**：检修真实部件，断供余载仍须支撑

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0226](../docs/literature/fanren/EVIDENCE.md#e-0226) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-10](../docs/literature/fanren/GAP_EVIDENCE.md#ne-10) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="natal_item"></a>
### 本命器物（器物类别） · `natal_item`

修订 `natal_item@1` · 状态 `adopted` · 规则基线 `rules-m107`

导灵短剑与本命器物：器身、供给和联系分别养成

**subtype**：natal_equipment_class

**effect**：长期祭炼形成真实接续并改变适配

**usage**：本命版本还需本人长期祭炼形成真实接续，适配可能更好，也增加某些伤损牵连；具体牵连范围随构造，不统一器碎人亡。转用别人的器物要处理旧联系与新适配，不照搬固定折损率。参照[第148、392、504、872章](../docs/literature/fanren/EVIDENCE.md#e-0504)及[第1267章](../docs/literature/fanren/EVIDENCE.md#e-1267)，不把古宝/本命/灵具作全场绝对排名。

**limitations**：牵连按构造，不统一器碎人亡或继承折损率

**maintenance**：结构、供给与本命联系分别处理

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0504](../docs/literature/fanren/EVIDENCE.md#e-0504) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-1267](../docs/literature/fanren/EVIDENCE.md#e-1267) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="pill_wenji"></a>
### 稳基丹 · `pill_wenji`

修订 `pill_wenji@1` · 状态 `adopted` · 规则基线 `rules-m107`

养脉散与稳基丹：日常调养和突破辅助分工

**subtype**：pill

**effect**：辅助特定养元路线重整承接、形成稳定结构

**usage**：拟稳基丹在相应活性材料、可控炉具及已学火候下分批处理和成形，帮助特定养元路线重整承接；服后须实际运转吸收，残余药力另处理，不能连服自动保证突破。

**limitations**：草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../docs/literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。

**maintenance**：草本与含灵兽材料路线分别开发并检验宿体；完整配方未定

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0235](../docs/literature/fanren/EVIDENCE.md#e-0235) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="pill_yangmai"></a>
### 养脉散 · `pill_yangmai`

修订 `pill_yangmai@1` · 状态 `adopted` · 规则基线 `rules-m107`

养脉散与稳基丹：日常调养和突破辅助分工

**subtype**：pill

**effect**：辅助受损承灵组织调养

**usage**：拟养脉散使用青芽草可用部分与相容基质，经过分拣、提取、去杂与适配检验，辅助受损承灵组织调养，不替人形成全部筑基结构。

**limitations**：草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../docs/literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。

**maintenance**：保存、检验与宿体适配；配比和时长未定

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0235](../docs/literature/fanren/EVIDENCE.md#e-0235) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="powered_sword"></a>
### 外供灵具短剑 · `powered_sword`

修订 `powered_sword@1` · 状态 `adopted` · 规则基线 `rules-m107`

导灵短剑与本命器物：器身、供给和联系分别养成

**subtype**：powered_tool

**effect**：储灵件和限供结构提供部分外部作用

**usage**：使用者学会适配握持、激发和停止，不必先有完整内修

**limitations**：供给和器身仍须成立；灵具不包办本人修炼结构

**maintenance**：补充储备与修复器身分开

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0504](../docs/literature/fanren/EVIDENCE.md#e-0504) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-1267](../docs/literature/fanren/EVIDENCE.md#e-1267) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="spell_talisman"></a>
### 封术符 · `spell_talisman`

修订 `spell_talisman@1` · 状态 `adopted` · 规则基线 `rules-m107`

封术符与符宝：储存、激发和实际损耗

**subtype**：spell_talisman

**effect**：封存火弹术有限成形/释放安排

**usage**：拟基础封术符以适配纤维载体、导引墨材和对应纹路，封存CN-M03的有限成形/释放安排。材料处理、成纹、输入力量与检验分开，字形相似不等于已形成作用；使用者须能识别方向、触发且承受实际接触，纸符不能无限保存无限力量。

**limitations**：不无限保存无限力量；字形相似不等于作用已形成

**maintenance**：补给、载体修复与重新封入分别处理

关联：

- `depends_on` → [fireball](#fireball)，固定修订 `fireball@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0164](../docs/literature/fanren/EVIDENCE.md#e-0164) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-26](../docs/literature/fanren/GAP_EVIDENCE.md#ne-26) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="spirit_sword"></a>
### 导灵短剑 · `spirit_sword`

修订 `spirit_sword@1` · 状态 `adopted` · 规则基线 `rules-m107`

导灵短剑与本命器物：器身、供给和联系分别养成

**subtype**：weapon

**effect**：实际剑胚承力，导灵嵌件引入相容力量

**usage**：拟导灵短剑以实际剑胚承力、导灵嵌件引入相容力量、握持界面传递使用意图；外供灵具版本再加储灵件与限供结构，使用者不必先有完整内修，但须学会安全激发与停止。制胚、接合、成纹、装供给与检验依部件发生，能发光不证明刃体已足够承力。

**limitations**：能发光不证明剑体承力；不自动授予内修境界

**maintenance**：制胚、接合、成纹与检验分别发生

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0504](../docs/literature/fanren/EVIDENCE.md#e-0504) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-1267](../docs/literature/fanren/EVIDENCE.md#e-1267) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="treasure_talisman"></a>
### 符宝 · `treasure_talisman`

修订 `treasure_talisman@1` · 状态 `adopted` · 规则基线 `rules-m107`

封术符与符宝：储存、激发和实际损耗

**subtype**：treasure_talisman

**effect**：由真实器物转用的有限输出与操持安排

**usage**：符宝另从真实器物取得可转用作用，需制作者有相应方法并付出器物或所载威能的实际代价；本批只拟继承有限输出与操持安排，耗尽不能靠改名恢复。补给、载体修复和重新封入分别判断，不设全符类共同损耗率。参照[第138、164章](../docs/literature/fanren/EVIDENCE.md#e-0164)与[NE-26](../docs/literature/fanren/GAP_EVIDENCE.md#ne-26)，成纹和封术构造为原创，未完整还原原著符宝制作。

**limitations**：不继承所有法宝能力；具体制作流程和损耗比例未穷尽

**maintenance**：所载威能、载体和器物损耗分别处理

字段性质：`effect`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=adapted（借用熟悉称谓，具体作用依本游戏内容）；`subtype`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`usage`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0164](../docs/literature/fanren/EVIDENCE.md#e-0164) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-26](../docs/literature/fanren/GAP_EVIDENCE.md#ne-26) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

## recipe

<a id="recipe_anchor"></a>
### 阵器锚器工艺 · `recipe_anchor`

修订 `recipe_anchor@1` · 状态 `adopted` · 规则基线 `rules-m107`

阵器与搬运傀儡：固定控制和现场判断的区别

**output**：阵器锚器

**conditions**：适配承力/导通材料及可用工艺工具

**steps**：制作锚器/接续件/供给架→装配→检验方向、松脱、断供响应

**partial_results**：已成器件与场地支撑实际保留

**limitations**：材料清单与具体构型未穷尽

关联：

- `produces` → [anchor_device](#anchor_device)，固定修订 `anchor_device@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`output`=original（M108游戏设计；M110整体采用，非原著事实）；`partial_results`=original（M108游戏设计；M110整体采用，非原著事实）；`steps`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0226](../docs/literature/fanren/EVIDENCE.md#e-0226) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-10](../docs/literature/fanren/GAP_EVIDENCE.md#ne-10) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="recipe_puppet"></a>
### 搬运傀儡工艺 · `recipe_puppet`

修订 `recipe_puppet@1` · 状态 `adopted` · 规则基线 `rules-m107`

阵器与搬运傀儡：固定控制和现场判断的区别

**output**：搬运傀儡

**conditions**：关节、抓持件、承重骨架、储灵件和可识别路径

**steps**：按部件装配并检验承重/识别/断供响应

**partial_results**：未完成或损坏部件按真实状态保留

**limitations**：本参照傀儡没有自主主体，暂停、检修、拆解针对实际部件；加入器灵是新增主体与关系问题，不因放入魂石就默认完成。断联可沿预设已成立的限供/停机安排收束，余载仍须支撑；断供不能把重物安全传回仓库。参照[第226章](../docs/literature/fanren/EVIDENCE.md#e-0226)、[NE-10/11](../docs/literature/fanren/GAP_EVIDENCE.md#ne-10)，具体器件与搬运行为是游戏原创。

关联：

- `occupancy` → [occupancy_6](#occupancy_6)，固定修订 `occupancy_6@1`；仅在原提案说明的适配、供给、操持与权限条件下成立
- `produces` → [hauling_puppet](#hauling_puppet)，固定修订 `hauling_puppet@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`output`=original（M108游戏设计；M110整体采用，非原著事实）；`partial_results`=original（M108游戏设计；M110整体采用，非原著事实）；`steps`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0226](../docs/literature/fanren/EVIDENCE.md#e-0226) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-10](../docs/literature/fanren/GAP_EVIDENCE.md#ne-10) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="recipe_spell_talisman"></a>
### 封术符工艺 · `recipe_spell_talisman`

修订 `recipe_spell_talisman@1` · 状态 `adopted` · 规则基线 `rules-m107`

封术符与符宝：储存、激发和实际损耗

**output**：封术符

**conditions**：适配纤维、导引墨材、所会方法和真实力量

**steps**：材料处理→成纹→输入力量→检验

**partial_results**：未成纹、载体损伤和已封力量分别保留

**limitations**：具体配比/时长未定；不能凭字形生成作用

关联：

- `produces` → [spell_talisman](#spell_talisman)，固定修订 `spell_talisman@1`；仅在原提案说明的适配、供给、操持与权限条件下成立
- `uses_material` → [conducting_ink](#conducting_ink)，固定修订 `conducting_ink@1`；仅在原提案说明的适配、供给、操持与权限条件下成立
- `uses_material` → [fiber_substrate](#fiber_substrate)，固定修订 `fiber_substrate@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`output`=original（M108游戏设计；M110整体采用，非原著事实）；`partial_results`=original（M108游戏设计；M110整体采用，非原著事实）；`steps`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0164](../docs/literature/fanren/EVIDENCE.md#e-0164) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-26](../docs/literature/fanren/GAP_EVIDENCE.md#ne-26) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="recipe_sword"></a>
### 导灵短剑工艺 · `recipe_sword`

修订 `recipe_sword@1` · 状态 `adopted` · 规则基线 `rules-m107`

导灵短剑与本命器物：器身、供给和联系分别养成

**output**：导灵短剑

**conditions**：剑胚、适配导灵嵌件、握持界面与真实工具工艺

**steps**：制胚→接合→成纹→装供给（若为外供版本）→检验

**partial_results**：按部件、接合和已完成工序保留

**limitations**：具体材料名录、配比与工时未定

关联：

- `produces` → [spirit_sword](#spirit_sword)，固定修订 `spirit_sword@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`output`=original（M108游戏设计；M110整体采用，非原著事实）；`partial_results`=original（M108游戏设计；M110整体采用，非原著事实）；`steps`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0504](../docs/literature/fanren/EVIDENCE.md#e-0504) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-1267](../docs/literature/fanren/EVIDENCE.md#e-1267) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="recipe_treasure_talisman"></a>
### 符宝工艺 · `recipe_treasure_talisman`

修订 `recipe_treasure_talisman@1` · 状态 `adopted` · 规则基线 `rules-m107`

封术符与符宝：储存、激发和实际损耗

**output**：符宝

**conditions**：真实器物与相应可转用方法，付实际代价

**steps**：取得可转用作用→封入有限输出与操持安排→检验

**partial_results**：器物/所载威能损耗与载体状态分别保留

**limitations**：没有还原原著完整制作流程，不设通用损耗率

关联：

- `produces` → [treasure_talisman](#treasure_talisman)，固定修订 `treasure_talisman@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`output`=original（M108游戏设计；M110整体采用，非原著事实）；`partial_results`=original（M108游戏设计；M110整体采用，非原著事实）；`steps`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0164](../docs/literature/fanren/EVIDENCE.md#e-0164) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-26](../docs/literature/fanren/GAP_EVIDENCE.md#ne-26) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="recipe_wenji"></a>
### 稳基丹工艺 · `recipe_wenji`

修订 `recipe_wenji@1` · 状态 `adopted` · 规则基线 `rules-m107`

养脉散与稳基丹：日常调养和突破辅助分工

**output**：稳基丹

**conditions**：相应活性材料、可控炉具及已学火候

**steps**：分批处理、成形、检验与宿体适配

**partial_results**：废液、半成物和可回收材料按工序保留

**limitations**：草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../docs/literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。

关联：

- `produces` → [pill_wenji](#pill_wenji)，固定修订 `pill_wenji@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`output`=original（M108游戏设计；M110整体采用，非原著事实）；`partial_results`=original（M108游戏设计；M110整体采用，非原著事实）；`steps`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0235](../docs/literature/fanren/EVIDENCE.md#e-0235) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="recipe_yangmai"></a>
### 养脉散工艺 · `recipe_yangmai`

修订 `recipe_yangmai@1` · 状态 `adopted` · 规则基线 `rules-m107`

养脉散与稳基丹：日常调养和突破辅助分工

**output**：养脉散

**conditions**：青芽草可用部分、相容基质与适配检验

**steps**：分拣→提取→去杂→适配检验

**partial_results**：废液、半成物和可回收材料各有真实去向

**limitations**：草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../docs/literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。

关联：

- `produces` → [pill_yangmai](#pill_yangmai)，固定修订 `pill_yangmai@1`；仅在原提案说明的适配、供给、操持与权限条件下成立
- `uses_material` → [compatible_medium](#compatible_medium)，固定修订 `compatible_medium@1`；仅在原提案说明的适配、供给、操持与权限条件下成立
- `uses_material` → [greenbud](#greenbud)，固定修订 `greenbud@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`output`=original（M108游戏设计；M110整体采用，非原著事实）；`partial_results`=original（M108游戏设计；M110整体采用，非原著事实）；`steps`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0235](../docs/literature/fanren/EVIDENCE.md#e-0235) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-04](../docs/literature/fanren/GAP_EVIDENCE.md#ne-04) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

## facility

<a id="herb_garden"></a>
### 药园 · `herb_garden`

修订 `herb_garden@1` · 状态 `adopted` · 规则基线 `rules-m107`

药园：青芽草的采种、养护与检验

**conditions**：种苗、地力、含灵土水、适当光照和真实使用条件

**functions**：水路、除病、养护和留种支持青芽草生长

**construction**：具体构筑未单列，依实际供给与设施工序

**maintenance**：土水续供、除病、观察成熟与种子

**limitations**：园地不自动产药；材料成熟与药性分别检验

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`construction`=original（M108游戏设计；M110整体采用，非原著事实）；`functions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0026](../docs/literature/fanren/EVIDENCE.md#e-0026) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-01](../docs/literature/fanren/GAP_EVIDENCE.md#ne-01) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="high_sanctuary"></a>
### 高阶洞府 · `high_sanctuary`

修订 `high_sanctuary@1` · 状态 `adopted` · 规则基线 `rules-m107`

高阶洞府与公共庇护：从个人成长到历史改变

**conditions**：拟高阶人物能提供某种真实守护、工艺或教学，换取场地、材料、清静或制度参与；其关切可为亲友、研究、安居或权力，不固定全部争天下。起始安排须交代资源由谁取得、传承怎样分布、谁实际执行及哪些历史矛盾仍存，不用“强者都不关心”补世界空白。

**functions**：按真实能力提供居所、清静或某项庇护/教习条件

**construction**：具体构筑未单列，不凭高阶称号生成设施

**maintenance**：供给、授权与执行者真实存在

**limitations**：个人境界不自动产生制度权利；历史来由须可解释

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`construction`=original（M108游戏设计；M110整体采用，非原著事实）；`functions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0673](../docs/literature/fanren/EVIDENCE.md#e-0673) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="insect_room"></a>
### 虫室 · `insect_room`

修订 `insect_room@1` · 状态 `adopted` · 规则基线 `rules-m107`

洞府、虫室与协作工坊：一处住所的不同条件

**conditions**：已选虫种、食物/介质、环境与实际来源

**functions**：饲育、繁殖与培育；成熟、灵智、训练分别变化

**construction**：依地权、供给和实际设施工序，不凭室名生成环境

**maintenance**：续供食物、检查环境与不中断过程，重要差异交回决定

**limitations**：不复制主角催虫条件；同伴有主体时沿真实关系

关联：

- `supports` → [breeding](#breeding)，固定修订 `breeding@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`construction`=original（M108游戏设计；M110整体采用，非原著事实）；`functions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1326](../docs/literature/fanren/EVIDENCE.md#e-1326) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-02](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="residence"></a>
### 洞府 · `residence`

修订 `residence@1` · 状态 `adopted` · 规则基线 `rules-m107`

洞府、虫室与协作工坊：一处住所的不同条件

**conditions**：候选洞府按实际需求设修行室、药园、虫室、工坊和接待处，不强制全部建齐。先查地权、灵气/水路、通风、可达与邻近影响，再按基础、隔离、供给和设施投入施工；室名不能自动生成湿度、药材、饲料或防护。

**functions**：候选洞府按实际需求设修行室、药园、虫室、工坊和接待处，不强制全部建齐。先查地权、灵气/水路、通风、可达与邻近影响，再按基础、隔离、供给和设施投入施工；室名不能自动生成湿度、药材、饲料或防护。

**construction**：按实际地权、场地、材料和工序

**maintenance**：虫室需按已选虫种安排繁殖、食物和不中断过程，成熟、灵智和训练分别变化；同伴若有自主主体按关系协作。熟悉维护可沿真实库存和已批准权限持续，缺料可购、求助、减产或停用，不能越权换珍物；搬迁只带可拆部分，地脉/地权和他人选择不打包。参照[第1326章](../docs/literature/fanren/EVIDENCE.md#e-1326)、[NE-01/02](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02)，设施布置与权限内容为游戏设计。

**limitations**：不凭设施名称自动获得库存、环境或权限

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`construction`=original（M108游戏设计；M110整体采用，非原著事实）；`functions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1326](../docs/literature/fanren/EVIDENCE.md#e-1326) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-02](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

<a id="waterworks"></a>
### 共同灌溉与防洪设施 · `waterworks`

修订 `waterworks@1` · 状态 `adopted` · 规则基线 `rules-m107`

河谷联居：普通生活与多种身体的协作

**conditions**：实际水路、土地/使用安排、材料和执行者

**functions**：灌溉、防洪与水下检修的公共条件

**construction**：按现场检查、协商给付和真实工序

**maintenance**：稳定供给和维护，修好后允许长期受益

**limitations**：出资只取得原约定使用权，不买下全村

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`construction`=original（M108游戏设计；M110整体采用，非原著事实）；`functions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-22](../docs/literature/fanren/GAP_EVIDENCE.md#ne-22) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="workshop"></a>
### 协作工坊 · `workshop`

修订 `workshop@1` · 状态 `adopted` · 规则基线 `rules-m107`

洞府、虫室与协作工坊：一处住所的不同条件

**conditions**：工具、工作位、材料库存、授权与相容场地

**functions**：支持已会工艺和真实分工

**construction**：按基础、隔离、供给和设施施工

**maintenance**：熟悉安排复用真实权限；缺料求助/购入/减产/停用

**limitations**：不能越权换珍物；移走工具不带走地权、地脉或他人

字段性质：`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`construction`=original（M108游戏设计；M110整体采用，非原著事实）；`functions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`maintenance`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1326](../docs/literature/fanren/EVIDENCE.md#e-1326) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-02](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-01](../docs/design/world/WORLD_FOUNDATIONS.md#gw-01) · [GW-12](../docs/design/world/WORLD_FOUNDATIONS.md#gw-12) · [GW-13](../docs/design/world/WORLD_FOUNDATIONS.md#gw-13) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-21](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21) · [GW-29](../docs/design/world/WORLD_FOUNDATIONS.md#gw-29) · [GW-40](../docs/design/world/WORLD_FOUNDATIONS.md#gw-40) · [GW-41](../docs/design/world/WORLD_FOUNDATIONS.md#gw-41) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06)

## organization

<a id="lineage_sect"></a>
### 山门传承团 · `lineage_sect`

修订 `lineage_sect@1` · 状态 `adopted` · 规则基线 `rules-m107`

山门传承团：授法、资源、职责与退出

**purpose**：拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。

**entry_conditions**：拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。

**rights**：拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。

**obligations**：成员可请求补篇、借室、申请材料、换职责或退出；答复看实际库存、所信、承诺与关系，既可能通融也可能拒绝。退出须交还借物、处理未完成事务与已有约束，已学知识不凭身份消失；若有真禁制须另有方法。参照[第134、144、217章](../docs/literature/fanren/EVIDENCE.md#e-0144)，不把筑基丹分配争执或升仙令变成所有门派统一制度。

**exit_conditions**：成员可请求补篇、借室、申请材料、换职责或退出；答复看实际库存、所信、承诺与关系，既可能通融也可能拒绝。退出须交还借物、处理未完成事务与已有约束，已学知识不凭身份消失；若有真禁制须另有方法。参照[第134、144、217章](../docs/literature/fanren/EVIDENCE.md#e-0144)，不把筑基丹分配争执或升仙令变成所有门派统一制度。

**limitations**：具体制度可变化；不以修为自动授予全部职权

关联：

- `teaches` → [spirit_gathering](#spirit_gathering)，固定修订 `spirit_gathering@1`；仅在原提案说明的适配、供给、操持与权限条件下成立

字段性质：`entry_conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`exit_conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`obligations`=original（M108游戏设计；M110整体采用，非原著事实）；`purpose`=original（M108游戏设计；M110整体采用，非原著事实）；`rights`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0144](../docs/literature/fanren/EVIDENCE.md#e-0144) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

## place

<a id="ferry_market"></a>
### 渡市 · `ferry_market`

修订 `ferry_market@1` · 状态 `adopted` · 规则基线 `rules-m107`

渡市与同行：散修交换、证据和真实运输

**environment**：拟渡市交易材料、成熟法门文本、代工与运输服务，货源来自实际生产/来货，摊位报价可因认识、库存与议价变化。人物可查看样品、请人检验、担保、赊借或拒绝，文本真伪与是否真的持有使用许可分开；买到传闻不能保证目的地仍开放。

**supply**：拟渡市交易材料、成熟法门文本、代工与运输服务，货源来自实际生产/来货，摊位报价可因认识、库存与议价变化。人物可查看样品、请人检验、担保、赊借或拒绝，文本真伪与是否真的持有使用许可分开；买到传闻不能保证目的地仍开放。

**discovery**：同行以目的地、运力、照料、费用和可承受风险订计划，途中变化按原授权或重新商议，迟到消息不倒改原期限。离开市场不刷新库存，对方可能另做交易；诈骗后果依证人、证据、身份和当地执行能力，不全界同步标敌。参照[第128、130、131章](../docs/literature/fanren/EVIDENCE.md#e-0130)，不照搬原摊位价格、固定大会周期或散修必抱团。

**access**：同行以目的地、运力、照料、费用和可承受风险订计划，途中变化按原授权或重新商议，迟到消息不倒改原期限。离开市场不刷新库存，对方可能另做交易；诈骗后果依证人、证据、身份和当地执行能力，不全界同步标敌。参照[第128、130、131章](../docs/literature/fanren/EVIDENCE.md#e-0130)，不照搬原摊位价格、固定大会周期或散修必抱团。

**limitations**：候选环境类型，不确定正式地图或固定主线

字段性质：`access`=original（M108游戏设计；M110整体采用，非原著事实）；`discovery`=original（M108游戏设计；M110整体采用，非原著事实）；`environment`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0130](../docs/literature/fanren/EVIDENCE.md#e-0130) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="restricted_gate"></a>
### 禁地与跨界通路 · `restricted_gate`

修订 `restricted_gate@1` · 状态 `adopted` · 规则基线 `rules-m107`

禁地与跨界通路：认识、时机、约定和适应

**environment**：拟一处旧阵通路有真实供给与封禁对象，开闭由相应条件变化，得知地点、找到入口、确认窗口、取得许可与真正通行分别成立。玩家可调查旧图、观察现场、请教、维修或暂缓，但无可行路径时允许受阻；禁御器不自动禁步行/神识/所有空间手段，各按具体作用检查。

**supply**：拟一处旧阵通路有真实供给与封禁对象，开闭由相应条件变化，得知地点、找到入口、确认窗口、取得许可与真正通行分别成立。玩家可调查旧图、观察现场、请教、维修或暂缓，但无可行路径时允许受阻；禁御器不自动禁步行/神识/所有空间手段，各按具体作用检查。

**discovery**：联络须走实际渠道，命牌提供其能取得的状态而不补定位与死因。跨界先核本人、物资与同伴的适应和后勤，净化可真解决某类问题，地方任职安排只是一种制度。闭关/远行前可复用供养、留实际联络人并设已知关注，期限继续沿TC-01—05，失联不自动改期。参照[第271章](../docs/literature/fanren/EVIDENCE.md#e-0271)、[NE-15—18/24](../docs/literature/fanren/GAP_EVIDENCE.md#ne-16)，第十一卷命牌后续按NE-15单列，具体通路与制度为原创。

**access**：联络须走实际渠道，命牌提供其能取得的状态而不补定位与死因。跨界先核本人、物资与同伴的适应和后勤，净化可真解决某类问题，地方任职安排只是一种制度。闭关/远行前可复用供养、留实际联络人并设已知关注，期限继续沿TC-01—05，失联不自动改期。参照[第271章](../docs/literature/fanren/EVIDENCE.md#e-0271)、[NE-15—18/24](../docs/literature/fanren/GAP_EVIDENCE.md#ne-16)，第十一卷命牌后续按NE-15单列，具体通路与制度为原创。

**limitations**：候选环境类型，不确定正式地图或固定主线

字段性质：`access`=original（M108游戏设计；M110整体采用，非原著事实）；`discovery`=original（M108游戏设计；M110整体采用，非原著事实）；`environment`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0271](../docs/literature/fanren/EVIDENCE.md#e-0271) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-16](../docs/literature/fanren/GAP_EVIDENCE.md#ne-16) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="river_settlement"></a>
### 河谷联居 · `river_settlement`

修订 `river_settlement@1` · 状态 `adopted` · 规则基线 `rules-m107`

河谷联居：普通生活与多种身体的协作

**environment**：拟由耕作者、运输者、诊疗者和修行者共同使用灌溉/防洪设施，泽鳍族可参与水下检修，木髓族可参与土水观察，但职业不由族属强定。每人有住所/日常供给、实际技能、正在进行的工作和具体牵挂，失修源于材料、人员或环境变化，不能为玩家进村固定触发灾难。

**supply**：拟由耕作者、运输者、诊疗者和修行者共同使用灌溉/防洪设施，泽鳍族可参与水下检修，木髓族可参与土水观察，但职业不由族属强定。每人有住所/日常供给、实际技能、正在进行的工作和具体牵挂，失修源于材料、人员或环境变化，不能为玩家进村固定触发灾难。

**discovery**：玩家可询问旧水路、检查现场、提出帮工/交易或不参与；能学会什么须有人会且愿教。共同出资只形成原约定的设施使用权，不自动买下全村，修好水路允许长期稳定受益。探索所得可以是可用通路、真实工艺或被纠正的误认，不必生成任务完成奖励。参照[NE-22/23](../docs/literature/fanren/GAP_EVIDENCE.md#ne-22)，具体共同体及族际劳动分工为原创。

**access**：玩家可询问旧水路、检查现场、提出帮工/交易或不参与；能学会什么须有人会且愿教。共同出资只形成原约定的设施使用权，不自动买下全村，修好水路允许长期稳定受益。探索所得可以是可用通路、真实工艺或被纠正的误认，不必生成任务完成奖励。参照[NE-22/23](../docs/literature/fanren/GAP_EVIDENCE.md#ne-22)，具体共同体及族际劳动分工为原创。

**limitations**：候选环境类型，不确定正式地图或固定主线

字段性质：`access`=original（M108游戏设计；M110整体采用，非原著事实）；`discovery`=original（M108游戏设计；M110整体采用，非原著事实）；`environment`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`supply`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-22](../docs/literature/fanren/GAP_EVIDENCE.md#ne-22) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

## care

<a id="intrusion_care"></a>
### 外来魔念辨认与处理 · `intrusion_care`

修订 `intrusion_care@1` · 状态 `adopted` · 规则基线 `rules-m107`

外来魔念与内在心境：先辨来源再处理

**symptoms**：可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。

**diagnosis**：可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。

**treatment**：可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。

**stop**：心境波动、修法改情感、记忆扰动与独立外魔分开，休整和心理支持可能帮助前者，不能凭安慰必然驱除后者。普通成功夺舍仍沿RC-14、局部控制沿MD-14/15、彻底死亡沿RC-17，本批不改。参照[NE-21/25](../docs/literature/fanren/GAP_EVIDENCE.md#ne-25)及[第十一卷2183章](../docs/literature/fanren/EVIDENCE.md#e-2183)，心劫不改写过去。

**limitations**：心境波动、修法改情感、记忆扰动与独立外魔分开，休整和心理支持可能帮助前者，不能凭安慰必然驱除后者。普通成功夺舍仍沿RC-14、局部控制沿MD-14/15、彻底死亡沿RC-17，本批不改。参照[NE-21/25](../docs/literature/fanren/GAP_EVIDENCE.md#ne-25)及[第十一卷2183章](../docs/literature/fanren/EVIDENCE.md#e-2183)，心劫不改写过去。

字段性质：`diagnosis`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`symptoms`=original（M108游戏设计；M110整体采用，非原著事实）；`treatment`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-2183](../docs/literature/fanren/EVIDENCE.md#e-2183) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-25](../docs/literature/fanren/GAP_EVIDENCE.md#ne-25) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-09](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-09) · [GW-25](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-25) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [GW-42](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-42) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="soul_care"></a>
### 神魂载体救护 · `soul_care`

修订 `soul_care@1` · 状态 `adopted` · 规则基线 `rules-m107`

神魂载体受损：保存可恢复主体状态

**symptoms**：先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。

**diagnosis**：先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。

**treatment**：先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。

**stop**：神魂干预需作用路径，不能借关心或心理支持直接补全结构。保住主体却未恢复行动也是真实结果；原主体已不可恢复时，另造相似者按新主体。参照[第566—567章](../docs/literature/fanren/EVIDENCE.md#e-0566)及[第十一卷2312、2321章](../docs/literature/fanren/EVIDENCE.md#e-2321)，阶段性恢复和稳固分别保留，不把半鬼/还魂个案变成全民复活。

**limitations**：神魂干预需作用路径，不能借关心或心理支持直接补全结构。保住主体却未恢复行动也是真实结果；原主体已不可恢复时，另造相似者按新主体。参照[第566—567章](../docs/literature/fanren/EVIDENCE.md#e-0566)及[第十一卷2312、2321章](../docs/literature/fanren/EVIDENCE.md#e-2321)，阶段性恢复和稳固分别保留，不把半鬼/还魂个案变成全民复活。

字段性质：`diagnosis`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`symptoms`=original（M108游戏设计；M110整体采用，非原著事实）；`treatment`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0566](../docs/literature/fanren/EVIDENCE.md#e-0566) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [E-2321](../docs/literature/fanren/EVIDENCE.md#e-2321) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-09](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-09) · [GW-25](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-25) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [GW-42](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-42) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="supply_fatigue"></a>
### 供给、疲劳与透支诊察 · `supply_fatigue`

修订 `supply_fatigue@1` · 状态 `adopted` · 规则基线 `rules-m107`

供给耗尽、疲劳与透支分别诊察

**symptoms**：先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。

**diagnosis**：先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。

**treatment**：先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。

**stop**：救助者须有识别办法、实际到达并取得接触条件；无法判断时可采取已知低风险护持或求医，不能保证都有可负担解法。参照[第1098章](../docs/literature/fanren/EVIDENCE.md#e-1098)和[NE-06](../docs/literature/fanren/GAP_EVIDENCE.md#ne-06)，不照搬恢复时长或统一烧精血代价。

**limitations**：救助者须有识别办法、实际到达并取得接触条件；无法判断时可采取已知低风险护持或求医，不能保证都有可负担解法。参照[第1098章](../docs/literature/fanren/EVIDENCE.md#e-1098)和[NE-06](../docs/literature/fanren/GAP_EVIDENCE.md#ne-06)，不照搬恢复时长或统一烧精血代价。

字段性质：`diagnosis`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`symptoms`=original（M108游戏设计；M110整体采用，非原著事实）；`treatment`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-1098](../docs/literature/fanren/EVIDENCE.md#e-1098) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

参照 [NE-06](../docs/literature/fanren/GAP_EVIDENCE.md#ne-06) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-09](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-09) · [GW-25](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-25) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [GW-42](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-42) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

<a id="tissue_care"></a>
### 肢体与承灵组织救治 · `tissue_care`

修订 `tissue_care@1` · 状态 `adopted` · 规则基线 `rules-m107`

肢体与承灵组织损伤：稳定、修复、适应

**symptoms**：肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。

**diagnosis**：肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。

**treatment**：肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。

**stop**：修复须真正形成相应组织与连接，功能恢复后仍可需重新适应，旧知识不自动消失。辅助药物按目标组织作用，灵具可代替一项行动功能，不必然治愈原伤。参照[第9章](../docs/literature/fanren/EVIDENCE.md#e-0009)、GW-07/25与BM-04；具体鳃/活髓医学为游戏原创，不能泛化为原著治疗体系。

**limitations**：修复须真正形成相应组织与连接，功能恢复后仍可需重新适应，旧知识不自动消失。辅助药物按目标组织作用，灵具可代替一项行动功能，不必然治愈原伤。参照[第9章](../docs/literature/fanren/EVIDENCE.md#e-0009)、GW-07/25与BM-04；具体鳃/活髓医学为游戏原创，不能泛化为原著治疗体系。

字段性质：`diagnosis`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`stop`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）；`symptoms`=original（M108游戏设计；M110整体采用，非原著事实）；`treatment`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0009](../docs/literature/fanren/EVIDENCE.md#e-0009) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-07](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07) · [GW-09](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-09) · [GW-25](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-25) · [GW-27](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27) · [GW-42](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-42) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-09](../docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09)

## activity

<a id="companion_cooperation"></a>
### 异族同伴与灵兽合作 · `companion_cooperation`

修订 `companion_cooperation@1` · 状态 `adopted` · 规则基线 `rules-m107`

异族同伴与灵兽合作：照料、训练和强制分开

**conditions**：拟同伴可共同采集、看护、研究、运输或守备，先看能沟通和真正会做什么。未具人物层自主的动物也有实际感知与学习，训练从它能理解的信号开始；有自主主体的兽类/器灵则可谈判、误解、拒绝或长期合作。共同相处与灵契记录不同事实，不用一条忠诚值替代全部关系。

**actions**：拟同伴可共同采集、看护、研究、运输或守备，先看能沟通和真正会做什么。未具人物层自主的动物也有实际感知与学习，训练从它能理解的信号开始；有自主主体的兽类/器灵则可谈判、误解、拒绝或长期合作。共同相处与灵契记录不同事实，不用一条忠诚值替代全部关系。

**outcomes**：捕捉、照料、伤害和解除约束各留下经历，成熟后需求或控制负担变化须重议安排。普通雇用不给读心/绝对服从；强制方法若真实成立按作用保留，解除不自动恢复信任。人物不因非人形而永远不可交涉，也不因已入队而变成玩家可随意分配的全部财产。参照[NE-02/09/12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02)，不普及噬金虫成本或银月自由条件。

**limitations**：捕捉、照料、伤害和解除约束各留下经历，成熟后需求或控制负担变化须重议安排。普通雇用不给读心/绝对服从；强制方法若真实成立按作用保留，解除不自动恢复信任。人物不因非人形而永远不可交涉，也不因已入队而变成玩家可随意分配的全部财产。参照[NE-02/09/12](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02)，不普及噬金虫成本或银月自由条件。

字段性质：`actions`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`outcomes`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [NE-02](../docs/literature/fanren/GAP_EVIDENCE.md#ne-02) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="occupancy_1"></a>
### 引灵与突破：动作占用 · `occupancy_1`

修订 `occupancy_1@1` · 状态 `adopted` · 规则基线 `rules-m107`

引灵与突破

**conditions**：初学需稳定姿态、观察自身警兆与主动校正；突破另占新结构形成所需部分

**actions**：护法警戒、设施平整外供；自稳后才能腾出已接替部分

**outcomes**：已炼化储备、未完成组织、残余药力与损伤

**limitations**：用于具体内容相容判断；不是键位或全医学仿真

字段性质：`actions`=original（M108具体活动设计，允许频繁迭代）；`conditions`=original（M108具体活动设计，允许频繁迭代）；`limitations`=original（M108具体活动设计，允许频繁迭代）；`name`=original（M108具体活动设计，允许频繁迭代）；`outcomes`=original（M108具体活动设计，允许频繁迭代）；`summary`=original（M108具体活动设计，允许频繁迭代）

规则联系：[NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="occupancy_2"></a>
### 火弹成形/投出：动作占用 · `occupancy_2`

修订 `occupancy_2@1` · 状态 `adopted` · 规则基线 `rules-m107`

火弹成形/投出

**conditions**：建立时需相应发力/操持与目标方向；持续引导另占本领

**actions**：已学预制结构可承接特定维持，不替人决定所有新目标

**outcomes**：在途作用、余热和点燃物，不因换操控消失

**limitations**：用于具体内容相容判断；不是键位或全医学仿真

字段性质：`actions`=original（M108具体活动设计，允许频繁迭代）；`conditions`=original（M108具体活动设计，允许频繁迭代）；`limitations`=original（M108具体活动设计，允许频繁迭代）；`name`=original（M108具体活动设计，允许频繁迭代）；`outcomes`=original（M108具体活动设计，允许频繁迭代）；`summary`=original（M108具体活动设计，允许频繁迭代）

规则联系：[NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="occupancy_3"></a>
### 御风陆行：动作占用 · `occupancy_3`

修订 `occupancy_3@1` · 状态 `adopted` · 规则基线 `rules-m107`

御风陆行

**conditions**：走跑姿态、落脚、平衡与维持供给

**actions**：已成自稳减少熟悉校正，不能代替实际观察地形

**outcomes**：当前速度、位置、失供后的支撑

**limitations**：用于具体内容相容判断；不是键位或全医学仿真

字段性质：`actions`=original（M108具体活动设计，允许频繁迭代）；`conditions`=original（M108具体活动设计，允许频繁迭代）；`limitations`=original（M108具体活动设计，允许频繁迭代）；`name`=original（M108具体活动设计，允许频繁迭代）；`outcomes`=original（M108具体活动设计，允许频繁迭代）；`summary`=original（M108具体活动设计，允许频繁迭代）

规则联系：[NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="occupancy_4"></a>
### 控物/御器：动作占用 · `occupancy_4`

修订 `occupancy_4@1` · 状态 `adopted` · 规则基线 `rules-m107`

控物/御器

**conditions**：对象联系、路径与精细调节；载人另占承重/防护

**actions**：场地固定或器物自稳可接替已定义持位，同伴可分管另一对象

**outcomes**：惯性、落点、器内余能与真实归属

**limitations**：用于具体内容相容判断；不是键位或全医学仿真

字段性质：`actions`=original（M108具体活动设计，允许频繁迭代）；`conditions`=original（M108具体活动设计，允许频繁迭代）；`limitations`=original（M108具体活动设计，允许频繁迭代）；`name`=original（M108具体活动设计，允许频繁迭代）；`outcomes`=original（M108具体活动设计，允许频繁迭代）；`summary`=original（M108具体活动设计，允许频繁迭代）

规则联系：[NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="occupancy_5"></a>
### 神识探察：动作占用 · `occupancy_5`

修订 `occupancy_5@1` · 状态 `adopted` · 规则基线 `rules-m107`

神识探察

**conditions**：注意与可到达的感应路径，精细观察可能影响同时控制

**actions**：他人报告可补信息，但仍需收到且保留来源

**outcomes**：旧样本与认识，不自动刷新成当前真相

**limitations**：用于具体内容相容判断；不是键位或全医学仿真

字段性质：`actions`=original（M108具体活动设计，允许频繁迭代）；`conditions`=original（M108具体活动设计，允许频繁迭代）；`limitations`=original（M108具体活动设计，允许频繁迭代）；`name`=original（M108具体活动设计，允许频繁迭代）；`outcomes`=original（M108具体活动设计，允许频繁迭代）；`summary`=original（M108具体活动设计，允许频繁迭代）

规则联系：[NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="occupancy_6"></a>
### 阵器/生产操作：动作占用 · `occupancy_6`

修订 `occupancy_6@1` · 状态 `adopted` · 规则基线 `rules-m107`

阵器/生产操作

**conditions**：身体可到达的器件、工具或炉位，现场调整占实际工作位置

**actions**：独立帮工或可靠结构接手明确步骤，需要许可与工具

**outcomes**：半成品、布局、热态、污染与已付材料

**limitations**：用于具体内容相容判断；不是键位或全医学仿真

字段性质：`actions`=original（M108具体活动设计，允许频繁迭代）；`conditions`=original（M108具体活动设计，允许频繁迭代）；`limitations`=original（M108具体活动设计，允许频繁迭代）；`name`=original（M108具体活动设计，允许频繁迭代）；`outcomes`=original（M108具体活动设计，允许频繁迭代）；`summary`=original（M108具体活动设计，允许频繁迭代）

规则联系：[NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="occupancy_7"></a>
### 形体重塑/合修：动作占用 · `occupancy_7`

修订 `occupancy_7@1` · 状态 `adopted` · 规则基线 `rules-m107`

形体重塑/合修

**conditions**：相关身体结构、共同接续与各自操持

**actions**：能力合适者提供外部稳定，不能凭同意替人完成全部内在工作

**outcomes**：已改变部分、各自剩余结构与未收束联系

**limitations**：用于具体内容相容判断；不是键位或全医学仿真

字段性质：`actions`=original（M108具体活动设计，允许频繁迭代）；`conditions`=original（M108具体活动设计，允许频繁迭代）；`limitations`=original（M108具体活动设计，允许频繁迭代）；`name`=original（M108具体活动设计，允许频繁迭代）；`outcomes`=original（M108具体活动设计，允许频繁迭代）；`summary`=original（M108具体活动设计，允许频繁迭代）

规则联系：[NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="public_protection"></a>
### 公共庇护与传授 · `public_protection`

修订 `public_protection@1` · 状态 `adopted` · 规则基线 `rules-m107`

高阶洞府与公共庇护：从个人成长到历史改变

**conditions**：拟高阶人物能提供某种真实守护、工艺或教学，换取场地、材料、清静或制度参与；其关切可为亲友、研究、安居或权力，不固定全部争天下。起始安排须交代资源由谁取得、传承怎样分布、谁实际执行及哪些历史矛盾仍存，不用“强者都不关心”补世界空白。

**actions**：提供具体庇护/传授并协商场地、材料、清静或制度参与

**outcomes**：庇护者长期安居、退让、死亡或公开技艺都会改变供应与议价，但结果经真实消息、组织调整和财产权利形成；不保证某次闭关必改朝换代。成熟工艺降低稀缺后，允许供给改善、旧生意转型和玩家转向传授/创造/交往，不后台回收丰裕。参照[第641、673章](../docs/literature/fanren/EVIDENCE.md#e-0673)，未来威慑年限仍是人物预测；本条不能证明长期经济稳定。

**limitations**：不保证统治期限或经济稳定，不后台回收丰裕

字段性质：`actions`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`outcomes`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0673](../docs/literature/fanren/EVIDENCE.md#e-0673) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

<a id="travel_plan"></a>
### 同行与运输计划 · `travel_plan`

修订 `travel_plan@1` · 状态 `adopted` · 规则基线 `rules-m107`

渡市与同行：散修交换、证据和真实运输

**conditions**：目的地、运力、照料、费用、风险和真实同意

**actions**：协商分担，途中变化按原授权或重新商议

**outcomes**：按实际运输、消息和履约承接变化

**limitations**：迟到消息不改期限；库存和机会不为计划冻结

字段性质：`actions`=original（M108游戏设计；M110整体采用，非原著事实）；`conditions`=original（M108游戏设计；M110整体采用，非原著事实）；`limitations`=original（M108游戏设计；M110整体采用，非原著事实）；`name`=original（M108游戏设计；M110整体采用，非原著事实）；`outcomes`=original（M108游戏设计；M110整体采用，非原著事实）；`summary`=original（M108游戏设计；M110整体采用，非原著事实）

参照 [E-0130](../docs/literature/fanren/EVIDENCE.md#e-0130) · main_novel · reference · 字段 `*`。性质与证据限制见研究原页。

规则联系：[GW-08](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08) · [GW-14](../docs/design/world/WORLD_FOUNDATIONS.md#gw-14) · [GW-15](../docs/design/world/WORLD_CYCLES.md#gw-15) · [GW-18](../docs/design/world/WORLD_CYCLES.md#gw-18) · [GW-22](../docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22) · [GW-31](../docs/design/world/WORLD_FOUNDATIONS.md#gw-31) · [GW-32](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32) · [GW-33](../docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33) · [GW-37](../docs/design/world/WORLD_CYCLES.md#gw-37) · [GW-38](../docs/design/world/WORLD_CYCLES.md#gw-38) · [NS-01](../docs/design/systems/CORE_LOOP.md#ns-01) · [NS-05](../docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05) · [NS-06](../docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06) · [NS-07](../docs/design/systems/NPC_AND_SOCIETY.md#ns-07) · [NS-08](../docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08) · [NS-10](../docs/design/systems/SYSTEM_CONTRACTS.md#ns-10)

## creation_option

<a id="ankle_history"></a>
### 曾有踝部旧伤 · `ankle_history`

修订 `ankle_history@1` · 状态 `adopted` · 规则基线 `rules-m107`

创建选项的实际得失

**benefits**：对某些落脚/攀附有实际限制，能通过姿态、装备或照料改变部分困难

**limitations**：不能再按同源“不擅跑/易失衡”重复返利，不保证伤永不治愈以维持预算平衡

**source**：M108配套创建选择；资质参考与人格框架分别理解

字段性质：`benefits`=original（已采用的游戏创建内容，非小说创建机制）；`limitations`=original（已采用的游戏创建内容，非小说创建机制）；`name`=original（已采用的游戏创建内容，非小说创建机制）；`source`=original（已采用的游戏创建内容，非小说创建机制）；`summary`=original（已采用的游戏创建内容，非小说创建机制）

规则联系：[NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="checking_habit"></a>
### 熟悉后偏向先核对步骤 · `checking_habit`

修订 `checking_habit@1` · 状态 `adopted` · 规则基线 `rules-m107`

创建选项的实际得失

**benefits**：NPC更可能使用已熟清单和求证，来源于具体习惯/经历

**limitations**：紧迫、价值和认识可改变取舍；不强制玩家确认全部步骤，不直接附成功率加成

**source**：M108配套创建选择；资质参考与人格框架分别理解

字段性质：`benefits`=original（已采用的游戏创建内容，非小说创建机制）；`limitations`=original（已采用的游戏创建内容，非小说创建机制）；`name`=original（已采用的游戏创建内容，非小说创建机制）；`source`=original（已采用的游戏创建内容，非小说创建机制）；`summary`=original（已采用的游戏创建内容，非小说创建机制）

规则联系：[NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="low_detection"></a>
### 常见检测低显应 · `low_detection`

修订 `low_detection@1` · 状态 `adopted` · 规则基线 `rules-m107`

创建选项的实际得失

**benefits**：只确认该检测下反应微弱，初始不能宣称已具常规内修条件

**limitations**：自愿选这种限制须公开已知取舍；没有保底隐藏神体，其他道路要实际找方法

**source**：M108配套创建选择；资质参考与人格框架分别理解

字段性质：`benefits`=original（已采用的游戏创建内容，非小说创建机制）；`limitations`=original（已采用的游戏创建内容，非小说创建机制）；`name`=original（已采用的游戏创建内容，非小说创建机制）；`source`=original（已采用的游戏创建内容，非小说创建机制）；`summary`=original（已采用的游戏创建内容，非小说创建机制）

规则联系：[NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="material_training"></a>
### 学过药材分拣或器具保养 · `material_training`

修订 `material_training@1` · 状态 `adopted` · 规则基线 `rules-m107`

创建选项的实际得失

**benefits**：经历中有材料、工具和教习，起点能熟练做相应普通工作

**limitations**：占真实学习时间，不连带精通炼丹/阵法；可再进修，也可能判断陌生物错误

**source**：M108配套创建选择；资质参考与人格框架分别理解

字段性质：`benefits`=original（已采用的游戏创建内容，非小说创建机制）；`limitations`=original（已采用的游戏创建内容，非小说创建机制）；`name`=original（已采用的游戏创建内容，非小说创建机制）；`source`=original（已采用的游戏创建内容，非小说创建机制）；`summary`=original（已采用的游戏创建内容，非小说创建机制）

规则联系：[NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="rock_receptivity"></a>
### 岩性承接组织较稳 · `rock_receptivity`

修订 `rock_receptivity@1` · 状态 `adopted` · 规则基线 `rules-m107`

创建选项的实际得失

**benefits**：在相容方法下较容易承受持续负荷，有利于对应身体训练

**limitations**：不自动有大储备/精细操持；跨源修炼仍需适配，不给全系减伤

**source**：M108配套创建选择；资质参考与人格框架分别理解

字段性质：`benefits`=original（已采用的游戏创建内容，非小说创建机制）；`limitations`=original（已采用的游戏创建内容，非小说创建机制）；`name`=original（已采用的游戏创建内容，非小说创建机制）；`source`=original（已采用的游戏创建内容，非小说创建机制）；`summary`=original（已采用的游戏创建内容，非小说创建机制）

规则联系：[NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="wood_sensitivity"></a>
### 草木性来源较易感应 · `wood_sensitivity`

修订 `wood_sensitivity@1` · 状态 `adopted` · 规则基线 `rules-m107`

创建选项的实际得失

**benefits**：对本地一类植物相关灵气变化较容易察觉，适合先学习相容引纳

**limitations**：不提高全部灵根/悟性；承接与控制另有条件，换地域可缺对应来源

**source**：M108配套创建选择；资质参考与人格框架分别理解

字段性质：`benefits`=original（已采用的游戏创建内容，非小说创建机制）；`limitations`=original（已采用的游戏创建内容，非小说创建机制）；`name`=original（已采用的游戏创建内容，非小说创建机制）；`source`=original（已采用的游戏创建内容，非小说创建机制）；`summary`=original（已采用的游戏创建内容，非小说创建机制）

规则联系：[NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

<a id="workshop_duty"></a>
### 承担共有工坊值守 · `workshop_duty`

修订 `workshop_duty@1` · 状态 `adopted` · 规则基线 `rules-m107`

创建选项的实际得失

**benefits**：以明确时段的实际工作换取住所/工具使用，增加熟人和学习接触

**limitations**：工具属共有，出行须交接或承担真实后果；既非免费资产，也不强制本人终身留下

**source**：M108配套创建选择；资质参考与人格框架分别理解

字段性质：`benefits`=original（已采用的游戏创建内容，非小说创建机制）；`limitations`=original（已采用的游戏创建内容，非小说创建机制）；`name`=original（已采用的游戏创建内容，非小说创建机制）；`source`=original（已采用的游戏创建内容，非小说创建机制）；`summary`=original（已采用的游戏创建内容，非小说创建机制）

规则联系：[NS-02](../docs/design/systems/CHARACTER_CREATION.md#ns-02) · [NS-03](../docs/design/systems/CHARACTER_MODEL.md#ns-03)

## 迁移来源与旧编号

43项CN与创建/占用两组配套内容的去向如下。完整M108原稿逐字保存在 `source_document`，用 `source m108` 查看；旧稿当时待审的历史保持，采用事件另外登记在M110。

[固定版本原稿](https://github.com/fyc1996/physics_cultivation/blob/80e1869a2f69fdbb39e6cabf900132d91fa9da43/docs/design/CONTENT_DESIGN.md) · SHA-256 `a8588c035135bd2e120d08101433c5dbe5bf8796a9cc8856289062386fe92fe2`

<a id="aux-creation"></a>
### AUX-CREATION · AUX-CREATION

[ankle_history](#ankle_history) · [checking_habit](#checking_habit) · [low_detection](#low_detection) · [material_training](#material_training) · [rock_receptivity](#rock_receptivity) · [wood_sensitivity](#wood_sensitivity) · [workshop_duty](#workshop_duty)

<a id="aux-occupancy"></a>
### AUX-OCCUPANCY · AUX-OCCUPANCY

[occupancy_1](#occupancy_1) · [occupancy_2](#occupancy_2) · [occupancy_3](#occupancy_3) · [occupancy_4](#occupancy_4) · [occupancy_5](#occupancy_5) · [occupancy_6](#occupancy_6) · [occupancy_7](#occupancy_7)

<a id="cn-h01"></a>
### CN-H01 · 供给耗尽、疲劳与透支分别诊察

[supply_fatigue](#supply_fatigue)

<a id="cn-h02"></a>
### CN-H02 · 肢体与承灵组织损伤：稳定、修复、适应

[tissue_care](#tissue_care)

<a id="cn-h03"></a>
### CN-H03 · 神魂载体受损：保存可恢复主体状态

[soul_care](#soul_care)

<a id="cn-h04"></a>
### CN-H04 · 外来魔念与内在心境：先辨来源再处理

[intrusion_care](#intrusion_care)

<a id="cn-l01"></a>
### CN-L01 · 人族：山乡与坊市的两种背景

[human](#human) · [market_background](#market_background) · [mountain_background](#mountain_background)

<a id="cn-l02"></a>
### CN-L02 · 青鳞蜥族：岩谷行走的血肉生命

[qinglin_lizard](#qinglin_lizard)

<a id="cn-l03"></a>
### CN-L03 · 泽鳍族：有肢水栖生命

[marsh_fin](#marsh_fin)

<a id="cn-l04"></a>
### CN-L04 · 移根木髓族：能缓慢迁移的植生生命

[rootwood](#rootwood)

<a id="cn-l05"></a>
### CN-L05 · 灯芯寄身族：器物承托的新生主体

[lamp_spirit](#lamp_spirit)

<a id="cn-m01"></a>
### CN-M01 · 养元引灵法：从辨认相容来源到稳定收纳

[spirit_gathering](#spirit_gathering)

<a id="cn-m02"></a>
### CN-M02 · 石衣锻体法：外供与身体负荷共同训练

[stone_body](#stone_body)

<a id="cn-m03"></a>
### CN-M03 · 火弹术：成形、投出与余火分开

[fireball](#fireball)

<a id="cn-m04"></a>
### CN-M04 · 御风诀：对自身建立陆行辅助

[wind_step](#wind_step)

<a id="cn-m05"></a>
### CN-M05 · 控物与御器：对象联系先于远处执行

[object_control](#object_control)

<a id="cn-m06"></a>
### CN-M06 · 敛神探察法：主动取样和收敛各有代价

[spirit_sensing](#spirit_sensing)

<a id="cn-m07"></a>
### CN-M07 · 双锚护阵：有限场地的持续遮挡

[dual_anchor](#dual_anchor)

<a id="cn-m08"></a>
### CN-M08 · 定形化形法：逐部分重塑并保持维持

[shape_change](#shape_change)

<a id="cn-m09"></a>
### CN-M09 · 炼血适形法：材料适配与稳定激发分别完成

[blood_adaptation](#blood_adaptation)

<a id="cn-m10"></a>
### CN-M10 · 同息合修法：协作工作与授权保持分明

[shared_breath](#shared_breath)

<a id="cn-p01"></a>
### CN-P01 · 药园：青芽草的采种、养护与检验

[greenbud](#greenbud) · [herb_garden](#herb_garden)

<a id="cn-p02"></a>
### CN-P02 · 养脉散与稳基丹：日常调养和突破辅助分工

[compatible_medium](#compatible_medium) · [pill_wenji](#pill_wenji) · [pill_yangmai](#pill_yangmai) · [recipe_wenji](#recipe_wenji) · [recipe_yangmai](#recipe_yangmai)

<a id="cn-p03"></a>
### CN-P03 · 封术符与符宝：储存、激发和实际损耗

[conducting_ink](#conducting_ink) · [fiber_substrate](#fiber_substrate) · [recipe_spell_talisman](#recipe_spell_talisman) · [recipe_treasure_talisman](#recipe_treasure_talisman) · [spell_talisman](#spell_talisman) · [treasure_talisman](#treasure_talisman)

<a id="cn-p04"></a>
### CN-P04 · 导灵短剑与本命器物：器身、供给和联系分别养成

[natal_item](#natal_item) · [powered_sword](#powered_sword) · [recipe_sword](#recipe_sword) · [spirit_sword](#spirit_sword)

<a id="cn-p05"></a>
### CN-P05 · 阵器与搬运傀儡：固定控制和现场判断的区别

[anchor_device](#anchor_device) · [hauling_puppet](#hauling_puppet) · [recipe_anchor](#recipe_anchor) · [recipe_puppet](#recipe_puppet)

<a id="cn-p06"></a>
### CN-P06 · 洞府、虫室与协作工坊：一处住所的不同条件

[breeding](#breeding) · [insect_room](#insect_room) · [residence](#residence) · [workshop](#workshop)

<a id="cn-r01"></a>
### CN-R01 · 未入道：日常本领已有，修行结构尚未形成

[mortal](#mortal)

<a id="cn-r02"></a>
### CN-R02 · 炼气：取得并学会使用自身炼化的力量

[inner_path](#inner_path) · [qi_refining](#qi_refining)

<a id="cn-r03"></a>
### CN-R03 · 筑基：形成能稳定承接的内在循环

[foundation](#foundation)

<a id="cn-r04"></a>
### CN-R04 · 结丹：形成更集中而可长期维持的力量核心

[core_formation](#core_formation)

<a id="cn-r05"></a>
### CN-R05 · 元婴：建立可承托自身部分活动的内在灵体

[nascent_spirit](#nascent_spirit)

<a id="cn-r06"></a>
### CN-R06 · 化神：神魂组织与外界灵气形成稳定协同

[spirit_transformation](#spirit_transformation)

<a id="cn-r07"></a>
### CN-R07 · 炼虚：把内外供给与多处作用组织为可维持整体

[void_refining](#void_refining)

<a id="cn-r08"></a>
### CN-R08 · 合体：身体、灵体与外部运转能协调承受变化

[integration](#integration)

<a id="cn-r09"></a>
### CN-R09 · 大乘：成熟重构自身并承担更大范围的持续作用

[great_completion](#great_completion)

<a id="cn-r10"></a>
### CN-R10 · 炼体道路：从已有身体训练到承灵重塑

[body_path](#body_path)

<a id="cn-r11"></a>
### CN-R11 · 植生与器物道路：按自己的载体建立对应变化

[artifact_path](#artifact_path) · [plant_path](#plant_path)

<a id="cn-r12"></a>
### CN-R12 · 外物精修与飞升：能力来源和地域事件分别承接

[ascension](#ascension) · [external_path](#external_path)

<a id="cn-s01"></a>
### CN-S01 · 河谷联居：普通生活与多种身体的协作

[river_settlement](#river_settlement) · [waterworks](#waterworks)

<a id="cn-s02"></a>
### CN-S02 · 渡市与同行：散修交换、证据和真实运输

[ferry_market](#ferry_market) · [travel_plan](#travel_plan)

<a id="cn-s03"></a>
### CN-S03 · 山门传承团：授法、资源、职责与退出

[lineage_sect](#lineage_sect)

<a id="cn-s04"></a>
### CN-S04 · 异族同伴与灵兽合作：照料、训练和强制分开

[companion_cooperation](#companion_cooperation)

<a id="cn-s05"></a>
### CN-S05 · 高阶洞府与公共庇护：从个人成长到历史改变

[high_sanctuary](#high_sanctuary) · [public_protection](#public_protection)

<a id="cn-s06"></a>
### CN-S06 · 禁地与跨界通路：认识、时机、约定和适应

[restricted_gate](#restricted_gate)
