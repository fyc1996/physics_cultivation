# 专用策略网络首版接口与语义审计

版本：0.2 · 2026-11-01。性质：【工程约定／游戏取舍】；不是原著事实。依据[实施计划Task1](../../development/plans/training/2026-11-01-npc-policy-training.md)、[共用契约](../../product/systems/COMMON_CONTRACTS.md)、[个人目标](../../product/systems/PERSONAL_GOALS.md)。实现见[contracts.py](../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/contracts.py)，评价边界见[独立验收](../validation/protocols/NPC_POLICY_EVALUATION.md)。已实现个人白名单编码、真实轨迹、GPU训练、ONNX/C++及DirectML回接。首版事实与限制以[运行报告](../validation/sp1/NPC_POLICY_REPORT.md)为准；完整游戏能力不由当前15种策略替代。

## 1. 数据边界与版本

世界执行数据W负责资产、占用、事件及实际后果；个人K保存本人观察、获知的声明和推测；本协议是从K投影出的只读请求。表现文字、世界调试状态、规则比较器分数不进入数值网络。稳定人物/报价/事件/目标ID用于找对象、关联责任和执行，不能按数值大小输入网络。

| 对象 | 首版版本 | 责任 |
|---|---|---|
| DecisionRequest / DecisionResult | `npc-policy-request/0.1` / `npc-policy-result/0.1` | 请求／人物／K绑定、候选和真实后端来源 |
| 个人事实 | `npc-policy-knowledge/0.1` | 事实值与未知、声明、估计、冲突和过时分开 |
| 候选语义 | `npc-policy-actions/0.1` | 下表15种当前策略及明确授权步骤；不是全部产品行动空间 |
| PolicyManifest | `npc-policy-manifest/0.1` | 支持能力、规则/内容绑定、特征/权重绑定 |
| 实验配置 | `npc-policy-experiment/0.1` | 世界历史分组、种子、采样/测量预算 |
| 特征 | `npc-policy-features/0.1` | 本版F=508；精确布局/类型/定义单位尺度见encoding.feature_spec()及数据集feature_spec.json；不是完整产品永久维度 |

结构通过校验不等于信息真实来自K，也不证明网络计算真实发生。Task2负责实际投影与隐藏真相反事实，Task6验证后端计算与哈希，Task8核对源调用、实际提交及后果。契约manifest不能部署为已训练网络；`require_deployable()`拒绝缺F、特征版本或模型摘要的对象。

旧`personal-view/0.2`和Qwen的`strategy-choice/0.1`继续由旧原型读取，不冒充新版。`read_legacy_qwen_input`只提供显式历史读取，返回脱离原对象的副本；不自动迁移、不直接训练。旧输入里的self.remainder、scores等必须经Task2白名单投影清除。旧PL1/PL2与旧权重不改写。

## 2. 请求字段及变化来源

所有集合脱离调用者原对象并冻结；`to_dict`产生独立JSON副本，`from_dict`拒绝未知字段/版本。时间均是int64世界秒、非负；不是现实等待秒。

| 字段 | 类型／范围／单位 | 来源／何时变化 | 影响选择或执行 |
|---|---|---|---|
| request_id | 非空字符串，≤256字符；世界内唯一 | 调度器每次新请求产生；批内重复拒绝；跨批消费去重待Task6 | 防止错接/重放结果，不进张量 |
| actor_id / k_version / at | 非负稳定整数／正整数／int64世界秒 | 人物寻址／本人更新认识递增／世界已知经过时间 | 校验本人和观察版本；at用于计算已知期限，绝对ID不当特征 |
| view | 注册字段→KnowledgeValue，见下表 | 只从本人认识投影；遗漏字段通过fact()得到unknown | 本人能力、投入、机会、占用和信息价值 |
| preferences | growth/wealth/learning/autonomy/patience→int 0..100 | 人物生成与有依据的偏好变化 | 同处境下选择不同目标/代价；缺项为未提供，不自动认作偏好0 |
| goal | 下述目标摘要或null | 本人形成、暂挂、阻碍、放弃或获知达成 | 当前追求与上级目标联系；null只表示无当前选定目标，不表示无性格 |
| plan | 下述计划摘要或null | 本人已授权计划执行/中断/反馈 | 已投入、剩余授权及继续/改路；不能每次重评清空预算 |
| memories | 结构化亲历/获知事件摘要列表 | 实际接收反馈/消息，按已知目标/对象检索 | 合作对象信任、责任、失败后的重试；不是取全世界历史 |
| ongoing | 本人已知在途活动列表 | 本人执行、作为教师获知教学、结果观察 | 剩余耗时及中断代价 |
| agreements | 本人已同意且认识为running的约定 | 双方授权/观察履行/失败 | 责任与收益；不把提出请求记成已同意 |
| candidates | 非空Candidate列表 | 仅依K和受支持规则生成 | 网络挑选一项授权计划；死亡者不创建空请求来充人数 |

能力判断仍可能出错；K中过时的报价在世界里已售罄，并不意味着原请求非法。协议不能读取W把这种候选提前删除。

### 2.1 事实值与认识

