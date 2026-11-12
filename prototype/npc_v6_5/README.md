# NPC 交互决策 v6.5

按《NPC 人格、价值观与决策交互模型训练方案》v1.2 §12.3 建立的独立工程。P0-02 至 P0-05 的特征、世界、情境及验收契约均已冻结。[心智与特征](CONTRACTS.md) · [世界与事务](WORLD_CONTRACT.md) · [情境与分组](SCENARIOS.md) · [指标与阶段验收](ACCEPTANCE.md)

| 部分 | 选型 |
| --- | --- |
| 仿真核心 | Windows x64 上的 CPython 3.12.4，P0-01 烟测只使用标准库 |
| 训练 | Python 与 PyTorch 2.4.1，优先采用 Windows DirectML GPU，包版本见 [DirectML 依赖锁](requirements-directml.lock) |
| 参考推理与对照 | PyTorch 2.4.1 CPU，包版本见 [CPU 依赖锁](requirements-cpu.lock) |
| 工程测试 | 标准库 unittest，固定种子 17、42、113 |
| 实验配置 | [P0 配置](configs/p0.json)，默认种子 17 |

仿真、规则和模型按 v1.2 独立开发。v6.4 已有交互可提供动作需求参考。正式游戏部署阶段再验证 ONNX 导出、C++ 推理和 UE 接入。

工程烟测、正式契约验收与历史版本可从[验收归档](history/README.md)查阅。主体引用注册检查列入 [P1 强制验收项](P1_ACCEPTANCE.md)。

## 离线构建与测试

从仓库根目录切换到本工程。使用与 `.python-version` 一致的 Python 可执行以下命令。

```powershell
Set-Location .\prototype\npc_v6_5
python -B -m unittest discover -s tests -v
python -B -m npc_training validate_schema
python -B -m npc_training validate_world
python -B -m npc_training validate_scenarios
python -B -m npc_training.acceptance
python -B -m npc_training smoke --seed 17 --output runs/p0-01
```

也可以用 `python -m venv --without-pip .venv` 建立只含标准库的本地环境，用 `.venv\Scripts\python.exe` 执行同样命令。烟测的可重复值是种子产生的四个整数。每次试验有独立的 `run_id`，报告保存有效配置、解释器版本、平台和源码及依赖锁摘要。P0-01 的输出是工程烟测记录。

训练和参考推理使用 Windows x64 兼容的本地 wheel 包。准备轮子后可用 `python -m pip install --no-index --find-links <wheelhouse> -r requirements-directml.lock` 安装 GPU 训练依赖，或以 `requirements-cpu.lock` 安装 CPU 对照环境，再运行 `python -m pip check`。工程烟测已在无 pip 的隔离环境运行。依赖版本在现有环境核对。

本机 AMD Radeon RX 6750 GRE 12GB 通过了 DirectML 双塔排序烟测。候选掩码、前向、反向和三次 AdamW 更新均跑通。AdamW 有一项算子回退到 CPU，实际训练吞吐仍待测量。现有 TheRock/ROCm 环境能识别显卡，首次分配 GPU 张量时触发驱动库访问异常。
