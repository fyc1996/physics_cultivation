# v6.5 特征语义与数值口径

[逐槽清单](contracts/feature_manifest.json)中的每槽给出序号、英文名、来源、编码及缺失模式。本文补充各组输入的计算与更新时机。下述时钟是模拟时间。原始事实以人物收到的观察为准，候选结果是当时的估计，任何现场结算在下一次完成观察后才可更新本人经历。

## 单位及编码

用 `clip01(x)=min(1,max(0,x))`，`clipSigned(x)=min(1,max(-1,x))`。有效域之外的入参由编码器拒绝。表中裁剪用于定义上游聚合或量纲映射。在输入契约上，布尔与数值严格分开。原始整数允许 JSON 中数学值为整数的数值，布尔、非整数和字符串均无效。NaN、±Inf、未登记来源／字段、多个活动 one-hot 值和必需字段缺失均拒绝。可选字段省略代表不适用，显式 null 代表未知，两者填 0 并由掩码区分。必填槽的 `raw_default` 供构造校验样例，编码时不替调用方补字段。

| 变换 | 公式 |
| --- | --- |
| `center_100` | 人格点数 x 为 0–100 整数，输出 `(x−50)/50`，范围 −1–1 |
| `value_share` | 十项完整原始整数 v 各为 0–100。总和大于零时 `vᵢ / Σv`，总和为零时每项恰为 0.1。缺一项即拒绝 |
| `identity` | 合法有界数直接保留，比例、概率为 0–1，有符号分量为 −1–1 |
| `boolean` | false→0，true→1。类别用 one-hot 表达 |
| `scale_clip` | 对合法非负 x 和正尺度 s 输出 `min(x,s)/s`。保留作线性基线，可表达明确预算饱和 |
| `log_saturate` | 对合法非负整数 x 和正尺度 s，令 `z=ln(1+x/s)`，输出 `z/(1+z)`。零仍为零。宽范围原始整数上限为 2⁶³−1，超过即拒绝 |
| `relative_ratio` | 输入 r 为已知比率，`r/(1+r)`。例如报价与参考价相同时输出 0.5，低／高于参考价分别低／高于 0.5。缺少正的参考价时不计算虚构比率 |

寿元、灵石、行动时间、承诺剩余期限、经验次数改为对数压缩。能定义同量纲分母的预算采用相对比例，例如当前灵力／自身最大灵力、预留时间／本人可用时间和报价／个人已知参考价。下面为人工构造的跨度样本，指标是不同原始值在 float32 量化后仍有多少个不同编码。现阶段没有世界样本分布可用于估计实际碰撞率。

| 字段 | 原始样本 | 旧线性不同值 | 新不同值 | 新尺度 s |
| --- | --- | ---: | ---: | --- |
| 剩余寿元 | 100、1,000、10,000 年 | 1／3 | 3／3 | 10 年 |
| 灵石 | 100、1,000、100,000,000 | 1／3 | 3／3 | 100 灵石 |
| 行动时间 | 1、3、30 日 | 1／3 | 3／3 | 3,600 模拟秒 |
| 承诺期限 | 1、30、365 日 | 1／3 | 3／3 | 86,400 模拟秒 |
| 经验次数 | 16、100、100,000 | 1／3 | 3／3 | 4 次 |

## 人物状态

以下默认规则适用于对应槽。分母为可见的正量才计算比例。没有记录属于不适用，记录存在而分子或必要参考量未知属于未知。已知空集合的数量是 0。对空集合的平均值和比例是未知。更新在观察所属事件时发生，派生槽于下次构造观察时重算。

