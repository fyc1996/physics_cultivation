# 人物交互核心首个里程碑 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 用可运行的 C++ 核心完成借炉、加工、归还、退款、研习及中途存读档，验证 S01 的确定结果。

**Architecture:** 核心持有权威数据、执行动作、按模拟时间结算，固定决策驱动命令。控制台只演示与检查核心，不代替最终第三人称界面；后续 UE 通过适配层使用相同核心。

**Tech Stack:** C++20、MSVC 19.38（本机已发现）、PowerShell 构建入口、C++ 标准库与 Windows 文件原子替换；本里程碑无新增第三方依赖。

**Spec:** [人物交互 v0.2](../../../technical/prototype/INTERACTION_DESIGN.md)、[UE 接入草案](../../../technical/prototype/UE_INTERACTION_IMPLEMENTATION.md)。

## Global Constraints

- 世界为单机本地状态；金额和模拟秒使用非负整数，所有权与容器分别保存。
- 一个物品实例在一个时刻只有一个物理容器；普通借约不能隔空扣款或收物。
- 租费 2、押金 10、借期 60 模拟秒是 S01 固定条件；加工 30 秒，交付/归还/退款 2 秒，研习 10 秒。
- 正常加工消耗一个原料，产出继承原料品质，丹炉耐用程度减 1；正常药粉增加一次研习和 10 进度。
- 实际动作启动占用资源，完成时原子结算；命令去重、取消释放占用，已完成不能回滚。
- 默认只有一项主动动作；借用交割占用双方，检查与控制本人当前动作不绕过权限。
- 所有新增内容位于 `prototype/interaction_core/`；不恢复旧代码或改动用户既有删除。模型和推理工具继续保留在项目外。
- 只兑现 M1；M2—M5 是后续边界，不能把固定决策原型宣称为自主 NPC 或最终游戏。

## Review Focus

- 重复提交及载入后重发：不得重复转移或产出；任务 2/4 检查同一命令的稳定收据。
- 边界时刻：到期秒归还为按时，下一秒才逾期；任务 2 检查期限和退款宽限。
- 交割中途取消、余额不足或物品被占用：零部分转移并释放占用；任务 2 检查双方资产。
- 恶意或损坏存档：格式、校验和或引用不合法时拒绝加载，旧世界与旧文件保持可用；任务 4 检查。
- 加工途中保存再恢复：剩余时间、物品占用和已应用收据连续；任务 4 检查只产出一次。

## 文件与边界

| 文件 | 职责 |
|---|---|
| `prototype/interaction_core/include/interaction/core.hpp` | M1 的标识、实体、提议、借约、动作、命令、收据与 Core 接口 |
| `prototype/interaction_core/src/core.cpp` | 校验、资源占用、动作结算、时钟及 SF0 核心夹具 |
| `prototype/interaction_core/src/save.cpp` | 版本化快照、校验、临时文件与原子替换 |
| `prototype/interaction_core/tests/core_tests.cpp` | 真实断言与失败退出码，不在 Release 中关闭断言 |
| `prototype/interaction_core/src/main.cpp` | 演示 S01，输出最终余额、研习、工具与借约结果 |
| `prototype/interaction_core/build.ps1` | 查找本机 VS C++ 环境，编译并运行测试和演示 |
| `prototype/interaction_core/.gitignore` | 忽略本目录构建产物、临时快照 |
| `prototype/interaction_core/README.md` | 运行方式、结果及未覆盖的后续能力 |

核心通用接口固定为 `Core::submit(const Command&) -> Receipt`、`Core::advance_to(SimTime)`、`Core::state() const -> const World&`、`Core::snapshot() const -> World`。`make_sf0() -> World` 产生固定夹具。命令注册首批 `MOVE/MAKE_LOAN_OFFER/ACCEPT_LOAN_OFFER/PROCESS/RETURN_ITEM/REFUND/USE_POWDER/CANCEL_ACTION`，其他动作明确不属于 M1。

`Core` 构造时验证传入 World。实体表使用稳定键；进行中动作保存起止时刻及执行参数，资源占用由进行中动作派生并检查一致性。历史记录可引用已消耗的物品，不能把这种合法历史误判成悬空的活动资源引用。货币加法和时间加法要检查溢出。

## Task 1: 可构建核心与模拟时钟

**Files:** 创建上述头文件、`core.cpp`、测试、构建入口及本目录忽略规则。

**Interfaces:** 定义 `World/Actor/Container/Item/Command/Receipt/Action/Offer/Loan` 与 `Core`；提供 `make_sf0()`，采用设计中的 5 名人物、初始钱款和物品。

- [x] 写 `sf0_has_finite_assets` 与 `move_consumes_simulated_time`；断言玩家 20、林岚 10 灵石，丹炉归林岚持有，初始进度为 0；玩家从 (-4,0) 到 (-2,0) 用时 1 秒。
- [x] 运行构建与测试，确认当前实现缺失导致失败，保留实际失败证据。
- [x] 实现结构、夹具、唯一容器校验、移动和时钟；拒绝向过去推进。
- [x] 运行 `powershell -ExecutionPolicy Bypass -File prototype/interaction_core/build.ps1`，新增断言应通过。

