# v6.4 地方交易、争端与遗产旧约

## 世界与决策

地方交易结算使用从田地实际产出的稻米批次。出售和接单要求双方在谷地市场，途中暂不可交易，同一批次不能重复挂牌。八日受控对照中，开放路线实际成交七次，买方支出七枚钱币后停止购买。限行路线在五次通行后耗尽担保，两日无法采集，限行到期后恢复一次交易。全程保留采集、运输、挂牌和收付的世界事件。[八日对照](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/regional_market_v64.py)

区域交易的继承训练保存了 48 和 144 次更新的权重，按开发集误差选 144。训练样本包含同一快照的合法原生命令分支和显式标记的设计偏好。四组独立初态各运行 1500 模拟秒，父模型均无区域成交，训练模型在 `208521` 和 `208522` 各成交一次，另外两组均无成交。这是局部市场的自主闭环证据，尚不足以证明多地区经济能长期保持供需与物流。[市场留出报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-regional-market-corrected-20261201/report.json) · [权重身份](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-regional-market-corrected-20261201/144/manifest.json)

暂缓争端需要与既有共同义务绑定。对方可接受、拒绝或维持未回应。生效期间双方不能发起或接受彼此的切磋邀请。到期及提前退出恢复切磋权限，原债务仍由原有账簿处理。以真实借款和待回应的切磋邀请建立压力初态，六组各观察 360 模拟秒。父模型无暂缓提议，继承训练的 144 次更新权重产生四次同意、一次拒绝和一次待回应。训练留出使用受控压力，后续需要在普通世界检验出现频率与改道质量。[争端留出报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-dispute-20261201/report.json) · [权重身份](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-dispute-20261201/144/manifest.json)

遗产旧约由实际资产转移触发，接收者主动查阅才能得知去世者当时的未清偿款项。承认与拒绝各有独立回执，原债务当事人及原账簿保留。测试通过了旁人无权访问、读取前改变隐藏金额不影响模型输入、读取后金额进入模型输入、分支回应及存档恢复。年度权威交接诊断覆盖欠款到期、围绕履约安排闭关、原生死亡、资产继承和继任者自行查阅职务档案。受控夹具按原生 72 小时的控制力训练档位设置，并保留走路时间。[遗产回归](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/tests/test_estate_commitments_v64.py) · [年度权威交接诊断](../../../../prototype/npc_runtime_411_to_v6_4/prototype/shared_world/tools/authority_longevity_diagnostic.py)

遗产训练从市场和争端权重继承，用二十六个分离世界根采集原生命令和设计者偏好，训练、开发与留出分别为十二、六和八组。48 和 144 次更新后按开发误差选择 144。八组留出各观察 600 模拟秒，父模型有零次查阅，训练版八组均查阅。六组有未清款项，三组承认、两组拒绝、一组未回应。两组款项在继承前已还清，档案显示空记录。八组旁人均未看到旧约事件。同一快照、同一权重仅替换继承者价值和性格输入，分别出现自主承认和拒绝。留出初态有已经发生的继承事件，普通世界长期出现频率尚待验证。[遗产留出报告](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-estate-20261202/report.json) · [权重身份](../../../../prototype/npc_runtime_411_to_v6_4/prototype/npc_policy/runs/v64-estate-20261202/144/manifest.json)

## 本地 2D

用旁观模式和种子 `208613`，初态只有既有借款与切磋邀请。通过实际 HTTP 页推进 360 模拟秒，返回 16 条决策。双方自行形成生效约定，第三个角色的个人视图中有零条相关约定。页面脚本实际渲染了双方决策，存读档后世界时间、记录条数和当事人约定一致。区域交易页以种子 `208521` 观察五人和 1500 模拟秒，返回 106 条决策，一次原生交易成交一枚钱币。2D 提供地方交易、争端约定和遗产旧约的个人面板，另有开发者实际事件及决策记录。

