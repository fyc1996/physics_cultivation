# D7.3 统一多目标策略接口与首批课程实施计划

> 使用 executing-plans 和 TDD，在现有工作区延续用户已批准的计划；旧D6/D7来源、权重、数据和证据冻结，不提交推送。

**Goal:** 让一个版本化策略接口同时表达G1筹备/信息/生产交易与筑基后的来源、学习、控制和积累；审核课程后才优先GPU训练，实际运行单列模型/程序/规则来源。

**Architecture:** 继续PracticeWorld一个权威状态。独立unified_policy生成K-only动态候选和个人计划分支，显式选择绑定后程序提交原有命令；独立课程/后端不拼接旧模型输出冒充统一模型。

**Spec:** [统一策略契约](../../../technical/prototype/UNIFIED_POLICY_CONTRACT.md)、[能力映射](../../../technical/prototype/D7_CAPABILITY_MAPPING.md)。

## Global Constraints

- 160h理论/480h实践/三项检验/独立控制与8h日上限不变，缺来源仍不能凭模型预测学会。
- 输入只读个人K/已知偏好/旧计划与真实既往回执。候选不接受World，不查未获知身体/别人库存，不把未知编码成无。
- 偏好不当物理禁令；保留等待、取消与多个合理顺序。输出引用稳定候选ID和观察摘要，拒绝错人/过期/改写候选。
- 旧58xxx只能开发训练/验证，按世界种子成组，派生分支不得跨组。标签是明确工程启发式，不是人类金标或最优长期收益。
- 数据必须绑定已通过的实际轨迹/原始K及反馈，反事实偏好单列，未执行的候选不能算实际履约。课程覆盖不够就不正式训练。
- 训练优先既有AMD GPU/DirectML，无静默CPU回退；不改默认。500前先处理满额唤醒/历史访问成本，不以本包代替500/年度/3D验收。

## Review Focus

- 隐藏真值变化时K相同须保持候选/编码相同；未知与已知0分别编码。
- 候选列表重排仍靠稳定ID解析，原对象/期限/价款不可被模型覆盖；只提交选中计划，真实失败回执必须保留。
- 筑基卷练习与控制两条顺序都可选；低预算偏好不能让可付报价物理消失。
- 训练/验证世界组隔离、原件篡改/特征/标签不一致拒绝；不可把结果倒灌本次输入。
- 模型失败不静默换规则，程序在途等待不冒充新推理；新能力覆盖与旧G1回归分别评价。

## Tasks

- [x] Task1 RED→GREEN：unified_policy.py 的候选/编码/选择绑定/反馈接口；兼容已执行的G1与接续动作，测试隔离/多方案/拒绝和独立计划。
- [x] Task2 RED→GREEN：unified_dataset.py 从D7.2B已审计轨迹提取真实K与旧计划，按世界成组、按阶段限额采样并重新生成候选/多方案标签；独立复核原件/数值/类型/来源与覆盖后输出准入报告。
- [ ] Task3 条件执行：课程审核PASS后unified_backend/train.py真实GPU三初始化，旧能力离线回归、CPU/GPU同权重校验和新59xxx小规模预检/恢复；记录覆盖与行为缺陷，更新队列。若课程仍缺关键反馈/方案依据，先补合法课程，不以训练轮数替代。

## 执行账本

Ruling: 延续已获批准的D7.3，不再次请求设计确认；沿用现有未提交工作，不移动/丢弃前两轮成果，不自动发布。候选保留旧D6特征语义，但新网络协议独立版本，不加载旧权重当统一网络。

Pre-flight: Task1候选分支→Task2数据→Task3后端共用schema/特征摘要；数据只用实际个人K，现有World和校验器不改。训练样本来自已开世界，因此验证只作开发检验，正式泛化须另冻新种子。500性能门槛独立，避免先启动无预算的大运行。

