# 共享世界专用决策网络 SP1 实施与实测

2026-11-01。性质：【工程实测／游戏取舍】，不新增原著事实。依据[完整训练主计划](../../../development/plans/training/2026-11-01-npc-policy-training-master.md)、[工程清单](../../../development/plans/training/2026-11-01-npc-policy-training.md)、[验收协议](../protocols/NPC_POLICY_EVALUATION.md)。[运行入口](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/README.md)；[完整执行账本与取舍](../../../development/ledgers/2026-11-01-npc-policy-training-progress.md)。当前任务优先级唯一见[阶段复盘](../../../development/STAGE_REVIEW.md)。

## 1. 当前结论

已真正实施个人K编码→共享世界采样→多解自动标签→GPU模仿→两轮自身处境纠错→ONNX/C++及GPU回接。首版73,472参数网络能够控制同一世界500名NPC，不需玩家或Qwen参与。M0—M3形成首轮可运行训练闭环，M4仅日级工程检查通过，月级/完整产品未通过。已通过500人CPU/GPU同初始世界24小时对照；正式三个未见500人世界的日级因果/来源工程检查均通过，行为与长窗口分项结论见下表。

这是C1单地点早期非战斗子集，**不是完整修仙游戏训练完成**。突破、疗伤、持续修行消耗、地图组织、谣言/欺骗/借贷、战斗、长期人口与3D尚无本版训练证据；普通生活仍背景处理。训练标签是自动未审建议，不能用自动合理集合命中100%宣称人物行为已获人类认可。

## 2. 产物和可复现性

所有新产物均在prototype/npc_policy，不覆盖旧PL1/PL2、旧500人Qwen证据或原内容JSON。

| 产物 | 实际位置／含义 |
|---|---|
| 正式模型 | [sp1-v1 manifest](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/sp1-v1/manifest.json)、[部署选择](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/sp1-v1/deployment.json)、同目录policy.onnx/parity.npz |
| 干净训练数据 | [clean-v3 manifest](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/datasets/sp1-clean-v3/manifest.json)、generation.json、train/validation.npz及17个完整episode |
| GPU实验 | [clean-v3运行](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/gpu-clean-v3-r1/run.json)、gpu_probe.json、experiments/shortlist/memory.json及checkpoint |
| 冻结依据 | [选型标准](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/configs/selection_v1.json)、[开封前构建摘要](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/sp1-v1-freeze.json)、[盲测矩阵](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/configs/blind_v1_frozen.json) |
| 单次轨迹 | 各runs子目录decisions/native_calls/execution/observations、people、initial/final.debug、world.save、episode/audit/memory；多数大记录gzip，不删责任换小文件 |

世界shared-world/0.3，存档SHARED3/个人紧凑v0.3。特征F=508，SHA256=`57a9228e6f8c29c56d4d4df3154a64249cfbdffac94eaba1d109b5065f021065`。精确字段布局、单位尺度、版本及各源文件/DLL/模型/数据摘要随manifest保存；稳定ID留在张量外。训练/运行源快照随episode封存，旧SHARED2缺少具体修炼来源不补造。

正式checkpoint：128x64-seed47，ONNX SHA256=`71ecdeb337ff9af132b302a155cdd83d87369c81b6a5da5c75fb946c2dc2c772`。原sp1.json字节摘要仍为`08849ed2476b22ac28d9ffd41d2cfb77652b5ff07ca60de63a7619142c79e49f`；其中旧规则/未训练字段是当时基线，实际采用清单以新dataset/model/run manifest为准。

## 3. 数据、训练与选型

pilot-v1撞20k有效建议护栏后保留原始轨迹，未冒称训练成功；v2按根世界×冷启动/稳态/重评各最多500条蓄水采样，保留完整世界执行，不让重复等待填满数据。pilot-v2为7759训练/3756验证；aggregate-v1为10182/3756，aggregate-v2为12611/3756。每轮真实混合当前网络、历史网络和独立规则，不替双方自动答应。

独立审阅发现因果缺陷后升级执行器，旧权重/数据保留历史地位。重新生成clean-v3，不把旧数值缓存混入新权威规则；**7066训练＋3682验证，14/3互斥根历史组，全部24世界小时**。当前/历史网只用于产生真实处境，当前rubric0.2从同一K重新标注；这些标签全部heuristic_k_only_unreviewed，不是人工金标。三个盲测世界不进入采样或选型。

每轮三容量×初始化11/23/47，共9次；首轮、两轮聚合、最终干净集共36次成功GPU训练。每次1200更新、batch64、采样种子311、学习率0.002、weight_decay0.0001、FP32/TensorAdamW。最终集每次76800决策曝光，平均10.87遍。后续不应把同根连续样本当独立人物泛化数量。