## Task 2: 借用、归还与退款

**Files:** 扩展 `core.hpp/core.cpp/core_tests.cpp`。

**Interfaces:** 同一 `submit` 接受提议、精确版本的接受、独立归还和退款；状态通过 `state()` 查询。命令指定行动者和实体 ID，模型不参与。

- [x] 写 `loan_moves_custody_not_ownership`、`duplicate_command_is_idempotent`、`insufficient_funds_transfer_nothing`、`cancel_transfer_releases_resources`、`deadline_is_inclusive`、`refund_debt_survives_nonpayment`。
- [x] 对提议租费 2/押金 10/借期 60，断言交割后玩家 8、林岚 22，丹炉所有者仍为林岚且持有者为玩家；归还本身不退款；退清后玩家 18、林岚 12。
- [x] 运行新增测试确认失败，再实现接受同一条款版本、参与者权限、双方动作位和资产占用、2 秒交割以及借约期限。
- [x] 实现取消、重复命令收据、归还槽、部分退款与未退余额、退款宽限；校验负数和溢出，不允许两个借约同时取得同一物品。
- [x] 运行全体核心测试；不只看正常交易一条路径。

## Task 3: 加工、研习与 S01 演示

**Files:** 扩展核心与测试，创建 `src/main.cpp`。

**Interfaces:** `PROCESS` 使用实际持有的丹炉与自有原料；`USE_POWDER` 使用自有药粉；`CANCEL_ACTION` 明确绑定未完成动作。

- [x] 写 `cannot_use_someone_elses_furnace`、`processing_finishes_once`、`spoiled_material_has_no_output`、`cancel_processing_has_no_yield`、`powder_use_consumes_once`、`normal_wear_to_zero_keeps_refund_due`。
- [x] 运行新增测试确认失败；实现 30 秒加工、品质继承、确定缺陷失败及损耗，生成稳定且不重复的产物 ID。
- [x] 实现 10 秒研习与低/普通/上品的 3/10/15 进度；保存完成次数，取消不产出、不消耗。
- [x] 演示固定 S01：接近、提议、接受、加工、归还、退款、使用；结尾检查玩家 18 灵石、一次研习、10 进度、丹炉 99、借约完成。
- [x] 构建并运行全部测试和演示，任何断言失败都返回非零退出码。

## Task 4: 可恢复快照与最终验证

**Files:** 创建 `save.cpp`，扩展头文件、测试、演示与 README。

**Interfaces:** `save_atomic(const World&, const std::filesystem::path&)`、`load_snapshot(const std::filesystem::path&) -> World`；加载返回新值，只有完成校验后调用方才替换当前 Core。保存运行代号，恢复时生成新的代号。

- [x] 写 `save_mid_processing_resumes_once`、`loaded_receipt_blocks_duplicate`、`corrupt_save_preserves_existing_world`、`previous_save_is_retained`。
- [x] 运行新增测试确认失败；实现版本化、带完整性校验的文本格式，保存实体、协议、进行中动作、事件和命令收据；解析限制文件大小与集合数量，拒绝重复键及非法枚举。
- [x] 保存先写同目录临时文件，再替换正式文件，保留上个有效版本；Windows 使用原子替换 API，错误时抛出明确异常，不以空世界覆盖旧状态。
- [x] 在加工第 15 秒保存，载入后再推进剩余 15 秒，只生成一份药粉并只损耗一次；继续完成 S01。
- [x] 运行构建、完整测试和演示；更新 README 与本计划复选框，记录实际工具链、覆盖范围和未验证项。
- [x] 审查本里程碑改动，修复会破坏资产、期限、取消或恢复的缺陷后再报告完成。提交只可包含本轮新增文件与对应文档，不包括用户原有删除；是否提交遵循当前会话要求。

## 后续里程碑（本计划未实现部分）

| 里程碑 | 后续交付与入口条件 |
|---|---|
| M2 规则自主交互 | 在 M1 可运行基础上加入完整行动、个人视图、消息/信念/关系、目标和候选；覆盖 S02—S08 与 T/B 检查 |
| M3 本地模型 | 用真实协议连接现有模型，测预算、缓存、排队与回退；不能把模型接入视为自动补齐 M2 |
| M4 UE 场景 | 安装并锁定匹配工具链的 UE 版本，绑定第三人称角色、场景和菜单；复用 M1/M2 规则 |
| M5 联测与试玩 | 运行时与画面同时负载、离线发布形态和连续两轮选择；以实测决定性能参数 |

## 本机准备记录

2026-10-28 已只读发现 VS 2022 Community 17.8、MSVC 19.38.33130，`VsDevCmd.bat` 可调用。未在启动器安装记录中发现 UE；部分注册表读取受限，不能据此断言全机没有引擎。未发现 PATH 或常见位置中的 CMake，因此本里程碑使用 VS 自带编译器，避免为了核心原型安装额外构建工具。已真实编译并运行核心，Windows SDK 足以支持本里程碑；UE 所需工具链版本仍需在引擎选型时核对。

执行方式：本会话直接实现并在完成时审阅，以控制上下文和 token 成本。用户已要求按上述顺序继续，先交付 M1；需要大体积下载、系统工具链变更或新阻碍时再说明实际影响。
