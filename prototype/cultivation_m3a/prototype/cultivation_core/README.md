# 长时成长领域原型 M3a

本模块将[联合校准v0.14](../../docs/game_content/packages/content/JOINT_CALIBRATION_CLOSURE.md)的成长子集接入独立C++20执行器。范围见[长期领域原型](../../docs/technical/prototype/LONG_TERM_CORE_SCOPE.md)，执行证据见[计划进度](../../docs/development/ledgers/2026-10-31-long-term-growth-core-progress.md)。旧借炉SF0与PL1/PL2保持独立，没有迁移它们的资产、秒级参数或存档。

## 运行与检查

从项目根目录PowerShell执行，需要已有Python和VS x64 C++工具链；构建/测试不下载依赖、不启动模型或训练。

```powershell
# 标准库Python测试：来源/版本/哈希/所选内容
python -X utf8 -m unittest discover -s prototype/cultivation_core/tests -p test_compile_catalog.py
# 全部C++检查
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\cultivation_core\build.ps1 -Target All
# 自动运行：修炼→中途存读档→取消/停留→继续到瓶颈
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\cultivation_core\build.ps1 -Demo
# 自动演示及手动入口的端到端检查（先构建-Demo）
python -X utf8 -m unittest discover -s prototype/cultivation_core/tests -p test_demo.py
# 手动开发菜单
powershell -NoProfile -ExecutionPolicy Bypass -File .\prototype\cultivation_core\build.ps1 -Play
```

单独可用`-Target Content/Core/Save`。生成头、可执行文件、测试和演示存档均在本模块build下。手动入口1开始、2输入世界秒推进、3取消、4保存、5加载、6查看、0退出；退出/输入结束不自动完成动作或保存。

## 当前行为与限制

- 构建时核对七份来源的精确版本/哈希，选择三门功法和炼气13层/筑基3段，输出定型常量。没有通用执行全部设计JSON的加载器。
- 修炼读取实际卷、控制≥20、资质、身体、环境/许可/位置与席位；精确有理进度和余数，取消保留真实已得值。
- 阶段满停在瓶颈，不自动晋级、增加寿元、生成物资或授技能。等待也不自动产出。
- 时间按阶段/寿尽边界推进，寿尽与阶段满同刻先停止生命/动作；同席争用按实际提交顺序，不给最小人物ID自动优先。
- 在途存读档保存余数、占用、收据和事件；拒绝不支持版本/绑定、坏数据/重复ID/超限，写入先校验并原子替换，失败保留原文件。

两人、单席是明确开发测试夹具，不是已生成的v0.7地区或500人世界。初始学习标为INITIAL_HISTORY；本版没有实际执行理论/练习/反馈过程，也没有完整人物历史生成器。控制台是显式W调试入口，**不是**完成个人认识隔离的玩家界面或策略输入。

环境天气/破坏等外部事件源、移动、正式K投影、学习/控制训练、药效/库存/交易/责任、G1、持续自主和500人负载仍按M3b—M5接入。世界中未注册这些写入源，本版不能用来证明它们的动态结算；不因已有类/定义而宣称已实现。

精确整数算法在受支持数值范围内工作，无法安全表示的输入明确拒绝；不会用浮点近似或回绕继续。当前为同步单线程执行：为事务失败保留旧World会复制当前状态，未测长期历史成本，不作500人性能结论。

2026-10-31最终验证：C++ Content8/Core10/Save8组、Python内容编译5项/CLI2项与实际Demo通过；Save8组连续20轮通过。独立审阅的两项P2已用失败测试复现、修复并复核关闭。Windows原子替换对特定拒绝/占用错误最多12次有限重试，持续失败保留旧文件；未定位的宿主错误来源不作具体归因。完整证据、限制与下一项M3b见实施进度。