| 容量 | 参数 | clean-v3验证KL | 教师首选一致 | 连续128人自动平均取舍差 |
|---|---:|---:|---:|---:|
| 128×64，seed47 | 73,472 | 0.003429 | 85.93% | 0.000286 |
| 256×128，seed23 | 163,328 | 0.003014 | 85.71% | 0.000882 |
| 512×256，seed11 | 392,192 | 0.002783 | 87.37% | 0.000128 |

三者连续验证均128人真实网络/128人提交、授权和因果检查无错；同K只改偏好，4名测试人物均改变所选策略；长期取舍是否合理仍待独立质量审阅。预先冻结标准是先过因果/偏好检查，再选平均自动取舍差距最优≤0.02的最小网，因此选128×64。KL或教师一致不是唯一依据，也不代表完整玩法质量。

最终9次训练内部墙钟合计58.80秒，每次5.90—7.55秒，含传输/同步/计算和周期验证；不含进程启动、数据加载、40步设备探测及最终落盘。36次同口径合计176.80秒，非整个工程/采样/审阅总耗时。每次的分段时间、曝光和哈希见experiments.json。

硬件为本机Ryzen5 7500F / RX6750GRE 12GB / 16GBRAM。实际训练device=privateuseone:0；参数、梯度和优化器张量均在AMD GPU，无静默回退。CPU只短程数值对照与导出。新数据首次探测因2个近零参数超旧逐元素阈值而停止，未算成功运行；诊断及联合数值门槛变更详见账本。最终40步CPU/GPU概率最大差0.000053，loss差0.00000167；ONNX推理容差仍为atol/rtol 1e-4。

## 4. CPU/GPU部署实测

[固定K微基准](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/benchmark-clean-v3-small-isolated.json)，同一真实500人初始K/权重，5次预热＋20次记录，中位毫秒。GPU含输入传输/同步/输出取回；GPU是**PyTorch DirectML推理原型，不是原生ORT GPU**。

| 人数 | C++ORT CPU | 同PyTorch CPU | PyTorch DirectML GPU |
|---:|---:|---:|---:|
| 1 | 0.075 | 0.108 | 0.440 |
| 16 | 0.568 | 0.397 | 0.632 |
| 64 | 2.216 | 1.364 | 1.369 |
| 500 | 21.557 | 9.654 | 3.172 |

最大分数差0.00000334，未超过容差。500人5125候选行的单次Python编码约2521ms，远大于评分；机器背景负载会影响这些小样本时间，不能作为最低硬件保证。

[连续CPU世界](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/backend-clean-v3-cpu/audit.json)与[连续GPU世界](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/backend-clean-v3-gpu/audit.json)：同seed1002/N500、稀缺4、偏好-40、公告延迟2、24小时；各3164次真实网络选择、3308条命令重放，500人均网络选择并提交，审计无错。合法竞争失败不算无网络。

| 全链路项 | CPU | GPU |
|---|---:|---:|
| 世界/采集/记录墙钟 | 67.81s | 68.29s |
| 后端载入（GPU含首次导入） | 0.043s | 3.982s |
| 世界＋后端载入 | 67.85s | 72.28s |
| 进程RSS高水位 | 254MiB | 473MiB |
| 首500人轮 | 7.388s | 7.793s |
| 集中重评轮 | 7.566s | 7.620s |
| ready到实际执行 p50 / p95 / max | 4.145 / 5.853 / 7.142s | 4.023 / 5.820 / 7.513s |

当前auto选CPU轻量基线；GPU训练仍优先且已经实际完成，GPU推理选项保留。纯批评分收益没有转化为本版全链路收益，下一步应先定位K/编码/世界/记录成本。上述时长不包含其后独立审计的墙钟，也没有3D，不能宣称达到交互实时门槛。GPU首次运行有冷核/载入开销，不应拿已预热3.172ms替代。

最终9次GPU训练进程RSS高水位965MiB；这是CPU进程驻留内存，不是显存。Windows PDH显存计数返回c0000bc8，本次**没有可靠GPU峰值显存测量**；memory.json只据实保存进程RSS、整机RAM和计数错误，不能用显卡标称12GB冒充实际占用。整机背景程序亦有RAM占用，最终还需最低配置与3D帧时间联合测量。

## 5. 正式500人和长窗口

正式模型、教师、源码/二进制和矩阵在开封前冻结；下列世界不用于修改v1权重或调标签。每个是同一World的500人，无玩家；冷启动、持续运行、集中重评均记录真实网络调用，复用保留原授权，回退不计新网络。