| 字段 | 类型／范围 | 来源与行为作用 |
|---|---|---|
| state | unknown/known/estimate/conflicted/stale/not_applicable | 未知、确有可引用值、估计区间、未决冲突、旧认识、不适用分别编码；未知/不适用不携带值 |
| value / lower / upper | 注册字段对应标量或null；区间成对且lower≤upper | 确定值、估计范围或过时旧值；未知不是0。冲突不强行取平均/选一方 |
| source | unknown/direct/inspection/public_notice/previous_public_notice/claim/inference/execution_feedback | 观察、旧公告、他人声明、本人推测分别保留；known＋claim仅指确有该声明，不是世界真值 |
| observed_at | 已知获得该信息的世界秒或null；≤请求at | 算认识年龄；不能用未来结果标注过去认识 |
| evidence_refs | 证据稳定ID列表；冲突至少两项不同引用 | 追溯来源、去重、再查证；字符串不能误拆成多个字符证据 |
| declared_by | 声明者稳定ID或null；claim必填 | 报价/传言的责任与可信历史；绑定而非数值特征 |

本版只登记当前有行为作用的标量，未登记字段拒绝；这不是完整人物模型。本人隐蔽资质、真实寿限、功法适配和他人私有库存，不能因引擎存在就加入。

| view字段 | 类型、单位、范围 | K来源／变化 | 行为消费者 |
|---|---|---|---|
| self.money | int≥0，当前原型货币单位，不直接等同正式灵石面额 | 本人资产观察／真实支付、收款 | 买卖、委托、学费与预算 |
| self.res.charcoal / res.binder / res.clean_water / res.ink | int≥0；分别g/g/L/g，每个名字均带self.前缀 | 本人可持有库存／加工、交割、回收 | 缺料、加工、出售；不代表已占用/承诺资产可重复使用 |
| self.progress | int 0..10000，当前阶段积累基点 | 当前测试配置允许的本人积累认识／修炼 | 是否继续积累；精确执行余数不投影，不推广成角色天生知道所有精度 |
| self.knows_ink | bool | T0已有学习经历或实际Learned反馈 | 能否承诺调墨、是否求教；不等于完整知识/控制/熟练三层 |
| self.busy / self.alive | bool | 自身活动/身体表现；死亡者不再送决策 | 继续/中断或新计划；不把其他人的私有状态当本人认识 |
| stock.res.charcoal / res.binder / res.clean_water / res.ink | int≥0；g/g/L/g，名字均带stock.前缀 | 当前地点检查或旧检查 | 回收有限无主库存；认识可过时，实际保留由执行器负责 |
| seats.capacity / seats.occupied | int≥0，名额 | 当地可见席位及旧观察 | 修炼/等位/换策略；空位不保证后来提交仍成功 |
| workstation.busy | bool | 当前/旧工位观察 | 加工/委托/等待；不是隐藏未来抢占 |

### 2.2 目标、计划、记忆与责任

| 结构 | 字段、类型与范围 | 更新与行为作用 |
|---|---|---|
| goal | goal_id/kind非空字符串；status=dormant/active/blocked/suspended/completed/abandoned；parent_id字符串或null且不能自指；known_since世界秒；cause_refs证据列表 | 目标形成及可知反馈；区分长期目标与子目标。**目前仍以短期goal为主**，持续上级意图已接入，宏观人生目标仍未完成 |
| plan标识/授权 | plan_id/goal_id/source_request_id字符串；strategy注册枚举；steps非空受支持步骤列表；terms可选已知原报价，接受/拒绝时必备 | 原请求授权、原报价与目标关联；程序仅展开授权步骤，不能替本人或对方选择新的主要策略 |
| plan进度 | cursor int 0..len(steps)，active时必须小于len；status=active/blocked/completed/cancelled；created_at世界秒；blocked_reason已观察原因或null | 实际尝试、受阻及中断；只有本人获知的原因进入该摘要 |
| plan预算 | budget.cash int≥0、budget.seconds int>0；cash_spent int 0..cash | 累计已花金额与自创建时刻起的时间；例如12已花10不因复用再变回12，实际追加3必须由执行器拒绝或重新授权 |
| memory | subject_ref/kind/event_ref字符串；known_at世界秒；count正整数；source=execution_feedback/claim/inspection | 合并事件摘要保留来源，取消方要区分本人/对方；按有关对象/责任检索，不仅截最后4条消息 |
| ongoing | kind=cultivate/process/gather/learn/wait；actor/owner非负稳定整数；reference≥-1，-1表示无报价引用；due世界秒；learn含role=pupil/teacher；cancel_effect可知说明文字可选 | 与现有K字段对应；仅本人执行或本人作为教师的教学。due是已知任务安排，不是窥见别人计划。cancel_effect是表现说明，数值编码须用审核后的kind/role/成本语义，不能解析任意文字当真相 |
| agreement | id/maker/taker非负整数；kind=commission/teach；price 0..10000货币单位；status=running；expires世界秒 | 仅本人为一方；双方不可相同、引用不能重复。expires为原报价关闭时刻，**不能当已接受工作的新违约期限**；实际工作due另看本人已知ongoing |

### 2.3 候选和结果

Candidate含id（本请求0..n-1）、strategy、goal、steps、budget和terms。step只允许注册verb及该verb真正使用的item/target/quantity/price；item为当前四资源注册索引，仅用于绑定（网络需转语义）；target为已知报价ID；数量≤1,000,000，价格0..10,000；wait数量为3600..172800世界秒。gather不能回收产物墨，只能前三种资源。步骤类型与数量合法不代表执行必定成功。

