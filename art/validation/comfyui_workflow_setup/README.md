# 2026-11-16 宗门工作流搭建核验

状态：**WORKFLOW_SETUP_VALIDATED / NOT_RENDERED / NOT_VISUALLY_APPROVED**。

## 实际执行

- 阅读半写实国风风格规范、岚川山宗空间母版、两张概念板和两幅 v2 总图。
- 只读访问运行中的 ComfyUI `system_stats`、`object_info`、`queue`；现有服务正常，检查时队列为空。
- 将已有鸟瞰 PNG 上传到 `input/physics_cultivation/lanchuan_8f8c4d3debd8d153.png` 作为图生图可读取示例。原文件 SHA256 前缀为 `8f8c4d3debd8d153`，未覆盖仓库原件。
- 搭建文生图、参考重绘、放大细化三套 UI/API JSON，默认镜头 02、seed `2026111602`，并写入 01–12 镜头预设。
- 在线结构检查：3/3 通过；本机 ComfyUI 原生 `execution.validate_prompt`：3/3 通过、无节点错误。
- 原生验证使用现有 `D:\anaconda3\envs\therock312\python.exe`，CPU 模式导入必要原生模块，无模型加载与采样。
- 独立只读审查已核对 UI/API 连线、widget 顺序、自动尺寸关联及本机节点源码兼容性，未发现已证实的问题；该审查不替代前端交互或真实采样测试。

证据：

- [schema_check.json](schema_check.json)：设备、版本、当时队列、节点与 UI/API 连线检查、API 图哈希。
- [native_validation.json](native_validation.json)：本机后端参数验证、输出节点和同一 API 图哈希。
- [input_check.json](input_check.json)：通过 `/view` 回读上传参考图，完整 SHA256 与仓库原件一致；完成时队列为空。
- 两张 `*_preview.jpg` 仅是旧参考图的缩小检查预览，**不是本次新生成图**。

## 适用边界

没有向 `/prompt` 提交生成任务，没有新宗门采样成图，未进行真实前端交互导入测试、速度/显存测试或美术验收。原生参数校验不会执行模型计算，因此不能据此声称驱动推理、2MP 采样或画面效果已验证。

原生验证脚本首次在沙箱导入时没有输出，确认是本任务进程后停止该进程，宿主运行可正常导入；未停止现有 ComfyUI。初版脚本的临时模块名导致原生模块循环导入，改为标准包导入后，最终三套后端验证通过。没有重装或修改 ComfyUI。

现有带标注鸟瞰仅作可读取示例；正式生成需换无字单幅图。当前 SD3 结构 ControlNet 不兼容本版 SDXL，工作流没有引用该权重；没有建立精确坐标或跨镜头一致性保证。

未修改 Blender/UE 工程、地图、现有宗门图或 NPC 模型训练状态。工作流使用和 GitHub 来源见 [tools/comfyui/README.md](../../../tools/comfyui/README.md)。
