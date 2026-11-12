# P1-02 R10 验收

方案 A 已落地。`transaction.compensate.offer_stones` 须为至少 1 枚灵石的整数。零、负数、小数及布尔值会在命令校验时被拒绝。验证覆盖争议、预约任务、余额和权威事件。基础和 P1 Schema 的最小值均为 1。回放校验适用于主步骤及其候选补偿条款。

`paid` 须绑定真实资源转移事件。日志复验逐项核对账本操作、收发钱包、金额和争议事件回执。同一世界锁内原子提交支付与争议终态。跨进程恢复属于 P1-06。

| 检查 | 通过 | 失败 |
| --- | ---: | ---: |
| R10 专项 | 4 | 0 |
| P1 全量 | 101 | 0 |
| P0 全量 | 154 | 0 |
| Schema、World、Scenario、Acceptance | 4 | 0 |

补偿的接受、拒绝、撤回和到期回放重复运行一致。执行命令、日志及源码哈希均已归档。两个冻结源发生正金额规则修订后，P0-03、P0-04 与 P0-05 的依赖链重新复验并发出 v9 记录。v8 原始证据由原信任锚点验证并归档。

[P1 运行清单](manifest.json) · [R10 专项输出](r10.txt) · [补偿回放](compensation_replay.json) · [P0 v9 运行清单](../p0_05_v9_verification/manifest.json) · [P0 v8 原始归档](../p0_05_v8_verification/frozen_contract.zip)