日级工程检查：三个世界均完整推进86400世界秒，可读存档，初次规划500人/集中重评500人均真实新网络；稳态实际新决策人数分别290/358/290，其余在途者按原授权执行，不能伪称稳态每轮都新调用500人。下表“新/复用/回退”分别是新选择次数/复用执行步数/规则回退次数。

| 种子 | 稀缺倍率 / growth偏移 / 消息延迟轮 | 网络/实际提交人数 | 新 / 复用 / 回退 | 采集墙钟 / RSS高水位 | 成交 / 学成 / 委托履行 | 独立重放 |
|---:|---|---|---|---|---|---|
| 9001 | 1 / 0 / 0 | 500 / 500 | 2765 / 85 / 0 | 55.44s / 209MiB | 35 / 9 / 0 | 无错误 |
| 9002 | 4 / -40 / 2 | 500 / 500 | 3059 / 116 / 0 | 58.07s / 327MiB | 22 / 5 / 0 | 无错误 |
| 9003 | 8 / 20 / 0 | 500 / 500 | 2775 / 39 / 0 | 58.10s / 385MiB | 44 / 7 / 1 | 无错误 |

[三世界汇总](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/blind-v1-summary.json)和各世界audit.json、per_person.summary.json、interactions.json保存逐人及双边证据。实际源码/DLL/模型摘要与开封前冻结清单一致；0规则回退、0已知关闭报价重试。所有交易与合作都绑定双方各自真实网络源选择，不借重放补覆盖。

**行为仍只部分达标：**三个世界分别131/80/160人在日窗口内没有任何被接受步骤，最连续拒绝8次；有积累进展者210/170/210。原因包含有限席位/单工位拥挤、报价在同一提交波中被先成交；不应把这些人全判“没有自主思考”，也不能将技术覆盖率当好玩。旧短目标blocked/suspended累积分别2171/2534/2193条（不是等量债务），暴露记录增长与目标收束问题。执行器每轮按保存的种子随机排队；仍需对长期机会分配及自动偏好基线作反事实和人工质量审阅；尚未证明长期受阻的人能找到更有价值的替代。

实际完成的委托例：seed9003、报价171。NPC312在第18小时由网络选commission，托管1000g炭＋100g胶＋1L工艺水＋报酬4；NPC462第19小时在本人公告K中获知并独立由网络选accept_commission，工位/材料真实占用；第20小时200g墨归312、报酬4归462，随后双方各自更新K/目标。源决策2208/2463、调用batch16/17、投料事件2563、产出2578、结算2579均可追溯。[双边记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/blind-v1-9003/interactions.json)保留双方选择及履行；这是一条实际轨迹，不新增固定故事或脚本角色。

月级[720小时配置](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/configs/long_window_v1.json)已实际运行，结论**incomplete／容量未通过**，不是把缩短后的窗口当通过：

| 月级检查 | 实际结果 |
|---|---|
| 目标／实际世界跨度 | 720h／234h＝9.75日；未达到30日 |
| 停止原因 | episode wall budget；1800s护栏在小时边界检查，连同退出后落盘总1852.50s，不是严格硬杀进程 |
| 新网络选择／回退 | 25,094／0；运行日志覆盖500人，未用未完成的审计冒充独立参与证明 |
| RSS高水位 | 594.68MiB；未触8192MiB内存护栏 |
| 首次／稳态／中点集中重评 | 首次1轮、稳态233轮；360h中点未到，不宣称本月测到峰值 |
| 最终资产／占用静态检查 | 无已检出错误；不代替完整源调用/命令重放 |
| 可读断点 | 无；当前预算中断分支未写world.save，**不能因此推断已撞64MiB存档上限** |
| 独立审计 | 25,094＞20,000决策护栏，audit_status=incomplete、stage_pass=false；未知项不补0 |
| 年级 | 月级前置未过，未运行，不能记通过 |

[原始episode](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/month-v1-1003/episode.json)、[审计停止结论](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/month-v1-1003/audit.json)、同目录完整原始选择/执行/人物/初末世界/真实调用/内存及源码快照均保留。没有强行删目标/约定或补资源取得通过。月级性能在历史增长后明显恶化，需增量观察/公告索引、公共编码、执行与记录归档、流式独立审计以及预算中止时的可靠断点，再复验月/年；原始v1结果不回写成通过。


日级结论只覆盖现有共享规则；有限资源/单工位会导致workstation_full、teacher_busy及并发成交后的offer_closed。本人已知关闭报价重试、伪造来源/完成、无资产增益是错误，审计分别核对。不能为了人人成长/赚钱改成自动补货、固定职业或替对方同意。

