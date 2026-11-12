# P1-06 存档与跨进程恢复

依据 [V1.2 开发计划](history/plans/NPC_PERSONALITY_VALUE_TRAINING_PLAN_V1_2.md) 的 P1-06 和第六节存档要求。

## 主持端接口

从 NPC 工程目录使用标准库即可存读档。存档路径的父目录须存在。

```python
from npc_training.world_runtime import WorldRuntime

world = WorldRuntime(
    actors=[{"actor_ref": "a", "site_ref": "hall", "age_s": 30, "remaining_lifespan_s": 100}],
    sites=["hall"],
    resources=[],
    seed=17,
)
world.draw_random()
world.save_game("world.json")

restored = WorldRuntime.load_game("world.json")
assert restored.draw_random() == world.draw_random()
```

- [world_runtime.py](npc_training/world_runtime.py) 提供保存、加载和按世界独立的随机流。缺省种子为 0。
- [savegame.py](npc_training/savegame.py) 定义 JSON 存档 `npc-savegame/1`。封装包含版本、状态和 SHA-256。记录世界、特征、心智、组织、权威事件、调度及评分规则版本，首版策略为纯规则，M0/M1 版本为空。同版支持存读档，跨版迁移尚无转换规则。
- 资源、已退役资源引用、取得顺序、事务和押金、预约、人物配置、定向知识、独立确认、决策审计和命令幂等登记一并保存。个人经验与关系反馈所依赖的结果、组织状态和调度堆使用原始事件及登记记录恢复。事件编号延续原序列，已结算任务保留其终态。
- 写入先落到同一目录的临时文件，刷盘后原子替换。加载创建新的运行时实例，验证完成后返回。加载本身不推进时间，也不耗用随机流。
- 存档包含主持端的完整状态，包括私有披露及隐藏资源。NPC 的读取接口仍为各自的个人观察。SHA-256 用于检测文件损坏，存档的来源信任由主持端负责。
- 对照测试使用相同初始状态和命令序列，比对世界快照、事件序列、个人心智、命令回执、规则评分和随机值。合作结算沿用当前实验口径。


## R01 原子保存与断电持久性

1. 在目标文件的同一目录写入临时文件。文件对象的 `flush()` 将 Python 缓冲交给操作系统，随后文件描述符的 `fsync()` 请求同步临时文件的内容及其必要元数据。
2. POSIX 路径在替换前打开父目录。父目录打开、文件写入、文件同步或原子替换失败时，原存档保持不变，保存流程会清理临时文件。
3. `os.replace()` 完成后，目标路径指向完整的新档。POSIX 路径随后对父目录执行 `fsync()`，请求持久化这次名称替换。文件同步与目录同步分别对应文件内容与目录项。
4. 文件系统对目录同步返回 `EINVAL`、`ENOTSUP` 或 `EOPNOTSUPP` 时，按平台不支持目录同步处理，保留文件同步与原子替换。Windows 路径也提供这两步，目录项在断电后的持久性由文件系统和存储环境决定。
5. 替换完成后，目录同步若因 `EIO` 等其他错误失败，保存接口抛出 `SaveDurabilityError`。此时新档已经提交，可以重新读取。目录项的断电持久性尚未确认，可检查新档或重试保存。

## 验收证据

[存档专项](p1_tests/test_savegame.py) · [初轮验收报告](history/p1_06_savegame_verification/report.md) · [运行与源码指纹清单](history/p1_06_savegame_verification/manifest.json)

正式发布版本为 **npc_v6_5 / P1-06-R01**，基线标识为 `20261206-123327`。R01 最终回归在 Windows CPython 3.12.4 运行，POSIX 分支的调用顺序、同步降级及故障恢复由独立的故障注入测试验证。源码聚合及逐文件 SHA-256 以发布清单为准。

[R01 最终验收与结果](history/p1_06_r01_verification/report.md) · [正式发布清单及源码指纹](history/p1_06_r01_verification/manifest.json)
