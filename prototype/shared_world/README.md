# 共享世界自主NPC验证原型

2026-11-05：**模型训练已按用户要求暂停，先完善游戏其他方面。** [模型阶段总结与恢复训练说明](../../docs/technical/models/NPC_POLICY_MODEL_SUMMARY.md)是当前模型入口；[分类实测记录](../../docs/technical/validation/README.md)保存各版本证据。旧计划中的“下一步”保留历史语境，不自动继续训练。

最新模型的执行入口为access_runtime/access_experiment，见模型总结。下方各D阶段命令保留对应版本范围，属于历史运行资料，不是暂停期间的任务；旧模型/规则/原生子集不能合并成完整产品验收。

D7.3统一网络有界入口：[实测报告](../../docs/technical/validation/UNIFIED_POLICY_REPORT.md)。纠错v2实际权重支持4/16/32人回放，保留个人K、候选选择、命令/回执、计划与续跑审计。这里还不是统一网络500人验收，运行及恢复方式见报告。

D7.2A入口：从仓库根使用既定GPU虚拟环境Python运行`python -X utf8 -m prototype.shared_world.tools.validate_responsive_continuation --output <全新目录> --count 16 --seed 57116 --days 400 --mode notice --delay 300`。`polling`为相同行动/资源的每日检查对照，`notice`只对本人目标相关且已送达通知重评；可选count32/seed57132。`--days 230 --cut-after 100`在100日后首次真实阅读的中途保存，再同mode/count/seed/delay、`--days 400 --resume <断点目录>`及新输出目录接续。输出含真实邮箱、游标、K/计划/模型与规则选择/实际钱物/原件回放，参见[契约](../../docs/technical/prototype/RESPONSIVE_CONTINUATION_CONTRACT.md)和[实测](../../docs/technical/validation/RESPONSIVE_CONTINUATION_REPORT.md)。新目标神经选择0，现有D6网只覆盖已有G1/生产段。

D7.1单World突破后接续入口：使用既定GPU虚拟环境Python，从仓库根目录运行`python -X utf8 -m prototype.shared_world.tools.validate_continuation --output <全新结果目录> --count 16 --seed 56116 --days 400`。可选count32；`--days 230 --cut-on-reading-after-day 220`在220日之后遇到真实借阅时于其中途保存，另一进程用同seed/count、`--days 400 --resume <断点目录>`和新output继续。旧D6模型只负责已支持的G1/生产选择，新借阅/理论目标明确为规则来源，非统一新网络。见[契约](../../docs/technical/prototype/CONTINUATION_CONTRACT.md)与[实测](../../docs/technical/validation/CONTINUATION_REPORT.md)。

D6真实信息网络入口（从仓库根目录，使用既定GPU虚拟环境的Python）：

```powershell
.\prototype\policy_learning\round2\.venv-gpu\Scripts\python.exe -X utf8 -m prototype.shared_world.tools.validate_information_policy --output prototype/npc_policy/runs/my-information-world --model prototype/npc_policy/checkpoints/g1-information-d6-v1/64x32-seed131.manifest.json --count 500 --seed 54201 --days 400 --scenario mixed
```

输出目录必须全新；`--scenario unknown`仅初始认识缺失，`mixed`另有有限真实坏料/假标/无标。`--days 200`生成断点，另一进程同参数加`--resume <断点目录>`、新output及days400接续。`start(inputs)`仅显式选料别名，程序不按隐藏效力筛货；所有模型/回执/逐份实际消耗和K/计划记录后全重放。省略模型为明确规则对照，`--rule-mode information`才是信息规则；旧D5模型为有标记的基线。见[D6报告](../../docs/technical/validation/G1_INFORMATION_REPORT.md)。这是G1信息子课程入口，非SP1/G1整合或全产品/年度/3D验收。

D5真实专网入口：`python -X utf8 -m prototype.shared_world.tools.validate_g1_policy --output <新目录> --model prototype/npc_policy/checkpoints/g1-policy-d5-v1/64x32-seed101.manifest.json --count 500 --seed 53101 --days 400`。省略`--model`为独立规则对照；`--days 200`产出断点后，以同参数加`--resume <断点目录>`、新output及days400实际换进程恢复。`--erase-dates`是声明的输入擦除压力测试。模型/数据/源码摘要必须匹配，不静默回退或覆盖旧结果；见[D5报告](../../docs/technical/validation/G1_POLICY_REPORT.md)。

