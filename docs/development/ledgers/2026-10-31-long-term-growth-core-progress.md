# SDD ledger — plan: docs/development/plans/world/2026-10-31-long-term-growth-core.md

2026-10-31。执行方式：当前会话顺序执行，TDD，最终一次整体审阅。内容联合校准v0.14已作静态核对，原参数不改。

Ruling: `.git`按环境配置只读，现工作区有大量既有改动/删除；在明确的新目录prototype/cultivation_core内隔离新增，不建立分支/工作树、不恢复或提交旧文件。此为遵守现工作区权限和原型隔离的选择，非声称创建了git worktree。

Ruling: 技能的git提交/工作台辅助脚本依赖写git和shell，不适用此环境；以本文件保留裁定/失败-成功命令/验证证据，不模拟提交。代码仍按逐项TDD和最终独立审阅执行。

Pre-flight Task1→2: ContentCatalog及StageDefinition由Task1定义，Task2只增数学函数，不重新解释来源参数。
Pre-flight Task2→3: GrowthResult须返回实际积分时长与达到满阶段所需边界，Core据此分段；全局SimTime和Duration均int64，过界明确失败。
Pre-flight Task3→4: 完整World包含收据、事件、占用与余数，加载必须先验证全量，再返回新World，不边解析边改旧世界。
Pre-flight Task4→5: 演示通过同一Core与save入口，不能直接修改正在执行的状态或伪造完成事件。

Task 1: complete — Python4测试与C++4测试通过；先观察编译器/头文件缺失的失败。初次测试临时目录超出可写根已改在模块build内；构建host参数按现有原型改为host_arch；资质高档测试木值10→60，使其符合水木平均70的原定义，未改算法。
Task 2: complete — 观察新增数学函数未实现的链接失败后实现；Content8组测试通过，含997次1秒分片与整日等价、巨大时长安全截到阶段满、非法余数/寿限溢出拒绝。MSVC对未声明聚合类型调用曾内部错误，先补接口声明后得到正常缺实现链接失败。
Task 3: complete — 先观察core头/源缺失的失败，再实现；Core8组通过，含实际前提、重复命令、两人争单席、取消、阶段满/寿尽同刻和分片等价。该版环境破坏/天气写入源仍未接，不据此宣称外部动态事件已实现。
Task 4: complete — 观察save头/源缺失失败后实现；Save5组通过，含在途恢复/命令去重、截断/版本/哈希/尾随/重复ID拒读、限额和失败写入不替换旧文件。Win32独占创建临时文件并MoveFileEx原子替换，未递归删除任何已有目录。
Task 5: complete — 实际Demo、CLI2项、Python内容编译5项、C++Content8/Core10/Save8组全部通过；存档8组连续20轮通过（160组重复回归，不是160个新增测试）。

## 审阅与修复证据

最终独立代码审阅发现两项P2：Accepted收据缺反向动作/人物/Cancel校验，以及合法分数格式但在途积分不可表示的余数。各自新增测试先实际失败，再修复；Core增加伪造收据5变体与不支持余数拒读，Save增加实际坏档文本加载/保存拒绝。复核确认两P2关闭、无新重要问题。

Ruling: 主审清理构建的RED脚手架——缺编译器时不得使用旧生成头。真实复制构建夹具中旧脚本在compiler缺失时仍构建成功（RED），改成强制compiler存在/每次核对来源后Python5项通过。未以脚本字符串匹配充当测试。

Windows保存调查：全套检查中多次复现MoveFileExW错误5；诊断确认写入/flush/close成功、目标非只读且两端DELETE探针可成功，但具体宿主拒绝来源未定位，未断言由某个扫描器造成。确定性不共享DELETE的锁可重现相同Move错误5/DELETE探针32；短锁60ms后释放的测试先失败。

Ruling: 对rename的5/32/33增加最多12次、间隔20ms的有界重试（最多约220ms等待），始终用同一已写好/flush/关闭的临时文件；目录或其他错误立即失败，不删目标、不copy覆盖。持续锁测试确认失败保留旧字节，短锁确认保存并读到不同random_seed的新World；最终20轮Save套件全部通过。write/flush/close错误立即捕获，失败清理只针对自建临时文件并报告清理错误码。独立复核接受该受限处理，没有把它当成修复未定位的外部根因。

## 最终运行命令与结果

- `python -X utf8 -m unittest discover -s prototype/cultivation_core/tests -p test_compile_catalog.py`：5项PASS。
- `powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\cultivation_core\build.ps1 -Target All`：Content8/Core10/Save8，共26组PASS，MSVC C++20 /W4 /WX。
- `powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\cultivation_core\build.ps1 -Demo`：SCRIPTED PASS，保存恢复最终World相同，取消停留无额外积累，进度10000仍为炼气一层且未自动晋级。
- `python -X utf8 -m unittest discover -s prototype/cultivation_core/tests -p test_demo.py`：2项PASS，退出不推进/保存，开发入口明确W DEBUG。
- 同一Save8组测试20次连续运行：全部PASS，输出保存在模块build/save-stress.log；没有当作500人/长期历史容量证据。
- 12份旧设计JSON、旧原型README/PL1/PL2报告保持哈希不变；额外核对13份旧交互源码/头文件/构建脚本与执行前哈希一致。没有复跑旧61项或PL训练，不声称其当前回归已通过。
- 最终文档检查：docs及新模块README共62篇Markdown，998处本地链接（505处锚点链接）有效；13份设计JSON可解析，当前任务队列已切到M3b，M3a五Task/24步骤完成状态一致。

## 交付状态与下一项

M3a限定范围完成。未实现M3b资源/学习/交易/K、M3c G1、外部天气/破坏源、M4自主/策略或M5共享500人；初始学习是声明的开发夹具历史，非真实执行学习。事务路径当前复制World保留失败前状态，长期历史/容量待之后测量。

下一项按既定范围开展M3b。当前工作留在新模块与设计/技术文档，`.git`只读，不创建提交/合并/发布，也不删除用户工作区。技能中的分支集成流程不适用本次交付，无需另选merge/PR/丢弃方案。
