# 当前接续摘要

更新时间：2026-10-03。本文件只保留当前接续所需信息；历史证据在 PROJECT_LOG.md。

- 已确认：ACB 优先级；随机有灵根凡人开局；浏览器、本地规则 NPC；大模型后期。
- 新确认：资质偏可玩性；首次突破满足条件必成功；实时推进+暂停，暂不加速。具体概率属于可调实现默认。
- 当前批次：规格、统一回归入口、配置校验、GitHub CI、agent 文件分工。见 [任务卡](tasks/ENG_BATCH_001.md)。玩法代码尚未进入检测/突破/存档实现。
- 当前检查：`python scripts/check.py`；运行：`python -m backend.main`。当前本地环境 Python 3.12.4；CI 计划覆盖 Windows/Linux、Python 3.11/3.12，最终结果以日志为准。
- GitHub 私有仓库已连接，备份恢复已验证。当前没有定时自动备份。
- 规格入口：[下一版本](specs/NEXT_VERSION.md)；数据/API入口：[数据](contracts/DATA.md)、[API](contracts/API.md)。
- 稳定 ID 已加入配置，角色状态仍是中文兼容层；存档版本、随机恢复、ID迁移是下一玩法批次的一部分。
- 下一步：完成本批次整合与 CI 验证，然后按规格实现检测→入门→突破→保存加载。UI 试玩与性能尚未验收。