| 组与槽 | 计算、方向和输入 | 更新触发 |
| --- | --- | --- |
| `personality.*`、`values.*` | 逐槽采用本人自有记录。人格正值代表更强特质，价值数值为个人总权重份额 | 建档或本人特质获准更新 |
| 道义 `autonomy_*` | informed_consent、mutual_choice、refusal_respect 为本人对知情同意、双方自主和尊重拒绝的偏好强度，越高越重视 | 本人道义更新 |
| 道义 `cost_bearing_*` | own_cost、cost_sharing、compensation 分别是本人承担、分担、补偿的偏好强度，越高越倾向该方式 | 本人道义更新 |
| 道义 `means_*` | deception_aversion、coercion_aversion、shifting_harm_aversion 分别为规避欺骗、强制、转嫁伤害的强度 | 本人道义更新 |
| 道义 `duty_*` | close_others、organization、strangers 分别为对亲近者、组织、陌生人的责任权重 | 本人道义更新 |
| 道义 `accountability_*` | contract、priority_of_rules、remedy 为契约、规则优先与寻求补救的偏好强度 | 本人道义更新 |
| `realm_*`、`bottleneck` | 本人公开给自己的境界映射到 foundation／formation／advanced，确定时恰一真。瓶颈按本人已确认状态映射布尔 | 境界、瓶颈认知改变 |
| `cultivation_progress`、`meridian_readiness`、`wound_fraction` | 当前境界内累计有效进展／该境界目标，已就绪经脉／当前需就绪经脉，已知伤势严重度／自身伤势量表上限。越高分别代表进展、准备、伤势增加 | 修炼、诊疗或新认知 |
| `energy_fraction`、`free_inventory_fraction` | 可用灵力／本人容量。空余库存容量／本人总容量 | 消耗、恢复、库存变化 |
| `owned_material_fraction`、`reserved_material_fraction` | 当前目标可用的材料份额／该目标材料需求。本人已预留的同类可计量数量／可拥有总量。多物品按各项需求份额取算术平均 | 目标、来源或预留更改 |
| `spirit_stone_reserve_fraction`、`spirit_stones`、`free_material_kinds` | 托管／本人计入托管的灵石总额，灵石总额，正可用量的材料种类数 | 收支、预留或库存变化 |
| `lifespan_remaining_s`、`available_time_s` | 本人已知估计剩余寿元与当前计划窗内可支配时间，单位模拟秒 | 时钟或本人寿元／计划变化 |
| `goalN.*` 与 `goalN_kind.*` | `present` 表示该位置有目标。priority=activation×importance×(1+urgency)/2，progress=已得进展÷所需进展，attainability=本人估计达成概率，含截止时间时 urgency=`1−clip01(max(0,deadline−now)/urgency_horizon)`。reservation_fraction=`clip01(reserved/max(1,可用秒))`。默认紧迫尺度一日。显式 null 截止时间表示未知，省略表示无期限。类型为该记录的 one-hot | 目标状态、证据、时钟、预约改变 |
| `emotion.*` | 8 个本人情绪强度的原始值。0 为已知无此情绪，1 为该情绪量表上限。更新和衰减由后续心智规则处理 | 可观察刺激或模拟时钟推进 |

### 经验摘要

统计窗口为截至本人观察时点的自身相关经历。原始行按观察时间排序，等时按事件引用。上下文相似度为已知可比较的地点、行动族、参与方式三项中相同项的比例。无可比较项时该样本相似度未知。取最近 64 个有观察时间的对应样本。正式世界如何确定上下文归属仍由后续实现。成功、失败和本人拒绝按已观察的最终类别计数。待定、截尾和未知结局不当作成功或失败。置信度均值、风险和结果均值仅使用该字段已知的样本。

| 槽 | 原始语义 |
| --- | --- |
| `success_rate`、`failure_rate`、`own_rejection_rate` | 各类已观察次数／三类已观察次数总和。高值表示对应事件比例升高 |
| `mean_progress_delta`、`mean_loss` | 已记录的目标进展差值均值（−1–1），已记录净资源损失占可用预算的比例均值（0–1） |
| `recency_similarity`、`context_match` | 近期相似度为 `mean(similarity × exp(-(now−observed_at)/30日))`，上下文匹配是这些已知 similarity 的不加权均值 |
| `reliable_source_fraction`、`observed_confidence` | 可靠来源占有来源判断样本比例，可靠定义为本人来源可靠度≥0.8。观测置信度为有置信度样本的置信度均值 |
| `cooperation_completion`、`trade_completion`、`research_completion` | 各领域的已知成功数／该领域已知成功或失败数，仅本人可观察的结果纳入 |
| `trial_count`、`success_count`、`failure_count`、`distinct_peer_count` | 窗口内已观察成功、失败或本人拒绝的总次数，两项各自次数，以及这些记录中不同已知对象数 |

经验事件只有到达本人观察时才纳入。计划失败可改变记录的真实结果类型，公开传闻和未结算事务保持原有可用性状态。

### 承诺与当前局势

待结集合为本人参与且处于 offered、negotiating、confirmed、executing 的事务。更新触发为关系到本人的事务、本人获知的规则或时间推进。

| 槽 | 原始语义 |
| --- | --- |
| `open_count`、`executing_count`、`negotiation_count` | 待结集合大小、执行中数、处于提出或议价数 |
| `nearest_due_s`、`time_reserved_s` | 最早已知期限减当前秒数并下限截为 0，待结事务为自己预留时间之和（有重复时间段时取并集） |
| `reserved_resource_fraction`、`penalty_fraction` | 当前待结所占自身资源份额／同类总量，适用的已知违约损失／本人可用预算。跨资源时按本人计划中各类权重取平均。没有可用权重时未知 |
| `known_default_risk`、`time_pressure`、`own_share` | 待结事务中已知违约风险的最大值。`1−clip01(nearest_due_s/86400)`。当前被评估承诺的个人份额，有多个候选事务时取最早已知期限，再取稳定事务引用 |
| `has_pending_response`、`has_conflict` | 是否有已知待本人回复的事务，是否发现自己的时间或资源预约冲突 |
| `strategic_level/plan_level/action_level`、`proactive/response` | 当前决策级别和主动／回应上下文，均恰一真 |
| `in_transit`、`in_danger` | 本人是否存在未完成旅行，或本人已观察到的危险 |
| `has_relationship`、`has_knowledge`、`has_experience` | 本人可用的对应记录集合是否非空 |
| `has_available_goal`、`has_active_transaction` | 是否存在至少一个自身活跃且前置可满足的目标。是否存在至少一笔本人待结事务 |