月/年是原著量级世界时长，不能降低成长年限来加速；壁钟/内存上限只控制实验何时停止。SP1没有墨的持续修行用途、完整突破和人口系统，即使空等很久也不能证明长期修仙智能。超世界/存档/审计预算均必须给出incomplete，不能删未结责任换通过。

## 6. 修复、测试与剩余门槛

一次独立审阅发现四个Important，均有真实失败回归后修复：取消的零收益修炼冒领后续成长；未来/无关源决策与伪造完成能通过；本人买入的延迟公告再次可买；材料准备目标无完成反馈。新执行器按具体Started/InputsCommitted等类型引用提供证据，目标完成与挂牌/提交分开。另修复已知自有墨卖单仍再生成重复卖单宏，临时忙碌不永久惩罚合作方。

最终新包66项、原共享33项回归通过；不是全项目所有模块覆盖。测试包括未知≠0、隐藏W干预、ID改名/候选置换/跨人隔离、预算/来源、双方授权、恢复因果、大步/小步时间一致和负向审计。新模型权重不是这些守恒性质的保证，执行器/审计仍必须保留。

当前不能宣称：已有人工金标质量结论、自由参数生成/长期人生规划、完整社会智能、月年持续修行、原生GPU产品部署或含3D的流畅性能。下一批必须以实际缺口和主计划M5—M8推进；不直接上长期RL，也不盲目扩宽网络。先补评价与可执行机制，之后再采对应真实收益/失败/责任轨迹训练。


同初始seed1001/N128/24小时的独立规则对照为758次RULE_BASELINE、792条命令、22次成交/1次学成，审计无错；小网822命令、15次成交/4次学成，不能按交易数量多寡简单判优。该规则就是自动标签基线，取舍差0是定义结果，不是独立质量证书。本轮Qwen新对照受到本地socket权限WinError10013限制，未获取新调用；不复用旧不同构建时延冒充同条件加速比，亦不让Qwen成为正式专网运行依赖。


数据来源补查：[clean-v3完整原始数据审计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/clean-v3-data-audit.json)共有16905条原始决策（有效蓄水训练/验证共10748，不混算），11560次实际网络＋5345次独立规则；15种策略都有实际被选记录。事实状态只有known/stale，unknown/estimate/claim/conflicted只有编码回归，**本版没有这些状态的真实训练覆盖**；不能凭接口支持就声称学会传言/欺骗/不确定性推理。后续须接实际信息渠道/检查来源后按根历史补样。

已生成[36条待人工审阅材料](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/label-review-v1.json)：仅验证组个人K/备选/偏好和自动建议，不含未来W作答；review_status=pending_human_review、gold=false。它是可审阅交付，不冒称已经得到玩家或人工金标评价，也没有反向加入训练。


性能定位另做seed1001/N128的cProfile诊断（不计正式时延）：26.85s中encode_requests累计11.05s，_row重复10456次；其余包括JSON/结构读回、deepcopy、观察和记录。[原始profile](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/profile-v1-validation/profile.txt)与cpu.prof已保留。该诊断有采样开销且与月测试并行，不能把26.85s混入正式基准；它支持先复用个人请求公共编码/减少重复拷贝的优化方向，而非先加网络容量。


当前模型包是本机原型入口：CPU运行还依赖共享世界/评分器DLL和已安装ORT runtime，GPU原型还读取原训练checkpoint；不是已完成的可独立分发游戏安装包。M8仍需整理运行时依赖、兼容门禁和完整离线安装验证。严格保留原型与产品部署边界。


用户公开入口已端到端执行：`./prototype/npc_policy/run.ps1 -Mode Play -Population 500 -Hours 24 -Seed 17001 -Output prototype/npc_policy/runs/entry-v1-17001`，进程退出0，500人真实网络/500人提交，审计无错；[result.json](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/entry-v1-17001/result.json)保存实际结果。这是入口可运行检查，独立于正式三个盲测，不增加盲测数量。


生成分布仍窄：当前初始配方/持货按i%2/i%4固定，年龄/功法亦来自测试夹具；seed主要改变现金、偏好及本轮矩阵条件。混合对手按i%4分配规则/历史/当前网络，与初始持货和已会配方存在相关性。ID没有进入神经张量不代表采样分布无偏；本次三盲测验证的是这一生成器的新种子/条件，不是任意族群/社会/布局泛化。后续应将政策来源和起始资质/知识/资产独立采样/交叉平衡，保留合法T0来源，再用新世界组复训与留测。


后续实施：用户授权的三个运行问题修复及新模型结果见[修复报告](NPC_POLICY_REPAIR_REPORT.md)。本页保持v1历史数值，旧月测运行仍为234/720h；后续全量审计通过不等于旧运行完成了30日。
