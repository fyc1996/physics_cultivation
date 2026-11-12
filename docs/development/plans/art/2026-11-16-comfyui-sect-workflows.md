# 宗门 ComfyUI 工作流制作记录

**目标：** 先交付可导入的工作流，用于重新制作岚川山宗总览与局部概念渲染。

**依据：** `docs/art/STYLE_GUIDE.md`、`docs/art/岚川山宗_空间母版_v2.md`、现有概念板和 `art/references/` 两幅 v2 参考图。

**实施选择（制作方判断）：**

- 使用现有 `sd_xl_base_1.0.safetensors` 和 `sdxl_vae_fp16fix.safetensors`，全部采用原生节点。
- 文生图适合重新探索画面；图生图适合依据单幅参考或同相机白模继续重绘；分开提供放大细化，方便先挑选构图。
- 不选 SD3：本次本机资源与 12GB 显存下，优先建立简单、可复用的 SDXL 基线。
- 不混用现有 SD3 结构的 ControlNet，不自动下载模型、修改依赖、重启服务。
- 保留空间母版，但文字和普通图生图不能精确锁定道路、桥梁或多视角几何。
- 生成图为概念参考；UE 场景渲染、可生产资产与最终人工批准另行验收。

## 文件与步骤

- [x] `tools/comfyui/scene_presets.json`：统一风格、负面词、01–12 镜头与人工核查项。
- [x] `tools/comfyui/workflow.py`：生成 UI/API 两种图、只读检查、参考图上传；默认不提交生成任务。
- [x] `tools/comfyui/workflows/`：文生图、参考重绘、放大细化三套可视化 JSON 与 API JSON。
- [x] `tools/comfyui/validate_native.py`：在现有 Python 中调用 ComfyUI 后端验证，不执行采样。
- [x] `tools/comfyui/README.md`：导入、切换场景、参数建议、输出归档、来源及限制。
- [x] `art/validation/comfyui_workflow_setup/`：记录本次设备/节点、图结构及后端验证结果。

## 验证范围

检查节点存在、模型选项、参数、UI/API 连线一致、无环、输入可读、PNG 元数据用途与输出节点；调用本机 `execution.validate_prompt` 检查后端接收条件。不得通过向 `/prompt` 提交任务来冒充“只验证”。本次不批量生成宗门图，不宣称视觉质量已提升。

不覆盖仓库既有图、母版、场景或其他未提交工作。交付在当前共享工作区的新增目录中，不进行提交、推送或分支集成。

## 本次结果

在线节点与 UI/API 结构检查 3/3 通过；现有 ComfyUI `execution.validate_prompt` 参数校验 3/3 通过。证据哈希与当前 API 图一致；12 个场景预设可解析，本次没有采样出图和视觉验收。检查报告及限制见 `art/validation/comfyui_workflow_setup/README.md`。
