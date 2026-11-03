# PL2：更多冲突、容量/样本对照、AMD显卡训练

第二轮全部位于本目录。首轮191个文件的内容哈希保留于`baseline_snapshot.json`，验证器逐一检查未改动；原正式规则、W1—W3和内容工作顺序不变。[本轮报告](REPORT.md)给出实际结果与限制。

## 直接运行

项目根目录PowerShell：

```powershell
# 使用本轮CPU训练的ONNX，真实执行3次交互，保存可审计轨迹
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\round2\run.ps1 -Mode Play

# 用显卡实际训练得到的权重，检查“保护已知他人安排”的决定及实际借约
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\round2\run.ps1 -Mode Play -Model gpu -Case protect_other_arrangement

# 接口/导出/资源指标测试，以及自定义AdamW与官方CPU AdamW的公式对照
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\round2\run.ps1 -Mode Test

# 全部数据缓存重编码、分组、真实轨迹重放、首轮未修改检查，重建报告
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\round2\run.ps1 -Mode Verify

# 从生成数据到CPU九组训练、GPU训练、导出、评估、性能和验证完整重做
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\round2\run.ps1 -Mode All
```

分项模式：`Generate / Train / GPU / Evaluate / Benchmark`。`All`会重新训练并覆盖本轮同名产物，先另存需要保留的结果。除首次依赖获取外，数据生成/训练/推理均离线。不要求显卡参与日常NPC推理：GPU训练权重也可在C++ ONNX Runtime CPU上运行。

CPU环境复用首轮已锁定的`../.venv`；本轮未改其中任何依赖。换机器按首轮bootstrap建立该环境并获取ORT头文件，然后执行本轮构建。GPU是独立的`.venv-gpu`，无系统驱动修改：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\policy_learning\round2\gpu\bootstrap.ps1 -RunProbe
```

依赖下载曾发生短传，安装器因SHA256不符安全停止，已通过按包重试且核对官方PyPI大小和SHA256解决；原错误/重试日志留存。现有`gpu/wheels`支持完全离线安装。若搬移时未携带wheel缓存，先联网执行`gpu/download-wheels.ps1`，然后bootstrap；完整包及哈希清单见`gpu/requirements.lock`和`wheel-manifest.json`。

## 本轮增加了什么

1. 九类情境：一般协商、紧急自用、收入缺口、已知他人安排、真实履约历史、错误预算声明、未知/冲突认识、有限工具争用、期限边界。
2. 历史来自先前真实借约，按本人已观察到的逾期/按期归还、未完成支付更新K和信任估计。未来隐藏归还延误不提前输入；“对方声称有钱”仍可能与实际余额不符。
3. 已知第三方用炉安排有真实Qi借约和有限丹炉交割，按交付时点核对是否及时。它由主交互后的串行驱动提交，不是并发请求仿真；承诺是独立实验侧车约定，没有冒充正式社会合同系统。
4. 主交互结束不会强制等到个人任务完成。固定期限检查真实成功动作的完成时间；晚完成不能冒充按时完成。自用期限是本切片的`work_at+45`；第三方安排时间是开始交割窗口，允许提议1秒+接受2秒，及时定义为`delivered_at<=claim_at+3`。这些是独立实验参数。脚本仍负责正常加工、归还、退款和已有安排的执行，网络仅选主借用回应。
5. 新教师加强接近自用期限及已有安排的机会代价，历史只通过K进入。规则改变和数据增加是不同因素，不能把行为改善全部归功于网络变大。

## 数据、编码与比较方法

32768训练世界、1024验证世界、2048独立测试世界；完整种子及先前历史同属一个split。5516段训练初始化经历全部实际执行，初始化动作明确标为脚本经历。JSONL保留K/候选/软标签来源/实际结果；W与初始化隐藏真相在`data/execution_debug`。训练只读K编码缓存，不读结果文件。

原220维上增加7个知识字段，各仍为数值+五状态one-hot+stale，共269维。新字段为观察到的逾期次数、按期次数、支付未完成次数、已知其他用炉安排的剩余时间与时长、自用目标期限、认识年龄。对象ID不入张量，隐藏条件不作候选硬屏蔽。`artifacts/encoding.json`给出字段顺序与尺度。

共享MLP比较hidden=[96,48]/[256,128]/[512,512]，精确参数量30625/102145/401409。每种容量分别训练2048/8192/32768世界；全部2400次AdamW更新、batch128、同学习率与验证频率，按照验证KL选中一个，再用两个额外种子复查。选型完成后才打开测试集，不用测试表现反选。

这是等更新预算对照，不是各数据规模都训练到收敛；32768世界每样本平均曝光更少。相同seed也不意味着不同容量拥有逐批相同随机顺序（初始化会消耗不同数量随机数）。因此容量结论仍属本配置下的实验，不能泛化为普遍最优容量。

固定的12个手写诊断在本轮训练前写出，不参与选模；不是声称已经过用户人工审核的真值。旧网络缺少7个新增字段且教师/数据不同，旧新整体改善不能作为容量的单因素因果证据。另保留small/8192的相同数据对照以及small/32768诊断；后者不是验证最佳small。

## 显卡训练的真实边界

实际设备RX6750GRE12GB，DirectML `privateuseone:0`。环境采用torch-directml0.2.5.dev240914 / torch2.4.1 / numpy1.26.4。torch版本字符串带`+cpu`是基础wheel标记；DML插件注册GPU后端，参数/梯度/矩状态的实际设备和无回退证据见`gpu/probe.json`。

原生torch2.4 AdamW的`lerp_`在该DML版本会回退CPU，失败记录保留于`probe_stock_adamw.json`。`gpu/optimizer.py`用等价mul/add更新首阶矩，其余按AdamW方程，CPU上40步随机/零梯度对照通过。列表softmax不识别所有候选共享的输出偏置，GPU对照中在CPU/GPU两端均固定此冗余标量，避免理论零梯度的舍入误差被Adam放大。原CPU九组实验保持官方AdamW不变。

短程CPU/GPU参数、梯度、损失对照，真实GPU完整训练、同环境512步CPU/GPU计时均已保存。512步非线性优化后的权重不逐元素一致，不能据短程误差声称长期逐权重可重现。正式计时不逐步读取loss，通过边界阻塞拷贝同步。完整训练计时包括CPU取样、传输和验证；驻留批次测速不含输入传输。两者不能混为同一个加速比。

## 关键产物

| 路径 | 内容 |
|---|---|
| `artifacts/experiments.json`, `artifacts/runs/` | 九组容量/数据对照、两次额外种子、完整曲线与每组权重 |
| `artifacts/selected.pt`, `selected.onnx` | 按预设验证KL选中的CPU训练权重与原生导出 |
| `gpu/selected.pt`, `selected.onnx` | 实际DirectML训练权重及导出 |
| `gpu/probe*.json`, `benchmark.json`, `training.json`, `export.json` | GPU兼容性、失败保留、同步测速、完整训练、导出一致性 |
| `artifacts/assessment.json`, `probes.json`, `traces_*.jsonl.gz` | 同2048世界的多个后端、按期目标/安排、诊断与实际资源流水 |
| `artifacts/play_*.json` | 可读连续交互演示，含初始化和决定前后记录 |
| `artifacts/benchmark.json` | 1/16/64/500不同个人输入的分段性能及内存 |
| `artifacts/verification.json` | 首轮未改、全量编码一致、分组、精确资源重放 |

仍属于冻结的小型候选评分实验。没有加入强化学习、完整地图资源工艺、通用承诺规划或500人共享世界。