terms仅含本人已见报价id/maker/kind/item/quantity/price/status/expires/declined_by_me；不含卖方真实余额或库存，也不直接携带旧规则known_experience自由字典，相关经历通过memories提供。接受/拒绝步骤必须绑定terms.id且maker不能是本人；原计划也保留此约束。买墨/卖墨/加工后出售必须对应墨，买料/卖料对应前三类材料，避免策略名与实际执行错位；数量/价格合法变体不被固定模板锁死。terms记录认识快照，不读取现时W重写，已接受计划可保留当时原报价。

DecisionResult回带request_id/actor_id/k_version、choice（本人候选索引）、backend_kind、source、model_id、elapsed_ms（有限非负墙钟毫秒）、call_id、model_sha256、feature_schema、error及schema。错人物、错K、过界choice、布尔值冒充整数和错模型版本均拒绝。model_id/sha/特征版本与manifest绑定；失败若退回规则必须单列fallback并记录原因。

| backend_kind | 允许source | 证据边界 |
|---|---|---|
| policy_network | NETWORK_NEW / NETWORK_POLICY_REUSE | 新调用／原授权复用须有call_id；还须Task6/8核对真实运算记录，不能靠本字符串计覆盖 |
| rule | RULE_BASELINE | 规则基线，不算新网络 |
| qwen | MODEL_NEW / MODEL_POLICY_REUSE | 原语言模型对照，独立来源，不计专网 |
| fallback | FALLBACK_RULE | 必须有error原因，不并入模型成功率 |
| initialization | INITIALIZATION | 初始化不算思考/提交覆盖 |

批内请求ID重复拒绝；跨批已消费请求去重、异步超时及重试归Task6。正确结果仍须经过C++执行，不能直接修改资产或标目标完成。

## 3. 现有候选逐项审计

旧Qwen基线审核来源：[decisions.py](../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/decisions.py)、[simulation.py](../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/simulation.py)、[knowledge.py](../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/knowledge.py)、[C++权威规则](../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/cpp/engine.cpp)。参数是当前测试配置／原创工程取舍；[profile](../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/profile.json)绑定原有工艺内容，不是把所有原著规则都实现了。

新网络候选实现另见[candidates.py](../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/candidates.py)，已采用的有限变体记于下表；其余更广参数空间仍未训练。

下表“重评”统一指本人观察到失败/取消/完成，或本人选择的检查时刻后重评；不会因为未见真相变化而提前获知。当前普通失败通常至少等1世界小时再评、busy默认复用、集中重评可处理busy；新入口已接本人结果/失败触发与有期限的目标连续性；宏观人生目标仍未覆盖。

| 策略／目标 | 对象、可知条件与授权 | 实际投入／时间／反馈与失败 | 参数覆盖 |
|---|---|---|---|
| cultivate／积累 | 本人，认为未满/有席位；授权一次修炼 | 占共享名额，最多1日；积累满/寿尽提前释放；可能提交时已满 | 环境与阶段固定，部分覆盖 |
| continue_plan／保留工作 | 本人busy，继续当前活动 | 不新开一份工作/不重置材料或预算；无工作则拒绝 | 当前在途控制已执行 |
| interrupt_plan／释放时间 | 本人在途或本人为教师 | 修炼保留已有进度；回收返无主库存；加工材料成损耗且退未赚委托款；教学已付费不自动返还 | 责任/损耗真实，规范不禁取消；完整追索未支持 |
| make_and_sell／加工收益 | 本人会配方、有1000g炭/100g胶/1L水，认为工位空 | 投料即消耗，1小时产200g墨；再贴卖单，不保证成交；工位被抢则失败 | 配方/产量固定，新挂牌价5/8；加工＋交易两种能力 |
| gather_and_make／补料加工 | 本人会，认为有限无主库存足够 | 每项回收1小时且先占库存，再加工/贴卖单；中断不凭空增料 | 缺量由本人缺口定；物品/单批/价固定，需回收＋加工＋交易能力 |
| commission／委托产墨 | 本人有整批材料和价3、无重复开放单 | 真材料与报酬托管；挂牌48小时；无人接则无成功；关闭退托管，承接后加工投入不可复用 | 委托费2/4变体、单批量固定；不是完整议价 |
| accept_commission／合作获酬 | 本人会、认为工位空，已见委托 | 接受后1小时加工，实际产物归委托者、完成才取酬；工位/报价变化可拒绝 | 每人仅保留有限个报价候选；合作＋加工能力 |
| offer_teaching／传授获酬 | 本人会、无重复教学挂牌 | 新挂价1/3，8小时课程；学员独立接受且教师届时须空闲；并非自动有人求教 | 配方/课时固定、报价有限变体，不是完整技艺教学 |
| seek_teaching／学配方 | 本人不会、认为付得起，已见教学 | 接受即付费、8小时后Learned；教师busy/已撤单可失败；中断不伪造已学会 | 一种配方，学习/熟练/控制尚未分层 |
| sell_material／出售自有料 | 本人有整批量且未重复挂牌 | 炭1000g/胶100g/水1L为整份基准，新候选另给半份及价1/3；买方另行接受；执行核实真实库存 | 报价量/价有有限变体，挂牌未保留货导致售罄是合法结果 |
| sell_ink／出售自有墨 | 本人有最多200g且未重复挂牌 | 新独立挂牌全份/半份、价3/6，买方同意后真交割 | 有限数量/价候选，不能称学习了自由定价 |
| buy_material / buy_ink／取得报价物 | 已见卖单、本人用途缺口与预算 | 接受时交割双方资产；过时单/卖方已售出/余额不足可拒绝 | 可选对象/报价，非自主改价/议价；墨只是一批准备目标，无持续修行消耗用途 |
| decline／拒绝报价 | 他人已见报价；现候选生成器主要给委托/教学 | 记录本人拒绝该报价；不是拒绝对方永远互动 | 执行器也允许拒绝卖单，契约保留此合法组合；完整声誉/惩罚未支持 |
| wait／以后重看 | 本人无新工作 | 新候选1小时/3小时等待占本人时间；不产生活费/补货/成长 | 有限时长变体；不是等多久都必有新机会 |

