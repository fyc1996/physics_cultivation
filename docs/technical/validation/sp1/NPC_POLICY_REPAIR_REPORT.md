# NPC三个运行问题：修复方法与实际进展

2026-11-01启动，2026-11-02续验。【工程实测／游戏取舍】。[原训练计划的修复包R1—R6](../../../development/plans/training/2026-11-01-npc-policy-training.md#8-sp1修复包长期吞吐可靠恢复受阻后改路用户授权执行)已获用户授权执行；[主计划§14](../../../development/plans/training/2026-11-01-npc-policy-training-master.md#14-m4修复前置2026-11-01用户授权)保留总路线。完整记录见[执行账本](../../../development/ledgers/2026-11-01-npc-policy-training-progress.md)，当前下一任务只在[阶段复盘](../../../development/STAGE_REVIEW.md)维护。旧[v1报告](NPC_POLICY_REPORT.md)与失败数据保留。

## 1. 通俗解释

- **越跑越慢：**同一个人的信息原来会随每个备选动作重算；越久以前的公告和已经不可能完成的小目标，也一直翻来覆去查。现在公共信息每人算一次，事件按人查，常用公告保留在活动页；没有成功步骤的旧尝试、已知过期的旧报价目标明确结束，未结约定继续保存。
- **中断后接不上：**现在定期保存，预算到期也保存。中途恰好断在半次调度时，回到上个完整断点。分块存档绑定世界、人物认识、计划、已付代价、随机状态及历史记录，旧交易不会重做一次。模型/代码变化必须明确记成分支，不能悄悄续跑。
- **受阻不灵活：**在训练样本里，让本人近期真实失败对相同路径产生有限期的负面影响，学习换对象、换路线、等待再看；保留承担风险重试的选择。它是角色自己的经验，不把对方一次忙碌当永久失信，也不偷看其他人的真实计划。

这些改动已实施。500人日级、中断恢复、月年窗口各有独立结论，不把“代码写好”当全部运行验证完成。

## 2. 已完成的方法验证

| 项目 | 实际结果／证据 |
|---|---|
| 500人固定输入编码 | 5125候选行，参考2466.15ms→复用479.87ms，约5.14倍；逐位相同，F仍508、特征摘要不变。[记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-encoding-benchmark.json) |
| 旧月测试完整审计 | 原25094条选择、25384条执行命令，新的磁盘分块审计完成，未发现因果/授权错误；606.66s、RSS峰值651.34MiB。[新审计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-audit-v1-month.json)。原世界只有9.75日，仍不算30日通过 |
| 审计方式 | 原始gzip逐行读，SQLite只作可重建索引，8MiB数据库页缓存及32行对象缓存；按批实际编码/评分、按命令实际重放；没有把2万上限调大或改成抽查 |
| 恢复逻辑 | 预算前后、命令提交一半被打断、真实换进程；世界/人物/命令与不间断运行等价。三种证据前缀改写都会拒绝，保存好的断点不被覆盖 |
| 来源验证 | 每行选择的call_id/权重摘要与真实调用绑定；执行源、二进制、后端类别和模型身份记录在checkpoint/0.2。普通续跑拒绝变化；显式分支保留原根历史与原/新身份 |
| 目标终结 | 失败且未成功一步的旧子目标、本人已见过期的卖/教/委托报价、精确来源的零收益取消修炼可以结束；已接受仍运行的课程不会因旧报价过期被抹掉 |
| 回归与审阅 | 最新新包89项＋共享33项通过（此前86项为分块阶段）；Python审阅3个Important、条件原生审阅1个Important均RED→GREEN修复；新增分块存储审阅无阻断项，修复后不派重复复审 |

原checkpoint/0.1可由旧构建读取；缺少来源或历史摘要时不能自动声称新版严格恢复。新协议明确拒绝未知证明，早期调试断点若需迁移须另记分支/证明。硬中断最多回退到上次周期断点，不承诺每条指令或断电时零损失。

## 3. 真正训练了什么

已完成两轮新增AMD GPU训练，各3容量×3初始化，共18次；原v1的36次另存，总54次。实际device=privateuseone:0，40步CPU/GPU数值探测通过，参数/梯度/优化器张量在GPU，无静默CPU回退。训练配置仍FP32、1200更新、batch64；CPU只校验、导出和当前轻量推理。

第一轮[数据](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/datasets/sp1-repair-v2/manifest.json)为7090训练/3710验证；第二轮[数据](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/datasets/sp1-repair-v2-long/manifest.json)为9839训练/5210验证，共15049有效决策。根历史仍训练14组/验证3组；追加32/128/500人的72h真实训练轨迹及独立500人72h验证轨迹，恢复/分支不跨组。对手来源改为独立种子哈希，不再跟初始持货i%4绑定。

第二轮让第一轮网络真实进入三日处境，包含48h报价过期与后续重评，再补样GPU纠错。早期24h数据的508维编码/行动语义兼容，原来源保留；未把验证样本塞进训练。标签为npc-policy-rubric/0.3自动未审建议，**不是人工金标**。第一轮generation.json的旧硬编码描述字段已显式纠正，并保留generation.original.json，实际行标签/数值manifest一直是0.3，没有改原轨迹掩盖来源。

[最终模型](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/checkpoints/sp1-v2/manifest.json)为128×64、73472参数、seed47，来自gpu-repair-v2-long。预先冻结[选型标准](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/configs/selection_repair_v2.json)：因果与偏好通过、真实结果人数相对基线不降超过5个百分点，再取自动取舍差距最优≤0.02的最小网。不是只挑教师准确率最高的网。

## 4. “会改路”有哪些实际证据

同seed1001、128人、稀缺4、growth偏移-40、公告延迟2、24小时，旧权重和新权重都运行在修复后的执行底座；[最终对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v2-long-validation-behavior.json)：

| 检查 | 旧模型 | 最终新小模型 |
|---|---:|---:|
| 实际获得成长/交易/学成/加工或委托结果的人数 | 74 | 85 |
| 被拒绝步骤 | 523 | 457 |
| 12h内连续同类再次被拒 | 397 | 229 |
| 被接受的等待动作 | 11 | 11 |
| 没有任何被接受步骤的人数 | 18 | 0 |

连续同类受阻减少约42%，实际结果人数增加；没有靠全员等待降低拒绝率。重复受阻是诊断指标，其中仍有合法竞争，不把每一次失败都当错误。学习/加工等单项不保证全部增加，三容量的原始事件与偏好取舍均留档；4名同K偏好反事实人物会改变所选策略，仍需人工质量评价。

实际例子：[104号人物记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-behavior-example-104.json)。0h加工遇到工位满，3h根据本人拒绝记忆改发教学报价；6h再试加工仍失败，9h改为修炼、12h继续在途。教学只是挂牌，没有他人接受证据，不能写成已赚到钱；重试仍被保留，改路不保证每次成功。

保留一个已知小缺口：临时失败降权目前按计划开始时刻粗估，前置多步后新发生的失败可能被低估；后续应版本化加入精确失败时刻，并同时让模型看到该字段，不偷偷用模型看不到的时间打标签。

## 5. 新500人、恢复及长窗口

最终模型/源码/新种子池在开封前冻结，见[冻结摘要](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/sp1-v2-freeze.json)。19001/19002/19003均500人、不同资源/偏好/消息条件，原9001池已见，不算本轮新盲测。[矩阵](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/configs/blind_repair_v2_frozen.json)。

三个新世界均完整运行24h，所有500人都有真实新网络选择和实际提交，独立审计无错，并生成最终可读断点。采集墙钟分别30.71/33.13/28.94秒；这些新种子不能与旧9001三个世界当作严格同输入性能比。固定输入的位级编码比较和同seed128人对照分别在上文，3D未加入。

公开入口的500人换进程恢复：6h连续运行，对照2h中止＋4h恢复，最终W及所有人的K/目标/计划完全相同；500个历史选择不计新调用，恢复后所有500人各有新网络选择，审计无错。[v2记录](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-public500-comparison.json)。

第一版修复v2的月测仍**未通过**：500人、同seed1003/稀缺8/成长偏好+20，1800s运行护栏下推进576/720h（24日），61512次网络选择，含落盘1855.13s；原v1为234h。且单体快照在144h后超64MiB，虽保留最后好断点，不能声称最终状态可恢复。[原样保留的运行](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v2-month-1003/episode.json)。

该24日失败段现已用其原构建完成独立全量审计：61512次选择／61924条执行命令，errors=[]，1675.22s，仍不把24日当30日通过。[补全审计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v2-month-1003/audit.json)。

由这次实测触发原计划R2a/R1a：C++事务保留只追加的历史，不再每步复制；已验证历史只校验新增后缀，仍检查当前共享资产/占用/授权。恢复重新全验历史；内存不足回滚用预分配容器和不分配的交换。3000混合命令和完整存档对照相同，持续分配失败1800个位置中128个真实失败均不改原世界和旧回执。

快照改为parts/0.1不可变分块＋原子索引；先完整读回和验证再发布。人物、认识、目标、决策历史、旧事实页和原生状态全部保留。原单体64MiB/原生32MiB、10万事件/命令仍保留；新归档另设普通块8MiB/整组512MiB/2048块预算。复制存档必须带archive目录；运行时仍完整载入历史，尚非无限年限冷热执行器。

新执行构建沿用同一sp1-v2权重，另有[构建冻结](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/sp1-v2-fast-freeze.json)与新29001/29002/29003留测；不把纯存储/原生优化算成又训练了一轮。旧v2三日结果不覆盖，新构建日/月/年结果分开登记。

新构建三组日级均24h完整、500人真实新网络/500人提交、0规则回退、完整审计无错、最终分块断点可读。[日级汇总](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v2-fast-day-summary.json)：

| 新种子 | 真实新选择 | 至少一步被接受的人 | 交易／学费支付／委托结算 |
|---|---:|---:|---|
| 29001 | 2786 | 434 | 41／8／6 |
| 29002 | 3049 | 500 | 22／2／3 |
| 29003 | 2784 | 409 | 41／8／6 |

三组各有66/0/91人整日没有被接受步骤；这不是未用模型，也不能被工程stage_pass掩盖。真实有限资源允许失败，但这些人物的重复争用、可用替代路径与偏好是否合理仍需行为评价。输入隔离/资产因果通过不等同“每个人物都表现有趣”。三组采集墙钟30.38/36.03/28.18s，有旧长轨迹补审计并行，作为记录、不作严格空载提速结论。

parts/0.1的500人真实换进程对照也已通过：连续6h vs2h中止＋4h续跑，W和全部人物认识/目标/计划相同；500条历史选择另计，恢复后500人有新网络计算，审计无错。[分块恢复实证](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-fast-public500-comparison.json)。另做[完整逐行对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-fast-public500-trace-comparison.json)，decisions与execution两类整文件均相同；早期辅助JSON的same_execution只比过拒绝计数，不拿该字段替代逐行证明。

新构建月级已完整采集720h：76940次真实选择，含最后落盘1632.59s，最终断点可读且checkpoint_is_final=true。月末快照解码223.05MiB、37个块引用、最新代引用块压缩约29.77MiB（不含保留旧代的整个archive目录）；完整独立审计已通过：errors=[]、500真实网络/500提交、全部实际命令重放。年级现已从该月末断点开始追加8040h，累计目标8760h。

[同一24日状态核对](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-month-prefix-equivalence.json)已完成：同sp1-v2权重/500人/seed1003/资源/偏好/消息，旧、新构建在576h均61512次选择，完整W相同；全部人物K/目标/计划/历史仅归一化源请求命名空间后也相同。这使提速有相同行为/因果依据。旧24日1855.13s含落盘与新到24日进度1039.38s统计边界不同，不把两数直接除成严格速度倍数。

月级[完整审计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v2-fast-month-1003/audit.json)耗时1602.91s，RSS高水位1939.77MiB，重放77367条命令。采集与审计分别统计，未把重放当新模型参与。

年级累计测试**未通过**：从月末同一世界追加运行，到744h＝31日触发原生`event_limit`（100000条）。前720h／76940选择是历史；本次新增2918次真实网络选择、500人均有新计算，运行/载入/落盘219.78s，世界静态资产检查无错。没有提高10万条或抹掉事件；离8760h目标很远，年度中点重评仍未测。

中断发生在744h的一轮调度中途。最新完整断点也标744h，但其已提交选择数少于半轮后的诊断，因此checkpoint_is_final=false；保存同一时间戳不代表保存了整轮。恢复会使用744h完整断点，半轮记录保留供诊断，未当可恢复最终进度。[年级运行](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v2-fast-year-1003/episode.json)。整段独立审计已结束，但发现4项模型调用记录错误，见下节；年级仍未通过。

大档实际换进程恢复已通过全量审计：[对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-large-public500-comparison.json)。从223MiB月末快照追加1h，76940历史选择另计，366人产生366次新网络选择；decisions及execution与年级续跑头1h的完整前缀逐条相同，最终断点可读。不要把这1h说成500人都新计算；500人换进程6h对照另见前文。载入/复拷证据/运行/再次落盘184.49s，完整审计1592.52s，明确仍有大档启动开销。

内存口径：`rss_highwater_bytes`是Windows进程生涯高水位，同一进程复用会含之前的采集峰值。月审计期采样RSS峰1234.10MiB，进程生涯高水位1939.77MiB；大档续跑审计期2332.73MiB，进程生涯2924.33MiB。不是3D整机或专属审计峰值；GPU显存峰仍未知。月级archive保留所有旧代约354.72MiB，最新代引用块约29.77MiB不能冒称整个目录大小。

旧fast年段的[完整审计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v2-fast-year-1003/audit.json)完成，80284条命令重放、1448.84s，报告missing_call_request/native_input_digest/native_offsets/native_score_shape。根因是整批已推理，执行中触限后剩余请求还未逐人写入决策日志；资源静态检查无错不等于调用证据完整。旧失败保留，不能删实际绑定强行消错。

修复先完整登记已经实际返回的全批请求/选择，再按原顺序执行。一个被计算过的选择可能还没有尝试命令，不把它冒充成功或履行。8人受控中断反例从“8次计算仅2行”RED到全8行且审计无错，安全断点仍为0h；正常预算/执行顺序/特征不改。配合标量复制，新89项策略＋33共享回归通过，已用独立v3执行构建复验。权重仍sp1-v2，未把纯执行修复算新训练。

执行v3在[冻结摘要](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/sp1-v2-execution-v3-freeze.json)后使用新39001/39002/39003三组，各500人24h，全部真实新网络/提交、全量审计无错、断点可读；采集约20.81/24.50/20.23s。它们是新种子，不与原组时长直接相除。

从旧月末断点明确登记同根执行分支后，新版仍到744h触10万事件；记录79867条，其中76940历史、2927本次，所有500人均有本次新计算。载入/运行/落盘190.74s仍单列，未把旧30日算成本次推进。[相同状态对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v3-hour744-equivalence.json)：完整安全断点选择数同为79508、全部人物及原生快照相同、触限后部分World也相同。旧实际79867绑定只记录79858行，漏9条；新实际79867绑定完整记录79867行。修复没有靠改变人物或资源绕开错误。

执行v3该段[完整审计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-v3-year-1003/audit.json)已通过：80284条执行命令重放、79867条选择及完整实际调用匹配、500人有本次新计算，errors=[]，耗时1309.73s；采样期RSS峰1573.70MiB，进程生涯高水位2188.65MiB。因event_limit，整个年级运行仍status=incomplete、stage_pass=false；“该段因果/调用无错”和“全年未过”同时成立。

汇总见[长窗口原始统计](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-long-window-summary.json)。本轮R1—R5及条件存储/拷贝/记录修复已实施；R6日/月级工程通过，年级未通过。下一工程项是原生/Core执行历史冷热分离及父证据段引用，随后按同一规则复验；没有把规划成文当冷热执行器完成。新权重仍只支持早期课程，实际玩法质量和M5—M8仍待后续。


## 6. 运行入口和边界

[入口说明](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/README.md)。新局默认sp1-v2；恢复默认读取断点所用模型和后端，不默默换成最新权重。示例：

```powershell
./prototype/npc_policy/run.ps1 -Mode Play -Population 500 -Hours 24 -Seed 27002 -Output prototype/npc_policy/runs/my-v2-world
./prototype/npc_policy/run.ps1 -Mode Play -Resume prototype/npc_policy/runs/my-v2-world -Hours 24 -Output prototype/npc_policy/runs/my-v2-continued
```

Hours在恢复时表示追加时长，根世界不变；同一输出目录只用于一次运行。若确要升级代码/模型后接旧断点，用显式BranchOnChange，记录分支，不把旧调用统计成新思考。旧v1原型存档没有新证明的不能不经迁移直接冒称严格恢复。

审阅保留的小缺口还包括：实验build_fast.ps1默认测试不自动选择fast DLL，本轮已显式运行原生对照/故障测试并对正式DLL跑共享回归；读取端缺块/解压及累计超限有防护，但仍缺三条直接负向回归。断电、并发目录和其它OS未验证。

本轮仍是单地点修炼/材料/加工/交易/教学/委托早期课程。突破疗伤、持续修炼资源用途、谣言借贷、地图组织、战术、人口/3D和人类认可的行为质量都没有因此完成。下一任务依[阶段复盘](../../../development/STAGE_REVIEW.md)，不盲目加大网络或先上长期RL；普通生活继续背景处理。

时间单位澄清：本压力测试的“年级窗口”沿原验收固定8760h＝365日；成长Core的一游戏年仍为360日，寿元/成长计算未修改。二者不是同一个常量，报告优先列实际小时/日，不把365日测试改写为寿元年定义。


## 7. 为什么世界模拟仍慢，GPU能否加速

当前GPU负责训练（AMD DirectML，新增18轮）；世界推进由CPU上的Python/C++执行，部署推理有CPU和GPU两条路径。DirectML提供机器学习张量算子，不会自动把Python字典/C++事务/JSON或磁盘记录搬到GPU。[官方介绍](https://learn.microsoft.com/en-us/windows/ai/directml)。

一个月500人的1632.59s是采集/模拟/最终落盘；其后的1602.91s是独立完整审计，单列，不是世界又推进了一月。27分钟不是500人CPU模拟的固有成本，而是此原型仍有大量随历史增长的处理。

从真实月末断点推进同一500人一天的[cProfile诊断](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-profile-large-day.json)，不含起始载入、训练标签观察回调、轨迹写盘、周期存档或完整审计，W与原年级744h完整断点相同：

| 环节 | 该诊断累计秒 | 含义 |
|---|---:|---|
| 个人观察/认识整理 | 59.54 | 历史记忆、闭单、公告等；大量标量递归复制 |
| 共享原生命令 | 40.54 | 2568次，包括事务备份/校验/拒绝；不是2568次神经推理 |
| 世界推进 | 8.25 | 24次advance |
| 世界状态生成与JSON读取 | 8.22 | 24次整段state |
| 策略适配总段 | 13.16 | 含个人结构投影、编码、解码及评分 |
| 其中：真正网络评分 | 0.063 | 24批，已包含在上一行，不能重复相加 |

全流程约141s带剖析及并行审计干扰，仅定位用；全程序deepcopy累计56.52s与多个调用链重叠，不能再与观察时间相加。单把0.063s评分换GPU无法解决其余成本。

据此追加CPU优化：不可变标量复用、可变行及嵌套数据保持独立副本。固定500人输入reference/fast/fast/reference用时2.527/0.562/0.570/2.140s，K逐值相同；[微基准](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-observation-copy-benchmark.json)只支持观察段约4.1倍，不支持整月4.1倍。[优化后同一天诊断](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-profile-large-day-v3.json)约63.98s，W仍相同；两次诊断上下文不同，不直接除成正式整日倍数。

GPU世界模拟可以研究，适合把大量类似更新组织为连续数组、一次批量计算，或并行采样更多独立训练世界。当前先做已测的CPU历史/事务/快照成本；再以同一规则、相同输入和完整后果比较CPU向量化与GPU方案。GPU测试必须计数据搬运、同步、提交与3D争用；复杂分支和频繁传输可能抵消内核收益。[GPU性能原则](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/)。此处引用原则，不宣称当前AMD实现了CUDA模拟。

已有[旧部署对照](NPC_POLICY_REPORT.md)：500人纯评分CPU21.557ms、GPU3.172ms；完整24h世界＋载入，CPU推理方案67.85s、GPU推理方案72.28s，两边世界规则都仍在CPU执行。它是旧构建的事实，不拿来替代本轮新构建比较；说明部署应看端到端，GPU训练优先不等于每段逻辑都必须上GPU。

本轮[最终证据核对](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/repair-final-verification.json)：源/模型/配置摘要匹配，89＋33回归通过，相关本地文件链接有效；所有实验进程已结束。全年未过和原生冷热待实现状态保留。