Task1 complete: 14接口检查RED→GREEN；统一117维候选编码、稳定绑定、独立分支/真实反馈。额外检验实际失败反馈与unknown委托掩码、满P缺检验不能奖励重复旧检验。
Ruling: 个人K的evidence.meridians=unknown以及本人PracticeEnded.effective是合法未知声明/实际反馈，不能按字段名称一刀切删除；只在这两个明确作用域允许，真实meridians数值仍拒绝。19接口/数据检查GREEN；课程正在生成，未准入前不训练。

Task2 complete: v4实际2248训练/481开发验证帧，按世界组隔离；全部原自主轨迹行号/K/旧计划/实际回执绑定及新脚本World原生命令/观察全回放、候选/张量/标签独立复算通过。课程覆盖12类情境；16条训练/16条验证独立信息观察，训练284次明确重复曝光不算新自主。
Ruling: v1/v2暴露未知材料读取/在途/权限稀有样本缺口；v3加强阶段保留及曝光平衡。随后发现目标仅在元数据而未参与新网选择，补真实active_goal、已知掩码/持续性，14→15接口检查RED→GREEN，最终独立127维v4准入。旧v1—v3不作当前训练依据，无训练前缀混算。
Ruling: 原始K同时重算数组不能独立证明来源正确；新增原始轨迹行号/摘要/观察/计划/回执与脚本完整World重放检查，伪造K即便重算标签仍拒绝。补新的准入信息独立观察数门槛，不能重复一帧过关。
Task3 in progress: 三初始化GPU与新59xxx小规模实际统一网入口已备，25项新检查已实现；最终仅一次独立审查后冻结来源，不修改默认，不提前跑500。

Final review: 单次独立审查完成，3 Important（origin元数据可伪增独立观察、准入信任未复算反馈计数、生产角色缺自愿突破）均RED→GREEN单轮修复。严格origin schema/规范身份、全部覆盖计数独立复算、实体资产驱动生产与自愿G1候选；不因角色/境界永久锁定职业。自审另补uint8 mask可绕过验证，错误dtype/shape在GPU前拒绝；相关完整loader负例均复现旧缺陷。
Ruling: 生产保留检查只要求真实可行工序，不为尚无草药的炼制者生成假生产。增加合法的筑基生产者T0脚本及实际照料记录，仍无免费理论/掌握/控制。最终33新检查GREEN；v4只作历史诊断，未训练，v5重建后再冻结GPU。

最终冻结：v5独立审核2250训练/483开发验证（24候选上限×127特征）全部PASS，原B35来源及默认模型不改。完整279策略＋172共享＝451 GREEN。单次审查3 Important已修复；额外mask类型缺口也有完整loader RED→GREEN。正式GPU配置64×32、种子211/223/227，启动于checkpoints/unified-d73-v1；未将测试/probe或数据重采样计为新自主。新59xxx行为预登记第一权重211，不能按新世界结果挑权重。

Task3首轮实证：3次实际AMD GPU训练、6条实际OS路径及练习在途换进程恢复/完整回放通过，9627次新增统一网选择（其中6641次新目标）。但首权重211的4人两名理论完成者均只有24h实践、控制69/70，0掌握/0积累；同初态规则2掌握/2积累。16人模型1掌握/0积累，权限阶段离线命中0/2。完整性PASS、行为NEEDS_CORRECTION分别登记于d73-unified-joint-v1/final-verification.json，不能用整体97.3%标签命中率宣告行为完成。

Task3定向纠错（继续当前任务）：v1代码、课程、权重与59xxx证据全部冻结，独立v2协议134维增加已学当前卷的控制条件掩码/缺口/满足、已知约定持续性/期限和可见普通席位。物理动作不封顶，不加钱/书/工具，不改160h/480h/检验。v5原件＋59xxx真实跑偏K/旧计划/实际回执＋原脚本真实占满/释放席位继续组成可回放课程；标签仍只读选择前个人K，多答案而非模型自标。59xxx已开为开发，禁止再称盲测；新60404/60416在运行前登记，首权重311，三初始化311/313/317优先GPU。单次独立审查已结束，后续修正用失败测试、独立loader和完整重放验证，不另发二审。