Candidate所需能力按全部步骤检查：gather_and_make不能仅声明processing就通过，accept_commission也须cooperation＋processing。行为许可不等于角色一定愿意。新生成器按已知报价语义排序并限制每类对象，不按人物ID旋转；改名/候选置换/批次隔离已有回归。完全同语义对象仍可能并列绑定，不宣称探索了所有伙伴。

## 4. 生命周期和参数缺口的处理

现有Simulation的goal大多是当前策略的短期结果；早期版本每次新选择会暂挂旧goal；修复版对无成功步骤或已知终结的旧目标明确abandoned，在途/未结责任保留；计划的cash_spent/created_at已保留。新执行器已将parent_id连接持续意图，并保留源请求/预算和按实际结果完成的短目标；宏观人生目标仍缺，修复后月级读回/因果已验证，宏观目标质量、执行冷热归档与年级仍未通过。

当前C++允许0..10000的挂牌价格、合法数量和不同已知报价对象；新生成器已接有限价/量/等待变体，原Qwen生成器仍保留。**Task2/3已接入少量实际合法变体**，如可负担的不同价格/出售量/等待时长，且逐项测试真实结算；初期不穷举连续空间。不先扩展尚无执行器的借贷、强取、鉴定、突破或战斗。固定条件现阶段只能训练对象/策略选择，不能宣称会定价/预算分配。

不增加没有行为作用的人物花字段，不拿普通吃饭/住宿制造训练需求。完整产品与后续包的覆盖登记唯一见[验收表](../validation/protocols/NPC_POLICY_EVALUATION.md)。


## 5. 已实施的编码与执行补充（v0.2）

`project_request`只接personal-view/0.2，不接World；去除self.remainder/真实寿限/规则scores/自由表现文字。当前F=508，SHA256=`57a9228e6f8c29c56d4d4df3154a64249cfbdffac94eaba1d109b5065f021065`。x为float32候选行；offsets为每人的行边界，mask控制padding；人物/报价绑定留在张量外。每人单独归一化，候选和NPC数量可变。尺度由字段单位定义，不使用验证/盲测拟合统计。新对象语义必须注册/升级，不能把陌生物品索引当连续数。

`notices_observed_at`为独立公告获知时刻（世界秒或null），不同于库存检查；缺失是未知。计划增加submitted，表示授权步骤已提交，不能当目标已实现。反复等待不重置已投入和持续意图；continue只控制在途、保留原计划源授权和累计预算。目标完成用本人亲历事件/回执/观察，挂牌不当成交。

世界执行升级shared-world/0.3，文本存档SHARED3。cultivate返回本次Started事件序号；实际取消/终结时按该序号产生正收益CultivationProgress。process回执指向InputsCommitted事件序号。报价引用和事件引用分类型解释，整数相同不表示同一对象；旧SHARED2缺来源时不伪造。批次进度基线仅W执行保存，不进入K/网络。规则授权和行政/道德许可仍分别处理。

本人已购/已关闭/已拒报价由直接反馈保存，不被旧公告覆盖。临时teacher_busy等最近失败24小时内可影响选择，旧临时忙碌不永久认定对方失信；亲历取消与约定仍可追溯。后台记录是完整证据，网络检索只取当前候选相关个人记忆。

`NativePolicyBackend`实际一次加载共享ONNX权重，日志包含输入/特征/模型摘要、逐人绑定/offsets、真实分数和耗时。`GpuPolicyBackend`是实际PyTorch DirectML推理试验，对同权重C++ORT独立重放，不能标成原生ORT GPU。禁用或数值异常不伪造成功，不静默混入规则参与。当前同步批次无异步超时服务的宣称；异步队列仍须另实现去重/过期处理。

旧章节中的Task编号表示原始任务归属；已实施状态以本节和运行报告优先。完整长期目标、主动查证/传播/欺骗、突破/恢复、多地点/组织/战斗不因这些接口可表示就算已训。


## 6. 2026-11-01修复契约补充

编码公共部分按人复用，与参考508维逐位相同；按人事件/活动公告索引属于执行加速，未读取的远处报价关闭不能提前进入K。近期反馈仍按本人可见记忆保留，rubric0.3对相同受阻路径作12h有限软降权；不新增物理禁令，精确失败时刻字段未加入，暂按计划创建时刻粗估。

无成功步骤的旧尝试、本人已见过期/撤回/失败报价、精确来源的零收益取消修炼可abandoned；已接受仍履行的晚课程和未结责任保留。事件引用和报价引用分别解释，未知旧来源不凭整数相似清账。

