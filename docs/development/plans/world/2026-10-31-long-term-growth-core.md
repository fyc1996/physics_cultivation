# M3a 长时成长领域基座 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking. 已顺序完成，实际RED/GREEN、裁定和最终检查见[执行记录](../../ledgers/2026-10-31-long-term-growth-core-progress.md)；不要重复执行已完成Task。

**Goal:** 交付能实际执行长期修炼、取消、寿尽和中途恢复的C++开发原型，验证v0.14采用范围中的成长子集；不把此里程碑冒称完整G1或500人游戏。

**Architecture:** 在`prototype/cultivation_core/`新增长期模块，借用旧原型的提交/推进/只读模式，不修改旧SF0/PL源码和数据。离线Python选择性编译固定来源JSON为C++常量；C++世界权威结算状态与统一时间，所有状态变更由命令和事件完成。

**Tech Stack:** C++20/MSVC、Windows PowerShell、Python标准库；无联网下载或新增第三方运行库。构建沿现有`interaction_core/build.ps1`的vswhere/MSVC入口模式，生成物只进新模块`build/`。

**Spec:** [长期领域原型首范围](../../../technical/prototype/LONG_TERM_CORE_SCOPE.md)§3；参数采用[联合校准v0.14](../../../game_content/packages/content/JOINT_CALIBRATION_CLOSURE.md)及其精确来源；当前任务队列见[阶段复盘](../../STAGE_REVIEW.md)。用户已授权依该顺序推进，不按旧500人计划自动切回语言模型路线。

## Global Constraints

- 模拟秒非负int64、1日86400秒/1年360日；保留世界年尺度，不将旧30秒配方搬入长期规则。
- M3a仅已炼气人物、正常积累/等待/取消。学会本境卷、控制≥20、身体、实际环境/权限/占用逐项检查；阶段满停止，无突破/药效/新知识或自动晋级。
- 进度0..10000，余数保存；无跨阶段溢出，取消保留实际进度。寿尽先停止动作，不能在同刻借阶段完成复活。
- 旧`interaction_core`和`policy_learning`及全部旧设计JSON只读；不迁移旧夹具。新测试配置不改参考地区容量或新增剧情。
- 命令ID和稳定实体ID不当数值特征/永久排序依据；相同命令去重。调试W不是产品K或网络输入。
- 实施时在指定新模块内隔离写入；不得恢复已有删除、全局git add或提交无关文件。当前`.git`只读，不将提交作为验证前提，不自动发布或合并。

## Review Focus

- 长时间积分乘法超界：Task2覆盖最大模拟时间/非法分母/不支持数值；报错而非回绕。
- 阶段完成与寿尽同刻：Task3测试寿尽先结算，状态/占用不遗留。
- 中断、重发命令及分片推进：Task3/4比较同一最终状态/余数/事件，取消不补收益。
- 坏存档/版本/来源哈希/重复ID：Task1/4拒读且保留当前世界，不能补默认健康/未掌握数据。
- 同一设施竞争及固定ID偏置：Task3测试提交顺序的实际占用，停止释放；不从个人未知真值生成候选（候选投影不在M3a）。

## 文件与接口边界

| 文件 | 职责 |
|---|---|
| `prototype/cultivation_core/tools/compile_catalog.py`、`tests/test_compile_catalog.py` | 校验七来源版本/哈希，导出三门功法与16阶段等选定常量；Python标准库测试 |
| `include/cultivation/content.hpp`、`src/content.cpp`、`tests/content_tests.cpp` | 定型定义/目录一致性与精确积累算法 |
| `include/cultivation/core.hpp`、`src/core.cpp`、`tests/core_tests.cpp` | 人物/环境/动作/命令/事件、时间积分与只读世界 |
| `include/cultivation/save.hpp`、`src/save.cpp`、`tests/save_tests.cpp` | 版本快照、严谨读取和原子保存 |
| `src/main.cpp`、`build.ps1`、`.gitignore`、`README.md` | 构建、开发者操作入口、实际验证边界 |
| `docs/development/ledgers/2026-10-31-long-term-growth-core-progress.md` | 执行时建立的证据/裁定记录，不预填成功 |

