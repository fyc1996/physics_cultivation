# 岚川山宗 ComfyUI 工作流

可复用的场景配置、构件拆分和逐阶段图片评估见 [SCENE_PIPELINE.md](SCENE_PIPELINE.md)。已准备 [藏经阁可视化样例页](../../art/validation/scene_reviews/library_review_v1/index.html)；ComfyUI 网页工作流列表的 `PhysicsCultivation/Library_v1_reference` 为参考重绘入口，另外提供 explore 和 refine。

本目录用于重新制作宗门环境**概念渲染参考图**。第一版按本机已安装模型搭建，包含三套可直接拖入 ComfyUI 的节点图及 01–12 镜头预设。默认镜头为 **02 南侧向北鸟瞰**。

搭建阶段已完成节点/参数/连线检查和 ComfyUI 后端校验。2026-11-16 又完成一张 **1344×768、30 步文生图实际测试**：推理、解码、保存与图片读取成功，服务端用时约 3 分 5 秒；[测试图与记录](../../art/validation/comfyui_smoke_test/20261116_014332/README.md)。参考重绘和 2MP 细化尚未实测，成图美术效果未通过验收。旧参考图、空间母版、Blender 与 UE 场景均未改动。

## 从概念图到第一套资产

1. 以二维空间母版和美术规范起步。先在草图上标出山门、主殿、道路、水系与桥位，再画出鸟瞰构图的大轮廓。预设里的“南侧向北”只描述画图时的观察方向。
2. 用 SDXL 探索总览，也可把无字构图草图送入参考重绘。将候选图对照母版检查，选定空间关系和建筑风格后，为待制作区域单独画局部图。
3. 从局部图中框出能重复拼装的构件，例如一段直檐、一跨门窗或一级石阶。记录每件的用途、尺度依据与连接面。给轮廓太小或被遮挡的构件另画单件参考，将补画部分作为设计判断。
4. 在 Blender 中按统一尺寸制作并试拼建筑模块。不规则道具可用单件图试验图生 3D，再检查背面、底面和比例。现有三套 JSON 覆盖二维出图，图生 3D 需单独验证。
5. 第一组模块能拼成完整单元后，再放入 UE5 搭建场景，设置实际相机，与先前选定的概念图对照。

## 直接使用

1. 打开已有 ComfyUI：`http://127.0.0.1:8188`。
2. 将下面的普通 `.json` 拖进画布，或用 ComfyUI 的打开工作流入口加载。`.api.json` 是程序调用格式，不作为本页推荐的可视化导入文件。
3. 检查当前镜头的提示词、输入图和种子，再点击运行。图上的中文便签注明用途与核查项。

| 文件 | 用途 | 默认设置 |
|---|---|---|
| [lanchuan_explore.json](workflows/lanchuan_explore.json) | 从头探索构图、材质和氛围 | 1344×768，30 步，CFG 5.5，denoise 1.0 |
| [lanchuan_reference.json](workflows/lanchuan_reference.json) | 依据单幅参考、同镜头白模或 UE 截图重绘 | 保持比例约 1MP，30 步，CFG 5.5，denoise 0.48 |
| [lanchuan_refine.json](workflows/lanchuan_refine.json) | 对已选构图放大并补充细节 | 保持比例约 2MP，20 步，CFG 5.0，denoise 0.22 |

三套共用 `dpmpp_2m / karras`，固定种子 `2026111602`，batch=1。先探索并挑选一张，再上传到细化流程的 **LoadImage**。细化流程独立运行，不会自动选择或接收探索流程的上一张图。

参考/细化使用 `ImageScaleToTotalPixels → GetImageSize`，按实际输入比例缩放、尺寸取 8 的倍数，自动连到正负两个 SDXL 编码节点的尺寸条件。这里的 1MP/2MP 按当前节点实现分别约为 1024²/2×1024² 像素。改变文生图宽高时，请同时修改两个编码节点的 width/height 和 target_width/target_height。

## 输入图与实际模型