checkpoint/0.2为执行持久化协议：来源绑定、规范JSON证据前缀摘要、世界/RNG/个人K/目标/预算、原子最新指针。parts/0.1将完整快照分块落盘，事实页仍独立恢复给各人。archive目录与索引必须一起复制；原单体读取路径继续支持，严格恢复需要完整证明。存储派生缓存和校验前缀不进模型输入。详情见[修复报告](../validation/sp1/NPC_POLICY_REPAIR_REPORT.md)。


分块清单字段仅为执行持久化数据，不进入模型张量；它们不改变人物能看见什么。

| 字段 | 类型／单位／边界 | 来源与作用 |
|---|---|---|
| schema | 固定字符串`npc-policy-snapshot-parts/0.1` | 写存档版本；读档按版解释，未知版拒绝 |
| parts[].key / kind | 顶层状态字段名／`scalar/list/mapping`枚举 | 写入时分解、读入时按原顺序完整组装；不允许冲突的类型或重复字典键 |
| parts[].file | archive内相对路径字符串 | 内容寻址的不可变gzip块；解析后不得离开archive；复制存档需同时复制块 |
| parts[].sha256 | 64位十六进制字符串 | 解压后UTF-8 JSON字节摘要，读回核对；不使用文件名代替验证 |
| parts[].bytes | 非负整数、解压字节 | 普通块≤8MiB，native块≤32MiB；先限额解压再核对大小 |
| decoded_bytes / parts数量 | 非负整数、解压字节／整数 | 整组≤512MiB且≤2048块；满额拒绝并保留上个好索引 |
| checkpoint.snapshot_format | 缺省旧单体或固定`parts/0.1` | 来源checkpoint/0.2；决定如何读取快照，不决定角色策略 |

原始三类决策/执行/实际调用证据按规范JSON前缀摘要单独绑定。分块清单不是新训练标签，原始gzip证据不是人物共有知识；背景存储和运行时个人K的边界继续保持。

## 7. N0测量及N1历史纵向实现（2026-11-02）

诊断数据全部是执行/研究数据，不进入K或模型输入。`npc-performance/0.1`区分core/collect/restore/audit；阶段为含嵌套耗时，不能相加当总耗时。`npc-acceptance/0.1`分别输出integrity、coverage、behavior、capacity、experience的状态和原因；未知为null/not_assessed/incomplete。accepted_step_people仅为至少一步被接受，result_people与goal_progress_people尚无新行为审计前保持null。恢复前缀不计新推理；新尝试按断点后的执行后缀计，含旧计划的真实接续。capacity须有跨度、采集和本次审计各自的时间/进程树采样RSS证据，无范围标记的旧内存数据或缺测不判pass；memory审计模式不借用上次streaming的采样。

原生诊断接口返回shared/Core备份及验证、状态/快照导出的次数和毫秒；不写进World JSON或存档。Core副本共享不可变状态，修改在新状态上验证后提交；共享事务备份不深复制完整成长史。显式seal_history封存共享事件/命令回执，身份与顺序保持，未结工作仍能访问其冷来源；旧SHARED 3全量导出/恢复继续兼容，原10万事件与32MiB上限在本纵向阶段保留。该阶段未宣称年度新格式或全量历史已移出内存。

| 历史字段/API | 类型／单位／范围 | 来源与行为作用 |
|---|---|---|
| RecordKey.world_id | 非空字符串≤128字符 | 外层世界标识；跨世界引用拒绝，不作为网络特征 |
| namespace | `event/command/offer/goal/checkpoint`枚举 | 区分因果类型，避免把报价编号当投入事件 |
| record_id | int64，0到2^63−1，布尔非法 | 追加前已有稳定编号；热转冷不改号；command记录保留原生字符串幂等ID |
| SegmentRef.segment_digest / ordinal | SHA256字符串／非负整数 | 封存后定位，摘要不参与生成记录身份 |
| lookup.status / record / reason | `found/not_found/unavailable`／JSON对象或null／字符串或null | 已发布清单中无键才是not_found；缺块、坏摘要为unavailable，不能据此再次扣款或抹除责任 |
| segment.bytes / keys | UTF-8字节数≤8MiB／类型化键列表 | 清单绑定内容与索引；每段≤4096行；对象属性JSON有限数值，拒绝NaN |
| manifest.generation / parent / segments | 非负整数／父清单SHA或null／不可变段引用列表 | 单写者事务发布，失败后缀不进入head；索引由清单重建；当前清单全量引用，N2才改增量父链 |

上述HistoryStore是N1小范围落盘适配，不替换checkpoint/0.2或原独立审计协议；非空目录缺head拒绝按新世界初始化；未测的并发/断电保证不自动成立。JournaledWorld保留小档全量原生快照，仅用于实际交易/在途取消/换进程验证，未接入500人runner。正式长期格式须接完整证据链与N2独立恢复审计后另版验收。

## 8. N4候选覆盖实验契约

配置`candidate_profile`为`legacy-v1`（默认）或`coverage-v1`（仅实验）。后者买物最多4个报价，先覆盖不同缺少物品；教学/接委托各最多2个，先保留最低/最高价格，再补同组对象。所有报价仍须满足本人K中的原资格、预算和关闭/拒绝检查；不新增物理规则、策略类别、教师评分或网络维数。短名单有上限，未暴露报价不等于不存在；同价同属性仍可能拥挤，不以NPC编号轮换对象。