生成头`build/generated_content.hpp`与测试/演示产物不进入设计目录。新模块namespace为`cultivation`，不和旧`interaction`符号混用。

### Task1：离线内容选择性编译和定型目录

**Interfaces:** Python `compile_catalog(adoption_path: Path, output_path: Path) -> None`；CLI `--adoption PATH --output PATH`。C++ `ContentCatalog compiled_catalog()`返回`content_version`、来源清单、`MethodDefinition`、`StageDefinition`和有限寿限/效率规则；ID查找缺项抛显式错误，不按枚举位置猜内容。

- [x] 写`tests/test_compile_catalog.py`：真实v0.14可编译；任一来源字节改动/版本错/缺必需字段/重复阶段ID均拒绝；输出不含作者敏感性表、expected答案或next_content；未完成写入不覆盖旧输出。
- [x] 运行`python -X utf8 -m unittest discover -s prototype/cultivation_core/tests -p test_compile_catalog.py`，确认缺实现的失败。
- [x] 实现编译器和定型目录，校验三门功法的适配规则、炼气13层/筑基3段、日历/寿限/积累因子；禁用未选择模块并输出源哈希，不导出全世界真相字段。生成结果按稳定ID排序以复现，执行公平不使用此排序。
- [x] 创建`build.ps1`的`-Target Content/All`选择及MSVC构建，创建`content_tests.cpp`核对`realm.qi.layer_01`180有效日、炼气层总预算29年、清衡适配固定1000‰、赤炉三个适配档与未知定义拒绝。
- [x] 运行上述Python测试及`powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\cultivation_core\build.ps1 -Target Content`，确认通过并记录输出。原型仍未开始G1/自主训练。

### Task2：有界精确积累与寿限派生

**Consumes:** Task1的`ContentCatalog`。

**Produces:** `ProgressState { int progress; int64 remainder_numerator, remainder_denominator; }`；`GrowthResult integrate_growth(const StageDefinition&, const GrowthFactors&, Duration seconds, ProgressState)`；`SimTime life_deadline(SimTime birth_at, int base_years, int constitution_permille)`。`GrowthFactors`含实际适配/环境/辅助‰，实际动作的辅助固定1000。

- [x] 在`content_tests.cpp`加入失败测试：180日基准满10000；500/1000/1500‰、环境1250‰、数学辅助1200‰按精确分数结算；1秒分片与整段相同；达到目标不溢入下一阶段。
- [x] 运行Content目标确认新增测试失败。
- [x] 实现整数约分和显式溢出检查：先限制到进度满所需的最早时间，不用float和逐秒循环；中间乘积不能证明安全时拒绝，保存规范化余数。寿限从出生累计，不从进入境界重新计年。
- [x] 加入进度/余数非法、负时长/不支持因子、寿限加法溢出测试，确认错误有类型/范围信息；外部用户反馈边界以后由K层处理，不将诊断直接喂网络。
- [x] 重跑Content目标，记录测试数量/结果。

### Task3：权威命令、环境占用与统一推进

**Produces:** `World make_growth_fixture()`（无姓名故事，显式初始历史/版本）；`Core(World, ContentCatalog)`、`Receipt submit(const Command&)`、`void advance_to(SimTime)`、`const World& state() const`。`Kind={BeginCultivation,Wait,Cancel}`；`World`保存实际状态、动作/占用、收据、事件和非负时钟。