遗产页以种子 `208719` 观察四人，实际页面渲染继承者的自主查阅和拒绝。玩家入口也验证了经同一个候选菜单查阅、承认以及保存恢复。可在下方命令添加 `--estate-weights "$runs/v64-estate-20261202/144/manifest.json"`，把末行改为 `--estate-demo --count 4 --seed 208719 --port 6818 --spectate`。市场页省略争端权重，使用 `--market-demo --count 5 --seed 208521 --port 6816 --spectate`。

在项目根目录执行 `PowerShell` 命令可复现。去掉 `--spectate` 可用指定人物进入玩家模式。

```powershell
$runs = 'prototype/npc_policy/runs'
& D:/anaconda3/envs/therock312/python.exe -B -m prototype.shared_world.observer.play_v64_expansion `
  --model prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json `
  --weights "$runs/v64-social-route-training/576/manifest.json" `
  --aid-weights "$runs/v64-aid-20261201-membership-driver/144/manifest.json" `
  --membership-weights "$runs/v64-membership-retention-20261201/144/manifest.json" `
  --shelter-weights "$runs/v64-shelter-information-driver-20261201/144/manifest.json" `
  --information-weights "$runs/v64-private-information-20261201/144/manifest.json" `
  --cash-weights "$runs/v64-organization-cash-corrected-20261201/144/manifest.json" `
  --market-weights "$runs/v64-regional-market-corrected-20261201/144/manifest.json" `
  --dispute-weights "$runs/v64-dispute-20261201/144/manifest.json" `
  --dispute-demo --count 4 --seed 208613 --port 6817 --spectate
```

## 长期验收进度

本次通过 62 项 v6.4 交互与原生世界回归，以及 54 项个人认识、异步消息和工作连续性回归。后一组覆盖消息送达唤醒复查、原工作继续与显式取消。遗产的 2D 证据来自实际本地 Edge 页面。[遗产旁观截图](../../../../logs/v64-estate-observer-20261202.png)

16 组留出保留原始种子与等长比较，首组已经生成三臂六小时报告，各臂中点恢复均精确一致。该组付费且学成的课程分别为 v6.3 两次、v6.4 初始化一次、v6.4 训练版零次。已有一门免费课在训练版完成，教师准备时间比 v6.3 晚 7865 秒。准备之前的同一时间窗口内，该教师的同行提议由 183 次增加到 379 次。这个轨迹暴露了既有承诺和新机会的优先级问题。第二组早前在计算详细决策轨迹指纹时出现内存错误。修复改用流式计算并按臂加载模型，嵌套数据、非 ASCII 内容及大输入与原摘要算法结果一致。保留中断轨迹，完整重跑第二组缺失的比较臂。[首组六小时对照](../../../../logs/evaluate-v64-heldout-route/known-teacher-198640/report.json)

500 人功能观察从 1145 / 21600 模拟秒的已校验存档恢复，现已越过 1321 秒和 6760 次决策。该任务绑定较早的私下信息扩展权重。叠加现金、市场、争端和遗产权重的独立 500 人短测，在第 100 次决策保存并跨进程恢复，最终跑满 60 模拟秒。500 人各作出首个决策并收到成功回执。完整交互的规模覆盖仍待长期验收。整个 v6.4 的产品采用仍取决于预登记的留出与陌生组合、个人连续性、普通世界主动性门槛。[留出目录](../../../../logs/evaluate-v64-heldout-route/suite.json) · [500 人长跑进度](../../../../logs/v64-open500-20261201/resume-verified-20261201.jsonl) · [新权重短测存档](../../../../logs/v64-open500-estate-smoke-20261202/checkpoint.json.gz)

产品范围中仍待完成的交互包括共同研究、扩展援救及伙伴撤离、组织创立与衰退、完整的势力争端以及长期人生中不同修行路线的联合验收。新增权重经过领域留出，教学退化尚需纠正。统一架构的联合训练和跨领域采用以计划第 4 与第 5 节为准。