- [x] Task3a：新特征/回归负例、原件严格绑定/覆盖复算/真实占位课程审核。
- [x] Task3b：独立v2 GPU三初始化、分阶段离线回归、CPU/GPU同权重校验。
- [x] Task3c：新60xxx 4/16人对照、原无来源分支、真实练习在途恢复与完整World/K/选择/约定/资产回放；如仍跑偏明确失败，不强迫成功。
- [x] Task3d：整理首轮负面与纠错结果、压缩可追溯证据及更新主计划，下一包才做精确语义性能优化/500人预算与混合联验。


Task3 final (2026-11-04): v1 integrity/recovery PASS, behavior NEEDS_CORRECTION; preserve. v2 targeted course and GPU training311/313/317 plus six actual 4/16-person OS paths PASS. First predeclared seed311 used. 4-neural 3 mastered/2 growing; paired rule 2/2; 16-neural 2/2; absent source 0. Exact cut/resume/fresh replay and no fallback. 10,245 neural +1,380 rule new choices; 7,195 new-goal neural. Across two cohorts six actual GPU trainings and 12 OS paths. 462 regressions (290 policy/172 shared). Finite-fee theory stalls and first-seed consent coverage remain; unified500 not validated. Next: budget/consent correction admission, equivalent state-cost profiling/optimization, then frozen-seed unified500 cold/stable/concentrated review.

## Next execution package: paid study completion and consent coverage

**Goal:** use the learner's visible money, quoted fee, remaining theory hours, daily study limit and consent expiry to choose study duration/renewal with a clear estimate of what remains affordable. Preserve paid short study as a legal choice; let actual payment, quota and expiry rules decide the outcome.

**Scope:** personal observation/feature and engineering-rubric correction only, then a separately versioned course/checkpoint/runtime. Preserve v1 and v2 hashes, checkpoints and rollout evidence. Do not select seeds or weights from previously opened validation results. Rule baseline remains separately tagged; never fallback silently.

**Order and gates:**

1. Add red cases for (a) exact known K after an interrupted/sub-day segment, (b) exact remaining full-study cost with insufficient funds, (c) long-lived repeatable consent versus expiring single offer, and (d) unknown expiry/terms. Unknown stays masked; counterfactual money/fees never alter W.
2. Define unit-safe known features for quoted cost, affordable full sessions, remaining theory and consent horizon. Derive only from the actor's own K and active proposal. Keep a paid short session among candidates; teacher scores may favor waiting/renewal when spending now predictably prevents course completion, with multiple acceptable answers when expiry or income opportunities create real tradeoffs.
3. Extend actual course rows from bound v2 observations and receipts; add only replayable, finite-money/actual-offer cases. Recompute labels from pre-choice K, bind parent trace/rows, replay World commands and independently audit masks, groups and counts. No free money, altered fees, new book or lower hour requirement.
4. Train three new GPU initializations under a fresh protocol; predeclare the first checkpoint and untouched seeds before opening worlds. Check fee/consent cases separately from aggregate accuracy.
5. Run paired 4/16-person neural/rule and no-source paths with an actual paid study mid-session cut/resume. Require world/K/choices/receipts/money/expiry/plans replay and report completion, paid hours, remaining funds and model coverage. If short-segment traps or consent misses persist, retain the negative and do not start unified500 yet.

- [ ] Budget/consent v3 features, RED→GREEN tests, source-bound actual course and independent admission.
- [ ] Three real GPU trainings and phase-specific coverage review.
- [ ] Fresh 4/16-person paired paths plus real paid-study interruption/resume.
- [ ] Update report/indices and re-evaluate whether semantics are stable enough for exact-state performance work.