- [x] 写`core_tests.cpp`失败测试：未学卷、控制19、身体不允、实际环境不足/权限不足或名额已占均不能正常积累；控制20/合格条件可开始；开始本身不发完整周期收益。
- [x] 运行`build.ps1 -Target Core`确认失败，再实现提交/实际前提/只读状态及有限事件推进；开始和终止都提交事件，命令重复只返回原收据。
- [x] 加入并运行时间测试：等待不产修为；取消保留已积累并释放席位；阶段满停止；寿尽中断；同刻寿尽优先；倒退推进拒绝且状态不变。外部条件变化先推进到其时刻再应用，不能追改已结算区间。
- [x] 加入并运行两人争单席、交换人物ID但保持提交顺序的变体、离场/中断释放和多次快进等价。M3a只检执行，不宣称这些测试实现了K候选隔离。
- [x] Content/Core全绿后记录实际结果。无独立满时工作/学习/调息与积累同得收益；未接的动作明确Unsupported。

### Task4：完整在途状态与坏快照拒读

**Produces:** `void save_atomic(const World&, const ContentCatalog&, const filesystem::path&)`、`World load_snapshot(const filesystem::path&, const ContentCatalog&)`。快照单独schema`cultivation-save/0.1.0`，不是0.14内容版本或SF0存档。

- [x] 写`save_tests.cpp`失败测试：非整日修炼中途保存/加载，继续推进与不中断路径的状态、余数、占用、收据/事件序号一致；加载不重发命令或阶段收益。
- [x] 运行`build.ps1 -Target Save`确认失败，使用标准库实现完整校验后返回新World；不在旧World上边解析边修改。原子替换以同目录临时文件完成，失败保留原可读文件。
- [x] 固定初版输入上限：单字符串4096字节、每集合100000项、文件16MiB，读取前/过程中检查；测试截断、尾随垃圾、重复ID、非法范围/余数/占用、错误版本/哈希和SF0格式拒读。
- [x] Save/Core/Content全绿，并证明拒读后调用方原世界不变；明确本模块不自动迁移旧存档。

### Task5：长时开发演示、整体验证与记录

**Produces:** `cultivation_demo --scripted`及可选手动开发菜单；`build.ps1 -Target All/Content/Core/Save -Demo`，默认只运行测试，启动模型/训练不是构建副作用。

- [x] 先写脚本演示验收：开始修炼→推进非整日→保存/恢复→继续→取消/重新安排→阶段满或寿尽；核对来自Task2的精确预算，无新增材料/寿元/知识。开发入口明确显示“W调试，非个人决策视图”。
- [x] 实现菜单/演示及README，显示实际模拟时间和阶段结果，支持概括推进，不逐日点击。输入结束/退出不自动完成尚未完成动作，不隐式保存。
- [x] 运行Python内容编译测试、`build.ps1 -Target All`和`build.ps1 -Demo`；检查实际输出、退出码及初始/最终资源状态。若旧代码保持哈希不变，只记录隔离证据，不冒称跑过旧61项回归。
- [x] 对照scope§3与Review Focus完成主审，按适用技能做一次整体代码审阅；重要问题实际修复并复测后才宣称M3a完成。测试不通过就记录未完成，不能以文档/计划代替结果。
- [x] 在progress记录命令/结果/裁定/残余限制，更新阶段队列到M3b。M3a完成不宣称G1、完整K、自主计划、训练、3D或共享500人已通过；后续按同一范围分段接入。

## 计划自检

Task1覆盖来源/版本/依赖与选择性导出，Task2覆盖精确积累/寿限，Task3覆盖动作/时间/占用/终止，Task4覆盖在途存档与拒读，Task5覆盖可运行演示和证据。字段类型/接口均由其负责Task定义，五类Review Focus有对应失败测试；scope中明确留给M3b—M5的内容不伪装在本计划交付内。

本计划已在M3a限定范围执行完成；后续按用户授权顺序进入M3b，不将本计划重复执行或当作G1/自主/500人已完成。涉及破坏性操作、对外发布或无法在当前工作区内安全实施时才单独处理。