`record_candidate_context=true`时，在候选生成、批量模型计算之前从本人K捕获只读诊断。最多4096个已知报价，满额报incomplete而非截断伪称全板；不含世界私有状态，不进入请求或508维张量。

| 字段 | 类型／单位／作用 |
|---|---|
| candidate_context.schema | 固定`npc-candidate-context/0.1`，纯研究/执行证据版本 |
| profile | 上述枚举；与运行配置绑定，恢复时省略则继承，显式改值拒绝 |
| view.actor / version / at | 人物稳定ID／个人K版本／int64世界秒；必须匹配该实际模型请求 |
| view.self / stock / seats / workstation_busy | 本人已知处境、库存和设施信息；重投影的事实/获知时刻须与原请求相同，未知仍未知 |
| view.offers | 个人已知报价列表，仅原TERMS字段；可为旧公告，不提前查全局真实关闭 |
| view.experiences / known_closed_offers / known_declined_offers | 本人相关经历及已知状态；经历摘要绑定原请求，不因事后结果增加 |
| row.candidate_context | 决策行中的旁证，不是神经输入；审计重建该profile的候选并与原请求逐项比较 |

捕获可从接续新增部分启用，旧前缀没有原板则保持未知；审计单列已验证的context行数。记录的K来源由采集器的个人投影边界保证，本轮新增检查是短名单/事实/经历绑定，并未新增完整感知渠道或传言真实性审计。

后续消融只增加profile枚举：`materials-v1`仅用买物4类覆盖、保持原教学/委托价格排序；`prices-v1`仅用教学/委托高低价覆盖、保持原买物3个上限。`legacy-v1`和`coverage-v1`的输出语义不变，默认仍legacy；新旧样本按原profile恢复与审计。

## 9. v1.4精确同分选择实验

不改DecisionRequest/508维或权重；`DecisionResult/0.1`仍只给合法choice。选分过程的旁证在真实native call的`selections[]`和对应trajectory行的`selection`，不塞进模型输入。CPU/GPU适配器共享此解码器，实际backend仍分别标注；同分只按本次实际计算的float32分数精确比较，不对近似分数加容差扩大范围。

| 字段 | 类型／范围／变化来源与用途 |
|---|---|
| config.selection_mode | `argmax-v1`默认首最高分；`exact-tie-v1`仅实验、均匀选精确最高分；决定解码/审计语义 |
| config.policy_seed | int64非负；显式独立策略种子，默认0，不消费World/排队RNG；恢复省略则继承，显式变化拒绝，即使allow_execution_branch |
| config.score_selection_schema | 新评分适配器固定`npc-score-selection/0.1`；新后缀不得缺旁证；还以冻结执行绑定中`selection.py`识别新采集格式，删除本字段不能降级；真正旧档/旧前缀无旁证只作原argmax |
| selection.schema / selection_mode / policy_seed | 上述协议/模式/种子副本；和配置及实际调用重算绑定 |
| selection.address | `[actor_id,k_version,at]`，稳定ID／正int64版本／非负int64世界秒；仅寻址个人随机流，不输入网络或伪造性格 |
| selection.rng / rejection_count | `sha256-personal-k-counter/1`或argmax的null；非负局部拒绝计数，绝非可漂移执行游标 |
| selection.tie_count / chosen_rank | 最高分候选数≥1／并列数组内的零起排名；不表示合理答案数 |
| selection.probability | 在当前分数及独立均匀流下的条件概率，tie为1/tie_count、argmax为1；不是正确率或给定种子后的随机不确定性 |

随机流：对ASCII JSON紧凑数组`[schema,seed,actor,k_version,at,rejection_count]`取SHA-256大端整数；拒绝不满均匀区间的尾部，再按并列数量取余。每人的K版本寻址独立于批次顺序、world_ref和执行次数。存档已有个人K及世界时刻，加配置seed/协议就可复现，不额外保存可变PRNG游标；丢弃的已计算未执行后缀不会前移策略流。相同K地址重复评分用同一随机数，属于明确的重算语义，不冒称持续独立重复抽签。

完整审计重算模型分数、原分数的精确最高分集合、选择、概率和地址，绑定调用与轨迹；仍重放真实世界命令/回执/双方授权/资源，随机性不代替因果审计。记录此选择器不等于已证明偏好、受阻反馈或长期质量改善。

不具备`configure_selection`的包装/规则后端目前只接受原默认模式和种子0；显式非默认模式或非零策略种子拒绝，不接受后再让子后端使用另一种子。当前MixtureBackend尚未提供实验选择转发，不以本次直接CPU后端验证冒称已覆盖包装器实验。

## 10. v1.4 B个人原生失败回执

本节保留B阶段的记录与训练准备合同；C阶段的正式模型消费、529维新运行默认及独立世界命名补充见§11。旧508维默认和历史记录语义不变。

性质：【游戏执行／训练准备协议】，非原著事实。`feedback_profile=legacy-v1`默认不记录新通道；`receipt-v1`记录实际本人收到的原生拒绝。恢复省略则继承，显式改值拒绝；旧存档没有记录就是未知，不能补成从未失败。本包不更改旧请求/508维/权重，新增通道的当前模型消费率为0；不伪造训练或行为改善。

