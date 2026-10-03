# 原型 API 契约（当前实施）

本地服务默认 `127.0.0.1:8765`。以下是当前接口；下一版本新增接口以 `docs/specs/` 为准，尚未实现。

| 方法与路径 | 请求 | 成功结果 |
|---|---|---|
| GET /api/world | 无 | 世界快照 |
| POST /api/player/move | 恰好含 dx/dy 的 JSON 对象；整数 -1/0/1，不能同时非零 | 世界快照；阻挡时位置不变、有日志反馈 |
| POST /api/player/cultivate | 空请求体或空 JSON 对象 | 切换吐纳状态并返回快照 |
| POST /api/world/tick | 空请求体或空 JSON 对象 | 推进一次 tick 并返回快照；当前保留的开发接口 |

成功返回 200。未知路径返回 404；已知 POST 路径中非法 UTF-8/JSON、非对象、非法字段或动作参数返回 400；请求体超过 64 KiB 返回 413。错误为 `{ "error": "说明", "code": "invalid_request | request_too_large | not_found" }`。解析/校验失败不能改变世界状态。不存在的静态文件或越出 frontend 的路径返回 404。

原型的 POST 移动、吐纳切换和手动 tick 并非重试幂等接口，客户端不要自动重发成功与否不明确的请求。下一版本暂停采用设置布尔状态，检测/功法/突破/读档另有重复操作规则。

快照字段：`time`、`map`、`camera`、`player`、`npcs`、`current_tile`、`progression`、`log`。坐标是整数格子；`time.seconds_per_tick` 为现实秒/tick；`progression.current/required` 为修为量。`progression.next_realm_available=false` 时下一境界尚未开放，`next_realm` 显示“暂未开放”。当前角色状态仍用中文境界/灵根字段，配置已新增稳定 ID，全面迁移将在存档功能中完成。

正常浏览器只读取世界，由后端线程推进时间。下一版本应限制或移除手动 tick 的普通玩家入口；暂停及速率规格尚未在当前代码实施。异常请求测试不等于已完成所有网络协议、安全、并发或 UI 恢复验证。