D4入口：`python -X utf8 -m prototype.shared_world.tools.validate_procurement --root <新结果目录>`，默认16/32/500各400日及200日真实OS恢复；`--populations 16`只作小规模预检。`python -X utf8 -m prototype.shared_world.tools.audit_procurement --root <已完成结果目录>`逐条重新计算K规则/个人计划并核验采购来源链。复用相同D3初态，新增成套成交；规则/神经分开，见[报告](../../docs/technical/validation/G1_PROCUREMENT_REPORT.md)。

2026-11-03 D3新增独立规则课程入口：`python -X utf8 -m prototype.shared_world.tools.validate_supply --root <新结果目录>`；须使用已构建原生成长算子的环境。16/32/500各400日、200日实际换进程恢复，禁止覆盖已有protocol目录。新增药圃/有限工业投入/加工与真实交易复用D2同一World，G1网络选择0；[实测报告](../../docs/technical/validation/G1_SUPPLY_REPORT.md)记录小规模重试与500人筹备失败，不能当神经500人或完整原生状态验收。

一个C++共享世界，Python维护每人的认识、偏好、目标、计划和模型调度。没有玩家输入入口。验收依据是[共享自主验证契约](../../docs/technical/validation/SHARED_NPC_AUTONOMY.md)；实施与实测状态见[进度](../../docs/superpowers/plans/2026-10-31-shared-autonomy-progress.md)。人数、模型覆盖和正确性分别报告，不以500条输入冒充500人持续自主。

## 使用