| 字段 | 类型／单位／作用与变化来源 |
|---|---|
| person.receipt_feedback / K.receipt_feedback | 同一份个人热摘要，schema=`personal-receipt-feedback/0.1`；只在显式记录模式创建；执行收到原生拒绝后更新、观察时带入本人K，存档保存 |
| actor_id / world_id | 非负int64人物ID／≤256字符稳定世界根；只绑定本人和来源，不作数字特征 |
| covered_since / history_before | 非负int64世界秒／固定unknown；起点前历史未知，只说明启用后的原生拒绝覆盖，不声称覆盖所有本地计划受阻 |
| cursor | 非负int64，收到新的失败回执增加1；保留的重复命令回执不重复计数，原生执行幂等仍由执行器承担 |
| records / pruned_through_at | 最多64条按游标有序记录／最后移出热摘要的获知世界秒或null；完整执行日志仍保留，热裁剪不是删债或遗忘 |
| record.at / known_at | 发生／本人获知的非负int64世界秒，前者≤后者；现同步回执两者相同，不拿计划创建时间代替 |
| received_after_k_version | 正int64；这次尝试所用K版本，回执在此版本之后收到。新请求只允许严格更早版本的回执；同秒也按此因果边界检查 |
| reason / verb | 原生回执实际原因字符串／已支持动作枚举；未知新原因编码为other，不转成没有失败；不把拒绝统一当对方品行差 |
| target / partner | 目标ID（未带目标则null，可保留实际无效-1）／本人原条款中已知对方ID或null；只做相等关系，未知不写0，不事后查W补对手 |
| source_ref | world_id、namespace=command_receipt、稳定command_id字符串；沿现执行器可追溯引用，尚未接int64冷段RecordKey，不冒称已经迁移 |
| feedback_context | `npc-receipt-context/0.1`；决策前捕获actor/K版本/世界秒、world_id、execution_cutoff和热摘要只读副本；旧/未记录ledger=null表示未知 |
| execution_cutoff | 候选产生时已有执行记录数，非负int64；不能仅相信自报前缀，必须包含所有早于当前请求K版本的本人同步失败，且不得含当前/更晚个人版本回执；该旁证序号不进入网络 |

上下文在候选产生时深拷贝，批量模型返回前不受后续执行修改。时间截点、个人游标和K版本一起验证：同一世界秒内在请求之后发生的失败也不得进入旧输入。跨人物回执、改变原因/来源/序号、超出执行前缀和损坏恢复均拒绝；世界真相仅供独立审计核对，不能成为新特征或教师答案。

恢复发布前还验证每条回执的received_after_k_version≤当前个人K版本、known_at≤当前K时刻；版本相等是合法的同步执行后状态，不能误拒。流式审计只在反馈模式建立SQLite人物/执行行号/对方引用索引，按需从原始DiskRows读取，保留32行解码缓存；legacy不收集此索引。索引是可重建旁证，不成为权威回执或神经输入。

训练准备：`npc-policy-features/0.2-feedback-prepared`固定旧508维前缀及21个增量特征，共529维，另带特征摘要；旧NativePolicyBackend明确拒绝529维。增量包括覆盖是否已知/12h窗口完整、最近失败存在/发生与获知年龄/数量/原因、当前候选是否同目标/对方/动作/受阻资源路线。ID只用于相等比较；过去失败是风险证据，不是物理禁令。过12h的可用性证据不继续降权，截断窗口不完整单列。

每条记录含`feedback_extension_sha256`、`feedback_feature_sha256`、`feedback_consumed_by_model=false`。完整审计重建来源并重新编码，不能靠哈希自行证明回执真实。`feedback_proposal`为`npc-policy-rubric/0.4-feedback`自动未审建议，使用精确回执时钟与有限期降权，保留不同对象/路线/短等待；不覆盖原annotation，不进入现训练打包器或当金标。旧0.3建议仍保留，计划创建时间近似只属于旧通道。

正式让模型使用529维，需要C阶段明确更新manifest/编码/数据/标签及部署版本，并在合法生成后做有依据的GPU纠错和连续行为检验；本包的记录、编码与建议通过不等于旧网已学会反馈。

## 11. v1.4 C合法T0与正式反馈模型（2026-11-03）

性质：【工程规则／校准配置】，非原著事实。初始化与实际执行分别版本化；当前仍是单地点、四资源、已有炼气章节的C1，不是完整地图、组织、功法学习或人口生成。

