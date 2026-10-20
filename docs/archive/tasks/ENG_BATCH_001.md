# ENG-BATCH-001：规格与验证基础设施

状态：已完成；主 agent 负责整合。范围：SPEC-001～004、ENG-001～004 的当前批次；不实现测灵根/突破/存档玩法，不新增模型依赖。

## 分工与文件归属

| agent | 工作 | 允许修改文件 |
|---|---|---|
| data_contracts | 数据与校验/对应测试 | backend/data_loader.py、data/ 两张现有表、tests/test_data_loader.py、docs/contracts/DATA.md |
| checks_ci | 回归入口/规则与 HTTP 测试/CI | scripts/check.py、tests/__init__.py、test_game_state.py、test_http.py、.github/workflows/checks.yml |
| release_specs | 下一版本功能规格 | docs/specs/ 下 NEXT_VERSION、ROOT_DISCOVERY、FIRST_BREAKTHROUGH、TIME_SAVE 四份文档 |
| 主 agent | 输入验证、显示兼容、文档/启动检查、整合/交付 | backend/main.py、backend/game_state.py、scripts/check_project.py、tests/test_project_checks.py、tests/test_startup.py、scripts/github_ci_status.ps1、其余项目文档与日志 |

共享契约：数据保持现有字典结构；添加 mortal/qi_1 和 root_* 稳定 ID；未知境界用 null 真实引用+独立规划标签。错误请求返回 error/code，不改变状态。各 agent 不提交/推送，不修改他人文件。

## 验收与接续

- 本地统一命令 `python scripts/check.py` 通过，外部工作目录也可调用。
- 配置校验拒绝类型/范围/ID/引用错误；数据损坏可定位字段。
- HTTP 非法输入、超过大小限制、静态穿越与有效动作有实际测试。
- 项目记录拒绝任务重复、坏依赖与失效链接。
- 下一版本规格明确确认项、实现默认和未来内容，功能未实现不能写完成。
- 提交推送后观察真实 GitHub CI 四个组合结果，再判定 ENG-002 完成。
- 独立审查后修复发现问题；记录实际结果、限制和下个任务。

交付证据：本地及外部cwd统一检查32项通过；planning_review独立审查无阻断性代码问题，提出的存储锁顺序/显式吐纳接口已补入规格。提交60f96a6的真实CI运行37104827330四组合全部成功。数据、测试和规格agent只修改各自文件，由主agent提交与整合；未创建worktree。UI/性能及下一版玩法尚未验证。