- Checkpoint：`sd_xl_base_1.0.safetensors`。
- VAE：`sdxl_vae_fp16fix.safetensors`，由独立 VAELoader 加载。
- 只使用 ComfyUI 原生节点，不需要付费 API、额外 LoRA、IPAdapter、Refiner 或模型下载。
- 本次检查设备：AMD Radeon RX 6750 GRE 12GB；ComfyUI 0.45.3，前端 1.58.5，现有 `therock312` Python。
- 默认输入为已上传的仓库旧鸟瞰：`physics_cultivation/lanchuan_8f8c4d3debd8d153.png`。上传不覆盖旧文件，也未提交生成。
- 对应原件：[02_lanchuan_v2_expanded_south_aerial_4k_upscaled.png](../../art/references/02_lanchuan_v2_expanded_south_aerial_4k_upscaled.png)。这张图**带中文标注、旧图中的部分桥路也可能偏离母版**，只用来证明输入可读取。正式重绘优先换成无字单幅参考或白模图；低降噪会保留旧标注、缺陷和构图。
- 不直接输入两张多格概念板：会连带重绘分格、标题和多个互不连续的视角。局部图应换成对应镜头的单幅参考。
- 仓库有 v2 正射规划图，可作方位核查；不要把带图例和文字的整张正射地图直接当作透视场景输入。

## 推荐制作顺序与调参

1. 先用 `explore` 看材质、留白、自然光和建筑尺度；比较时每次只改提示词、种子或一个参数。
2. 选定方向后用 `reference`。旧图改氛围可从 denoise 0.30–0.45 试起；本版 0.48 为重绘起点。白模到材质可试 0.55–0.70，但更容易改变几何。以上是待试参数，不是本次实测结论。
3. 构图合适后才用 `refine`。先试 0.18–0.25 的低降噪，观察是否改坏屋顶、桥梁、窗格和道路，再决定是否继续。
4. 细化的约 2MP **尚未在该显卡上采样验证**。如内存紧张，先将 megapixels 降到 1.4–1.6。VAE 分块只降低编码/解码峰值，不等于分块扩散采样，不保证 2MP 必然可运行。

同一 seed 方便比较，但不保证不同后端逐像素一致，也不能保证多个镜头是同一世界。SDXL Base 是本机可用的起点，节点检查通过不证明美术效果优于旧图。

## 场景预设与生成工作流文件

[scene_presets.json](scene_presets.json) 包含共享风格、排除词、各镜头提示词、相机方位和人工复核项：

| 编号 | 镜头 | 编号 | 镜头 |
|---|---|---|---|
| 01 | 正射规划氛围草图 | 07 | 西部药谷与运输口 |
| 02 | 南向北鸟瞰总览 | 08 | 东北工坊 |
| 03 | 南部山门 | 09 | 东南演武场 |
| 04 | 主殿与南广场 | 10 | 北部洞府 |
| 05 | 三层藏经阁 | 11 | 主殿内部木构 |
| 06 | 弟子生活院落 | 12 | 北向南反向俯瞰 |

在项目根目录的 PowerShell 中执行下面命令，可离线生成某一镜头的三套工作流。`build` 只写 JSON，不请求 ComfyUI、不运行生成。默认会覆盖本工具生成的六个 JSON；需要保留手改节点图时，先另存，或使用单独 `--output-dir`。

```powershell
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/workflow.py build --scene 04 --seed 2026111604 --output-dir tools/comfyui/workflows/04_mainhall
```

在 ComfyUI 节点里点击上传也可以换图。需要程序准备输入时，可执行：

```powershell
$referenceName = & 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/workflow.py upload art/references/02_lanchuan_v2_expanded_south_aerial_4k_upscaled.png
if ($LASTEXITCODE -ne 0) { throw '上传失败' }
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/workflow.py build --scene 02 --reference-name $referenceName --output-dir tools/comfyui/workflows/02_aerial
```

`upload` 只新增参考输入；使用内容哈希命名和 `overwrite=false`，不清队列，不改服务环境。跨机器使用时需要重新上传，默认输入名不代表其他机器已有此图。全局参数 `--server` 写在子命令前。

## 输出、复现与验收