项目根目录PowerShell，使用现有MSVC和Python标准库，不安装依赖、不训练或覆盖旧网络：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File prototype/shared_world/build.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File prototype/shared_world/run.ps1 -Mode rule -Count 500 -Rounds 48 -Seed 7
powershell -NoProfile -ExecutionPolicy Bypass -File prototype/shared_world/run.ps1 -Mode model -Count 500 -Rounds 24 -Seed 7
```

`-Output`指定一个尚不存在的结果目录；默认创建带时间的新目录。`-Scarcity 8`减少有限公共存量；`-PreferenceShift -20`改变成长偏好分布；`-MessageDelay 2`使公告/存量隔两轮才重新观察，自我状态与亲历反馈仍即时可知。

模型模式使用已有`D:/AI/gpu_inference_validation/tools/llama-server.exe`及`models/Qwen3-4B-Q4_K_M.gguf`，可用`-ServerPath/-ModelPath`替换。仅绑定127.0.0.1:8187，4个槽共享同一模型权重，结束关闭本次创建的服务。运行环境须允许本机HTTP；沙箱套接字拒绝不是模型决策通过。脚本不连接远程推理服务。

`-CacheRamMiB 0`默认关闭服务器额外的历史提示KV快照缓存，4个推理槽自身的KV仍保留。已安装服务器的`--help`标明普通默认值8192MiB（决策模型可设0）；早期模型诊断采用普通默认，出现大量缓存淘汰，后续对照显式记录该值。此项不是删掉NPC个人记忆。

模型世界运行结束后默认另做12次偏好诊断：相同个人K/候选，仅改变成长、财富、学习偏好，保存`preference_probes.json`。这些选择不执行、不计入500人的覆盖或世界运行负载，可用`-SkipPreferenceProbes`关闭。

每轮推进1世界小时；cold为500人首次选择；steady为受支持日程的持续运行；reevaluation额外让所有存活人物（含在途者）集中判断继续、取消或选择其他策略。每轮的执行采用确定的排队顺序；推理并发完成顺序不直接改变抢占优先级。大批同刻请求仍可能争抢同一名额，这是实际失败，不自动替人物改选。

## 关键字段约定

| 字段 | 类型/单位与含义 | 变化与行为作用 |
|---|---|---|
| `now/due/expires/next_review` | int64世界秒，1日86400秒、1年360日；T0为1000年 | 行动推进/精确事件边界改变；决定工期、年龄、占用、约定有效期和重新判断时点 |
| `actor/entity_id` | 0..N−1及对应`npc-N`，本世界内稳定；恢复校验与成长人物一一绑定 | 标识独立状态/知识/授权，不能按显示姓名认人 |
| `money/inventory/stock` | 非负整数；资金为灵石结算单位，库存依次炭g/黏合剂g/净水L/墨unit | 有限初始化、实际回收/生产/交易/托管/消耗；本人精确持有可知，他人不公开 |
| `offer` | 单调整数ID，maker/taker、kind/status、总价price、数量、期限及实际escrow | 卖方/委托人/教师先授权，对方另行判断；交割复核真实库存和时间，报价不是凭空物资 |
| `job.command_id/commit_sequence` | 启动命令ID/材料投入事件序号，仅执行与存档数据 | 与收据、原料账本及产出记录互证，阻止坏档把等待改成免费制造；不送入策略输入 |
| `K.version/observed_at/ongoing` | 本人观察版本、各类观察时间、本人在途内容/期限/中断后果 | 直接观察/公告/本人反馈更新；旧公告保持旧时间，缺失信息为unknown/None，不补0 |
| `K.experiences` | 按对方稳定ID累计本人亲历事件种类/次数 | 为合作/拒绝/再交易提供认识，旁观者不获知；没有条目表示缺该证据，不是全局信誉为0 |
| `goal` | kind/status、建立时本人状态、关联命令/报价及完成证据 | 模型/规则选择及真实结果更新；提交请求只算awaiting_result，关联结果被本人观察后才完成 |
| `plan` | steps≤16、整数cursor、现金/时间预算、累计cash_spent、源decision/K版本 | 有效策略可执行后续步骤；花费累计不重置，阻碍/超时后重评；当前预算≤12灵石/2日为测试配置 |
| `source/model_executed` | 来源枚举；model_executed为是否成功执行过模型步骤 | MODEL_NEW/有效复用/RULE_BASELINE/FAILURE_FALLBACK分开；严格成功覆盖与实际模型响应人数分别报告 |

在途制造遇寿尽不产出，已耗材料保留实际损失，托管未赚酬金退回；阶段满及时释放成长任务。成长、死亡、工期和约定边界共同推进，整段/分段及恢复后结果须一致。完整继承、追索与百年人口演变仍在后续。

## 范围与数据

- 成长复用`cultivation_core`：采用v0.14绑定的功法/炼气阶段，真实年限、精确进度余数与寿元；满阶段停瓶颈。
- 物资采用v0.8的`proc.ink`：1000g炭、100g黏合剂、1L净水，工作1h产200单位墨。构建核对精确来源，不允许来源变更后沿用旧参数。初始合格质量是明确夹具前提，本版不模拟隐藏污染/检测。
- [profile.json](profile.json)单独版本记录新测试配置：有限初始持有、公共无主回收缓存、1工位、有限修炼席、8h简化配方教学、报价和委托条件。它们是游戏测试选择，不是原著事实或完整地区的生成结果。没有补货/再生，库存耗尽可使路线不可行。
- 全员处于同一共享地点，现场工位/存量和公告可观察；他人资金、库存、已学内容、目标和计划不公开。多地点移动、完整单位学习体系、品质生态、G1/战斗/3D和百年人口接续均未实现。
- 买卖由实际卖方报价、买方另行判断；卖方没有承诺无限库存。委托在提出时托管材料和酬金，承接者实际占工位、投入时间，完成才领酬；取消制造不返还已消耗原料。教学双方投入8h，费用按本版条款在开始支付，中断不自动补学或退款；本版不模拟后续追索司法。
- 原始W调试出口`native.state()`与个人K分开；模型后端不持有World。候选只消费K，含旧信息时可合法尝试后失败。K未知的他人状态标记unknown，不补成0。
- 所有人有独立偏好，能选择多种策略；规则评分只是调试对照，不作为唯一正确行为/训练标签。目标完成须直接观察到进展，提交报价/请求仅算等待结果。

## 结果文件

| 文件 | 内容 |
|---|---|
| `report.json` | 逐人模型覆盖、来源、交互/失败、守恒与信息反事实、三阶段及全链路耗时 |
| `people.json` | 每人K、偏好、当前/历史目标、条件计划、预算、下次重评与执行记录 |
| `decisions.jsonl` | 本人K版本、候选/选择、真实请求与模型回复、排队/编码/推理/解码与回退原因 |
| `execution.jsonl` | 实际步骤/收据、决策引用、模型新选择/策略复用/规则/回退来源 |
| `initial.debug.json` / `final.debug.json` | 明确标记的世界真相，含资产/托管/占用/双方交互事件，不进入模型请求 |
| `world.save.json` | C++完整世界（含成长余数/动作/收据）和Python认识/计划/RNG的版本化快照 |
| `memory.json` | 按秒采样的原型/模型进程RSS、整机RAM及整块显卡专用内存；含其他程序占用，不能冒充本模型独占显存 |
| `audit.json` | `inspect_run.py`后评估逐人成长/受阻/等待，并按记录命令重放至完整原生快照相同；重放不计新自主决策 |

若当前原生二进制与记录哈希不同，默认重放会拒绝；明确使用`inspect_run.py <结果目录> --allow-native-revision`可作跨修订核查，另写`audit_patched.json`并记录双方哈希，不覆盖同版核查。

personal-view/0.2包括本人在途事项、剩余期限、中断后果、已接受约定及本人亲历的交易/履行/中断记录。对方未被本人观察到的经历不会变成全局声誉。shared-autonomy-save/0.2里的旧personal-view/0.1可读取，下一次观察刷新；SHARED1旧世界格式仍拒绝。未记录的经历不补成“从未发生”。

尚无用户确认的等待/快进速度阈值。需要结合模型覆盖、长期受阻、无进展、资源竞争及真实等待判断；正确性通过不等于行为质量或游玩体验通过。

G1领域参考执行器另见[首片报告](../../docs/technical/validation/G1_EXECUTION_REPORT.md)；入口python -X utf8 -m prototype.shared_world.tools.validate_g1。它直接读取已采用的v0.5/v0.8/v0.12参数，独立验证共享领域因果，尚未成为本原生500人入口或旧策略网络支持的动作，不转换早期修为、不更换默认模型。

D2已在同一权威状态接原生无状态成长、控制练习与调息，见[准备课程报告](../../docs/technical/validation/G1_PREPARATION_REPORT.md)。新DLL由build_growth_math.ps1构建到build_g1math；课程入口为python -X utf8 -m prototype.shared_world.tools.validate_preparation --root 一个尚未存在的结果目录，拒绝覆盖已冻结证据。规则16/32/500及恢复通过，未调用旧策略网做G1，也没有将整个状态迁进C++；新鲜材料供应与持续重试仍待下一包。


## D7.2B 完整筑基卷实践入口

[契约](../../docs/technical/prototype/FOUNDATION_PRACTICE_CONTRACT.md)、[报告](../../docs/technical/validation/FOUNDATION_PRACTICE_REPORT.md)。继承D7.2A，不改旧运行入口和默认网络。使用既有GPU虚拟环境（此处载入旧网络推理，没有新训练）：

```powershell
./prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe -X utf8 -m prototype.shared_world.tools.validate_foundation_practice --output prototype/npc_policy/runs/MY-NEW-WORLD --count 16 --seed 58216 --days 400 --access-mode standing --practice-source
```

输出目录必须不存在。省略`--practice-source`保留原缺实操来源分支；此开关是有限配套来源夹具，不能当免费获得配套的游戏动作。`--access-mode segment`使用逐段授权参考策略。所有新增目标明确规则来源，旧D6网络选择单列。

实际练习在途恢复：首进程指定`--cut-after 100`，找到100日后的首次实际练习并在中途停止；另一个新进程用相同配置、全新输出目录和`--resume 原目录`接到400日，第二次不加cut参数。若找不到实际在途则不能声称恢复验收通过。保存World、K、个人计划/订阅/邮箱游标和旧选择前缀，重放不算新自主。
