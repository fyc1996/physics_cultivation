# 逐步操作演示 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 将 M1 的流程变成可用数字菜单逐步操作、能理解每一步资产与时间变化的中文控制台演示。

**Architecture:** 增加使用流输入输出的控制台适配器，所有资产和动作仍通过已有 Core；保留自动 S01，新增 `-Play` 进入交互。本次为 M1.1 的体验入口，NPC 回应沿用固定场景条件；完整目标、候选和性格决策继续由 M2 实现。

**Tech Stack:** 现有 C++20/MSVC/PowerShell，无新增依赖。

**Spec:** [详细设计第 11—13 节](../../../technical/prototype/INTERACTION_DESIGN.md)、[M1 运行说明](../../../../prototype/interaction_m1_m2a/prototype/interaction_core/README.md)。用户已要求在上一版上进行“逐步操作并看清后果”的下一步。

## Global Constraints

- 租费 2、押金 10、借期 60 秒；加工 30 秒、研习 10 秒，沿用 Core 的实际结算。
- 主菜单提供交谈与借还、加工与研习、等待、存读档及退出；各子菜单可返回，不因浏览、无效输入或 EOF 推进时间。
- 借用在提交前显示具体条款并由玩家确认。确认后人物按固定场景回应；不得把该回应宣传为已完成自主 NPC 或模型接入。
- 加工与研习只启动动作；通过等待推进，可中止或在中途保存。移动和短交割可直接推进到完成，并解释经过时间。
- 只显示玩家资产、本人借约和当面发生的结果，不展示其余人物背包、缺陷、余额或模型调试字段。
- 保留旧 `-Demo` 自动验证，默认构建运行全部测试；新增 `-Play`、可选 `-BuildOnly` 和双击启动入口。

## Review Focus

- 菜单等待被当作现实计时：无输入及 EOF 时不得自动完成动作。
- 取消确认却已经付款：取消条款卡后钱、物品和时钟不变。
- 玩家尚未拿到工具却加工：给出可理解反馈，保留原料。
- 中途读取快照后命令 ID 冲突：根据恢复后的收据生成 ID，后续动作仍可正确完成一次。
- 读档失败破坏当前进度或中文乱码：加载成功后再替换状态，输出明确错误，启动入口配置并恢复终端编码。

## 文件与接口

| 文件 | 变化 |
|---|---|
| `prototype/interaction_core/include/interaction/console.hpp` | `run_interactive(Core&, std::istream&, std::ostream&, const std::filesystem::path&) -> int` |
| `prototype/interaction_core/src/console.cpp` | 数字输入、菜单、状态和变化说明；通过 Core 执行动作及保存恢复 |
| `prototype/interaction_core/src/main.cpp` | `--interactive` 分派，默认自动演示保留 |
| `prototype/interaction_core/tests/console_tests.cpp` | 脚本输入驱动真实交互适配器，以 Core 的最终状态断言 |
| `prototype/interaction_core/build.ps1` | 默认两组测试、`-Play` 及只构建；中文输出编码在结束时恢复 |
| `prototype/interaction_core/play.cmd` | 用户双击启动交互 |
| `prototype/interaction_core/README.md` | 优先说明怎么玩、怎样退出、怎样运行自动验证 |

## Task 1: 可测试的交互入口

- [x] 写真实输入脚本测试：完整 S01、取消借用确认、先加工被拒、菜单错误与 EOF 不耗时、中途取消、保存恢复后完成、读档失败保留状态。
- [x] 用占位适配器构建，确认依赖互动行为的用例失败；原 31 项保持通过。
- [x] 实现菜单与状态投影：显示自己的钱、原料/药粉、实际持有丹炉、进行中动作及本人借约；所有拒绝信息用中文解释。
- [x] 实现借还与加工/研习菜单；固定条件经确认才产生提议与交割。加工中断使用现有 CANCEL_ACTION，普通操作不能绕过忙碌约束。
- [x] 实现等待与存读档，动作完成后显示资金、物品、进度及时间变化；全部交互测试通过。

## Task 2: 启动、自动检查与说明

- [x] 给 main 增加 `--interactive`，保留默认 S01；构建脚本默认运行核心及交互测试，增加 `-Play` 和 `-BuildOnly`。
- [x] 加入双击启动入口；检查错误退出码，不更改机器全局执行策略；设置和恢复终端 UTF-8 输出编码。
- [x] 实际通过脚本输入运行交互可执行文件，核对中文输出及 S01 最终状态；再运行旧自动演示。
- [x] 更新 README、实现状态和进度记录，并做一次最终只读审阅，按实际测试报告交付。

## 本轮设计选择

使用固定林岚借炉场景，可重复申请、提前归还、逾期继续持有和催退；钱不足、工具未持有或正在忙碌时均按真实 Core 结果反馈。为避免误导，本轮不模拟动态议价、其他 NPC 自主行动或关系成长。它们仍需 M2 的完整执行与认知模块；这里的接口允许后续替换固定回应。

交互默认存档 `interactive.save` 位于运行目录（官方入口为 `build/`）。加工、研习中退出不自动推进或保存；玩家可在退出前显式保存。程序结束或输入流结束均正常返回，不强制完成当前动作。
