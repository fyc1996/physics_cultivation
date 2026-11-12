# NPC 人格与价值观决策实验

这个离线原型实现独立的小世界、Utility AI 和两套随机初始化的候选模型。15 项人格、10 项价值及个人道义参与比较结构化行动。世界核验候选和观测版本后处理财物、许可和时间。候选包括调查、交易、借炉、议价、合作、研习、修炼和换地点。NPC 各自保存已知证据、关系和履约经历。

## 运行与训练

在仓库根目录运行。规则模拟可用普通 Python 3.12。训练需要 PyTorch，以下命令使用项目现有环境的 CPU 后端。

```powershell
python -m prototype.personality_decision simulate --steps 240 --seed 601
python -m prototype.personality_decision simulate --steps 120 --save prototype/personality_decision/runs/midpoint.json
python -m prototype.personality_decision simulate --steps 120 --resume prototype/personality_decision/runs/midpoint.json

$npcPython = '.\prototype\policy_learning\round2\.venv-gpu\Scripts\python.exe'
& $npcPython -m unittest prototype.personality_decision.test_experiment
& $npcPython -m prototype.personality_decision train --epochs 16 --output prototype/personality_decision/runs/reproduction
& $npcPython -m prototype.personality_decision simulate --mode hybrid-priors --checkpoint prototype/personality_decision/runs/g1-final/seed-42.pt --seed 601
```

保存路径的父目录需要存在。继续模拟时使用同一策略和检查点。默认使用 `rules`，研究模式为 `outcome`、`hybrid-priors` 和 `hybrid`。加载时校验特征版本与权重校验和，结果显示实际使用的模式。训练输出目录需要为空。

## 世界与数据

- 三地点、默认 20 名修士、固定炉位、可见的本地材料和可交易库存。实验设有公开可见的议约时段，只有当事人收到具体条款。
- 单轮提交推进一个模拟日，支持确认、拒绝、取消和到期。借炉押金托管，成交后借方优先得到一次决策机会，按约归还或提前交回后退款。库存或地点发生变化可导致提交失败。押金、权威事件和调度游标随世界存档。
- 语料按世界组预分区，规则锚点和单步后续路线估计提供排序标签。每个候选独立执行以得到结果标签。反事实组只改一项人格或价值。挑战组包含异地炉位、高费条款及更极端的价值配置。
- M1 独立预测可观察结果，M0 单独评分或以有界残差修正规则。M1 不使用自身预测作为输入。模型给出排名，规则决定哪些动作可提议，世界再确认能否执行。
- `runs/g1-final/` 包含实验协议、数据审计、结果标签、带校验和的模型和闭环轨迹。[特征契约](SCHEMA.md) · [G1 验证记录](REPORT.md)
