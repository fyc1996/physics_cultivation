# 人格候选排序 v1

这一版采用附档第 5.2 节的独立候选排序架构。个人和候选分别编码，再用同一评分网络比较候选。本轮用随机权重、新题库和三个训练种子，历史权重及训练数据均未载入。

| 文件 | 内容 |
|---|---|
| [personality_course.py](personality_course.py) | 25 个性格与价值字段、个人状态、候选编码、Utility 教师及反事实题库 |
| [train_personality.py](train_personality.py) | 排序网络、训练、权重加载以及独立留出集验收 |
| [上传的训练方案](NPC_PERSONALITY_VALUE_TRAINING_PLAN.md) | 原始训练设计。实际运行按用户后续指示使用从零初始化路径 |
| [模型版本索引](../../docs/technical/models/NPC_MODEL_VERSIONS.md) | 独立实验和历史模型的开发入口 |

## 本地训练产物

本机目录为 `prototype/npc_personality_ranking_v1/runs/r1/`。

| 文件 | 内容 |
|---|---|
| `dataset.json` | 数据划分、字段、题型及完整文件校验和 |
| `examples.zh.json` | 可读题目、人物性格、价值、备选方案及教师打分 |
| `train.npz`、`validation.npz`、`test.npz` | 128,000 条训练、16,000 条验证、16,000 条测试决策记录 |
| `seed-17.pt`、`seed-42.pt`、`seed-113.pt` | 三份随机初始化后训练的权重 |
| `runs.json`、`report.json` | 逐轮结果、选型、逐维留出对照，以及权重校验和 |

首轮在 CPU 上完成。验证集选中的种子为 17，其排序第一的方案在留出题中有 96.88% 落入规则教师的可接受范围。16 万条记录由 100,000 条规则题和 30,000 对反事实组成，按 93 个手写情境生成。这一轮验证的是规则偏好模仿，后果预测、独立偏好修正和多人运行仍需单独训练或验收。

## 复现

从仓库根目录运行，使用有 PyTorch 和 NumPy 的 Python 环境，指定一个新的输出目录。

```powershell
python -m prototype.npc_personality_ranking_v1.train_personality --epochs 10 --threads 6 --output prototype/npc_personality_ranking_v1/runs/reproduction
```
