# 共享世界专用策略网络与历史SP1入口

2026-11-23定稿（训练／验收实际运行于2026-11-22）：最新 **v5.5** 工程／训练实验采用504维、先选目标再选动作，已接通实际教学／双人合作、三地点旅行、有限采集及组织加入／贡献／退出。七份GPU权重（4份R1、2份纠正、1份100次更新的新鲜经历重放）身份／加载有效；仅选中 **R1/64/619** 作实验观察模型，旧默认保留。100次回放候选退步，两份成功模仿纠正模型均退化为全等待，均未采用。已执行验收但能力／性能未达标：真实Edge、同一8人终档在两个全新进程中的精确接续，以及500人终档跨进程精确接续通过；500人预算内仅推进8模拟秒，8天目标失败；人格反事实0/56对改变语义选择，本次预算内自主教学／合作完成均为0。500人终档恢复在预算测试后另行核验通过，不计入600秒测试耗时。训练／工程检查有效不等于产品能力通过；完整治理、战斗与高阶技能未实现。范围见[v5.5架构](../../docs/technical/prototype/NPC_DECISION_V55.md)，证据见[训练与验收结果](../../docs/technical/validation/MIND_V55_TRAINING_REPORT.md)。

v55独立入口（项目根目录、既有Python环境；以下为已选R1/64/619实验观察模型，不更换旧默认）：

```powershell
.\prototype\policy_learning\round2\.venv-gpu\Scripts\python.exe -B -m prototype.shared_world.observer.play_v55 --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json --port 6766 --seed 55008 --count 8
```

