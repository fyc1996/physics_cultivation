# 借炉候选评分实验 SF0-PL1

本目录完成 **个人可知视图 → 编码 → 实际训练的 MLP → ONNX → C++ ONNX Runtime → 原 C++ 执行器** 的离线闭环。结果见 [REPORT.md](REPORT.md)。实验不修改正式系统与原型源码。

这是目标条件化的**借用回应评分器**。网络选择接受、拒绝或具体反建议；不直接结算资产，也不负责通用规划。借方接受反建议、加工、研习、归还，贷方退款及恢复自身工作，是明确的脚本流程。

## 运行

从项目根目录的 PowerShell 执行，现有 `.venv` 和构建文件可直接复用：

```powershell
# 重编译并运行接口/编码/原生ONNX测试
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\run.ps1 -Mode Test

# 使用已训练模型，通过C++执行完整交互，打印本人反馈并保存轨迹
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\run.ps1 -Mode Play

# 离线重做：构建、测试、生成数据、学习曲线训练、导出、回接、基准、完整性检查
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\run.ps1 -Mode All

# 可选：使用既有本地Qwen模型；只监听127.0.0.1，退出清理自己启动的服务
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\run_qwen.ps1
```

分项可用 `-Mode Generate / Train / Evaluate / Benchmark / Verify`。首次换机器需先执行 `bootstrap.ps1`，这一步下载锁定的依赖和官方 ORT 1.20.1 头文件；运行、生成数据与训练本身不联网。需 Python 3.12 与 VS x64 C++ 工具链。隔离环境由 Anaconda Python 3.12.4 创建；不依赖全局 torch，不安装显卡训练环境。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\bootstrap.ps1
```

更换实验种子、查看单次真实结算：

```powershell
.\prototype\policy_learning\.venv\Scripts\python.exe .\prototype\policy_learning\play.py --seed 300005 --turns 3 --trace artifacts/my_trace.json
```

`All` 不自动运行 Qwen；可加 `-Qwen`。Qwen 对照会覆盖同名请求记录，应先复制需要保留的旧记录。单独重新训练不会改 Qwen 原始响应。修改实现或编码后应重跑相应验证，报告中的测量值不会自动更新。

## 冻结规则及范围

- 版本 `SF0-PL1.0.0`；`frozen/` 内的 core/npc/save 源码及两个头文件是当前 `interaction_core` 的逐字副本，哈希见 `frozen_hashes.json`。源快照不自动跟随后续正式原型修改。
- SF0 是旧可执行夹具；没有读取系统设计 JSON，没有拼接 W1/W2/W3。保留旧的 30 模拟秒加工、10 秒研习、次数与进度。这些数值不表示正式成长体系。
- 初始化使用合法有限资产；改变借方起始位置、双方现金、贷方时间安排、隐藏裂纹和借方实际归还延误。Python 生成完整配置；原生端初始化后只用 `Core::submit` 与时间推进改变世界。
- 物品所有权、持有、支付、押金责任、反建议的新版本同意、生产消耗与归还退款，均由冻结执行器检查结算。
- 只取原型内的贷方/借方角色。不同 seed 表示独立世界与人物配置；不是已实现了具有500名NPC的共享世界。

## 适配层

`policy.Environment` 提供：

| 接口 | 行为 |
|---|---|
| `reset(scenario(seed))` | 重新生成一个完整独立世界，提交真实借用提议，返回贷方个人视图 |
| `observe()` | 自身余额、已见工具状态、自身计划/目标、已收到请求、本地关系记忆与声明；不读他人实际余额/背包、裂纹或脚本未来延误 |
| `candidates()` | 从个人视图生成可尝试的接受、拒绝和多组条款；谨慎/偏好/冲突不作为硬屏蔽 |
| `step(candidate)` | 校验本轮候选和修订号；提交真实回应、推进整段相遇及脚本后续，返回本人可观察反馈 |
| `request(fee, deposit, duration)` | 上段处理后，在同一个World提出下一次请求；消耗的原料不会重生 |
| `debug()` | 显式 W 调试接口；含资金、物品流水、借约与动作，禁止喂给模型 |
| `save(path)` | 保存原 Core 的 W 快照；K和初始化配置保留于轨迹及meta文件，未提供完整人物状态的单文件读档接口 |

`step` 是相遇粒度，不是每个低层动作一个强化学习步。执行硬条件失败可以导致无交付；模型不能绕过校验。拒绝及失败后的停止、最多三轮、下一轮请求条款由驱动器规定，未训练循环恢复策略。

个人关系、诚信/耐心/互惠倾向、目标权重、现金保留线和个人约定时间是 **PL1本地侧车数据**。个人约定表示已知的自用承诺/约定时点，影响评分及冲突检查；没有冒充实现通用社会承诺或第三方合同。原型真实借约与退款责任仍在 Core 内。没有从 W3 的局部偏好参数推导这些字段。

## 编码协议

`artifacts/encoding.json` 是可机器读取的完整字段顺序和尺度。每个候选一行220维：3个行动种类 one-hot，加31个知识字段，每字段7维：

```
[clip(value / scale, -4, 4), unknown, known, estimated, conflicted, not_applicable, stale]
```

无值状态载荷为0，仍有不同状态位；已知零值有 `known=1`。估计可以错误，冲突不偷偷选用真实值。`stale` 与状态独立。JSON保留证据来源与观察时刻；模型使用认识状态/过时位，没有通用证据文本编码。

字段覆盖自身倾向、3种目标及保留钱款、已知自身状态、自用时间、关系信任/熟悉度、预计归还延误、收到的预算声明、个人约定、计划缺口，以及原请求/候选的租费、押金、时长、预计干扰、未覆盖财产风险、协商代价与预计对方接受程度。后五类代价/不确定性由同一个个人视图计算，既不使用真实隐藏概率，也不把教师效用塞进输入。对象始终为已识别的请求者与丹炉；对象ID只寻址，不入张量。

候选顺序按可见条款可重复打乱，训练中再次打乱。全部候选使用同一组 `220→96→48→1` 权重；变长候选展平为动态ONNX行，解码时按各人候选边界取最大分。31字段的固定顺序是特征协议，候选不占固定输出位置。

## 数据与训练

- `data/{train,validation,test}.jsonl.gz`：决定前K、候选、规则软标签、标注来源、选择、执行后K和调试结果引用。
- `data/execution_debug/*.jsonl.gz`：单独保存完整初始化配置、隐藏条件和实际结算；训练器不打开该目录。
- `data/*.npz`：只由K/候选编码得出的张量、软标签与有效候选mask。mask仅用于填充行，不屏蔽隐藏障碍。
- `data/splits.json`：完整种子列表。8192/512/768个独立世界，训练100000起、验证200000起、测试300000起；相邻帧/完整轨迹不会跨集合。额外连续评估400000起，性能输入500000起，手写诊断900001配置。
- 所有数据由运行适配层生成，未载入设计样例；每条训练记录实际执行一个按软标签抽样的候选。并未对所有候选逐一执行反事实评估，也未用事后结果反向生成标签。
- 标签为 `rule_utility_v1`：现金/帮助收益、谨慎与抵押风险、自用/个人约定冲突、耐心与反建议代价等。效用温度0.7转换为软排序标签。它是实验起步规则，**不是人格真值**。手写探针可人工核对，未声称已经由用户审核；Qwen只做对照，不提供本轮训练标签。
- CPU PyTorch 2.5.1+cpu，AdamW，种子20261030，批128，4线程。逐步使用512、2048、8192个世界，最多120 epoch；按验证KL选择与早停，不用测试集调参。保存完整曲线与每轮日志；学习曲线仍在改善，因此8192不是“样本已经足够”的结论。

## 产物与检查

| 产物 | 内容 |
|---|---|
| `artifacts/scorer.pt` | 实际训练权重、版本和随机种子 |
| `artifacts/scorer.onnx` | opset17动态候选行的导出模型 |
| `artifacts/config.json` | 网络、优化器、选模信息及训练张量SHA256 |
| `artifacts/training_log.json`, `learning_curve.json` | 完整训练过程及规模比较 |
| `artifacts/metrics.json` | 独立测试与PyTorch/原生ORT评分、行动一致性 |
| `artifacts/continuous_trace.json` | 网络驱动三次请求的完整视图/选择/真实资源流水 |
| `artifacts/trajectories_*.jsonl.gz` | 规则和网络各128世界的连续执行记录 |
| `artifacts/behavior_probes.json` | 手写诊断、预期、实际决定，包括失败案例 |
| `artifacts/qwen_comparison.json`, `qwen_requests/` | 同输入三种后端、Qwen原始响应、服务端时间、PS复测及日志 |
| `artifacts/benchmark.json` | 不同输入批量、分段P50/P95、内存与计时边界 |
| `artifacts/verification.json` | 冻结哈希、分割、全部编码缓存一致性、种子重放与候选逆序检查 |

原生推理实现使用官方 [ONNX Runtime C++ API](https://github.com/microsoft/onnxruntime/blob/v1.20.1/include/onnxruntime/core/session/onnxruntime_cxx_api.h)，通过已安装CPU wheel的 `onnxruntime.dll` 载入；没有用Python重写MLP代替原生推理。采用锁定PyTorch的 [ONNX导出接口](https://pytorch.org/docs/2.5/onnx.html)，显式 `dynamo=False`，与新版本默认选择无关。

9项独立接口/导出测试与原交互原型61项回归的实测记录见报告。模型行为失败和未覆盖能力同样保留，不能将这些测试通过解释为“复杂人物智能已验证”。
