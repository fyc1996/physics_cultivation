# P1-06 R01 正式验收

**验收通过。** 发布版本为 npc_v6_5 / P1-06-R01，开发基线为 20261206-123327。使用 Windows CPython 3.12.4 执行，P1-06 首轮报告及证据保持原样。

## 持久性与故障覆盖

- 文件 `flush()` 和文件 `fsync()` 均先于 `os.replace()`。POSIX 在替换前打开父目录，替换完成后同步目录项。
- 文件同步、父目录打开或替换失败时，原档逐字节一致且能正常读取，临时文件清理完毕。取消故障注入后可以重新保存并恢复。
- 目录同步报告不支持的错误码时保留文件同步与原子替换。模拟运行覆盖 `EINVAL`、`ENOTSUP` 及 `EOPNOTSUPP`。
- 替换后目录同步发生 `EIO` 时验证 `SaveDurabilityError`、错误号、目标路径、读回新档的世界快照及后续正常保存恢复。此时新档已提交，断电后的目录项持久性尚未确认。
- Windows 通过真实文件同步、原子替换和恢复读取验证。POSIX 路径通过故障注入验证控制流和状态。本次执行环境为 Windows，未执行原生 POSIX 文件系统同步验证与实机断电测试。

## 最终回归

| 检查 | 通过 | 失败 | 原始日志 |
| --- | ---: | ---: | --- |
| P1-06 存档专项 | 16 | 0 | [savegame.txt](savegame.txt) |
| P1 全量 | 236 | 0 | [p1.txt](p1.txt) |
| P0 全量 | 154 | 0 | [p0.txt](p0.txt) |
| Schema | 1 | 0 | [schema.txt](schema.txt) |
| World | 1 | 0 | [world.txt](world.txt) |
| Scenario | 1 | 0 | [scenario.txt](scenario.txt) |
| Acceptance | 1 | 0 | [acceptance.txt](acceptance.txt) |
| P0-02 冻结核验 | 1 | 0 | [freeze.txt](freeze.txt) |
| POSIX 路径故障注入及 Windows 降级 | 7 | 0 | [posix_directory_sync.txt](posix_directory_sync.txt) |
| 20 人无渲染存档续跑 | 1 | 0 | [headless_20.txt](headless_20.txt) |
| 跨进程恢复与决策回放 | 1 | 0 | [cross_process.txt](cross_process.txt) |

独立的 20 人无渲染测试在进行中存档，恢复后完成 10 次研习和 10 次练功，复提决策未追加权威事件。跨进程测试逐项比对连续运行与读档续跑的快照、权威事件、个人观察、回执、评分日志及随机流。专项均纳入完整 P1 测试，表中数量有重叠。

## 发布指纹

| 对象 | SHA-256 |
| --- | --- |
| 90 个登记源码文件聚合 | `b0670a081a5073281ec2049dc3428f1a2a13c3effa0c43dec5c9367d2a28b183` |
| 源码 ZIP | `88a853fe963d12b01c332a59c2d64caafaa4660a81a8e051bc58b4f51b5e2ca0` |
| P0-02 冻结指纹 | `8055c92e598cf0a64cc309c7769b4589df458503974498c4073e164d53dbda5b` |

[发布清单与实际命令](manifest.json) · [源码 ZIP](source.zip) · [源码逐项指纹](SOURCE_SHA256SUMS.txt) · [归档逐项指纹](SHA256SUMS.txt) · [完整发布包](../p1_06_r01_release.zip) · [首轮历史验收](../p1_06_savegame_verification/report.md)