打开当前运行的 [本机观察台](http://127.0.0.1:6766)。真实Edge操作验收已通过，可加 `--spectate` 纯旁观；同一8人终档的两个新进程及500人终档跨进程精确接续通过；恢复测试在预算后另行执行，不计入600秒耗时。浏览器通过不等于NPC能力／500人持续性能通过；下文保留前置版本运行记录。 [2026-11-23宿主只读服务确认](../../docs/technical/validation/data/v55-service-20261123.json)记录在线服务匹配已选R1/64/619。

前置实验（2026-11-21）**v5.4** 已实现共享个人处境、版本化方案与真实社会义务，完成两容量×三种子GPU继承训练、2D浏览器及500人验收执行。旧能力保留通过；借还循环、后果预测与持续性能仍有未通过项，旧默认保留。新代码为 `*_v54.py`，使用独立 `prototype.shared_world.observer.play_v54` 入口。[该版报告](../../docs/technical/validation/MIND_V54_TRAINING_REPORT.md)列出权重、来源、恢复和质量边界。

2026-11-20：用户明确恢复本轮训练，**新增 206 维个体心智 v5 首片，继承 511 并实际 GPU 训练 64×32／128×64 两种容量**。[本轮训练与运行报告](../../docs/technical/validation/MIND_V5_TRAINING_REPORT.md)为最新实验入口；旧权重与默认不替换，完整人格和自然资源闭环未通过。以下 SP1／511 说明保留各自历史接口；旧计划不自动继续训练。

148 维 511 固定入口为 access_runtime/access_experiment；新 v5 使用 `shared_world.observer.play --model` 和独立 `model_v5` 加载器。下方 sp1-v2 默认和 run.ps1 示例属于旧 SP1 接口，不能用来加载 511 或 v5。

当前默认模型sp1-v2，执行代码为v3（完整登记批量结果、标量复制优化）；[三个问题的通俗修复报告](../../docs/technical/validation/sp1/NPC_POLICY_REPAIR_REPORT.md)记录性能、恢复和改路的实际结果。

首版已实现个人K投影、15种策略/有限条款候选、持续目标/授权计划、真实共享轨迹、GPU模仿与两轮自身处境纠错、ONNX/C++及GPU推理对照。默认一次500人、无玩家输入。完整修仙产品仍待SP2—SP4扩充。

- [实际训练/行为/性能与缺口报告](../../docs/technical/validation/sp1/NPC_POLICY_REPORT.md)
- [完整主计划](../../docs/development/plans/training/2026-11-01-npc-policy-training-master.md)、[执行账本](../../docs/development/ledgers/2026-11-01-npc-policy-training-progress.md)
- [接口](../../docs/technical/prototype/NPC_POLICY_INTERFACE.md)、[独立验收](../../docs/technical/validation/protocols/NPC_POLICY_EVALUATION.md)
- [原封存种子基线](configs/sp1.json)、[实际GPU配置](configs/sp1_gpu_v1.json)、[冻结选型标准](configs/selection_v1.json)、[正式盲测矩阵](configs/blind_v1_frozen.json)
- [当前任务队列](../../docs/development/STAGE_REVIEW.md)

## 运行

项目根目录PowerShell，使用本机已有隔离环境；不自动下载、生成或训练。

```powershell
# 测试（需已有世界/评分器DLL）
./prototype/npc_policy/run.ps1 -Mode Test
# 无玩家共享世界；输出必须是新目录，实际保存每个人K/目标/计划/模型与执行记录
./prototype/npc_policy/run.ps1 -Mode Play -Population 500 -Hours 24 -Seed 17001 -Output prototype/npc_policy/runs/my-world-17001
# 明确选择GPU推理（不是GPU训练开关）
./prototype/npc_policy/run.ps1 -Mode Play -Backend gpu -Population 500 -Hours 24 -Seed 17002 -Output prototype/npc_policy/runs/my-world-gpu-17002
# 优先GPU训练新的三容量×三种子实验，不覆盖旧结果
./prototype/npc_policy/run.ps1 -Mode Train -Dataset prototype/npc_policy/datasets/sp1-repair-v2-long -Output prototype/npc_policy/runs/my-gpu-training
# 独立重放/审计已经存在的运行；重放不计新模型参与
./prototype/npc_policy/run.ps1 -Mode Audit -Output prototype/npc_policy/runs/my-world-17001
```

`auto`读取模型包deployment.json。当前CPU是实测后的轻量推理基线；正式训练全部优先AMD GPU。GPU批量纯评分更快，当前全链路主要耗在K/候选/编码/世界和记录，CPU/GPU推理都保留。GPU后端是PyTorch DirectML，未声称原生ORT GPU或含3D负载。

恢复同一个世界（Hours表示追加时长，使用新输出目录）：

```powershell
./prototype/npc_policy/run.ps1 -Mode Play -Resume prototype/npc_policy/runs/my-world-17001 -Hours 24 -Output prototype/npc_policy/runs/my-world-17001-continued
```

断点默认读取原模型/后端并验证代码、二进制与三种历史证据前缀。模型或执行版本变化会拒绝普通续跑；显式`-BranchOnChange`可记录兼容分支，原根历史不变，历史调用不当新思考。旧v1存档/早期checkpoint0.1仍保留原构建可读性，缺少新证明时不能自动冒称严格恢复。周期断点是完整小时边界，硬中断可能回退到上次保存；不承诺断电零损失。

## 数据、训练和恢复

`workflow.py --config ... --current ... --historical ... --output NEW`可复现clean-v3生成方法：完整17个训练/验证世界、当前/历史/规则混合、真实24小时轨迹及源码/二进制快照；盲测不进入生成器。`train.py`锁定数据摘要/GPU设备/曝光与初始化，`export.py`只从已登记checkpoint导出。旧PL1/PL2、旧共享Qwen运行及各轮历史模型不覆盖。

主要模块：contracts/encoding/candidates → teacher/dataset/aggregate/workflow → model/train/export → native/backend/gpu_backend → evaluate/run。原生编译入口为本目录build.ps1和../shared_world/build.ps1；导出使用已有CPU PyTorch/ONNX环境，不改变正式GPU训练设备。

每个episode包含initial/final.debug.json（世界真相，仅审计）、decisions.jsonl.gz（个人请求/实际选择/标签来源）、native_calls.jsonl.gz（真实计算）、execution.jsonl.gz（授权/回执）、people.json.gz、observations.jsonl.gz、可读world.save.json快照索引、archive不可变分块、episode/audit/memory.json。不能把debug真相接到模型输入。个人状态v0.3共享不可变旧认识页；checkpoint/0.2＋parts/0.1把完整快照分块保存，恢复先验全部摘要并实际读回C++内层。复制存档必须带archive及原始证据前缀，不能只复制索引；运行时仍完整加载历史。旧SHARED2/个人v0.2显式兼容，不假造缺少的修炼来源。

标签是heuristic_k_only_unreviewed，rubric0.3自动建议，**不是人工金标**。修炼/墨工艺/有限材料/交易/教学/委托有真实执行；突破疗伤、多地点组织、欺骗借贷、战斗、长期人口和3D尚无本版训练证据。日常吃饭住宿继续背景处理。
