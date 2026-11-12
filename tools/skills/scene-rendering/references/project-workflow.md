# 项目现有工具入口

所有项目路径均相对 `D:\AI\physics_cultivation`，在项目根目录运行命令。

固定阶段与自动审查见 [automatic-review.md](automatic-review.md)。本页列出已有工具，其能力以实际运行结果为准。

## 场景配置与评估页

先读 `tools/comfyui/SCENE_PIPELINE.md`。示例配置在 `tools/comfyui/scenes/library_review_v1.json`，复制成当前场景版本后修改，避免覆盖先前候选和反馈。

```powershell
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/prepare_scene.py tools/comfyui/scenes/library_review_v1.json
```

示例命令会刷新该示例的评估页。实际任务使用新建的配置文件路径。

配置字段包括 `scene_id`、`preset`、`seed`、`comfy_reference_name`、`reference_image`、`render_image`、`model_preview`、`assembly_preview`、`scene` 与 `assets`。`scene` 需有 `name`、`camera`、`prompt`、`width`、`height`、`review`。场景英文提示词与项目共享风格合并。构件的 `box` 为 0–1 的左、上、右、下坐标，另填 `name`、`purpose`、`method`。

评估页与生成的工作流在 `art/validation/scene_reviews/<scene_id>/`。将实际选中图或截图路径写入配置后重新运行脚本即可刷新，`review.json` 中的已有评语会保留。

`prepare_scene.py` 只生成工作流、裁图和评估页。实际采样需要在 ComfyUI 打开 UI JSON 运行，或提交配套 API JSON。网页已有示例 `PhysicsCultivation/Library_v1_reference`、`Library_v1_explore`、`Library_v1_refine`，任务开始时核对是否仍存在及输入图是否有效。

## 输入与参数校验

```powershell
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/workflow.py upload art/references/当前单幅参考.png
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/workflow.py check --output-dir art/validation/scene_reviews/当前编号/workflows
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/validate_native.py --workflow-dir art/validation/scene_reviews/当前编号/workflows --report art/validation/scene_reviews/当前编号/native_validation.json
```

上面命令中的中文路径为需替换的当前任务路径。上传命令返回 `comfy_reference_name`。参数校验不执行采样，尚不能证明完整推理成功。

实际 API 采样使用 `POST /prompt`，请求中的 `prompt` 为配套 API JSON 对象，`extra_data.extra_pnginfo.workflow` 为 UI JSON 对象。保存回执的 `prompt_id`，读取 `GET /history/<prompt_id>` 等待完成。成功后按 history 返回的 `filename`、`subfolder`、`type` 使用 `GET /view` 读取并保存实际图片。保存原始执行历史，有错误时读取节点与异常详情后处理。

## 已有证据与使用边界

- SDXL 单张出图记录 `art/validation/comfyui_smoke_test/20261116_014332/`。
- 藏经阁纯文字与参考重绘对照 `art/validation/sdxl_library_style/20261116_133431/`。参考重绘使用 denoise 0.42，其实际 API/UI 图保存在该目录。参考图中的天空修补接缝与成图栏杆接头仍有可见缺陷。
- 可视化样例 `art/validation/scene_reviews/library_review_v1/index.html`。页面里的旧候选不能作为新修改工作流的出图证据。
- 启动、环境、Blender/UE 工程、文件归档及协作约束以根目录 `AGENTS.md` 为准。

此 skill 的维护源文件在 `tools/skills/scene-rendering/`。安装位置为用户技能目录中的 `scene-rendering/`，更新维护源后同步安装副本并重新校验。
