# D7.1 Single World Continuation Implementation Plan

> 使用superpowers:executing-plans原地执行；现有会话已授权常规取舍与执行，不再次请求相同范围批准。不改冻结D6源/权重/实验，不自动提交推送。

**Goal:** 在唯一G1世界接通稳定突破后的有偿书卷使用与分段理论学习，验证不同人物继续往来。

**Architecture:** 新ContinuationWorld继承InformationWorld；资产/钱/时间/身体/事件仍一个账本，学习记录增加版本。旧SP1仅迁入契约语义，不并跑旧World。

**Tech Stack:** 现有Python/JSON及原生无状态成长算子；正式新目标规则与旧D6模型来源单列。

**Spec:** [D7.1契约](../../../technical/prototype/CONTINUATION_CONTRACT.md)。

## Global Constraints

- 筑基理论160h、有效学习8h/日；不自动补480h实践或真实考核，不授予完整功法/控制。
- 有限书卷、真实付费/占用/时钟；无基本生活劳动前置。
- 未知/私人进度不泄露，明确命令去重/存档版本，不回写旧D6模型行为结论。

## Review Focus

- 双重借出/过期公告/余额不足原子拒绝；身体占用不能同时修炼加工。
- 取消部分时间不丢失或重复计学，收费取整不能被零费循环利用。
- 午夜/日上限/死亡/所有权和实际持有在恢复后不变。
- 理论不授完整能力；来源不足不制造书卷，其他人物不获私人记录。
- 费用、工作、来源和进度篡档拒绝；新增规则选择不冒充旧网络选择。

## Task1 权威状态与真实学习

Files: 新`prototype/shared_world/continuation.py`、`tests/test_continuation.py`。

- [x] 核心条件/收费/取消/占用/知识隔离/恢复/篡档负例先RED。
- [x] 最小World实现，GREEN后完整共享回归。

## Task2 真实接续与混合轨迹

Files: 新`prototype/npc_policy/continuation_policy.py`、共享tools下接续验证工具。

- [x] 从个人K产生借阅/等候/继续/中断选项，规则/旧D6模型来源单列。
- [x] 16/32真实G1与学习竞争、不同偏好、实际OS断点接续及全World/K/选择/计划/收费重放。

## Task3 审查与收口

- [x] 一次最终独立审查、重要问题单轮修复，回归和恢复验证。
- [x] 报告实际完成、行为缺陷与来源覆盖；更新主计划/阶段/索引，后续D7.2不是本包已完成。

最终：D7.1已通过四OS路径与全部重放/恢复；221日4h真实阅读在途切断（寻找上界230日）、新进程接至400日，完整checkpoint一致。15新共享检查/完整133共享＋228策略GREEN。正式v3原件见d7-reading-joint-v3/final-verification.json；v1/v2与失败原件保留，审查2Important/1Minor及运行报价顺序缺陷已修。新目标规则8710复核，旧D6网5955次新增选择，新GPU0/新目标神经0。单本书/日级调度导致分散未完成等问题明确留给D7.2，不扩本包为全D7。
