# GAME-BATCH-001：山谷首次修仙流程

状态：已完成。64项回归、Edge完整流程及重启读档、独立审查修复、CI四组合通过，代码推送与本地备份已完成，见M009～M012。基线 bc3a9ce；范围 GAME-001、GAME-002、SAVE-001、QA-001，遵循四份已确定规格。

## 文件归属

| 负责人 | 工作 | 独占文件 |
|---|---|---|
| gameplay_v1 | 隐藏资质、检测、功法、突破、暂停及事实模型 | backend/game_state.py、data/progression.json、tests/test_game_state.py、tests/test_gameplay.py |
| storage_v1 | 存档编码、候选校验、原子写入、回退和存储锁 | backend/save_codec.py、backend/save_manager.py、tests/test_storage.py |
| frontend_v1 | 地图测灵石、操作、面板、错误恢复和存档交互 | frontend/ |
| 主 agent | HTTP接口、服务依赖注入、集成/浏览器验证、文档和交付 | backend/main.py、tests/test_http.py、scripts/browser_smoke.mjs、scripts/browser_qa_server.py、项目文档 |

共享模型由 gameplay_v1 单一写入。存储通过 export_save/validate_save/import_save 调用规则层；storage lock → world lock，反向取锁禁止。公开快照不可泄露隐藏资质；存档保存完整事实和RNG。API错误沿用error字符串+code。

## 验收

1. 统一检查通过，包含未测资质不泄露、检测/功法重复无奖励、首次突破仅扣一次、暂停不推进。
2. 临时目录验证保存加载、RNG、损坏备份回退、未来版本保护、并发I/O和故障恢复。
3. 服务实例注入独立世界及存档目录；测试不接触真实玩家存档。普通服务关闭手动tick，测试实例可以显式开启。
4. 使用已安装Edge和Node24执行无头浏览器真实页面流程，不安装游戏运行依赖；截图与临时存档留在忽略的 .backups 内。
5. 独立审查、修复、CI四组合、推送和本地备份；日志分别注明功能规则/浏览器/性能验证边界。

若对话中断，先检查此卡和HANDOFF，读取各agent交付状态；不能将单模块完成当作全部流程已验收。
