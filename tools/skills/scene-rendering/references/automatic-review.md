# 自动审查与纠错

## 每阶段审查

| 阶段 | 检查项 | 纠正动作 |
|---|---|---|
| 文字描述 | 风格、建筑身份、层数、用途、空间关系是否明确且互相一致 | 补齐描述并消除冲突 |
| 场景图 | 主体完整性、与描述相符程度、结构和尺度、项目风格 | 调整提示词、取景或种子重出候选，再交用户确认 |
| 独立细化图 | 是否沿用确认设计，是否混入其他物体，遮挡和模糊是否妨碍建模 | 修正裁取、背景与重绘参数，补充必要视图 |
| 最小构件图 | 是否拆成独立实体，轮廓、厚度、底部、接口与多视图是否清楚一致 | 继续拆分或重绘单件，注明补设计依据 |
| 图生 3D | 文件可读、有效网格、粘连与缺失、比例、对源图的造型符合程度 | 改输入图或生成参数后重试，或在 Blender 修整 |
| Blender 组装 | 原型数量、位置、比例、接口、悬空、穿插、遗漏、整体设计符合程度 | 调整构件或装配，再渲染多视图检查 |

技术脚本提供可重复检查。图像清晰度指标只能提示模糊风险；背景混入、结构错乱和风格需要实际查看图片。正常文件尺寸、UV 和材质不代表造型已通过。图生 3D 的源网格可有待修整项，最终导出需检查适用的 UV、材质、尺寸和部件完整性。

审查代理可用时，独立提供当前原图、必要的多视图、对象描述和已确认设计，要求指出具体问题位置及证据。不要只把执行者的“已经修好”结论作为输入。无法看到图片、视图不足或证据矛盾时记录“无法判断”，补证据后再审查。

## 纠错循环

每个对象和阶段保留初始尝试及至多两轮自动纠正。一次纠正需要记录问题、原因判断、采取动作、修复前后的文件与再审查结论，改动应针对已定位的问题。成功后继续下游，达到上限仍不通过则停止该对象自动重试并向用户展示证据。

同一问题影响多个对象时，先修正共同上游。上游输入或设计变化后，所有依赖该版本的下游结果需重新复核，纠正次数不能通过更换对象编号或重建记录清零。另一个独立对象不因该失败被无故阻塞。

审查状态采用“通过”“需修正”“无法判断”，输入已变化的结果显示待复核。只对当前输入哈希匹配的结论放行。保存历史，避免用新文件覆盖修复前的证据。

## 用户确认

整体设计图自动审查通过后等待用户确认，再进入独立细化与原型制作。中间阶段自动推进，最终组装模型再次交用户确认。若用户只要求某个阶段，按该范围交付。

用户批准绑定该次设计或组装版本的文件证据。上游设计有实质改变时，旧批准不能替代新设计确认。系统检查通过、审查代理通过和用户批准分别记录，测试用批准不能写成真实用户批准。

## 记录与页面

每条审查至少保留对象编号、阶段、输入文件与哈希、依赖版本、问题位置、原因判断、修复动作、结论、纠正轮次和证据路径。图片与模型都使用实际文件来源。评估页呈现对象级状态、阻塞理由、修复前后图和用户确认状态。

项目技术检查入口为 `tools/comfyui/scene_audit.py`，每个运行目录的 `audit.json` 保存阶段记录。本次明确授权的小型构件验证使用 `purpose="component_validation"`，正式制作使用 `purpose="production"`。验证目的只用于验证后端和机制，不产生真实用户批准，也不能用于跳过正式场景的整体设计确认。

Python API 如下。`dependencies` 为字符串键列表，例如 `["scene:scene_image", "plinth:part_detail"]`，键格式为对象编号与阶段以冒号连接。技术与视觉审查均为当前版本的 `passed` 后才能前进。

- `init_run(run_dir, purpose="production")` 初始化正式运行，或为独立机制验证指定 `component_validation`。
- `record_review(run_dir, object_id, stage, artifacts, technical, visual, dependencies=(), issues=(), action="", reviewer="...")` 保存本次审查。阶段为 `description`、`scene_image`、`object_detail`、`part_detail`、`mesh`、`assembly`。`technical`、`visual` 分别含 `verdict` 与证据文件路径列表 `evidence`，结论为 `passed`、`needs_fix` 或 `uncertain`。`issues` 记录具体位置、原因与修正建议。
- `reserve_correction(run_dir, object_id, stage, action)` 在发起修复前登记本轮动作，最多两轮并保留历史。然后执行针对性修复、重新出图或处理网格，再以当前文件记录审查。记录器自身不替代实际修复和任务执行；执行代理需读取问题、针对性调整、重跑实际任务、再审查并记录。下一条 `record_review` 会结束该次待审纠正。
- `refresh(run_dir)` 对照当前输入 SHA 与依赖版本，将旧结论标为待复核。
- `can_start(run_dir, stage, dependencies)` 在推进前核对依赖与确认条件。正式运行进入 `object_detail` 及之后阶段需整体设计确认，最终组装交付需最终用户确认。
- `confirm(run_dir, checkpoint, user_evidence_file)` 的 `checkpoint` 为 `design` 或 `final`，仅在实际收到用户对该版本的批准后使用。证据 JSON 含 `actor="user"`、`decision="approved"` 和明确评语 `message`。保存真实消息来源，不制作虚假批准文件。

可执行入口：

```powershell
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/scene_audit.py refresh art/validation/scene_reviews/当前运行编号
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/scene_audit.py overview art/validation/scene_reviews/当前运行编号
```

“当前运行编号”需替换为实际运行目录。`overview` 生成 `audit.html`，场景评估页提供该审查页入口。页面展示真实证据与状态，自动审查通过仍与用户确认独立。