## 候选动作

候选绑定时采集以下属性。改变对象、条款、规则或已知证据时重新绑定。固定 ID 与公开参数由候选协议保存。各估计只用当时的个人见闻和提出的条款。

| 组／槽 | 计算、方向和缺失 |
| --- | --- |
| `action.<family>`、`subtype.*`、`conduct.*` | 行为族和子类型是已登记 one-hot。手段位读取已登记的意图标签。第三方损害使用具体候选的 `cost.transferred_harm>0`，并继承该槽的适用和已知掩码 |
| `action.is_reply`、`is_revised_terms`、`starts_transaction`、`continues_commitment` | 依次判断存在须回应的在途提议、条款与该报价有差异、动作发起新事务、动作推进本人已确认承诺。由原始动作绑定决定 |
| `terms.relative_price` | 报价单位价／本人已知的同类、同成色参考单位价，再使用比率编码 |
| `duration_s`、`due_in_s` | 申请的占用时间。本人已知期限减观察时点并下限截零，都是模拟秒 |
| `escrow_fraction`、`compensation_fraction`、`cancellation_cost_fraction` | 押金、补偿以及取消成本各自以本人相应可用资源预算为分母 |
| `quantity_fraction`、`target_distance_fraction` | 请求量／本人该次所需量。本人知道的路径距离／本次可行动距离预算 |
| `goal_relevance`、`own_share`、`security_fraction` | 候选所对齐活跃目标的最大非负预期进展。条款中本人的分成／可分配总额。有权确认的担保价值／违约暴露额 |
| `resource_quality`、`availability_confidence` | 本人已知品相在该物品类别量表中的相对位置。本人估计交付对象有货的概率。资源未知时分别保持未知 |
| `terms.has_partner`、`has_resource`、`requires_confirmation` | 绑定是否有对方、标的资源、双方确认要求。无该属性可不提供 |
| `evidence.trust`、`affinity`、`respect`、`favor`、`obligation`、`hostility` | 从本人对指定对象的有向记录逐值取出，范围 −1–1。正值分别表示更信任／亲近／尊敬、更偏向该对象、更感到欠对方义务、更敌视 |
| `evidence.confidence`、`independently_confirmed`、`source_direct` | 对所用信念的已知置信度均值。是否有独立来源确认。主要依据是否亲历或直接收到。无依据不造证据 |
| `evidence.public_rule_known`、`anticipated_sanction` | 是否观察到适用于候选的公开规则。预期处罚损失／本人可用风险预算 |
| `evidence.evidence_recency`、`known_claim_count`、`observation_count` | 最近依据新鲜度 `exp(-(now−learned_at)/30日)`，涉候选的不同已知主张数、可追溯观察事件数 |
| `evidence.has_contradiction`、`identity_verified` | 存在可比较且已知的相反证据，及目标身份已被本人核实 |
| `estimate.*`、`estimate_known.*`、`forecast_confidence.*` | 六项估计依次以概率、条件概率、归一化进展差、损失份额、模拟秒、概率表示。估计是否已知和采纳预测的置信度依据 [契约](CONTRACTS.md) 计算 |
| `value_impact.*` | 10 项效应分别为对该价值的预期影响 `Σ(probability_of_outcome × signed_value_effect)`，效果量为 −1–1。使用本人预测分布。方向为价值满足增加 |
| `method_impact.*` | 每组对应 3 项原始方式系数的算术平均。越高代表方式与该组方向同向。Utility 使用完整 15 项系数 |
| `goal_impact.goal1…4` | 候选预期该目标进展减目前进展，按目标所需总进展归一化并裁剪到 −1–1。空目标位置不适用 |
| `goal_impact.relationship` | 预期目标关系亲和度增量，按该关系量表宽度归一化至 −1–1 |
| `cost.resources`、`time`、`risk` | 预期耗用／本人可用预算、预计占用秒／本人可用行动窗、`clip01(期望已知损失比例 + 风险厌恶×灾难概率)`。数值越高代价越大 |
| `cost.moral_burden`、`transferred_harm` | 本人对已知残余原则冲突的严重度。估计转嫁第三人的损害／该情境严重损害参考尺度，分别裁剪至 0–1 |
| `cost.switching`、`repeated_attempt`、`inertia` | 改换既有路线需重做的投入／本人可用预算。冷却窗内同目标、对象、条款的失败次数／配置重试预算。当前已承诺路线的未结责任权重。均裁剪至 0–1，inertia 为保留路线的正向惯性 |
| `mask.has_counterparty` | 候选已知明确有对方时为 1 |
| 其余 7 个 `mask.has_*` | 对应条款、关系、证据、估计、价值、目标或代价组中至少有一项已知时为 1，已知零值也计入 |

行为族下全部已登记子类型和各自可用预测头由 [逐槽清单](contracts/feature_manifest.json) 唯一枚举。上表的归因量表、时间窗和风险分母是契约口径。只有获得可观察事实或明确配置分母时才填数，完整世界生成这些输入的适配器留在 P1。
