# 共享世界自主NPC Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 同一共享世界至少500人，无玩家输入，真实本地模型选择策略，报告个人行为、信息隔离、资产因果及全链路性能。

**Architecture:** C++权威执行库存/资金/交易/工位/委托/学习及成长；复用cultivation_core精确成长和存档编码。Python标准库通过DLL调用，负责个人K、偏好/目标/条件计划、规则对照、局域模型HTTP、调度和日志。模型只接个人视图及据此产生的策略候选。

**Tech Stack:** MSVC C++20、Python标准库/ctypes、现有llama.cpp与本地Qwen3-4B；不下载依赖，不覆盖PL实验。

**Spec:** [共享自主验证契约](../../../technical/validation/protocols/SHARED_NPC_AUTONOMY.md)，用户2026-10-31明确授权四步顺序及交付。

## Global Constraints

- 同一World至少500名实际持续NPC，玩家不计入；普通生活背景处理。
- 世界真相与个人认识分开；候选不依赖未获知真相；多种合理选择。
- 模型新决策、模型策略复用、规则、回退和初始化分别记录。
- 首轮是共享地点内的非战斗子集；不宣称完成地图行走、G1、战斗或3D。
- 原内容JSON及旧原型不迁移改写。新增运行配置单独版本，来源可追溯。
- 当前.git只读且工作区有既有改动；在prototype/shared_world新增，不提交/还原既有文件。

## Review Focus

- 失效报价、重复命令、过期/拒绝/中断不能双花或生成免费资产（Task1）。
- 反馈的可见范围及候选间接泄漏，改变未知资产不影响个人输入（Task2）。
- 等待、预算与有限策略复用，持续受阻不无限重试（Task3）。
- 模型失败、错误编号、队列公平、冷启动与重评峰值完整计入（Task4）。
- 在途成长/加工/委托与K/计划存读档、逐步/快进一致（Task1/5）。

## Task 1: 共享执行

Files: `prototype/shared_world/{build.ps1,native.py,cpp/engine.hpp,cpp/engine.cpp,cpp/bridge.cpp,tests/test_execution.py}`；为成长存档增加内存编码API。

Interfaces: `NativeWorld(count, seed, scarcity)`，`state()`调试W，`command(id, actor, verb, target=-1, item=0, quantity=0, price=0)`，`advance(seconds)`，`dump()/restore(text)`。

- [x] 写并运行失败测试：交易须卖方报价/买方接受，重复请求不重复交割；有限资源/单工位；委托双方同意/实际托管；取消无免费产出；时间/存档等价。
- [x] 实现版本化世界、真实资产/占用/事件、成长桥接及有界快照。
- [x] 执行模块测试并登记RED→GREEN证据。

## Task 2: 个人认识

Files: `knowledge.py,tests/test_knowledge.py`。Interfaces: `observe(state, actor, previous)`；`candidates(view, preferences)`只消费K。

- [x] 先测试其他人的隐藏库存变化不影响输入/候选；旧报价保留到实际获知变化；反馈只进入可观察者。
- [x] 实现自我状态、公开公告/工位/资源的本地观察，事件限定投递，未知不补0。
- [x] 运行知识及执行回归。

## Task 3: 目标、计划和规则基线

Files: `decisions.py,simulation.py,tests/test_autonomy.py`。Interfaces: `Simulation(world, backend, seed)`，`run(rounds)`，逐人K/goal/plan/trace。

- [x] 先测试无玩家循环、拒绝/耗尽后重评、等待上限、预算不重置、偏好/认识的行为差异。
- [x] 策略候选覆盖成长、获取/加工/买卖、委托及求教；不按固定职业驱动；规则来源显式标记。
- [x] 用小规模调试，再运行实际500规则对照。

## Task 4: 本地模型与调度

Files: `inference.py,run.py,run.ps1,tests/test_inference.py`。Interfaces: 同一`choose(view,candidates)`后端协议；真实HTTP输入仅个人K；有界批次并发、公平轮次、执行前版本检查。

- [x] 先测试格式错误/越界输出回退且不计模型覆盖、请求隔离、队列次序/超时和统计来源。
- [x] 连接现有本地模型；记录实际请求/输出/时间/token、首规划/持续/集中重评，不脚本代替主决策。
- [x] 运行真实模型500人，覆盖未完成者明确列出。

## Task 5: 联合验证与报告

Files: `validation.py,tests/test_validation.py,README.md`，`docs/technical/validation/runtime/SHARED_NPC_REPORT.md`，导航/阶段状态。

- [x] 测试守恒/占用/授权/信息反事实及存读档继续一致，错误能被检测。
- [x] 多种子/资源/偏好/消息配置运行；输出逐人轨迹、双方资产事件、初次/稳态/集中重评耗时、队列分位数、RAM/VRAM和回退/覆盖。
- [x] 整体审阅并修复重要问题；报告实际限制，不凭人数宣称体验流畅。
