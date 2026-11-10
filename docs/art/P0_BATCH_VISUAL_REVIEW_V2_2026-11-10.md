# P0 31 款环境资源 · V2 第二次集中视觉审核

**审核日期：** 2026-11-10
**提交证据：** 用户上传 `p0_remaining_review_bundle(1).zip`。
本文件报告的是 ZIP 内的实测产物，不代表 V3 代码已经实机运行。

## 本地自动 QA 证据

压缩包包含 `run_summary.json`、31份生成报告、31份处理 QA JSON、
62张正背预览图、木/石/植被等按材质分开的 PBR PNG；
**不含** OBJ、FBX、BLEND 或 UE5 工程。

- `attempted=31`、`total_remaining=31`；
  **31/31 READY_FOR_REVIEW，0 FAILED**。
- 12款原型从 `attempt_001` 复用，19款修订版成功写入
  `attempt_002`。V2批次记录的流水线指纹：
  `74a7a982f73fe28c9320a7acce7384f48f1d6a8971cc3540359cd2b74a71c27e`。
- 31份加工报告均为 `quality_status=REVIEW_REQUIRED`、
  `non_manifold_edges=0`、`uv_layers=1`、
  `collision_generated=true`、
  `mesh_cleanup.merge_by_distance_applied=false`、
  `pbr.generator=p0_surface_pbr_v1`；材料槽数未丢失。
  每个模型仍含通用警告：程序化表面需要 UE Lightmap UV2
  和引擎内材质通道复核。
- 新版双坡屋顶 A001 的生成数据明确记录两侧
  `gable_side_pitch_rad=[[-1,0.36],[1,-0.36]]`，
  洞府 A001 的 `part_counts` 不再包含 `Cave_Dark_Opening`。

**技术结论：** 自动生成/处理/拓扑门禁31/31通过；
没有出现证据中的技术失败，但**不是UE5正式资产验收**。

## 按两角度预览进行的视觉审核

与 V1 [逐款审核](P0_BATCH_VISUAL_REVIEW_2026-11-10.md)
相比，新版成果明显改善：石头不再只有标准几何球面，
三款灌木/三款草丛具有真实单独叶形，瓦顶中央屋脊上扬，
过渡路面可见散石，A002 布棚出现织物下垂与檐边，
木质招牌去掉十字符号，洞府已成为可见的空心入口。

| 资产 | V2 视觉判断 | 理由 |
|---|---|---|
| ENV_ROCK_SMALL_A001 | 保留 | 风化卧石轮廓自然度改善 |
| ENV_ROCK_SMALL_A002 | 保留 | 立石呈不对称多面形 |
| ENV_ROCK_SMALL_A003 | 保留 | 溪边低矮散石比 V1 更自然 |
| ENV_PINE_A001 | **待改 V3** | 松针冠层仍窄且重复水平分层 |
| ENV_PINE_A002 | **待改 V3** | 松冠与 A001 结构接近、缺不规则形态 |
| ENV_BAMBOO_A001 | **待改 V3** | 竹竿和叶片稀疏，上下分布过于不平衡 |
| ENV_SHRUB_A001 | 保留 | 分叉枝和可辨叶片，符合原型 |
| ENV_SHRUB_A002 | 保留 | 疏枝形与 A001 区分清楚 |
| ENV_SHRUB_A003 | 保留 | 低矮匍匐型更加明显 |
| ENV_GRASS_A001 | 保留 | 尖细曲叶比锥杆合理 |
| ENV_GRASS_A002 | 保留 | 较高较疏草丛可辨 |
| ENV_GRASS_A003 | 保留 | 低矮溪边草形成不同变体 |
| ENV_WALL_A001/A002/A003 | 保留 V1 | 原版三款墙体无必要重做 |
| ENV_ROOF_A001 | 保留 V2 | 两侧坡向恢复高屋脊，影像可辨双坡顶 |
| ENV_ROOF_A002 | 保留 V1 | 单坡木石屋顶原型可用 |
| ENV_OPENING_A001/A002 | 保留 V1 | 木门、木格窗清楚 |
| ENV_STRUCTURE_A001/A002 | 保留 V1 | 柱梁构件已可用于模块搭建 |
| ENV_ROAD_STONE_A001/A002 | 保留 V1 | 直路、转角基础形态完成 |
| ENV_ROAD_STONE_A003 | 保留 V2 | 可见局部收窄与散石过渡 |
| ENV_BRIDGE_WOOD_A001 | 保留 V1 | 木桥及护栏形态完整，碰撞仍需引擎复核 |
| ENV_STALL_MARKET_A002 | 保留 V2 | 布棚具有下垂褶皱感；仍非物理布模拟 |
| ENV_SIGN_MARKET_A001 | 保留 V2 | 古朴空白木匾，可待 UE5 后期加入正确字样 |
| ENV_CAVE_ENTRANCE_A001 | 保留 V2 | 去掉原本封堵通道的暗平面；专用穿行碰撞未实现 |
| ENV_TRAINING_PLATFORM_A001 | 保留 V1 | 石台阵纹与层级足以识别 |
| ENV_SPIRIT_HERB_A001 | **待改 V3** | 直杆插在大片土盘里、叶形过规则 |
| ENV_SPIRIT_HERB_A002 | **待改 V3** | 似规则羽状架子，仍缺蕨类外扩形态 |

**合计：26款可保留，5款仅需要一次定点 V3 修改**。
视觉保留是`VISUAL_PROTOTYPE_PASSED`意义上的原型结论，
**不自动写入**注册表 `HUMAN_APPROVED` /
`UE_IMPORTED` / `IN_GAME_VERIFIED`。

## V3 定点修复：代码已接入，但未实机验收

`generate_p0_remaining.py` 只修3个自然类家族：
松树两型、竹丛一型、灵草两型。松树用宽阔不对称侧枝、
云状针叶簇；竹子用8根粗细不同的带节竹竿和成簇披针叶；
月叶草是低位阔叶莲座与小芽，翡翠蕨是拱向外缘的羽状复叶，
移除旧大土盘。

`p0_remaining_assets.json` 把12款 V1、14款 V2、
5款 V3 标为不同 `visual_revision`。
`run_p0_batch.py` 增加 V2 原批次指纹锁和 V3 构件
语义 QA；只有**原依赖 Git blob SHA 仍一致、原流水线指纹
匹配、实际已保存 QA 证据可复核**时，才复用已经审核的
26款；5款旧 V2 不能冒充 V3。测试加入 12+14+5 数量、
V2 复用限制、V3松针/竹叶/灵草几何证据等断言。

**下一步：** 不逐款发图、不重新审核26款。等用户本地运行
同一 `run_p0_remaining_batch.ps1 -RunTests` 命令后，
再次统一上传更新的
`art/workspace/p0_remaining_batch_v1/p0_remaining_review_bundle.zip`
复核5款 V3 图像与 QA，严格禁止根据代码静态检查宣称
V3已经通过。P0仍为40款；原有9款视觉原型冻结；
NPC训练暂停；UE5游戏内验证另行进行。
