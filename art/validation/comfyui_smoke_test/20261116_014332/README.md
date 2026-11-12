# ComfyUI 单张实际出图测试

2026-11-16（北京时间）按用户要求测试，结论：**现有 ComfyUI 可完成本套 SDXL 文生图工作流的真实推理、解码与保存。**

- 工作流：宗门 02 鸟瞰文生图，1344×768，batch=1，30 步，CFG 5.5，DPM++ 2M / Karras，denoise=1.0。
- 模型：`sd_xl_base_1.0.safetensors`；VAE：`sdxl_vae_fp16fix.safetensors`；seed：`2026111602`。
- prompt_id：`776bc9c3-abdd-4f8a-990f-d849e1f7d719`。
- 服务端从 execution_start 至 execution_success：**185.259 秒**，约 3 分 5 秒，包含本次加载与分块解码，不是纯采样计时。
- 成图：[lanchuan_sdxl_smoke_00001_.png](../../../references/lanchuan/comfyui_smoke_test/20261116_014332/lanchuan_sdxl_smoke_00001_.png)。PNG 可完整解码，尺寸正确，保留 prompt/workflow 元数据；已实际打开检查，非黑图、空图。
- 原服务输出：`D:\AI\ComfyUI-aki-v1.4\output\PhysicsCultivation\validation\20261116_014332\lanchuan_sdxl_smoke_00001_.png`。

本目录保存 [实际 UI 工作流](workflow.json)、[实际 API 工作流](workflow.api.json)、[完整请求](request.json)、[任务提交回执](submission.json)、[执行历史](history.json)、[参数与文件校验记录](run.json)及缩小预览 `preview.jpg`。未覆盖原工作流或旧宗门参考图，未改依赖或重启服务。

**美术效果未通过验收。** 实际图更接近近距离山村建筑群，建筑密度高，未建立总图要求的主溪、药谷、固定桥位及完整地标关系。本次证明出图链路可用，不证明提示词足以锁定空间母版，也未测试参考重绘或 2MP 放大细化流程。