点击运行后，SaveImage 写入现有 ComfyUI 的 `output/PhysicsCultivation/lanchuan/<镜头>_<模式>/`。以本机默认目录为例，总览探索输出在 `D:\AI\ComfyUI-aki-v1.4\output\PhysicsCultivation\lanchuan\02_explore\`。单张连通性测试使用独立的 `output/PhysicsCultivation/validation/20261116_014332/` 前缀，已归档到本项目 `art/references/lanchuan/comfyui_smoke_test/20261116_014332/`。

本页生成的可视化流程运行时，ComfyUI 默认会将提示词和工作流写进 PNG 元数据。程序调用 `.api.json` 时，应在请求中一并携带配套 UI 图：

```json
{
  "prompt": "这里放 API JSON 对象，不是文件名字符串",
  "extra_data": {"extra_pnginfo": {"workflow": "这里放对应 UI JSON 对象"}}
}
```

上面只是请求结构示意，不可原样提交。项目脚本**没有自动调用 `/prompt` 的功能**。后续若通过 API 出图，需要等任务结束、读取 history 和实际图片，再记录执行结果；提交成功不等于生成完成。

选中成图后将 PNG、当时的 UI/API JSON、镜头编号、输入图来源、模型、seed、steps、CFG、denoise、尺寸及筛选说明归档到 `art/references/lanchuan/<批次>/`。对比及视觉复核记录归档到 `art/validation/`。贴图任务另存到具体资产的 `blender/textures/<资产标识>/`，本套流程不承诺无缝或物理正确的 PBR 贴图。

人工复核以 [STYLE_GUIDE.md](../../docs/art/STYLE_GUIDE.md) 和[空间母版](../../docs/art/岚川山宗_空间母版_v2.md)为准：

- 山水自然、木石古朴、真实瓦木结构、色彩克制、前中远景明确，避免金碧辉煌与泛光。
- 不随渲染改动世界道路、水系、主轴、G 桥和 A–J 地标身份；朝南镜头的画面左东右西，世界坐标不随画面左右翻转。
- **普通图生图是软构图引导，未使用 ControlNet，也未建立跨镜头几何锁定。** 真正落实母版需用同一 UE/Blender 白模导出各镜头；对应工具资产和场景修改不在本次范围。
- 风格规范中的 A001 仍没有核实的仓库文件位置，本次未将其他图冒称为 A001，也未声明达到其品质。

## 本机检查与后续扩展

```powershell
# 读取现有 API，校验节点/模型选项、参数范围、图连线、无环与 UI/API 一致；不排队
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/workflow.py check

# 直接调用本机 ComfyUI 的 validate_prompt，CPU 导入，不启动服务、不加载模型、不执行采样
& 'D:\anaconda3\envs\therock312\python.exe' tools/comfyui/validate_native.py
```

检查其他输出目录时使用 `--output-dir`（check）或 `--workflow-dir`（validate_native），默认只检查目录直接包含的 API 文件。

检查记录在 [art/validation/comfyui_workflow_setup/](../../art/validation/comfyui_workflow_setup/README.md)。第一版完成 3/3 后端参数校验；API 正常与模型存在不代表驱动、采样及最终图像已实测。

本机 ControlNet 文件 `diffusion_pytorch_model.safetensors` 的头部包含 SD3 的 `context_embedder`、`pos_embed`、`controlnet_blocks` 结构，不能接到 SDXL。IPAdapter 节点存在，但没有可用 IPAdapter 权重，所以本版没有依赖它们。若后续要增加 SDXL Depth/Canny 控制，应先选择匹配 SDXL 的模型、确认下载授权，再添加预处理与控制节点；不能仅因下拉框有文件就声称兼容。

## GitHub 参考

参考官方作者公开示例的节点连接方式，按本项目场景重建，未照搬陌生第三方节点包或模型依赖：

- [ComfyUI_examples / SDXL](https://github.com/comfyanonymous/ComfyUI_examples/blob/master/sdxl/README.md)：SDXL 原生检查点与约百万像素的尺寸思路。本版没有使用示例中的 Refiner。
- [ComfyUI_examples / 2 Pass Txt2Img](https://github.com/comfyanonymous/ComfyUI_examples/blob/master/2_pass_txt2img/README.md)：先构图、放大、再图生图细化的流程。本版拆为独立工作流，便于人工挑图后再细化。
- [ComfyUI_examples / ControlNet](https://github.com/comfyanonymous/ComfyUI_examples/blob/master/controlnet/README.md)：控制图类型与模型需匹配，应用节点不会自动生成深度或边缘。该原则用于排除本机不匹配的 SD3 控制权重，未作为本版依赖。

来源文件 SHA 与采纳范围见 [sources.json](sources.json)。本版的风格与空间内容来自本项目文档；不是从公开示例推导出的宗门设计。