| 字段／协议 | 类型／范围／单位、来源与消费者 |
|---|---|
| generation_profile | legacy-v1保留旧夹具；independent-t0-v1启用独立生成。配置/执行数据，不进网络；恢复省略继承，显式改值拒绝 |
| generation_settings.knowledge_permille | int[0,1000]，默认500；决定已在T0前学会制墨者数量floor(N×比例/1000)，本人knows_ink直接影响候选与输入；不是未来免费学习 |
| red_method_permille | int[0,1000]，默认333；两种已支持功法的合法初始份额。影响原生成长适配/速率；本课程尚未提供功法转换决策，不把全员真实功法/资质塞给网络 |
| root_min / root_max | int[1,100]且min≤max，默认20/80；五行资质各自采样，原生成长执行器消费；未获知资质不成为个人事实 |
| streams | inventory/knowledge/methods/ages/roots/money/preferences/scheduler各一非负int63种子，SHA-256域分离；生成规则与已生成描述落盘，不共享可变游标。旧夹具/排队保持原样 |
| actor.id / entity_id | 稳定人物ID和npc-ID字符串，仅寻址/绑定；没有按编号模数分配知识、物品或功法，新网络不接收ID数值 |
| actor.inventory / stock / initial_items | 四资源整数数组，单位依次g/g/L/g；已有四种合法持货包独立打乱，缓存沿有限scarcity参数，资产总账=T0持有＋缓存；原生校验守恒，不再生/重发 |
| actor.money / money_initial | 个体20—40货币单位，独立打乱互补资金包；总额固定30×N，奇数余人30；仅T0合法已有，不是每天生活补助 |
| actor.age_years / roots / method_id | 16—45个世界年／五维资质／稳定功法ID；年龄按360日世界年换birth_at，实际寿元规则继续消费；不伪造此前交易或人际经历 |
| actor.preferences | 五项int[10,100]，独立域采样，个人决策数据；增长偏移在控制器按原配置截断0—100。显式偏好不消费调度RNG，其他人的偏好不进本人K |
| initial-generation.json | shared-t0-generation/0.1，完整W初始化描述、来源和SHA-256；仅执行/诊断。恢复及独立审计重生成核对，缺失/篡改拒绝 |

T0适配器只支持SHARED3/CULTIVATION_SAVE1的无历史初始模板，固定纪元1000个世界年、零成长/行动/回执/事件；先在单独原生实例验证后发布。运行后、推进时间后或已生成的世界不能再次初始化。原生DLL/物理规则不改；legacy profile的旧初始说明仍只适用于旧夹具，新描述单列。格式/内容不匹配须升级，不宽松猜测。

正式模型特征注册为npc-policy-features/0.2，共529维；B的0.2-feedback-prepared与旧0.1/508维保留。部署manifest须绑定注册特征摘要和feedback_context_schema=npc-receipt-context/0.1；只有529维模型可消费对应上下文，缺提供者/绑定拒绝，旧模型不静默吞掉新字段。

| 执行／证据字段 | 意义 |
|---|---|
| native_call.feature_sha256 | 实际注册布局摘要，和模型/权重/输入字节绑定，不能仅靠行声明证明消费 |
| native_call.feedback_bindings | 与bindings逐项对应的决策前上下文SHA；collector冻结后提供给编码器，审计重算来源和529维输入 |
| row.feedback_consumed_by_model | 仅该实际新网络调用为0.2布局时true；规则建议、旧网诊断、恢复前缀、授权复用分别计数 |
| new_feedback_model_coverage | 新后缀中实际消费529维的新网络选择数／新网络选择总数；不是正确率。另列people/count，未知上下文数量与消费不同 |
| legacy-v1＋record_feedback_context | 新通道ledger=null表示没有精确记录；保留旧可知摘要，增量显式未知。不得补成“有记录但从未失败”的空ledger |

打包529维前完整重审来源；训练/验证按世界根及种子隔离，保留旧课程、已知/过时和精确通道未知样本；仅去除同人同根、张量及标签完全相同的重复等待，不抹掉真实时间变化。新标签为0.4-feedback自动未审建议，旧annotation不覆盖，数值拟合不代表人格或游戏质量。

打包身份以磁盘原始episode.json为准：调用者传入的group、split、configuration、population、decisions、source_sha256及root_history必须与原记录一致；原始决策行的group/split也须一致，然后才做跨根/种子隔离。不得给调用者更名过的真实验证世界贴训练标签。历史数据集不重写，模型继续绑定原manifest摘要。

新建529维模型运行时，未指定feedback_profile则启用receipt-v1；旧508维仍默认legacy-v1。显式legacy-v1仍表示精确通道未知，供真实未知课程使用。恢复始终继承旧档模式，不能因当前模型支持反馈就伪造中断前历史。

| 世界引用配置 | 类型／来源／作用 |
|---|---|
| feedback_world_id | ≤256字符非空字符串；新运行默认取该独立世界的group，或显式指定，创建者须保证不同世界的标识独立。保存后不随恢复改变；绑定回执来源，不作数字特征 |
| feedback_world_id_origin | world_group／explicit_world_id／legacy_lineage_alias；分别表示新世界组标识、显式标识和旧档沿袭的谱系别名；恢复继承，显式改变拒绝 |
| root_history | 数据分组的谱系标识；同起点分叉共用以阻止跨训练/验证泄漏，新建独立世界的回执不以它充当世界标识 |

旧记录未存独立世界ID，按其原root_history/group别名解释，并必须连同原运行路径引用；旧同根分叉的引用不能当全局唯一。恢复保留原别名及legacy_lineage_alias，原回执/原始数据不重编号。此兼容规则不把历史命名缺陷隐藏为已修复的全局引用。

CPU/GPU共用注册编码器；GPU推理基准也随模型选择508或529布局，并携带真实冻结上下文。基准直接评分不产生新自主选择，GPU训练、推理、原记录重放及实际世界选择分别计数。

正式训练优先GPU，导出可复用既有CPU PyTorch/ONNX环境；实际训练设备与推理设备分开记录。C首轮三个同容量初始化已训练并在真实500人运行中消费新通道；行为替换门槛未过，旧默认保留。完整课程与年度要求仍见主计划，不能据此推断全部产品达标。
