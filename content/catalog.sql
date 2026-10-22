PRAGMA user_version=1;
BEGIN TRANSACTION;
CREATE TABLE activity_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), conditions TEXT NOT NULL DEFAULT '', actions TEXT NOT NULL DEFAULT '', outcomes TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "activity_profile" VALUES('companion_cooperation@1','拟同伴可共同采集、看护、研究、运输或守备，先看能沟通和真正会做什么。未具人物层自主的动物也有实际感知与学习，训练从它能理解的信号开始；有自主主体的兽类/器灵则可谈判、误解、拒绝或长期合作。共同相处与灵契记录不同事实，不用一条忠诚值替代全部关系。','拟同伴可共同采集、看护、研究、运输或守备，先看能沟通和真正会做什么。未具人物层自主的动物也有实际感知与学习，训练从它能理解的信号开始；有自主主体的兽类/器灵则可谈判、误解、拒绝或长期合作。共同相处与灵契记录不同事实，不用一条忠诚值替代全部关系。','捕捉、照料、伤害和解除约束各留下经历，成熟后需求或控制负担变化须重议安排。普通雇用不给读心/绝对服从；强制方法若真实成立按作用保留，解除不自动恢复信任。人物不因非人形而永远不可交涉，也不因已入队而变成玩家可随意分配的全部财产。参照[NE-02/09/12](../literature/fanren/GAP_EVIDENCE.md#ne-02)，不普及噬金虫成本或银月自由条件。','捕捉、照料、伤害和解除约束各留下经历，成熟后需求或控制负担变化须重议安排。普通雇用不给读心/绝对服从；强制方法若真实成立按作用保留，解除不自动恢复信任。人物不因非人形而永远不可交涉，也不因已入队而变成玩家可随意分配的全部财产。参照[NE-02/09/12](../literature/fanren/GAP_EVIDENCE.md#ne-02)，不普及噬金虫成本或银月自由条件。');
INSERT INTO "activity_profile" VALUES('travel_plan@1','目的地、运力、照料、费用、风险和真实同意','协商分担，途中变化按原授权或重新商议','按实际运输、消息和履约承接变化','迟到消息不改期限；库存和机会不为计划冻结');
INSERT INTO "activity_profile" VALUES('public_protection@1','拟高阶人物能提供某种真实守护、工艺或教学，换取场地、材料、清静或制度参与；其关切可为亲友、研究、安居或权力，不固定全部争天下。起始安排须交代资源由谁取得、传承怎样分布、谁实际执行及哪些历史矛盾仍存，不用“强者都不关心”补世界空白。','提供具体庇护/传授并协商场地、材料、清静或制度参与','庇护者长期安居、退让、死亡或公开技艺都会改变供应与议价，但结果经真实消息、组织调整和财产权利形成；不保证某次闭关必改朝换代。成熟工艺降低稀缺后，允许供给改善、旧生意转型和玩家转向传授/创造/交往，不后台回收丰裕。参照[第641、673章](../literature/fanren/EVIDENCE.md#e-0673)，未来威慑年限仍是人物预测；本条不能证明长期经济稳定。','不保证统治期限或经济稳定，不后台回收丰裕');
INSERT INTO "activity_profile" VALUES('occupancy_1@1','初学需稳定姿态、观察自身警兆与主动校正；突破另占新结构形成所需部分','护法警戒、设施平整外供；自稳后才能腾出已接替部分','已炼化储备、未完成组织、残余药力与损伤','用于具体内容相容判断；不是键位或全医学仿真');
INSERT INTO "activity_profile" VALUES('occupancy_2@1','建立时需相应发力/操持与目标方向；持续引导另占本领','已学预制结构可承接特定维持，不替人决定所有新目标','在途作用、余热和点燃物，不因换操控消失','用于具体内容相容判断；不是键位或全医学仿真');
INSERT INTO "activity_profile" VALUES('occupancy_3@1','走跑姿态、落脚、平衡与维持供给','已成自稳减少熟悉校正，不能代替实际观察地形','当前速度、位置、失供后的支撑','用于具体内容相容判断；不是键位或全医学仿真');
INSERT INTO "activity_profile" VALUES('occupancy_4@1','对象联系、路径与精细调节；载人另占承重/防护','场地固定或器物自稳可接替已定义持位，同伴可分管另一对象','惯性、落点、器内余能与真实归属','用于具体内容相容判断；不是键位或全医学仿真');
INSERT INTO "activity_profile" VALUES('occupancy_5@1','注意与可到达的感应路径，精细观察可能影响同时控制','他人报告可补信息，但仍需收到且保留来源','旧样本与认识，不自动刷新成当前真相','用于具体内容相容判断；不是键位或全医学仿真');
INSERT INTO "activity_profile" VALUES('occupancy_6@1','身体可到达的器件、工具或炉位，现场调整占实际工作位置','独立帮工或可靠结构接手明确步骤，需要许可与工具','半成品、布局、热态、污染与已付材料','用于具体内容相容判断；不是键位或全医学仿真');
INSERT INTO "activity_profile" VALUES('occupancy_7@1','相关身体结构、共同接续与各自操持','能力合适者提供外部稳定，不能凭同意替人完成全部内在工作','已改变部分、各自剩余结构与未收束联系','用于具体内容相容判断；不是键位或全医学仿真');
CREATE TABLE background_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), experience TEXT NOT NULL DEFAULT '', skills TEXT NOT NULL DEFAULT '', assets TEXT NOT NULL DEFAULT '', obligations TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "background_profile" VALUES('mountain_background@1','山乡家庭/照料者供养；经历占实际时间','按实际师长学习采药、辨路或耕作的一项熟悉技艺','家中物资扣除已使用及共有部分','背景家人有自己的生活，不保证永续帮助','会采药不等于会炼丹；资质可自愿未知');
INSERT INTO "background_profile" VALUES('market_background@1','坊市匠户经历与实际教习','识别常用材料、保养工具、接触工艺用语','不免费继承店铺、法门和人脉','工具和物资来源须有背景说明','会读账不等于懂符文；熟人不永久配合');
CREATE TABLE care_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), symptoms TEXT NOT NULL DEFAULT '', diagnosis TEXT NOT NULL DEFAULT '', treatment TEXT NOT NULL DEFAULT '', stop TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "care_profile" VALUES('supply_fatigue@1','先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。','先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。','先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。','救助者须有识别办法、实际到达并取得接触条件；无法判断时可采取已知低风险护持或求医，不能保证都有可负担解法。参照[第1098章](../literature/fanren/EVIDENCE.md#e-1098)和[NE-06](../literature/fanren/GAP_EVIDENCE.md#ne-06)，不照搬恢复时长或统一烧精血代价。','救助者须有识别办法、实际到达并取得接触条件；无法判断时可采取已知低风险护持或求医，不能保证都有可负担解法。参照[第1098章](../literature/fanren/EVIDENCE.md#e-1098)和[NE-06](../literature/fanren/GAP_EVIDENCE.md#ne-06)，不照搬恢复时长或统一烧精血代价。');
INSERT INTO "care_profile" VALUES('tissue_care@1','肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。','肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。','肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。','修复须真正形成相应组织与连接，功能恢复后仍可需重新适应，旧知识不自动消失。辅助药物按目标组织作用，灵具可代替一项行动功能，不必然治愈原伤。参照[第9章](../literature/fanren/EVIDENCE.md#e-0009)、GW-07/25与BM-04；具体鳃/活髓医学为游戏原创，不能泛化为原著治疗体系。','修复须真正形成相应组织与连接，功能恢复后仍可需重新适应，旧知识不自动消失。辅助药物按目标组织作用，灵具可代替一项行动功能，不必然治愈原伤。参照[第9章](../literature/fanren/EVIDENCE.md#e-0009)、GW-07/25与BM-04；具体鳃/活髓医学为游戏原创，不能泛化为原著治疗体系。');
INSERT INTO "care_profile" VALUES('soul_care@1','先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。','先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。','先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。','神魂干预需作用路径，不能借关心或心理支持直接补全结构。保住主体却未恢复行动也是真实结果；原主体已不可恢复时，另造相似者按新主体。参照[第566—567章](../literature/fanren/EVIDENCE.md#e-0566)及[第十一卷2312、2321章](../literature/fanren/EVIDENCE.md#e-2321)，阶段性恢复和稳固分别保留，不把半鬼/还魂个案变成全民复活。','神魂干预需作用路径，不能借关心或心理支持直接补全结构。保住主体却未恢复行动也是真实结果；原主体已不可恢复时，另造相似者按新主体。参照[第566—567章](../literature/fanren/EVIDENCE.md#e-0566)及[第十一卷2312、2321章](../literature/fanren/EVIDENCE.md#e-2321)，阶段性恢复和稳固分别保留，不把半鬼/还魂个案变成全民复活。');
INSERT INTO "care_profile" VALUES('intrusion_care@1','可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。','可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。','可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。','心境波动、修法改情感、记忆扰动与独立外魔分开，休整和心理支持可能帮助前者，不能凭安慰必然驱除后者。普通成功夺舍仍沿RC-14、局部控制沿MD-14/15、彻底死亡沿RC-17，本批不改。参照[NE-21/25](../literature/fanren/GAP_EVIDENCE.md#ne-25)及[第十一卷2183章](../literature/fanren/EVIDENCE.md#e-2183)，心劫不改写过去。','心境波动、修法改情感、记忆扰动与独立外魔分开，休整和心理支持可能帮助前者，不能凭安慰必然驱除后者。普通成功夺舍仍沿RC-14、局部控制沿MD-14/15、彻底死亡沿RC-17，本批不改。参照[NE-21/25](../literature/fanren/GAP_EVIDENCE.md#ne-25)及[第十一卷2183章](../literature/fanren/EVIDENCE.md#e-2183)，心劫不改写过去。');
CREATE TABLE change_record(id INTEGER PRIMARY KEY, revision_id TEXT NOT NULL REFERENCES entry_revision(id), reason TEXT NOT NULL, created_at TEXT NOT NULL);
INSERT INTO "change_record" VALUES(1,'human@1','initial import','2026-10-22T14:12:19.153255+00:00');
INSERT INTO "change_record" VALUES(2,'qinglin_lizard@1','initial import','2026-10-22T14:12:19.235762+00:00');
INSERT INTO "change_record" VALUES(3,'marsh_fin@1','initial import','2026-10-22T14:12:19.308076+00:00');
INSERT INTO "change_record" VALUES(4,'rootwood@1','initial import','2026-10-22T14:12:19.384975+00:00');
INSERT INTO "change_record" VALUES(5,'lamp_spirit@1','initial import','2026-10-22T14:12:19.452304+00:00');
INSERT INTO "change_record" VALUES(6,'mortal@1','initial import','2026-10-22T14:12:19.550734+00:00');
INSERT INTO "change_record" VALUES(7,'qi_refining@1','initial import','2026-10-22T14:12:19.671620+00:00');
INSERT INTO "change_record" VALUES(8,'foundation@1','initial import','2026-10-22T14:12:19.812437+00:00');
INSERT INTO "change_record" VALUES(9,'core_formation@1','initial import','2026-10-22T14:12:19.948079+00:00');
INSERT INTO "change_record" VALUES(10,'nascent_spirit@1','initial import','2026-10-22T14:12:20.034021+00:00');
INSERT INTO "change_record" VALUES(11,'spirit_transformation@1','initial import','2026-10-22T14:12:20.166005+00:00');
INSERT INTO "change_record" VALUES(12,'void_refining@1','initial import','2026-10-22T14:12:20.288181+00:00');
INSERT INTO "change_record" VALUES(13,'integration@1','initial import','2026-10-22T14:12:20.415647+00:00');
INSERT INTO "change_record" VALUES(14,'great_completion@1','initial import','2026-10-22T14:12:20.541660+00:00');
INSERT INTO "change_record" VALUES(15,'body_path@1','initial import','2026-10-22T14:12:20.664245+00:00');
INSERT INTO "change_record" VALUES(16,'plant_path@1','initial import','2026-10-22T14:12:20.799685+00:00');
INSERT INTO "change_record" VALUES(17,'external_path@1','initial import','2026-10-22T14:12:20.981958+00:00');
INSERT INTO "change_record" VALUES(18,'spirit_gathering@1','initial import','2026-10-22T14:12:21.121730+00:00');
INSERT INTO "change_record" VALUES(19,'stone_body@1','initial import','2026-10-22T14:12:21.225487+00:00');
INSERT INTO "change_record" VALUES(20,'fireball@1','initial import','2026-10-22T14:12:21.324432+00:00');
INSERT INTO "change_record" VALUES(21,'wind_step@1','initial import','2026-10-22T14:12:21.415496+00:00');
INSERT INTO "change_record" VALUES(22,'object_control@1','initial import','2026-10-22T14:12:21.496494+00:00');
INSERT INTO "change_record" VALUES(23,'spirit_sensing@1','initial import','2026-10-22T14:12:21.578025+00:00');
INSERT INTO "change_record" VALUES(24,'dual_anchor@1','initial import','2026-10-22T14:12:21.666699+00:00');
INSERT INTO "change_record" VALUES(25,'shape_change@1','initial import','2026-10-22T14:12:21.725829+00:00');
INSERT INTO "change_record" VALUES(26,'blood_adaptation@1','initial import','2026-10-22T14:12:21.803669+00:00');
INSERT INTO "change_record" VALUES(27,'shared_breath@1','initial import','2026-10-22T14:12:21.877516+00:00');
INSERT INTO "change_record" VALUES(28,'supply_fatigue@1','initial import','2026-10-22T14:12:21.954658+00:00');
INSERT INTO "change_record" VALUES(29,'tissue_care@1','initial import','2026-10-22T14:12:22.004616+00:00');
INSERT INTO "change_record" VALUES(30,'soul_care@1','initial import','2026-10-22T14:12:22.051672+00:00');
INSERT INTO "change_record" VALUES(31,'intrusion_care@1','initial import','2026-10-22T14:12:22.103395+00:00');
INSERT INTO "change_record" VALUES(32,'greenbud@1','initial import','2026-10-22T14:12:22.159949+00:00');
INSERT INTO "change_record" VALUES(33,'pill_yangmai@1','initial import','2026-10-22T14:12:22.224705+00:00');
INSERT INTO "change_record" VALUES(34,'spell_talisman@1','initial import','2026-10-22T14:12:22.294238+00:00');
INSERT INTO "change_record" VALUES(35,'spirit_sword@1','initial import','2026-10-22T14:12:22.365841+00:00');
INSERT INTO "change_record" VALUES(36,'anchor_device@1','initial import','2026-10-22T14:12:22.418560+00:00');
INSERT INTO "change_record" VALUES(37,'residence@1','initial import','2026-10-22T14:12:22.491878+00:00');
INSERT INTO "change_record" VALUES(38,'river_settlement@1','initial import','2026-10-22T14:12:22.531516+00:00');
INSERT INTO "change_record" VALUES(39,'ferry_market@1','initial import','2026-10-22T14:12:22.575091+00:00');
INSERT INTO "change_record" VALUES(40,'lineage_sect@1','initial import','2026-10-22T14:12:22.663652+00:00');
INSERT INTO "change_record" VALUES(41,'companion_cooperation@1','initial import','2026-10-22T14:12:22.741674+00:00');
INSERT INTO "change_record" VALUES(42,'high_sanctuary@1','initial import','2026-10-22T14:12:22.801506+00:00');
INSERT INTO "change_record" VALUES(43,'restricted_gate@1','initial import','2026-10-22T14:12:22.879413+00:00');
INSERT INTO "change_record" VALUES(44,'mountain_background@1','initial import','2026-10-22T14:12:22.961443+00:00');
INSERT INTO "change_record" VALUES(45,'market_background@1','initial import','2026-10-22T14:12:23.009698+00:00');
INSERT INTO "change_record" VALUES(46,'inner_path@1','initial import','2026-10-22T14:12:23.079135+00:00');
INSERT INTO "change_record" VALUES(47,'artifact_path@1','initial import','2026-10-22T14:12:23.145585+00:00');
INSERT INTO "change_record" VALUES(48,'ascension@1','initial import','2026-10-22T14:12:23.189565+00:00');
INSERT INTO "change_record" VALUES(49,'herb_garden@1','initial import','2026-10-22T14:12:23.239343+00:00');
INSERT INTO "change_record" VALUES(50,'pill_wenji@1','initial import','2026-10-22T14:12:23.281329+00:00');
INSERT INTO "change_record" VALUES(51,'compatible_medium@1','initial import','2026-10-22T14:12:23.330666+00:00');
INSERT INTO "change_record" VALUES(52,'recipe_yangmai@1','initial import','2026-10-22T14:12:23.377694+00:00');
INSERT INTO "change_record" VALUES(53,'recipe_wenji@1','initial import','2026-10-22T14:12:23.427732+00:00');
INSERT INTO "change_record" VALUES(54,'treasure_talisman@1','initial import','2026-10-22T14:12:23.489268+00:00');
INSERT INTO "change_record" VALUES(55,'fiber_substrate@1','initial import','2026-10-22T14:12:23.551511+00:00');
INSERT INTO "change_record" VALUES(56,'conducting_ink@1','initial import','2026-10-22T14:12:23.608912+00:00');
INSERT INTO "change_record" VALUES(57,'recipe_spell_talisman@1','initial import','2026-10-22T14:12:23.658608+00:00');
INSERT INTO "change_record" VALUES(58,'recipe_treasure_talisman@1','initial import','2026-10-22T14:12:23.708617+00:00');
INSERT INTO "change_record" VALUES(59,'powered_sword@1','initial import','2026-10-22T14:12:23.763531+00:00');
INSERT INTO "change_record" VALUES(60,'natal_item@1','initial import','2026-10-22T14:12:23.815073+00:00');
INSERT INTO "change_record" VALUES(61,'recipe_sword@1','initial import','2026-10-22T14:12:23.870773+00:00');
INSERT INTO "change_record" VALUES(62,'hauling_puppet@1','initial import','2026-10-22T14:12:23.926659+00:00');
INSERT INTO "change_record" VALUES(63,'recipe_anchor@1','initial import','2026-10-22T14:12:23.978578+00:00');
INSERT INTO "change_record" VALUES(64,'recipe_puppet@1','initial import','2026-10-22T14:12:24.029877+00:00');
INSERT INTO "change_record" VALUES(65,'insect_room@1','initial import','2026-10-22T14:12:24.088135+00:00');
INSERT INTO "change_record" VALUES(66,'workshop@1','initial import','2026-10-22T14:12:24.142442+00:00');
INSERT INTO "change_record" VALUES(67,'breeding@1','initial import','2026-10-22T14:12:24.189948+00:00');
INSERT INTO "change_record" VALUES(68,'waterworks@1','initial import','2026-10-22T14:12:24.234927+00:00');
INSERT INTO "change_record" VALUES(69,'travel_plan@1','initial import','2026-10-22T14:12:24.301227+00:00');
INSERT INTO "change_record" VALUES(70,'public_protection@1','initial import','2026-10-22T14:12:24.370901+00:00');
INSERT INTO "change_record" VALUES(71,'wood_sensitivity@1','initial import','2026-10-22T14:12:24.446697+00:00');
INSERT INTO "change_record" VALUES(72,'rock_receptivity@1','initial import','2026-10-22T14:12:24.456569+00:00');
INSERT INTO "change_record" VALUES(73,'low_detection@1','initial import','2026-10-22T14:12:24.467717+00:00');
INSERT INTO "change_record" VALUES(74,'material_training@1','initial import','2026-10-22T14:12:24.478078+00:00');
INSERT INTO "change_record" VALUES(75,'workshop_duty@1','initial import','2026-10-22T14:12:24.490650+00:00');
INSERT INTO "change_record" VALUES(76,'ankle_history@1','initial import','2026-10-22T14:12:24.502458+00:00');
INSERT INTO "change_record" VALUES(77,'checking_habit@1','initial import','2026-10-22T14:12:24.513791+00:00');
INSERT INTO "change_record" VALUES(78,'occupancy_1@1','initial import','2026-10-22T14:12:24.523144+00:00');
INSERT INTO "change_record" VALUES(79,'occupancy_2@1','initial import','2026-10-22T14:12:24.540788+00:00');
INSERT INTO "change_record" VALUES(80,'occupancy_3@1','initial import','2026-10-22T14:12:24.548346+00:00');
INSERT INTO "change_record" VALUES(81,'occupancy_4@1','initial import','2026-10-22T14:12:24.560757+00:00');
INSERT INTO "change_record" VALUES(82,'occupancy_5@1','initial import','2026-10-22T14:12:24.575283+00:00');
INSERT INTO "change_record" VALUES(83,'occupancy_6@1','initial import','2026-10-22T14:12:24.582157+00:00');
INSERT INTO "change_record" VALUES(84,'occupancy_7@1','initial import','2026-10-22T14:12:24.591597+00:00');
CREATE TABLE content_snapshot(id TEXT PRIMARY KEY, rule_baseline_id TEXT NOT NULL REFERENCES rule_baseline(id), milestone TEXT NOT NULL, note TEXT NOT NULL);
INSERT INTO "content_snapshot" VALUES('content-m110','rules-m107','M110','首批内容整体通过；历史快照保持，工作设计可持续迭代');
CREATE TABLE creation_option_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), benefits TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '');
INSERT INTO "creation_option_profile" VALUES('wood_sensitivity@1','对本地一类植物相关灵气变化较容易察觉，适合先学习相容引纳','不提高全部灵根/悟性；承接与控制另有条件，换地域可缺对应来源','M108配套创建选择；资质参考与人格框架分别理解');
INSERT INTO "creation_option_profile" VALUES('rock_receptivity@1','在相容方法下较容易承受持续负荷，有利于对应身体训练','不自动有大储备/精细操持；跨源修炼仍需适配，不给全系减伤','M108配套创建选择；资质参考与人格框架分别理解');
INSERT INTO "creation_option_profile" VALUES('low_detection@1','只确认该检测下反应微弱，初始不能宣称已具常规内修条件','自愿选这种限制须公开已知取舍；没有保底隐藏神体，其他道路要实际找方法','M108配套创建选择；资质参考与人格框架分别理解');
INSERT INTO "creation_option_profile" VALUES('material_training@1','经历中有材料、工具和教习，起点能熟练做相应普通工作','占真实学习时间，不连带精通炼丹/阵法；可再进修，也可能判断陌生物错误','M108配套创建选择；资质参考与人格框架分别理解');
INSERT INTO "creation_option_profile" VALUES('workshop_duty@1','以明确时段的实际工作换取住所/工具使用，增加熟人和学习接触','工具属共有，出行须交接或承担真实后果；既非免费资产，也不强制本人终身留下','M108配套创建选择；资质参考与人格框架分别理解');
INSERT INTO "creation_option_profile" VALUES('ankle_history@1','对某些落脚/攀附有实际限制，能通过姿态、装备或照料改变部分困难','不能再按同源“不擅跑/易失衡”重复返利，不保证伤永不治愈以维持预算平衡','M108配套创建选择；资质参考与人格框架分别理解');
INSERT INTO "creation_option_profile" VALUES('checking_habit@1','NPC更可能使用已熟清单和求证，来源于具体习惯/经历','紧迫、价值和认识可改变取舍；不强制玩家确认全部步骤，不直接附成功率加成','M108配套创建选择；资质参考与人格框架分别理解');
CREATE TABLE entry(id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('species','background','realm','path','method','material','item','recipe','facility','organization','place','care','activity','creation_option')), working_revision_id TEXT REFERENCES entry_revision(id) DEFERRABLE INITIALLY DEFERRED, adopted_revision_id TEXT REFERENCES entry_revision(id) DEFERRABLE INITIALLY DEFERRED, retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN (0,1)));
INSERT INTO "entry" VALUES('human','species','human@1','human@1',0);
INSERT INTO "entry" VALUES('qinglin_lizard','species','qinglin_lizard@1','qinglin_lizard@1',0);
INSERT INTO "entry" VALUES('marsh_fin','species','marsh_fin@1','marsh_fin@1',0);
INSERT INTO "entry" VALUES('rootwood','species','rootwood@1','rootwood@1',0);
INSERT INTO "entry" VALUES('lamp_spirit','species','lamp_spirit@1','lamp_spirit@1',0);
INSERT INTO "entry" VALUES('mortal','realm','mortal@1','mortal@1',0);
INSERT INTO "entry" VALUES('qi_refining','realm','qi_refining@1','qi_refining@1',0);
INSERT INTO "entry" VALUES('foundation','realm','foundation@1','foundation@1',0);
INSERT INTO "entry" VALUES('core_formation','realm','core_formation@1','core_formation@1',0);
INSERT INTO "entry" VALUES('nascent_spirit','realm','nascent_spirit@1','nascent_spirit@1',0);
INSERT INTO "entry" VALUES('spirit_transformation','realm','spirit_transformation@1','spirit_transformation@1',0);
INSERT INTO "entry" VALUES('void_refining','realm','void_refining@1','void_refining@1',0);
INSERT INTO "entry" VALUES('integration','realm','integration@1','integration@1',0);
INSERT INTO "entry" VALUES('great_completion','realm','great_completion@1','great_completion@1',0);
INSERT INTO "entry" VALUES('body_path','path','body_path@1','body_path@1',0);
INSERT INTO "entry" VALUES('plant_path','path','plant_path@1','plant_path@1',0);
INSERT INTO "entry" VALUES('external_path','path','external_path@1','external_path@1',0);
INSERT INTO "entry" VALUES('spirit_gathering','method','spirit_gathering@1','spirit_gathering@1',0);
INSERT INTO "entry" VALUES('stone_body','method','stone_body@1','stone_body@1',0);
INSERT INTO "entry" VALUES('fireball','method','fireball@1','fireball@1',0);
INSERT INTO "entry" VALUES('wind_step','method','wind_step@1','wind_step@1',0);
INSERT INTO "entry" VALUES('object_control','method','object_control@1','object_control@1',0);
INSERT INTO "entry" VALUES('spirit_sensing','method','spirit_sensing@1','spirit_sensing@1',0);
INSERT INTO "entry" VALUES('dual_anchor','method','dual_anchor@1','dual_anchor@1',0);
INSERT INTO "entry" VALUES('shape_change','method','shape_change@1','shape_change@1',0);
INSERT INTO "entry" VALUES('blood_adaptation','method','blood_adaptation@1','blood_adaptation@1',0);
INSERT INTO "entry" VALUES('shared_breath','method','shared_breath@1','shared_breath@1',0);
INSERT INTO "entry" VALUES('supply_fatigue','care','supply_fatigue@1','supply_fatigue@1',0);
INSERT INTO "entry" VALUES('tissue_care','care','tissue_care@1','tissue_care@1',0);
INSERT INTO "entry" VALUES('soul_care','care','soul_care@1','soul_care@1',0);
INSERT INTO "entry" VALUES('intrusion_care','care','intrusion_care@1','intrusion_care@1',0);
INSERT INTO "entry" VALUES('greenbud','material','greenbud@1','greenbud@1',0);
INSERT INTO "entry" VALUES('pill_yangmai','item','pill_yangmai@1','pill_yangmai@1',0);
INSERT INTO "entry" VALUES('spell_talisman','item','spell_talisman@1','spell_talisman@1',0);
INSERT INTO "entry" VALUES('spirit_sword','item','spirit_sword@1','spirit_sword@1',0);
INSERT INTO "entry" VALUES('anchor_device','item','anchor_device@1','anchor_device@1',0);
INSERT INTO "entry" VALUES('residence','facility','residence@1','residence@1',0);
INSERT INTO "entry" VALUES('river_settlement','place','river_settlement@1','river_settlement@1',0);
INSERT INTO "entry" VALUES('ferry_market','place','ferry_market@1','ferry_market@1',0);
INSERT INTO "entry" VALUES('lineage_sect','organization','lineage_sect@1','lineage_sect@1',0);
INSERT INTO "entry" VALUES('companion_cooperation','activity','companion_cooperation@1','companion_cooperation@1',0);
INSERT INTO "entry" VALUES('high_sanctuary','facility','high_sanctuary@1','high_sanctuary@1',0);
INSERT INTO "entry" VALUES('restricted_gate','place','restricted_gate@1','restricted_gate@1',0);
INSERT INTO "entry" VALUES('mountain_background','background','mountain_background@1','mountain_background@1',0);
INSERT INTO "entry" VALUES('market_background','background','market_background@1','market_background@1',0);
INSERT INTO "entry" VALUES('inner_path','path','inner_path@1','inner_path@1',0);
INSERT INTO "entry" VALUES('artifact_path','path','artifact_path@1','artifact_path@1',0);
INSERT INTO "entry" VALUES('ascension','method','ascension@1','ascension@1',0);
INSERT INTO "entry" VALUES('herb_garden','facility','herb_garden@1','herb_garden@1',0);
INSERT INTO "entry" VALUES('pill_wenji','item','pill_wenji@1','pill_wenji@1',0);
INSERT INTO "entry" VALUES('compatible_medium','material','compatible_medium@1','compatible_medium@1',0);
INSERT INTO "entry" VALUES('recipe_yangmai','recipe','recipe_yangmai@1','recipe_yangmai@1',0);
INSERT INTO "entry" VALUES('recipe_wenji','recipe','recipe_wenji@1','recipe_wenji@1',0);
INSERT INTO "entry" VALUES('treasure_talisman','item','treasure_talisman@1','treasure_talisman@1',0);
INSERT INTO "entry" VALUES('fiber_substrate','material','fiber_substrate@1','fiber_substrate@1',0);
INSERT INTO "entry" VALUES('conducting_ink','material','conducting_ink@1','conducting_ink@1',0);
INSERT INTO "entry" VALUES('recipe_spell_talisman','recipe','recipe_spell_talisman@1','recipe_spell_talisman@1',0);
INSERT INTO "entry" VALUES('recipe_treasure_talisman','recipe','recipe_treasure_talisman@1','recipe_treasure_talisman@1',0);
INSERT INTO "entry" VALUES('powered_sword','item','powered_sword@1','powered_sword@1',0);
INSERT INTO "entry" VALUES('natal_item','item','natal_item@1','natal_item@1',0);
INSERT INTO "entry" VALUES('recipe_sword','recipe','recipe_sword@1','recipe_sword@1',0);
INSERT INTO "entry" VALUES('hauling_puppet','item','hauling_puppet@1','hauling_puppet@1',0);
INSERT INTO "entry" VALUES('recipe_anchor','recipe','recipe_anchor@1','recipe_anchor@1',0);
INSERT INTO "entry" VALUES('recipe_puppet','recipe','recipe_puppet@1','recipe_puppet@1',0);
INSERT INTO "entry" VALUES('insect_room','facility','insect_room@1','insect_room@1',0);
INSERT INTO "entry" VALUES('workshop','facility','workshop@1','workshop@1',0);
INSERT INTO "entry" VALUES('breeding','method','breeding@1','breeding@1',0);
INSERT INTO "entry" VALUES('waterworks','facility','waterworks@1','waterworks@1',0);
INSERT INTO "entry" VALUES('travel_plan','activity','travel_plan@1','travel_plan@1',0);
INSERT INTO "entry" VALUES('public_protection','activity','public_protection@1','public_protection@1',0);
INSERT INTO "entry" VALUES('wood_sensitivity','creation_option','wood_sensitivity@1','wood_sensitivity@1',0);
INSERT INTO "entry" VALUES('rock_receptivity','creation_option','rock_receptivity@1','rock_receptivity@1',0);
INSERT INTO "entry" VALUES('low_detection','creation_option','low_detection@1','low_detection@1',0);
INSERT INTO "entry" VALUES('material_training','creation_option','material_training@1','material_training@1',0);
INSERT INTO "entry" VALUES('workshop_duty','creation_option','workshop_duty@1','workshop_duty@1',0);
INSERT INTO "entry" VALUES('ankle_history','creation_option','ankle_history@1','ankle_history@1',0);
INSERT INTO "entry" VALUES('checking_habit','creation_option','checking_habit@1','checking_habit@1',0);
INSERT INTO "entry" VALUES('occupancy_1','activity','occupancy_1@1','occupancy_1@1',0);
INSERT INTO "entry" VALUES('occupancy_2','activity','occupancy_2@1','occupancy_2@1',0);
INSERT INTO "entry" VALUES('occupancy_3','activity','occupancy_3@1','occupancy_3@1',0);
INSERT INTO "entry" VALUES('occupancy_4','activity','occupancy_4@1','occupancy_4@1',0);
INSERT INTO "entry" VALUES('occupancy_5','activity','occupancy_5@1','occupancy_5@1',0);
INSERT INTO "entry" VALUES('occupancy_6','activity','occupancy_6@1','occupancy_6@1',0);
INSERT INTO "entry" VALUES('occupancy_7','activity','occupancy_7@1','occupancy_7@1',0);
CREATE TABLE entry_relation(revision_id TEXT NOT NULL REFERENCES entry_revision(id), role TEXT NOT NULL, target_id TEXT NOT NULL REFERENCES entry(id), target_revision_id TEXT NOT NULL REFERENCES entry_revision(id), conditions TEXT NOT NULL, PRIMARY KEY(revision_id,role,target_id));
INSERT INTO "entry_relation" VALUES('recipe_yangmai@1','uses_material','greenbud','greenbud@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_yangmai@1','uses_material','compatible_medium','compatible_medium@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_yangmai@1','produces','pill_yangmai','pill_yangmai@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_wenji@1','produces','pill_wenji','pill_wenji@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_spell_talisman@1','uses_material','fiber_substrate','fiber_substrate@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_spell_talisman@1','uses_material','conducting_ink','conducting_ink@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_spell_talisman@1','produces','spell_talisman','spell_talisman@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_treasure_talisman@1','produces','treasure_talisman','treasure_talisman@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_sword@1','produces','spirit_sword','spirit_sword@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_anchor@1','produces','anchor_device','anchor_device@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_puppet@1','produces','hauling_puppet','hauling_puppet@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('spell_talisman@1','depends_on','fireball','fireball@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('dual_anchor@1','depends_on','anchor_device','anchor_device@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('lineage_sect@1','teaches','spirit_gathering','spirit_gathering@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('mountain_background@1','applies_to','human','human@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('market_background@1','applies_to','human','human@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('insect_room@1','supports','breeding','breeding@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('spirit_gathering@1','occupancy','occupancy_1','occupancy_1@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('foundation@1','occupancy','occupancy_1','occupancy_1@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('fireball@1','occupancy','occupancy_2','occupancy_2@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('wind_step@1','occupancy','occupancy_3','occupancy_3@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('object_control@1','occupancy','occupancy_4','occupancy_4@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('spirit_sensing@1','occupancy','occupancy_5','occupancy_5@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('dual_anchor@1','occupancy','occupancy_6','occupancy_6@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('recipe_puppet@1','occupancy','occupancy_6','occupancy_6@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('shape_change@1','occupancy','occupancy_7','occupancy_7@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
INSERT INTO "entry_relation" VALUES('shared_breath@1','occupancy','occupancy_7','occupancy_7@1','仅在原提案说明的适配、供给、操持与权限条件下成立');
CREATE TABLE entry_revision(id TEXT PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES entry(id), parent_id TEXT REFERENCES entry_revision(id), name TEXT NOT NULL CHECK(length(trim(name))>0), summary TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('working','adopted','rejected')), rule_baseline_id TEXT NOT NULL REFERENCES rule_baseline(id), reason TEXT NOT NULL, created_at TEXT NOT NULL);
INSERT INTO "entry_revision" VALUES('human@1','human',NULL,'人族','人族：山乡与坊市的两种背景','adopted','rules-m107','initial import','2026-10-22T14:12:19.150705+00:00');
INSERT INTO "entry_revision" VALUES('qinglin_lizard@1','qinglin_lizard',NULL,'青鳞蜥族','青鳞蜥族：岩谷行走的血肉生命','adopted','rules-m107','initial import','2026-10-22T14:12:19.234711+00:00');
INSERT INTO "entry_revision" VALUES('marsh_fin@1','marsh_fin',NULL,'泽鳍族','泽鳍族：有肢水栖生命','adopted','rules-m107','initial import','2026-10-22T14:12:19.307742+00:00');
INSERT INTO "entry_revision" VALUES('rootwood@1','rootwood',NULL,'移根木髓族','移根木髓族：能缓慢迁移的植生生命','adopted','rules-m107','initial import','2026-10-22T14:12:19.384492+00:00');
INSERT INTO "entry_revision" VALUES('lamp_spirit@1','lamp_spirit',NULL,'灯芯寄身族','灯芯寄身族：器物承托的新生主体','adopted','rules-m107','initial import','2026-10-22T14:12:19.451445+00:00');
INSERT INTO "entry_revision" VALUES('mortal@1','mortal',NULL,'未入道','未入道：日常本领已有，修行结构尚未形成','adopted','rules-m107','initial import','2026-10-22T14:12:19.547444+00:00');
INSERT INTO "entry_revision" VALUES('qi_refining@1','qi_refining',NULL,'炼气','炼气：取得并学会使用自身炼化的力量','adopted','rules-m107','initial import','2026-10-22T14:12:19.671427+00:00');
INSERT INTO "entry_revision" VALUES('foundation@1','foundation',NULL,'筑基','筑基：形成能稳定承接的内在循环','adopted','rules-m107','initial import','2026-10-22T14:12:19.810730+00:00');
INSERT INTO "entry_revision" VALUES('core_formation@1','core_formation',NULL,'结丹','结丹：形成更集中而可长期维持的力量核心','adopted','rules-m107','initial import','2026-10-22T14:12:19.945504+00:00');
INSERT INTO "entry_revision" VALUES('nascent_spirit@1','nascent_spirit',NULL,'元婴','元婴：建立可承托自身部分活动的内在灵体','adopted','rules-m107','initial import','2026-10-22T14:12:20.033415+00:00');
INSERT INTO "entry_revision" VALUES('spirit_transformation@1','spirit_transformation',NULL,'化神','化神：神魂组织与外界灵气形成稳定协同','adopted','rules-m107','initial import','2026-10-22T14:12:20.165653+00:00');
INSERT INTO "entry_revision" VALUES('void_refining@1','void_refining',NULL,'炼虚','炼虚：把内外供给与多处作用组织为可维持整体','adopted','rules-m107','initial import','2026-10-22T14:12:20.285809+00:00');
INSERT INTO "entry_revision" VALUES('integration@1','integration',NULL,'合体','合体：身体、灵体与外部运转能协调承受变化','adopted','rules-m107','initial import','2026-10-22T14:12:20.415441+00:00');
INSERT INTO "entry_revision" VALUES('great_completion@1','great_completion',NULL,'大乘','大乘：成熟重构自身并承担更大范围的持续作用','adopted','rules-m107','initial import','2026-10-22T14:12:20.541356+00:00');
INSERT INTO "entry_revision" VALUES('body_path@1','body_path',NULL,'炼体道路','炼体道路：从已有身体训练到承灵重塑','adopted','rules-m107','initial import','2026-10-22T14:12:20.663338+00:00');
INSERT INTO "entry_revision" VALUES('plant_path@1','plant_path',NULL,'植生修行道路','植生与器物道路：按自己的载体建立对应变化','adopted','rules-m107','initial import','2026-10-22T14:12:20.798054+00:00');
INSERT INTO "entry_revision" VALUES('external_path@1','external_path',NULL,'外物精修道路','外物精修与飞升：能力来源和地域事件分别承接','adopted','rules-m107','initial import','2026-10-22T14:12:20.981266+00:00');
INSERT INTO "entry_revision" VALUES('spirit_gathering@1','spirit_gathering',NULL,'养元引灵法','养元引灵法：从辨认相容来源到稳定收纳','adopted','rules-m107','initial import','2026-10-22T14:12:21.120458+00:00');
INSERT INTO "entry_revision" VALUES('stone_body@1','stone_body',NULL,'石衣锻体法','石衣锻体法：外供与身体负荷共同训练','adopted','rules-m107','initial import','2026-10-22T14:12:21.225194+00:00');
INSERT INTO "entry_revision" VALUES('fireball@1','fireball',NULL,'火弹术','火弹术：成形、投出与余火分开','adopted','rules-m107','initial import','2026-10-22T14:12:21.324127+00:00');
INSERT INTO "entry_revision" VALUES('wind_step@1','wind_step',NULL,'御风诀','御风诀：对自身建立陆行辅助','adopted','rules-m107','initial import','2026-10-22T14:12:21.415219+00:00');
INSERT INTO "entry_revision" VALUES('object_control@1','object_control',NULL,'控物与御器','控物与御器：对象联系先于远处执行','adopted','rules-m107','initial import','2026-10-22T14:12:21.496248+00:00');
INSERT INTO "entry_revision" VALUES('spirit_sensing@1','spirit_sensing',NULL,'敛神探察法','敛神探察法：主动取样和收敛各有代价','adopted','rules-m107','initial import','2026-10-22T14:12:21.577791+00:00');
INSERT INTO "entry_revision" VALUES('dual_anchor@1','dual_anchor',NULL,'双锚护阵','双锚护阵：有限场地的持续遮挡','adopted','rules-m107','initial import','2026-10-22T14:12:21.666348+00:00');
INSERT INTO "entry_revision" VALUES('shape_change@1','shape_change',NULL,'定形化形法','定形化形法：逐部分重塑并保持维持','adopted','rules-m107','initial import','2026-10-22T14:12:21.725598+00:00');
INSERT INTO "entry_revision" VALUES('blood_adaptation@1','blood_adaptation',NULL,'炼血适形法','炼血适形法：材料适配与稳定激发分别完成','adopted','rules-m107','initial import','2026-10-22T14:12:21.803424+00:00');
INSERT INTO "entry_revision" VALUES('shared_breath@1','shared_breath',NULL,'同息合修法','同息合修法：协作工作与授权保持分明','adopted','rules-m107','initial import','2026-10-22T14:12:21.877253+00:00');
INSERT INTO "entry_revision" VALUES('supply_fatigue@1','supply_fatigue',NULL,'供给、疲劳与透支诊察','供给耗尽、疲劳与透支分别诊察','adopted','rules-m107','initial import','2026-10-22T14:12:21.954308+00:00');
INSERT INTO "entry_revision" VALUES('tissue_care@1','tissue_care',NULL,'肢体与承灵组织救治','肢体与承灵组织损伤：稳定、修复、适应','adopted','rules-m107','initial import','2026-10-22T14:12:22.004395+00:00');
INSERT INTO "entry_revision" VALUES('soul_care@1','soul_care',NULL,'神魂载体救护','神魂载体受损：保存可恢复主体状态','adopted','rules-m107','initial import','2026-10-22T14:12:22.051398+00:00');
INSERT INTO "entry_revision" VALUES('intrusion_care@1','intrusion_care',NULL,'外来魔念辨认与处理','外来魔念与内在心境：先辨来源再处理','adopted','rules-m107','initial import','2026-10-22T14:12:22.103167+00:00');
INSERT INTO "entry_revision" VALUES('greenbud@1','greenbud',NULL,'青芽草','药园：青芽草的采种、养护与检验','adopted','rules-m107','initial import','2026-10-22T14:12:22.159590+00:00');
INSERT INTO "entry_revision" VALUES('pill_yangmai@1','pill_yangmai',NULL,'养脉散','养脉散与稳基丹：日常调养和突破辅助分工','adopted','rules-m107','initial import','2026-10-22T14:12:22.224420+00:00');
INSERT INTO "entry_revision" VALUES('spell_talisman@1','spell_talisman',NULL,'封术符','封术符与符宝：储存、激发和实际损耗','adopted','rules-m107','initial import','2026-10-22T14:12:22.293969+00:00');
INSERT INTO "entry_revision" VALUES('spirit_sword@1','spirit_sword',NULL,'导灵短剑','导灵短剑与本命器物：器身、供给和联系分别养成','adopted','rules-m107','initial import','2026-10-22T14:12:22.365581+00:00');
INSERT INTO "entry_revision" VALUES('anchor_device@1','anchor_device',NULL,'阵器锚器','阵器与搬运傀儡：固定控制和现场判断的区别','adopted','rules-m107','initial import','2026-10-22T14:12:22.418301+00:00');
INSERT INTO "entry_revision" VALUES('residence@1','residence',NULL,'洞府','洞府、虫室与协作工坊：一处住所的不同条件','adopted','rules-m107','initial import','2026-10-22T14:12:22.491514+00:00');
INSERT INTO "entry_revision" VALUES('river_settlement@1','river_settlement',NULL,'河谷联居','河谷联居：普通生活与多种身体的协作','adopted','rules-m107','initial import','2026-10-22T14:12:22.531203+00:00');
INSERT INTO "entry_revision" VALUES('ferry_market@1','ferry_market',NULL,'渡市','渡市与同行：散修交换、证据和真实运输','adopted','rules-m107','initial import','2026-10-22T14:12:22.574897+00:00');
INSERT INTO "entry_revision" VALUES('lineage_sect@1','lineage_sect',NULL,'山门传承团','山门传承团：授法、资源、职责与退出','adopted','rules-m107','initial import','2026-10-22T14:12:22.663345+00:00');
INSERT INTO "entry_revision" VALUES('companion_cooperation@1','companion_cooperation',NULL,'异族同伴与灵兽合作','异族同伴与灵兽合作：照料、训练和强制分开','adopted','rules-m107','initial import','2026-10-22T14:12:22.741321+00:00');
INSERT INTO "entry_revision" VALUES('high_sanctuary@1','high_sanctuary',NULL,'高阶洞府','高阶洞府与公共庇护：从个人成长到历史改变','adopted','rules-m107','initial import','2026-10-22T14:12:22.801202+00:00');
INSERT INTO "entry_revision" VALUES('restricted_gate@1','restricted_gate',NULL,'禁地与跨界通路','禁地与跨界通路：认识、时机、约定和适应','adopted','rules-m107','initial import','2026-10-22T14:12:22.879073+00:00');
INSERT INTO "entry_revision" VALUES('mountain_background@1','mountain_background',NULL,'山乡背景','人族：山乡与坊市的两种背景','adopted','rules-m107','initial import','2026-10-22T14:12:22.961085+00:00');
INSERT INTO "entry_revision" VALUES('market_background@1','market_background',NULL,'坊市匠户背景','人族：山乡与坊市的两种背景','adopted','rules-m107','initial import','2026-10-22T14:12:23.009265+00:00');
INSERT INTO "entry_revision" VALUES('inner_path@1','inner_path',NULL,'内修道路','炼气：取得并学会使用自身炼化的力量','adopted','rules-m107','initial import','2026-10-22T14:12:23.078741+00:00');
INSERT INTO "entry_revision" VALUES('artifact_path@1','artifact_path',NULL,'器物寄身修行道路','植生与器物道路：按自己的载体建立对应变化','adopted','rules-m107','initial import','2026-10-22T14:12:23.145315+00:00');
INSERT INTO "entry_revision" VALUES('ascension@1','ascension',NULL,'飞升与跨界通行','外物精修与飞升：能力来源和地域事件分别承接','adopted','rules-m107','initial import','2026-10-22T14:12:23.189130+00:00');
INSERT INTO "entry_revision" VALUES('herb_garden@1','herb_garden',NULL,'药园','药园：青芽草的采种、养护与检验','adopted','rules-m107','initial import','2026-10-22T14:12:23.238946+00:00');
INSERT INTO "entry_revision" VALUES('pill_wenji@1','pill_wenji',NULL,'稳基丹','养脉散与稳基丹：日常调养和突破辅助分工','adopted','rules-m107','initial import','2026-10-22T14:12:23.281026+00:00');
INSERT INTO "entry_revision" VALUES('compatible_medium@1','compatible_medium',NULL,'相容基质（材料类别）','养脉散与稳基丹：日常调养和突破辅助分工','adopted','rules-m107','initial import','2026-10-22T14:12:23.329831+00:00');
INSERT INTO "entry_revision" VALUES('recipe_yangmai@1','recipe_yangmai',NULL,'养脉散工艺','养脉散与稳基丹：日常调养和突破辅助分工','adopted','rules-m107','initial import','2026-10-22T14:12:23.377178+00:00');
INSERT INTO "entry_revision" VALUES('recipe_wenji@1','recipe_wenji',NULL,'稳基丹工艺','养脉散与稳基丹：日常调养和突破辅助分工','adopted','rules-m107','initial import','2026-10-22T14:12:23.427447+00:00');
INSERT INTO "entry_revision" VALUES('treasure_talisman@1','treasure_talisman',NULL,'符宝','封术符与符宝：储存、激发和实际损耗','adopted','rules-m107','initial import','2026-10-22T14:12:23.488930+00:00');
INSERT INTO "entry_revision" VALUES('fiber_substrate@1','fiber_substrate',NULL,'适配纤维载体（材料类别）','封术符与符宝：储存、激发和实际损耗','adopted','rules-m107','initial import','2026-10-22T14:12:23.551308+00:00');
INSERT INTO "entry_revision" VALUES('conducting_ink@1','conducting_ink',NULL,'导引墨材（材料类别）','封术符与符宝：储存、激发和实际损耗','adopted','rules-m107','initial import','2026-10-22T14:12:23.608710+00:00');
INSERT INTO "entry_revision" VALUES('recipe_spell_talisman@1','recipe_spell_talisman',NULL,'封术符工艺','封术符与符宝：储存、激发和实际损耗','adopted','rules-m107','initial import','2026-10-22T14:12:23.658366+00:00');
INSERT INTO "entry_revision" VALUES('recipe_treasure_talisman@1','recipe_treasure_talisman',NULL,'符宝工艺','封术符与符宝：储存、激发和实际损耗','adopted','rules-m107','initial import','2026-10-22T14:12:23.708388+00:00');
INSERT INTO "entry_revision" VALUES('powered_sword@1','powered_sword',NULL,'外供灵具短剑','导灵短剑与本命器物：器身、供给和联系分别养成','adopted','rules-m107','initial import','2026-10-22T14:12:23.763330+00:00');
INSERT INTO "entry_revision" VALUES('natal_item@1','natal_item',NULL,'本命器物（器物类别）','导灵短剑与本命器物：器身、供给和联系分别养成','adopted','rules-m107','initial import','2026-10-22T14:12:23.814681+00:00');
INSERT INTO "entry_revision" VALUES('recipe_sword@1','recipe_sword',NULL,'导灵短剑工艺','导灵短剑与本命器物：器身、供给和联系分别养成','adopted','rules-m107','initial import','2026-10-22T14:12:23.870417+00:00');
INSERT INTO "entry_revision" VALUES('hauling_puppet@1','hauling_puppet',NULL,'搬运傀儡','阵器与搬运傀儡：固定控制和现场判断的区别','adopted','rules-m107','initial import','2026-10-22T14:12:23.926359+00:00');
INSERT INTO "entry_revision" VALUES('recipe_anchor@1','recipe_anchor',NULL,'阵器锚器工艺','阵器与搬运傀儡：固定控制和现场判断的区别','adopted','rules-m107','initial import','2026-10-22T14:12:23.978335+00:00');
INSERT INTO "entry_revision" VALUES('recipe_puppet@1','recipe_puppet',NULL,'搬运傀儡工艺','阵器与搬运傀儡：固定控制和现场判断的区别','adopted','rules-m107','initial import','2026-10-22T14:12:24.029623+00:00');
INSERT INTO "entry_revision" VALUES('insect_room@1','insect_room',NULL,'虫室','洞府、虫室与协作工坊：一处住所的不同条件','adopted','rules-m107','initial import','2026-10-22T14:12:24.087796+00:00');
INSERT INTO "entry_revision" VALUES('workshop@1','workshop',NULL,'协作工坊','洞府、虫室与协作工坊：一处住所的不同条件','adopted','rules-m107','initial import','2026-10-22T14:12:24.142247+00:00');
INSERT INTO "entry_revision" VALUES('breeding@1','breeding',NULL,'虫兽饲育与培育','洞府、虫室与协作工坊：一处住所的不同条件','adopted','rules-m107','initial import','2026-10-22T14:12:24.189699+00:00');
INSERT INTO "entry_revision" VALUES('waterworks@1','waterworks',NULL,'共同灌溉与防洪设施','河谷联居：普通生活与多种身体的协作','adopted','rules-m107','initial import','2026-10-22T14:12:24.234696+00:00');
INSERT INTO "entry_revision" VALUES('travel_plan@1','travel_plan',NULL,'同行与运输计划','渡市与同行：散修交换、证据和真实运输','adopted','rules-m107','initial import','2026-10-22T14:12:24.300983+00:00');
INSERT INTO "entry_revision" VALUES('public_protection@1','public_protection',NULL,'公共庇护与传授','高阶洞府与公共庇护：从个人成长到历史改变','adopted','rules-m107','initial import','2026-10-22T14:12:24.370527+00:00');
INSERT INTO "entry_revision" VALUES('wood_sensitivity@1','wood_sensitivity',NULL,'草木性来源较易感应','创建选项的实际得失','adopted','rules-m107','initial import','2026-10-22T14:12:24.446362+00:00');
INSERT INTO "entry_revision" VALUES('rock_receptivity@1','rock_receptivity',NULL,'岩性承接组织较稳','创建选项的实际得失','adopted','rules-m107','initial import','2026-10-22T14:12:24.456397+00:00');
INSERT INTO "entry_revision" VALUES('low_detection@1','low_detection',NULL,'常见检测低显应','创建选项的实际得失','adopted','rules-m107','initial import','2026-10-22T14:12:24.467535+00:00');
INSERT INTO "entry_revision" VALUES('material_training@1','material_training',NULL,'学过药材分拣或器具保养','创建选项的实际得失','adopted','rules-m107','initial import','2026-10-22T14:12:24.477930+00:00');
INSERT INTO "entry_revision" VALUES('workshop_duty@1','workshop_duty',NULL,'承担共有工坊值守','创建选项的实际得失','adopted','rules-m107','initial import','2026-10-22T14:12:24.490480+00:00');
INSERT INTO "entry_revision" VALUES('ankle_history@1','ankle_history',NULL,'曾有踝部旧伤','创建选项的实际得失','adopted','rules-m107','initial import','2026-10-22T14:12:24.502258+00:00');
INSERT INTO "entry_revision" VALUES('checking_habit@1','checking_habit',NULL,'熟悉后偏向先核对步骤','创建选项的实际得失','adopted','rules-m107','initial import','2026-10-22T14:12:24.513631+00:00');
INSERT INTO "entry_revision" VALUES('occupancy_1@1','occupancy_1',NULL,'引灵与突破：动作占用','引灵与突破','adopted','rules-m107','initial import','2026-10-22T14:12:24.522944+00:00');
INSERT INTO "entry_revision" VALUES('occupancy_2@1','occupancy_2',NULL,'火弹成形/投出：动作占用','火弹成形/投出','adopted','rules-m107','initial import','2026-10-22T14:12:24.540492+00:00');
INSERT INTO "entry_revision" VALUES('occupancy_3@1','occupancy_3',NULL,'御风陆行：动作占用','御风陆行','adopted','rules-m107','initial import','2026-10-22T14:12:24.548062+00:00');
INSERT INTO "entry_revision" VALUES('occupancy_4@1','occupancy_4',NULL,'控物/御器：动作占用','控物/御器','adopted','rules-m107','initial import','2026-10-22T14:12:24.560593+00:00');
INSERT INTO "entry_revision" VALUES('occupancy_5@1','occupancy_5',NULL,'神识探察：动作占用','神识探察','adopted','rules-m107','initial import','2026-10-22T14:12:24.575085+00:00');
INSERT INTO "entry_revision" VALUES('occupancy_6@1','occupancy_6',NULL,'阵器/生产操作：动作占用','阵器/生产操作','adopted','rules-m107','initial import','2026-10-22T14:12:24.581934+00:00');
INSERT INTO "entry_revision" VALUES('occupancy_7@1','occupancy_7',NULL,'形体重塑/合修：动作占用','形体重塑/合修','adopted','rules-m107','initial import','2026-10-22T14:12:24.591384+00:00');
CREATE TABLE entry_source(revision_id TEXT NOT NULL REFERENCES entry_revision(id), source_id TEXT NOT NULL REFERENCES source_reference(id), field_name TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('reference','adaptation','historical')), PRIMARY KEY(revision_id,source_id,field_name));
INSERT INTO "entry_source" VALUES('human@1','E-0127','*','reference');
INSERT INTO "entry_source" VALUES('qinglin_lizard@1','NE-03','*','reference');
INSERT INTO "entry_source" VALUES('qinglin_lizard@1','NE-05','*','reference');
INSERT INTO "entry_source" VALUES('marsh_fin@1','NE-01','*','reference');
INSERT INTO "entry_source" VALUES('rootwood@1','NE-12','*','reference');
INSERT INTO "entry_source" VALUES('lamp_spirit@1','NE-09','*','reference');
INSERT INTO "entry_source" VALUES('mortal@1','E-0067','*','reference');
INSERT INTO "entry_source" VALUES('qi_refining@1','E-0007','*','reference');
INSERT INTO "entry_source" VALUES('foundation@1','E-0216','*','reference');
INSERT INTO "entry_source" VALUES('core_formation@1','E-0398','*','reference');
INSERT INTO "entry_source" VALUES('nascent_spirit@1','E-0488','*','reference');
INSERT INTO "entry_source" VALUES('nascent_spirit@1','E-2189','*','reference');
INSERT INTO "entry_source" VALUES('spirit_transformation@1','E-1257','*','reference');
INSERT INTO "entry_source" VALUES('void_refining@1','E-1529','*','reference');
INSERT INTO "entry_source" VALUES('integration@1','E-1757','*','reference');
INSERT INTO "entry_source" VALUES('great_completion@1','E-2186','*','reference');
INSERT INTO "entry_source" VALUES('body_path@1','E-0009','*','reference');
INSERT INTO "entry_source" VALUES('body_path@1','E-1196','*','reference');
INSERT INTO "entry_source" VALUES('plant_path@1','NE-12','*','reference');
INSERT INTO "entry_source" VALUES('external_path@1','E-1267','*','reference');
INSERT INTO "entry_source" VALUES('external_path@1','E-2446','*','reference');
INSERT INTO "entry_source" VALUES('spirit_gathering@1','E-0235','*','reference');
INSERT INTO "entry_source" VALUES('stone_body@1','E-0009','*','reference');
INSERT INTO "entry_source" VALUES('fireball@1','E-0067','*','reference');
INSERT INTO "entry_source" VALUES('wind_step@1','E-0074','*','reference');
INSERT INTO "entry_source" VALUES('object_control@1','E-0148','*','reference');
INSERT INTO "entry_source" VALUES('spirit_sensing@1','E-0891','*','reference');
INSERT INTO "entry_source" VALUES('spirit_sensing@1','E-0676','*','reference');
INSERT INTO "entry_source" VALUES('dual_anchor@1','E-0226','*','reference');
INSERT INTO "entry_source" VALUES('shape_change@1','NE-03','*','reference');
INSERT INTO "entry_source" VALUES('blood_adaptation@1','NE-05','*','reference');
INSERT INTO "entry_source" VALUES('shared_breath@1','NE-08','*','reference');
INSERT INTO "entry_source" VALUES('supply_fatigue@1','E-1098','*','reference');
INSERT INTO "entry_source" VALUES('supply_fatigue@1','NE-06','*','reference');
INSERT INTO "entry_source" VALUES('tissue_care@1','E-0009','*','reference');
INSERT INTO "entry_source" VALUES('soul_care@1','E-0566','*','reference');
INSERT INTO "entry_source" VALUES('soul_care@1','E-2321','*','reference');
INSERT INTO "entry_source" VALUES('intrusion_care@1','NE-25','*','reference');
INSERT INTO "entry_source" VALUES('intrusion_care@1','E-2183','*','reference');
INSERT INTO "entry_source" VALUES('greenbud@1','E-0026','*','reference');
INSERT INTO "entry_source" VALUES('greenbud@1','NE-01','*','reference');
INSERT INTO "entry_source" VALUES('pill_yangmai@1','E-0235','*','reference');
INSERT INTO "entry_source" VALUES('pill_yangmai@1','NE-04','*','reference');
INSERT INTO "entry_source" VALUES('spell_talisman@1','E-0164','*','reference');
INSERT INTO "entry_source" VALUES('spell_talisman@1','NE-26','*','reference');
INSERT INTO "entry_source" VALUES('spirit_sword@1','E-0504','*','reference');
INSERT INTO "entry_source" VALUES('spirit_sword@1','E-1267','*','reference');
INSERT INTO "entry_source" VALUES('anchor_device@1','E-0226','*','reference');
INSERT INTO "entry_source" VALUES('anchor_device@1','NE-10','*','reference');
INSERT INTO "entry_source" VALUES('residence@1','E-1326','*','reference');
INSERT INTO "entry_source" VALUES('residence@1','NE-02','*','reference');
INSERT INTO "entry_source" VALUES('river_settlement@1','NE-22','*','reference');
INSERT INTO "entry_source" VALUES('ferry_market@1','E-0130','*','reference');
INSERT INTO "entry_source" VALUES('lineage_sect@1','E-0144','*','reference');
INSERT INTO "entry_source" VALUES('companion_cooperation@1','NE-02','*','reference');
INSERT INTO "entry_source" VALUES('high_sanctuary@1','E-0673','*','reference');
INSERT INTO "entry_source" VALUES('restricted_gate@1','E-0271','*','reference');
INSERT INTO "entry_source" VALUES('restricted_gate@1','NE-16','*','reference');
INSERT INTO "entry_source" VALUES('mountain_background@1','E-0127','*','reference');
INSERT INTO "entry_source" VALUES('market_background@1','E-0127','*','reference');
INSERT INTO "entry_source" VALUES('inner_path@1','E-0007','*','reference');
INSERT INTO "entry_source" VALUES('artifact_path@1','NE-12','*','reference');
INSERT INTO "entry_source" VALUES('ascension@1','E-1267','*','reference');
INSERT INTO "entry_source" VALUES('ascension@1','E-2446','*','reference');
INSERT INTO "entry_source" VALUES('herb_garden@1','E-0026','*','reference');
INSERT INTO "entry_source" VALUES('herb_garden@1','NE-01','*','reference');
INSERT INTO "entry_source" VALUES('pill_wenji@1','E-0235','*','reference');
INSERT INTO "entry_source" VALUES('pill_wenji@1','NE-04','*','reference');
INSERT INTO "entry_source" VALUES('compatible_medium@1','E-0235','*','reference');
INSERT INTO "entry_source" VALUES('compatible_medium@1','NE-04','*','reference');
INSERT INTO "entry_source" VALUES('recipe_yangmai@1','E-0235','*','reference');
INSERT INTO "entry_source" VALUES('recipe_yangmai@1','NE-04','*','reference');
INSERT INTO "entry_source" VALUES('recipe_wenji@1','E-0235','*','reference');
INSERT INTO "entry_source" VALUES('recipe_wenji@1','NE-04','*','reference');
INSERT INTO "entry_source" VALUES('treasure_talisman@1','E-0164','*','reference');
INSERT INTO "entry_source" VALUES('treasure_talisman@1','NE-26','*','reference');
INSERT INTO "entry_source" VALUES('fiber_substrate@1','E-0164','*','reference');
INSERT INTO "entry_source" VALUES('fiber_substrate@1','NE-26','*','reference');
INSERT INTO "entry_source" VALUES('conducting_ink@1','E-0164','*','reference');
INSERT INTO "entry_source" VALUES('conducting_ink@1','NE-26','*','reference');
INSERT INTO "entry_source" VALUES('recipe_spell_talisman@1','E-0164','*','reference');
INSERT INTO "entry_source" VALUES('recipe_spell_talisman@1','NE-26','*','reference');
INSERT INTO "entry_source" VALUES('recipe_treasure_talisman@1','E-0164','*','reference');
INSERT INTO "entry_source" VALUES('recipe_treasure_talisman@1','NE-26','*','reference');
INSERT INTO "entry_source" VALUES('powered_sword@1','E-0504','*','reference');
INSERT INTO "entry_source" VALUES('powered_sword@1','E-1267','*','reference');
INSERT INTO "entry_source" VALUES('natal_item@1','E-0504','*','reference');
INSERT INTO "entry_source" VALUES('natal_item@1','E-1267','*','reference');
INSERT INTO "entry_source" VALUES('recipe_sword@1','E-0504','*','reference');
INSERT INTO "entry_source" VALUES('recipe_sword@1','E-1267','*','reference');
INSERT INTO "entry_source" VALUES('hauling_puppet@1','E-0226','*','reference');
INSERT INTO "entry_source" VALUES('hauling_puppet@1','NE-10','*','reference');
INSERT INTO "entry_source" VALUES('recipe_anchor@1','E-0226','*','reference');
INSERT INTO "entry_source" VALUES('recipe_anchor@1','NE-10','*','reference');
INSERT INTO "entry_source" VALUES('recipe_puppet@1','E-0226','*','reference');
INSERT INTO "entry_source" VALUES('recipe_puppet@1','NE-10','*','reference');
INSERT INTO "entry_source" VALUES('insect_room@1','E-1326','*','reference');
INSERT INTO "entry_source" VALUES('insect_room@1','NE-02','*','reference');
INSERT INTO "entry_source" VALUES('workshop@1','E-1326','*','reference');
INSERT INTO "entry_source" VALUES('workshop@1','NE-02','*','reference');
INSERT INTO "entry_source" VALUES('breeding@1','E-1326','*','reference');
INSERT INTO "entry_source" VALUES('breeding@1','NE-02','*','reference');
INSERT INTO "entry_source" VALUES('waterworks@1','NE-22','*','reference');
INSERT INTO "entry_source" VALUES('travel_plan@1','E-0130','*','reference');
INSERT INTO "entry_source" VALUES('public_protection@1','E-0673','*','reference');
CREATE TABLE facility_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), conditions TEXT NOT NULL DEFAULT '', functions TEXT NOT NULL DEFAULT '', construction TEXT NOT NULL DEFAULT '', maintenance TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "facility_profile" VALUES('residence@1','候选洞府按实际需求设修行室、药园、虫室、工坊和接待处，不强制全部建齐。先查地权、灵气/水路、通风、可达与邻近影响，再按基础、隔离、供给和设施投入施工；室名不能自动生成湿度、药材、饲料或防护。','候选洞府按实际需求设修行室、药园、虫室、工坊和接待处，不强制全部建齐。先查地权、灵气/水路、通风、可达与邻近影响，再按基础、隔离、供给和设施投入施工；室名不能自动生成湿度、药材、饲料或防护。','按实际地权、场地、材料和工序','虫室需按已选虫种安排繁殖、食物和不中断过程，成熟、灵智和训练分别变化；同伴若有自主主体按关系协作。熟悉维护可沿真实库存和已批准权限持续，缺料可购、求助、减产或停用，不能越权换珍物；搬迁只带可拆部分，地脉/地权和他人选择不打包。参照[第1326章](../literature/fanren/EVIDENCE.md#e-1326)、[NE-01/02](../literature/fanren/GAP_EVIDENCE.md#ne-02)，设施布置与权限内容为游戏设计。','不凭设施名称自动获得库存、环境或权限');
INSERT INTO "facility_profile" VALUES('high_sanctuary@1','拟高阶人物能提供某种真实守护、工艺或教学，换取场地、材料、清静或制度参与；其关切可为亲友、研究、安居或权力，不固定全部争天下。起始安排须交代资源由谁取得、传承怎样分布、谁实际执行及哪些历史矛盾仍存，不用“强者都不关心”补世界空白。','按真实能力提供居所、清静或某项庇护/教习条件','具体构筑未单列，不凭高阶称号生成设施','供给、授权与执行者真实存在','个人境界不自动产生制度权利；历史来由须可解释');
INSERT INTO "facility_profile" VALUES('herb_garden@1','种苗、地力、含灵土水、适当光照和真实使用条件','水路、除病、养护和留种支持青芽草生长','具体构筑未单列，依实际供给与设施工序','土水续供、除病、观察成熟与种子','园地不自动产药；材料成熟与药性分别检验');
INSERT INTO "facility_profile" VALUES('insect_room@1','已选虫种、食物/介质、环境与实际来源','饲育、繁殖与培育；成熟、灵智、训练分别变化','依地权、供给和实际设施工序，不凭室名生成环境','续供食物、检查环境与不中断过程，重要差异交回决定','不复制主角催虫条件；同伴有主体时沿真实关系');
INSERT INTO "facility_profile" VALUES('workshop@1','工具、工作位、材料库存、授权与相容场地','支持已会工艺和真实分工','按基础、隔离、供给和设施施工','熟悉安排复用真实权限；缺料求助/购入/减产/停用','不能越权换珍物；移走工具不带走地权、地脉或他人');
INSERT INTO "facility_profile" VALUES('waterworks@1','实际水路、土地/使用安排、材料和执行者','灌溉、防洪与水下检修的公共条件','按现场检查、协商给付和真实工序','稳定供给和维护，修好后允许长期受益','出资只取得原约定使用权，不买下全村');
CREATE TABLE field_provenance(revision_id TEXT NOT NULL REFERENCES entry_revision(id), field_name TEXT NOT NULL, origin_kind TEXT NOT NULL CHECK(origin_kind IN ('original','adapted','reference','unconfirmed','needs_review')), rationale TEXT NOT NULL, PRIMARY KEY(revision_id,field_name));
INSERT INTO "field_provenance" VALUES('human@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('human@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('human@1','body','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('human@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('human@1','life_cycle','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('human@1','perception','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('human@1','action','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('human@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('human@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','body','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','life_cycle','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','perception','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','action','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qinglin_lizard@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','body','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','life_cycle','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','perception','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','action','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('marsh_fin@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','body','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','life_cycle','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','perception','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','action','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('rootwood@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','body','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','life_cycle','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','perception','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','action','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lamp_spirit@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mortal@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mortal@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mortal@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mortal@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mortal@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mortal@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mortal@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qi_refining@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('qi_refining@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qi_refining@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qi_refining@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qi_refining@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qi_refining@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('qi_refining@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('foundation@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('foundation@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('foundation@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('foundation@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('foundation@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('foundation@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('foundation@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('core_formation@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('core_formation@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('core_formation@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('core_formation@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('core_formation@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('core_formation@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('core_formation@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('nascent_spirit@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('nascent_spirit@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('nascent_spirit@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('nascent_spirit@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('nascent_spirit@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('nascent_spirit@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('nascent_spirit@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_transformation@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('spirit_transformation@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_transformation@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_transformation@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_transformation@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_transformation@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_transformation@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('void_refining@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('void_refining@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('void_refining@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('void_refining@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('void_refining@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('void_refining@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('void_refining@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('integration@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('integration@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('integration@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('integration@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('integration@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('integration@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('integration@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('great_completion@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('great_completion@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('great_completion@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('great_completion@1','formation','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('great_completion@1','abilities','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('great_completion@1','stabilization','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('great_completion@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('body_path@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('body_path@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('body_path@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('body_path@1','development','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('body_path@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('plant_path@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('plant_path@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('plant_path@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('plant_path@1','development','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('plant_path@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('external_path@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('external_path@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('external_path@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('external_path@1','development','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('external_path@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_gathering@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('stone_body@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('fireball@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fireball@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('wind_step@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wind_step@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('object_control@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('object_control@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sensing@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('dual_anchor@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shape_change@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('blood_adaptation@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('shared_breath@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('supply_fatigue@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('supply_fatigue@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('supply_fatigue@1','symptoms','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('supply_fatigue@1','diagnosis','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('supply_fatigue@1','treatment','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('supply_fatigue@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('supply_fatigue@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('tissue_care@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('tissue_care@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('tissue_care@1','symptoms','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('tissue_care@1','diagnosis','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('tissue_care@1','treatment','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('tissue_care@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('tissue_care@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('soul_care@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('soul_care@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('soul_care@1','symptoms','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('soul_care@1','diagnosis','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('soul_care@1','treatment','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('soul_care@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('soul_care@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('intrusion_care@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('intrusion_care@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('intrusion_care@1','symptoms','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('intrusion_care@1','diagnosis','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('intrusion_care@1','treatment','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('intrusion_care@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('intrusion_care@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('greenbud@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('greenbud@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('greenbud@1','properties','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('greenbud@1','source','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('greenbud@1','renewal','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('greenbud@1','storage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('greenbud@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_yangmai@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_yangmai@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_yangmai@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_yangmai@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_yangmai@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_yangmai@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_yangmai@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spell_talisman@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spell_talisman@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spell_talisman@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spell_talisman@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spell_talisman@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spell_talisman@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spell_talisman@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sword@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sword@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sword@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sword@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sword@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sword@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('spirit_sword@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('anchor_device@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('anchor_device@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('anchor_device@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('anchor_device@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('anchor_device@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('anchor_device@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('anchor_device@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('residence@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('residence@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('residence@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('residence@1','functions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('residence@1','construction','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('residence@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('residence@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('river_settlement@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('river_settlement@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('river_settlement@1','environment','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('river_settlement@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('river_settlement@1','discovery','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('river_settlement@1','access','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('river_settlement@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ferry_market@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ferry_market@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ferry_market@1','environment','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ferry_market@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ferry_market@1','discovery','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ferry_market@1','access','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ferry_market@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','purpose','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','entry_conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','rights','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','obligations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','exit_conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('lineage_sect@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('companion_cooperation@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('companion_cooperation@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('companion_cooperation@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('companion_cooperation@1','actions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('companion_cooperation@1','outcomes','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('companion_cooperation@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('high_sanctuary@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('high_sanctuary@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('high_sanctuary@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('high_sanctuary@1','functions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('high_sanctuary@1','construction','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('high_sanctuary@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('high_sanctuary@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('restricted_gate@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('restricted_gate@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('restricted_gate@1','environment','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('restricted_gate@1','supply','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('restricted_gate@1','discovery','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('restricted_gate@1','access','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('restricted_gate@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mountain_background@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mountain_background@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mountain_background@1','experience','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mountain_background@1','skills','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mountain_background@1','assets','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mountain_background@1','obligations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('mountain_background@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('market_background@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('market_background@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('market_background@1','experience','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('market_background@1','skills','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('market_background@1','assets','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('market_background@1','obligations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('market_background@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('inner_path@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('inner_path@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('inner_path@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('inner_path@1','development','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('inner_path@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('artifact_path@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('artifact_path@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('artifact_path@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('artifact_path@1','development','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('artifact_path@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('ascension@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('herb_garden@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('herb_garden@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('herb_garden@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('herb_garden@1','functions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('herb_garden@1','construction','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('herb_garden@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('herb_garden@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_wenji@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_wenji@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_wenji@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_wenji@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_wenji@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_wenji@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('pill_wenji@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('compatible_medium@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('compatible_medium@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('compatible_medium@1','properties','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('compatible_medium@1','source','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('compatible_medium@1','renewal','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('compatible_medium@1','storage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('compatible_medium@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_yangmai@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_yangmai@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_yangmai@1','output','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_yangmai@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_yangmai@1','steps','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_yangmai@1','partial_results','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_yangmai@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_wenji@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_wenji@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_wenji@1','output','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_wenji@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_wenji@1','steps','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_wenji@1','partial_results','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_wenji@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('treasure_talisman@1','name','adapted','借用熟悉称谓，具体作用依本游戏内容');
INSERT INTO "field_provenance" VALUES('treasure_talisman@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('treasure_talisman@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('treasure_talisman@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('treasure_talisman@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('treasure_talisman@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('treasure_talisman@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fiber_substrate@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fiber_substrate@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fiber_substrate@1','properties','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fiber_substrate@1','source','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fiber_substrate@1','renewal','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fiber_substrate@1','storage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('fiber_substrate@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('conducting_ink@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('conducting_ink@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('conducting_ink@1','properties','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('conducting_ink@1','source','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('conducting_ink@1','renewal','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('conducting_ink@1','storage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('conducting_ink@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_spell_talisman@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_spell_talisman@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_spell_talisman@1','output','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_spell_talisman@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_spell_talisman@1','steps','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_spell_talisman@1','partial_results','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_spell_talisman@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_treasure_talisman@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_treasure_talisman@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_treasure_talisman@1','output','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_treasure_talisman@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_treasure_talisman@1','steps','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_treasure_talisman@1','partial_results','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_treasure_talisman@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('powered_sword@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('powered_sword@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('powered_sword@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('powered_sword@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('powered_sword@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('powered_sword@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('powered_sword@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('natal_item@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('natal_item@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('natal_item@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('natal_item@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('natal_item@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('natal_item@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('natal_item@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_sword@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_sword@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_sword@1','output','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_sword@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_sword@1','steps','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_sword@1','partial_results','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_sword@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('hauling_puppet@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('hauling_puppet@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('hauling_puppet@1','subtype','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('hauling_puppet@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('hauling_puppet@1','usage','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('hauling_puppet@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('hauling_puppet@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_anchor@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_anchor@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_anchor@1','output','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_anchor@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_anchor@1','steps','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_anchor@1','partial_results','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_anchor@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_puppet@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_puppet@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_puppet@1','output','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_puppet@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_puppet@1','steps','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_puppet@1','partial_results','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('recipe_puppet@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('insect_room@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('insect_room@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('insect_room@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('insect_room@1','functions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('insect_room@1','construction','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('insect_room@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('insect_room@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('workshop@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('workshop@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('workshop@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('workshop@1','functions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('workshop@1','construction','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('workshop@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('workshop@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','learning','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','target','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','effect','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','stop','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','research','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('breeding@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('waterworks@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('waterworks@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('waterworks@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('waterworks@1','functions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('waterworks@1','construction','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('waterworks@1','maintenance','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('waterworks@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('travel_plan@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('travel_plan@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('travel_plan@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('travel_plan@1','actions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('travel_plan@1','outcomes','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('travel_plan@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('public_protection@1','name','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('public_protection@1','summary','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('public_protection@1','conditions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('public_protection@1','actions','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('public_protection@1','outcomes','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('public_protection@1','limitations','original','M108游戏设计；M110整体采用，非原著事实');
INSERT INTO "field_provenance" VALUES('wood_sensitivity@1','name','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('wood_sensitivity@1','summary','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('wood_sensitivity@1','benefits','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('wood_sensitivity@1','limitations','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('wood_sensitivity@1','source','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('rock_receptivity@1','name','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('rock_receptivity@1','summary','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('rock_receptivity@1','benefits','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('rock_receptivity@1','limitations','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('rock_receptivity@1','source','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('low_detection@1','name','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('low_detection@1','summary','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('low_detection@1','benefits','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('low_detection@1','limitations','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('low_detection@1','source','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('material_training@1','name','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('material_training@1','summary','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('material_training@1','benefits','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('material_training@1','limitations','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('material_training@1','source','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('workshop_duty@1','name','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('workshop_duty@1','summary','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('workshop_duty@1','benefits','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('workshop_duty@1','limitations','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('workshop_duty@1','source','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('ankle_history@1','name','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('ankle_history@1','summary','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('ankle_history@1','benefits','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('ankle_history@1','limitations','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('ankle_history@1','source','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('checking_habit@1','name','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('checking_habit@1','summary','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('checking_habit@1','benefits','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('checking_habit@1','limitations','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('checking_habit@1','source','original','已采用的游戏创建内容，非小说创建机制');
INSERT INTO "field_provenance" VALUES('occupancy_1@1','name','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_1@1','summary','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_1@1','conditions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_1@1','actions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_1@1','outcomes','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_1@1','limitations','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_2@1','name','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_2@1','summary','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_2@1','conditions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_2@1','actions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_2@1','outcomes','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_2@1','limitations','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_3@1','name','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_3@1','summary','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_3@1','conditions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_3@1','actions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_3@1','outcomes','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_3@1','limitations','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_4@1','name','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_4@1','summary','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_4@1','conditions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_4@1','actions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_4@1','outcomes','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_4@1','limitations','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_5@1','name','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_5@1','summary','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_5@1','conditions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_5@1','actions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_5@1','outcomes','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_5@1','limitations','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_6@1','name','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_6@1','summary','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_6@1','conditions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_6@1','actions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_6@1','outcomes','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_6@1','limitations','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_7@1','name','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_7@1','summary','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_7@1','conditions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_7@1','actions','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_7@1','outcomes','original','M108具体活动设计，允许频繁迭代');
INSERT INTO "field_provenance" VALUES('occupancy_7@1','limitations','original','M108具体活动设计，允许频繁迭代');
CREATE TABLE item_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), subtype TEXT NOT NULL DEFAULT '', effect TEXT NOT NULL DEFAULT '', usage TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '', maintenance TEXT NOT NULL DEFAULT '');
INSERT INTO "item_profile" VALUES('pill_yangmai@1','pill','辅助受损承灵组织调养','拟养脉散使用青芽草可用部分与相容基质，经过分拣、提取、去杂与适配检验，辅助受损承灵组织调养，不替人形成全部筑基结构。','草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。','保存、检验与宿体适配；配比和时长未定');
INSERT INTO "item_profile" VALUES('spell_talisman@1','spell_talisman','封存火弹术有限成形/释放安排','拟基础封术符以适配纤维载体、导引墨材和对应纹路，封存CN-M03的有限成形/释放安排。材料处理、成纹、输入力量与检验分开，字形相似不等于已形成作用；使用者须能识别方向、触发且承受实际接触，纸符不能无限保存无限力量。','不无限保存无限力量；字形相似不等于作用已形成','补给、载体修复与重新封入分别处理');
INSERT INTO "item_profile" VALUES('spirit_sword@1','weapon','实际剑胚承力，导灵嵌件引入相容力量','拟导灵短剑以实际剑胚承力、导灵嵌件引入相容力量、握持界面传递使用意图；外供灵具版本再加储灵件与限供结构，使用者不必先有完整内修，但须学会安全激发与停止。制胚、接合、成纹、装供给与检验依部件发生，能发光不证明刃体已足够承力。','能发光不证明剑体承力；不自动授予内修境界','制胚、接合、成纹与检验分别发生');
INSERT INTO "item_profile" VALUES('anchor_device@1','formation_device','固定护阵覆盖边界并承接供给/偏转','为CN-M07制作锚器、接续件与供给架，须选适配承力与导通材料，装配后检验方向、松脱和断供响应。','松脱影响相应覆盖，不自动兼具禁空/遮识/困魂','支撑、导通、限供和实际损坏分别处理');
INSERT INTO "item_profile" VALUES('pill_wenji@1','pill','辅助特定养元路线重整承接、形成稳定结构','拟稳基丹在相应活性材料、可控炉具及已学火候下分批处理和成形，帮助特定养元路线重整承接；服后须实际运转吸收，残余药力另处理，不能连服自动保证突破。','草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。','草本与含灵兽材料路线分别开发并检验宿体；完整配方未定');
INSERT INTO "item_profile" VALUES('treasure_talisman@1','treasure_talisman','由真实器物转用的有限输出与操持安排','符宝另从真实器物取得可转用作用，需制作者有相应方法并付出器物或所载威能的实际代价；本批只拟继承有限输出与操持安排，耗尽不能靠改名恢复。补给、载体修复和重新封入分别判断，不设全符类共同损耗率。参照[第138、164章](../literature/fanren/EVIDENCE.md#e-0164)与[NE-26](../literature/fanren/GAP_EVIDENCE.md#ne-26)，成纹和封术构造为原创，未完整还原原著符宝制作。','不继承所有法宝能力；具体制作流程和损耗比例未穷尽','所载威能、载体和器物损耗分别处理');
INSERT INTO "item_profile" VALUES('powered_sword@1','powered_tool','储灵件和限供结构提供部分外部作用','使用者学会适配握持、激发和停止，不必先有完整内修','供给和器身仍须成立；灵具不包办本人修炼结构','补充储备与修复器身分开');
INSERT INTO "item_profile" VALUES('natal_item@1','natal_equipment_class','长期祭炼形成真实接续并改变适配','本命版本还需本人长期祭炼形成真实接续，适配可能更好，也增加某些伤损牵连；具体牵连范围随构造，不统一器碎人亡。转用别人的器物要处理旧联系与新适配，不照搬固定折损率。参照[第148、392、504、872章](../literature/fanren/EVIDENCE.md#e-0504)及[第1267章](../literature/fanren/EVIDENCE.md#e-1267)，不把古宝/本命/灵具作全场绝对排名。','牵连按构造，不统一器碎人亡或继承折损率','结构、供给与本命联系分别处理');
INSERT INTO "item_profile" VALUES('hauling_puppet@1','non_subject_puppet','按可识别路径完成已定义搬运','另拟搬运傀儡以关节、抓持件、承重骨架、储灵件和可识别路径完成已定义搬运；须真实提供物资并具备可用装卸点，借用仓位另查权限，物体超出识别/承载就按条件受阻，不现场发明新工艺。','本参照傀儡没有自主主体，暂停、检修、拆解针对实际部件；加入器灵是新增主体与关系问题，不因放入魂石就默认完成。断联可沿预设已成立的限供/停机安排收束，余载仍须支撑；断供不能把重物安全传回仓库。参照[第226章](../literature/fanren/EVIDENCE.md#e-0226)、[NE-10/11](../literature/fanren/GAP_EVIDENCE.md#ne-10)，具体器件与搬运行为是游戏原创。','检修真实部件，断供余载仍须支撑');
CREATE TABLE material_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), properties TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', renewal TEXT NOT NULL DEFAULT '', storage TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "material_profile" VALUES('greenbud@1','拟青芽草为需含灵土水和适当光照的药材，根部可提供某种组织调养成分；成分形成、体积增长和种子成熟分别发生。取得种苗、检查来源与地力、安排水路和除病后才能持续生长，拔根采收会改变活株，留种须等真实成熟。表观长大不保证药性或繁殖能力齐全。','需含灵土水和适当光照；取得种苗并检查来源/地力','留种须真实成熟，拔根采收改变活株','检验已知成熟表现及杂质；保存的具体条件继续按材料定义','检验可辨某些成熟表现与已知杂质，不能凭年份标签知全部药性。普通农艺与灵能辅助各补其能补的条件，人工繁育真实成功后可扩大供给；土水需续供，不凭小瓶特例普遍瞬时催药。参照[第25—26、220章](../literature/fanren/EVIDENCE.md#e-0026)与[NE-01](../literature/fanren/GAP_EVIDENCE.md#ne-01)，本草名称和药用方向为原创。');
INSERT INTO "material_profile" VALUES('compatible_medium@1','与目标调养工艺及宿体相容的基质类别','具体材料尚未确定，不虚构供应','依以后实际所选材料','依实际材料','材料类别不是已完成配方');
INSERT INTO "material_profile" VALUES('fiber_substrate@1','适配封术符承托要求的纤维载体类别','具体原料来源未定','依实际纤维来源','保存条件依所选载体','不是已定材质或完整配方');
INSERT INTO "material_profile" VALUES('conducting_ink@1','用于相应纹路导引的墨材类别','具体材料来源未定','依实际材料','保存条件依实际墨材','名字不保证已形成可用符纹');
CREATE TABLE method_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), conditions TEXT NOT NULL DEFAULT '', learning TEXT NOT NULL DEFAULT '', target TEXT NOT NULL DEFAULT '', effect TEXT NOT NULL DEFAULT '', maintenance TEXT NOT NULL DEFAULT '', stop TEXT NOT NULL DEFAULT '', research TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "method_profile" VALUES('spirit_gathering@1','先有能感应和承接所用灵气的组织、可理解的口诀/示范与低负荷来源。初学依次辨认所感、试引入、炼化和收归，教师可纠偏与断开外供；自学者须有可用说明和自己能感知的警兆。未能辨认来源时，不能用面板选项替代感应。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','先有能感应和承接所用灵气的组织、可理解的口诀/示范与低负荷来源。初学依次辨认所感、试引入、炼化和收归，教师可纠偏与断开外供；自学者须有可用说明和自己能感知的警兆。未能辨认来源时，不能用面板选项替代感应。','按所述供给/维持与控制条件','初次形成只得到对应运转，不自动学会火弹。失稳时先减引入并收归已炼化部分，无法安全继续的实际残留须照料；耗力、刺痛和外供中断的可感表现分别反馈。研究可改变取样、引入与收归顺序或借用已会的稳定器物，但本人不会的内在操持须先学。参照[第7、67、235章](../literature/fanren/EVIDENCE.md#e-0235)，具体练习结构为游戏设计。','初次形成只得到对应运转，不自动学会火弹。失稳时先减引入并收归已炼化部分，无法安全继续的实际残留须照料；耗力、刺痛和外供中断的可感表现分别反馈。研究可改变取样、引入与收归顺序或借用已会的稳定器物，但本人不会的内在操持须先学。参照[第7、67、235章](../literature/fanren/EVIDENCE.md#e-0235)，具体练习结构为游戏设计。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('stone_body@1','名称原创。按本人骨、腱、鳞或相应承重组织选择姿态，先以可承受负荷练动作与恢复，再用适配外供辅助组织改变。普通食物提供生长材料，辅助药物依已识药性使用，不能用灵石直接补齐血肉或把疼痛当必然有效。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','名称原创。按本人骨、腱、鳞或相应承重组织选择姿态，先以可承受负荷练动作与恢复，再用适配外供辅助组织改变。普通食物提供生长材料，辅助药物依已识药性使用，不能用灵石直接补齐血肉或把疼痛当必然有效。','按所述供给/维持与控制条件','练成的承受与动作只作用于实际训练部分；能搬重物不等于会精密御器。过载前可卸重、降供，已发生撕裂需CN-H02处理。陌生身体须重新选择接触与支撑，熟练者可研究更省力姿态/供给接续，不能跳过身体适应。参照[第9、1196章](../literature/fanren/EVIDENCE.md#e-0009)，不复制金刚诀层数、极限与普遍痛苦门槛。','练成的承受与动作只作用于实际训练部分；能搬重物不等于会精密御器。过载前可卸重、降供，已发生撕裂需CN-H02处理。陌生身体须重新选择接触与支撑，熟练者可研究更省力姿态/供给接续，不能跳过身体适应。参照[第9、1196章](../literature/fanren/EVIDENCE.md#e-0009)，不复制金刚诀层数、极限与普遍痛苦门槛。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('fireball@1','学会将自身可用力量转为受控热作用，建立能承载并传出的火团；先练成形和停止，再练投出与有限引导。点燃普通燃料需实际可燃物和条件，离开供给后没有燃料的部分消退，已点燃的物件继续燃烧；能否在水中维持由已会结构决定，不设见水必熄或万物必燃。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','学会将自身可用力量转为受控热作用，建立能承载并传出的火团；先练成形和停止，再练投出与有限引导。点燃普通燃料需实际可燃物和条件，离开供给后没有燃料的部分消退，已点燃的物件继续燃烧；能否在水中维持由已会结构决定，不设见水必熄或万物必燃。','按所述供给/维持与控制条件','可试成形稳定、投出方向、释放方式以及自己已会的持续供给，改变后仍需实际成形与传递。尚在手边可收束所控供给，已经投出的作用不能按取消回到手中；掩体只按其实际耐受/遮挡保护。先观察热、光与目标变化，失败不免费透露全部抗性。参照[第67章](../literature/fanren/EVIDENCE.md#e-0067)，不普及其强描述、温度或威力。','可试成形稳定、投出方向、释放方式以及自己已会的持续供给，改变后仍需实际成形与传递。尚在手边可收束所控供给，已经投出的作用不能按取消回到手中；掩体只按其实际耐受/遮挡保护。先观察热、光与目标变化，失败不免费透露全部抗性。参照[第67章](../literature/fanren/EVIDENCE.md#e-0067)，不普及其强描述、温度或威力。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('wind_step@1','已有能在行动时维持的供给与相应控制，以灵能作用减轻或辅助身体行进；落脚、平衡和制动仍依自身动作。不同身体分别训练转向，不能由学会口诀直接得空中悬停、载人或穿墙。本方法只作用本人，帮助同伴要有另一种已定义手段。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','已有能在行动时维持的供给与相应控制，以灵能作用减轻或辅助身体行进；落脚、平衡和制动仍依自身动作。不同身体分别训练转向，不能由学会口诀直接得空中悬停、载人或穿墙。本方法只作用本人，帮助同伴要有另一种已定义手段。','按所述供给/维持与控制条件','可减供并回到原有行进，已经形成的速度不凭停止瞬间归零；失供后脚下地形与实际支撑决定后果。研究可围绕已会范围调整推助方向与步态配合，不能免费生成飞行器。参照[第74章](../literature/fanren/EVIDENCE.md#e-0074)，保留陆行与持续耗法力的区别，原著对体力的强描述不照搬为无限耐受。','可减供并回到原有行进，已经形成的速度不凭停止瞬间归零；失供后脚下地形与实际支撑决定后果。研究可围绕已会范围调整推助方向与步态配合，不能免费生成飞行器。参照[第74章](../literature/fanren/EVIDENCE.md#e-0074)，保留陆行与持续耗法力的区别，原著对体力的强描述不照搬为无限耐受。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('object_control@1','先能辨认并接触建立联系的对象，学会相应驱动；普通控物侧重位置/受力，法器还检查内部结构与权限，飞行载具另要实际承重和防护。先练低负荷起止和回收，再练移动与不同对象；仅看见宝物不解旧禁制，会举石头也不等于会驱全部飞剑。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','先能辨认并接触建立联系的对象，学会相应驱动；普通控物侧重位置/受力，法器还检查内部结构与权限，飞行载具另要实际承重和防护。先练低负荷起止和回收，再练移动与不同对象；仅看见宝物不解旧禁制，会举石头也不等于会驱全部飞剑。','按所述供给/维持与控制条件','断联后，惯性、支撑和器内自稳分别承接；能安全落下的安排须事先具备，不统一瞬间入背包。可研究已会对象的轨迹、持位与供给接续，精细多物仍增加实际操持负担；换器物、修复和祭炼不是改名字。参照[第67、148、872章](../literature/fanren/EVIDENCE.md#e-0148)，不推广虚天鼎专属口诀或低阶器物规则到全部器物。','断联后，惯性、支撑和器内自稳分别承接；能安全落下的安排须事先具备，不统一瞬间入背包。可研究已会对象的轨迹、持位与供给接续，精细多物仍增加实际操持负担；换器物、修复和祭炼不是改名字。参照[第67、148、872章](../literature/fanren/EVIDENCE.md#e-0148)，不推广虚天鼎专属口诀或低阶器物规则到全部器物。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('spirit_sensing@1','依已有神识组织训练向可到达部分取样，辨认可感的灵气变化、器物响应或异常干扰；一次取样保留来源、时间和判断。屏蔽、伪装与对抗可能限制所得，探不到不等于空无一物；对方也可能察觉探查。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','依已有神识组织训练向可到达部分取样，辨认可感的灵气变化、器物响应或异常干扰；一次取样保留来源、时间和判断。屏蔽、伪装与对抗可能限制所得，探不到不等于空无一物；对方也可能察觉探查。','按所述供给/维持与控制条件','扩大范围、延长观察、提高辨别和维持隐蔽可能争用本领，先按实际条件选择。收敛减少自身暴露，同时失去对应预警，不免费两全。神识疲劳可休整，实际魂伤另治；本法不包含搜魂、读心、远程诊断全部器官或命牌定位。参照[第891、1098章](../literature/fanren/EVIDENCE.md#e-0891)及[第676章](../literature/fanren/EVIDENCE.md#e-0676)，不把对手猜测当真实功法。','扩大范围、延长观察、提高辨别和维持隐蔽可能争用本领，先按实际条件选择。收敛减少自身暴露，同时失去对应预警，不免费两全。神识疲劳可休整，实际魂伤另治；本法不包含搜魂、读心、远程诊断全部器官或命牌定位。参照[第891、1098章](../literature/fanren/EVIDENCE.md#e-0891)及[第676章](../literature/fanren/EVIDENCE.md#e-0676)，不把对手猜测当真实功法。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('dual_anchor@1','名称、结构原创。两处锚器固定遮挡区边界，一处供给件沿已接续通路维持对指定来向实物/对应灵力作用的偏转；支撑地基与适配纹路共同承载。须携器、固定、接续并检查方向，部署完成与启用分开；阵器可降低布置门槛，不能让使用者自动学会阵理。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','名称、结构原创。两处锚器固定遮挡区边界，一处供给件沿已接续通路维持对指定来向实物/对应灵力作用的偏转；支撑地基与适配纹路共同承载。须携器、固定、接续并检查方向，部署完成与启用分开；阵器可降低布置门槛，不能让使用者自动学会阵理。','按所述供给/维持与控制条件','锚器松脱先改变所依覆盖，供给断开使持续作用消退，已偏转物仍继续运动。开放缺口、改变朝向或改拦截对象需要对应可改结构，不能拿同一按钮同时禁空、遮识和困魂。可收束后拆迁，已损地基不自动恢复。参照[第226、271章](../literature/fanren/EVIDENCE.md#e-0226)，不冒称小说阵法的完整构造或万能防御。','锚器松脱先改变所依覆盖，供给断开使持续作用消退，已偏转物仍继续运动。开放缺口、改变朝向或改拦截对象需要对应可改结构，不能拿同一按钮同时禁空、遮识和困魂。可收束后拆迁，已损地基不自动恢复。参照[第226、271章](../literature/fanren/EVIDENCE.md#e-0226)，不冒称小说阵法的完整构造或万能防御。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('shape_change@1','名称原创。先以可感知且能维持的小范围形体改变训练，身体材料、承灵路径、感官与支撑都要相容，再研究较大形体变化。伪装表面、临时变形和永久组织重塑各留对应记录，不因人形出现便改族属、语言或身份。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','名称原创。先以可感知且能维持的小范围形体改变训练，身体材料、承灵路径、感官与支撑都要相容，再研究较大形体变化。伪装表面、临时变形和永久组织重塑各留对应记录，不因人形出现便改族属、语言或身份。','按所述供给/维持与控制条件','临时变化结束时沿已学恢复过程重组；永久改变不靠取消直接撤销。若原材料另有寄存，要有真实承托与回接路径，不能把质量藏进未定义空间。器物/植生生命不能照抄血肉法，受损或材料不足可中止并修复已成部分。参照[NE-03](../literature/fanren/GAP_EVIDENCE.md#ne-03)，不采用全族同一化形阶级或每次化形必渡统一雷劫。','临时变化结束时沿已学恢复过程重组；永久改变不靠取消直接撤销。若原材料另有寄存，要有真实承托与回接路径，不能把质量藏进未定义空间。器物/植生生命不能照抄血肉法，受损或材料不足可中止并修复已成部分。参照[NE-03](../literature/fanren/GAP_EVIDENCE.md#ne-03)，不采用全族同一化形阶级或每次化形必渡统一雷劫。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('blood_adaptation@1','名称原创。取得来源可查的血脉材料后，先辨认可用部分与宿体相容性，以能隔离/观察的试制学习处理，再把目标结构或暂时作用接入本人已有承托。材料带来特定适配机会，不能以喝血获得对方完整记忆、文化与修为。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','名称原创。取得来源可查的血脉材料后，先辨认可用部分与宿体相容性，以能隔离/观察的试制学习处理，再把目标结构或暂时作用接入本人已有承托。材料带来特定适配机会，不能以喝血获得对方完整记忆、文化与修为。','按所述供给/维持与控制条件','未接入可停止处理并封存，已形成的依赖须逐项稳固、解除或修复；出现排斥先按真实身体变化救治，不另加“血脉冲突值”统一罚。可研究替代材料或跨族改法，一次成功只支持当次身体/工艺。参照[NE-05/06](../literature/fanren/GAP_EVIDENCE.md#ne-05)，不给韩立真血改法套全族通用成功率。','未接入可停止处理并封存，已形成的依赖须逐项稳固、解除或修复；出现排斥先按真实身体变化救治，不另加“血脉冲突值”统一罚。可研究替代材料或跨族改法，一次成功只支持当次身体/工艺。参照[NE-05/06](../literature/fanren/GAP_EVIDENCE.md#ne-05)，不给韩立真血改法套全族通用成功率。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('shared_breath@1','名称原创。参与者各自会对应运转，通过一条可控制的外部接续共同稳住供给，一方承担引入/平整，一方承担自身炼化，或按已学方式交换；各自必须具备实际可做部分。开始前说明投入、可接触对象、警兆与停止办法，关系身份不代替同意。','按条件与学习段的实际已会/未会范围','依本方法所述实际对象与接触途径','名称原创。参与者各自会对应运转，通过一条可控制的外部接续共同稳住供给，一方承担引入/平整，一方承担自身炼化，或按已学方式交换；各自必须具备实际可做部分。开始前说明投入、可接触对象、警兆与停止办法，关系身份不代替同意。','按所述供给/维持与控制条件','可先减共同供给再各自收归，断联后处理本人的余能与已成结构；不会收束者不能以“取消合作”安全退出所有后果。协调熟练与各自身体成长分别积累，亲密、结婚或领灵契不自动加修为。强制夺取是另有作用和伤害的办法，不混称共同授权。参照[NE-08](../literature/fanren/GAP_EVIDENCE.md#ne-08)，特定体质赠予的条件不推广为所有合修。','可先减共同供给再各自收归，断联后处理本人的余能与已成结构；不会收束者不能以“取消合作”安全退出所有后果。协调熟练与各自身体成长分别积累，亲密、结婚或领灵契不自动加修为。强制夺取是另有作用和伤害的办法，不混称共同授权。参照[NE-08](../literature/fanren/GAP_EVIDENCE.md#ne-08)，特定体质赠予的条件不推广为所有合修。','未具备的操持不能由意图补齐；具体限制见条件与停止段');
INSERT INTO "method_profile" VALUES('ascension@1','实际通路、防护、人和物的适应及落点认识','须取得可用跨界方法和准备','真实界域通路与随行人、物','有条件跨界通行','同伴供养、运输和联络须实际安排','可选择留下；过程后果按通路与已付准备','具体跨界方法的继续扩展','不是所有道路必刷的新境界，不推独立续作后续制度');
INSERT INTO "method_profile" VALUES('breeding@1','已选生灵的繁殖来源、食物/介质、环境和不中断要求','按对象实际生命史学习饲育','所选虫兽的生长和培育条件','改变实际生长条件，成熟、灵智与训练分别发展','真实喂养与环境维护','失养/中断按具体过程承接，不统一即死','按已知材料和条件研究培育，成功可以扩大供给','不普及噬金虫成本、年限与催熟法');
CREATE TABLE organization_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), purpose TEXT NOT NULL DEFAULT '', entry_conditions TEXT NOT NULL DEFAULT '', rights TEXT NOT NULL DEFAULT '', obligations TEXT NOT NULL DEFAULT '', exit_conditions TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "organization_profile" VALUES('lineage_sect@1','拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。','拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。','拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。','成员可请求补篇、借室、申请材料、换职责或退出；答复看实际库存、所信、承诺与关系，既可能通融也可能拒绝。退出须交还借物、处理未完成事务与已有约束，已学知识不凭身份消失；若有真禁制须另有方法。参照[第134、144、217章](../literature/fanren/EVIDENCE.md#e-0144)，不把筑基丹分配争执或升仙令变成所有门派统一制度。','成员可请求补篇、借室、申请材料、换职责或退出；答复看实际库存、所信、承诺与关系，既可能通融也可能拒绝。退出须交还借物、处理未完成事务与已有约束，已学知识不凭身份消失；若有真禁制须另有方法。参照[第134、144、217章](../literature/fanren/EVIDENCE.md#e-0144)，不把筑基丹分配争执或升仙令变成所有门派统一制度。','具体制度可变化；不以修为自动授予全部职权');
CREATE TABLE path_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), conditions TEXT NOT NULL DEFAULT '', development TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "path_profile" VALUES('body_path@1','参照[第9章](../literature/fanren/EVIDENCE.md#e-0009)和[第1196、1267章](../literature/fanren/EVIDENCE.md#e-1196)，先区分普通出力/技艺、相容外供下的组织适应、全身协同与真实可修复/重塑条件；本批用这些变化描述道路，不另套一个同倍率等级条。CN-M02先从负荷、动作与恢复入门；灵具提供外部作用，不能替人长出全部承灵组织。','没有常见灵根者可以依实际途径发展身体或借器物；是否最终延寿、生成新承接结构，要找到并学会相应方法。原著人物关于凡人上限与后天灵根机缘保留人物说明性质，本游戏不规定无根者永远不得长生，也不保证每个开局已有通往全部高阶的路线。','本游戏具体道路；不自动替代其他身体的条件或形成统一等级倍率');
INSERT INTO "path_profile" VALUES('plant_path@1','活髓、营养运输与灵能承接','CN-L04从活髓、营养运输与灵能承接形成稳定组织，不复制人类经脉；CN-L05从主体供给、感知、控制接口与寄身结构分别学习改造，不把换昂贵灯座等同本人突破。两者可以形成承接核心与有条件脱离原载体的能力，认定阶段看实际形成的条件，名称可按传承另称并附已知对应。','照抄人族丹方、搬入灵池或更换工具都可能无效。血肉转植生、植生变器物、化形与主体迁移各是另有过程的改变，不能免费互换模板。参照[NE-09/12](../literature/fanren/GAP_EVIDENCE.md#ne-12)，具体道路及跨族对照由游戏原创，不声称小说已有完整对应表。');
INSERT INTO "path_profile" VALUES('external_path@1','符师、炼器者、阵师和灵具使用者可以靠技艺、设施及外供改变生活；器物高阶不自动提高操持者境界。大规模协作或设施能提供部分强效条件，不能保证任何境界差都能用数量补齐。本人修行、已会工艺、设施规模与职位分别记录，允许低内修而高工艺，也允许高修为尚不懂炼丹。','飞升是有条件的跨界通行，不列成每条道路必刷的额外等级；本传终章只提供一次抵达事件，独立续作的后续阶梯不由此补入。准备要覆盖通路、防护、人和物的适应、随行者供养与落点认识；可以选择留下。参照[第1267章](../literature/fanren/EVIDENCE.md#e-1267)、[第十一卷2445—2446章](../literature/fanren/EVIDENCE.md#e-2446)，不移植韩立秘术、飞升劫参数或仙界后续制度。','本游戏具体道路；不自动替代其他身体的条件或形成统一等级倍率');
INSERT INTO "path_profile" VALUES('inner_path@1','适合有相应承灵组织者，法门/身体/来源与维持实际成立','未入道、炼气、筑基、结丹、元婴、化神、炼虚、合体、大乘的本游戏功能对应','不强制全族群同一器官/阶梯；称谓不自动授予全部能力');
INSERT INTO "path_profile" VALUES('artifact_path@1','主体供给、感知、控制接口与寄身结构分开','CN-L04从活髓、营养运输与灵能承接形成稳定组织，不复制人类经脉；CN-L05从主体供给、感知、控制接口与寄身结构分别学习改造，不把换昂贵灯座等同本人突破。两者可以形成承接核心与有条件脱离原载体的能力，认定阶段看实际形成的条件，名称可按传承另称并附已知对应。','照抄人族丹方、搬入灵池或更换工具都可能无效。血肉转植生、植生变器物、化形与主体迁移各是另有过程的改变，不能免费互换模板。参照[NE-09/12](../literature/fanren/GAP_EVIDENCE.md#ne-12)，具体道路及跨族对照由游戏原创，不声称小说已有完整对应表。');
CREATE TABLE path_stage(revision_id TEXT NOT NULL REFERENCES entry_revision(id), position INTEGER NOT NULL CHECK(position>=0), stage_id TEXT NOT NULL REFERENCES entry(id), stage_revision_id TEXT NOT NULL REFERENCES entry_revision(id), conditions TEXT NOT NULL, PRIMARY KEY(revision_id,position), UNIQUE(revision_id,stage_id));
INSERT INTO "path_stage" VALUES('inner_path@1',0,'mortal','mortal@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',1,'qi_refining','qi_refining@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',2,'foundation','foundation@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',3,'core_formation','core_formation@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',4,'nascent_spirit','nascent_spirit@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',5,'spirit_transformation','spirit_transformation@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',6,'void_refining','void_refining@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',7,'integration','integration@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
INSERT INTO "path_stage" VALUES('inner_path@1',8,'great_completion','great_completion@1','按本游戏内修路线的实际形成与稳固条件，不约束全部生命');
CREATE TABLE place_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), environment TEXT NOT NULL DEFAULT '', supply TEXT NOT NULL DEFAULT '', discovery TEXT NOT NULL DEFAULT '', access TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "place_profile" VALUES('river_settlement@1','拟由耕作者、运输者、诊疗者和修行者共同使用灌溉/防洪设施，泽鳍族可参与水下检修，木髓族可参与土水观察，但职业不由族属强定。每人有住所/日常供给、实际技能、正在进行的工作和具体牵挂，失修源于材料、人员或环境变化，不能为玩家进村固定触发灾难。','拟由耕作者、运输者、诊疗者和修行者共同使用灌溉/防洪设施，泽鳍族可参与水下检修，木髓族可参与土水观察，但职业不由族属强定。每人有住所/日常供给、实际技能、正在进行的工作和具体牵挂，失修源于材料、人员或环境变化，不能为玩家进村固定触发灾难。','玩家可询问旧水路、检查现场、提出帮工/交易或不参与；能学会什么须有人会且愿教。共同出资只形成原约定的设施使用权，不自动买下全村，修好水路允许长期稳定受益。探索所得可以是可用通路、真实工艺或被纠正的误认，不必生成任务完成奖励。参照[NE-22/23](../literature/fanren/GAP_EVIDENCE.md#ne-22)，具体共同体及族际劳动分工为原创。','玩家可询问旧水路、检查现场、提出帮工/交易或不参与；能学会什么须有人会且愿教。共同出资只形成原约定的设施使用权，不自动买下全村，修好水路允许长期稳定受益。探索所得可以是可用通路、真实工艺或被纠正的误认，不必生成任务完成奖励。参照[NE-22/23](../literature/fanren/GAP_EVIDENCE.md#ne-22)，具体共同体及族际劳动分工为原创。','候选环境类型，不确定正式地图或固定主线');
INSERT INTO "place_profile" VALUES('ferry_market@1','拟渡市交易材料、成熟法门文本、代工与运输服务，货源来自实际生产/来货，摊位报价可因认识、库存与议价变化。人物可查看样品、请人检验、担保、赊借或拒绝，文本真伪与是否真的持有使用许可分开；买到传闻不能保证目的地仍开放。','拟渡市交易材料、成熟法门文本、代工与运输服务，货源来自实际生产/来货，摊位报价可因认识、库存与议价变化。人物可查看样品、请人检验、担保、赊借或拒绝，文本真伪与是否真的持有使用许可分开；买到传闻不能保证目的地仍开放。','同行以目的地、运力、照料、费用和可承受风险订计划，途中变化按原授权或重新商议，迟到消息不倒改原期限。离开市场不刷新库存，对方可能另做交易；诈骗后果依证人、证据、身份和当地执行能力，不全界同步标敌。参照[第128、130、131章](../literature/fanren/EVIDENCE.md#e-0130)，不照搬原摊位价格、固定大会周期或散修必抱团。','同行以目的地、运力、照料、费用和可承受风险订计划，途中变化按原授权或重新商议，迟到消息不倒改原期限。离开市场不刷新库存，对方可能另做交易；诈骗后果依证人、证据、身份和当地执行能力，不全界同步标敌。参照[第128、130、131章](../literature/fanren/EVIDENCE.md#e-0130)，不照搬原摊位价格、固定大会周期或散修必抱团。','候选环境类型，不确定正式地图或固定主线');
INSERT INTO "place_profile" VALUES('restricted_gate@1','拟一处旧阵通路有真实供给与封禁对象，开闭由相应条件变化，得知地点、找到入口、确认窗口、取得许可与真正通行分别成立。玩家可调查旧图、观察现场、请教、维修或暂缓，但无可行路径时允许受阻；禁御器不自动禁步行/神识/所有空间手段，各按具体作用检查。','拟一处旧阵通路有真实供给与封禁对象，开闭由相应条件变化，得知地点、找到入口、确认窗口、取得许可与真正通行分别成立。玩家可调查旧图、观察现场、请教、维修或暂缓，但无可行路径时允许受阻；禁御器不自动禁步行/神识/所有空间手段，各按具体作用检查。','联络须走实际渠道，命牌提供其能取得的状态而不补定位与死因。跨界先核本人、物资与同伴的适应和后勤，净化可真解决某类问题，地方任职安排只是一种制度。闭关/远行前可复用供养、留实际联络人并设已知关注，期限继续沿TC-01—05，失联不自动改期。参照[第271章](../literature/fanren/EVIDENCE.md#e-0271)、[NE-15—18/24](../literature/fanren/GAP_EVIDENCE.md#ne-16)，第十一卷命牌后续按NE-15单列，具体通路与制度为原创。','联络须走实际渠道，命牌提供其能取得的状态而不补定位与死因。跨界先核本人、物资与同伴的适应和后勤，净化可真解决某类问题，地方任职安排只是一种制度。闭关/远行前可复用供养、留实际联络人并设已知关注，期限继续沿TC-01—05，失联不自动改期。参照[第271章](../literature/fanren/EVIDENCE.md#e-0271)、[NE-15—18/24](../literature/fanren/GAP_EVIDENCE.md#ne-16)，第十一卷命牌后续按NE-15单列，具体通路与制度为原创。','候选环境类型，不确定正式地图或固定主线');
CREATE TABLE realm_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), conditions TEXT NOT NULL DEFAULT '', formation TEXT NOT NULL DEFAULT '', abilities TEXT NOT NULL DEFAULT '', stabilization TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "realm_profile" VALUES('mortal@1','五类起点都可谋生、交往、学习和使用符合条件的普通工具。','五类起点都可谋生、交往、学习和使用符合条件的普通工具。','学习文字、听过法诀、天然感灵或使用外供器物，不等于已完成内修。首次主动引纳能否形成可用法力，须经CN-M01；没有共同经验条把搬货、交谈直接累计成炼气。','参照[第7、67章](../literature/fanren/EVIDENCE.md#e-0067)，本条是共同起点的游戏定义。','');
INSERT INTO "realm_profile" VALUES('qi_refining@1','适配组织能感应、引入、炼化并保留可用力量，学会低负荷起止；形成后可分别学习火弹、御器等具体术法。','适配组织能感应、引入、炼化并保留可用力量，学会低负荷起止；形成后可分别学习火弹、御器等具体术法。','此阶段的控制仍常需主动校正，移动或分心可能影响稳定。储备耗尽先使施用受限，知识保留；盲目继续引入可伤承接组织。','参照[第7、67章](../literature/fanren/EVIDENCE.md#e-0007)，不移植原著层数或所有法术准入表。','');
INSERT INTO "realm_profile" VALUES('foundation@1','在身体适应、运转已熟与来源可控时，尝试把反复主动校正的部分固定为相互支持的承接结构。','在身体适应、运转已熟与来源可控时，尝试把反复主动校正的部分固定为相互支持的承接结构。','成功后日常姿态变化较易维持熟悉运转，腾出注意学习新操持；尚未稳固时仍需调养。稳基丹可辅助适配与形成，但不能代替未会操持，也不定为所有人唯一门票。','参照[第215—216章](../literature/fanren/EVIDENCE.md#e-0216)，结构解释及丹药职能为游戏改写。','');
INSERT INTO "realm_profile" VALUES('core_formation@1','已有稳定循环后，按法门把部分储备与运转组织成可承受更高输出的核心；本路线可呈凝丹形态，其他身体须另作承托转译。','已有稳定循环后，按法门把部分储备与运转组织成可承受更高输出的核心；本路线可呈凝丹形态，其他身体须另作承托转译。','凝成、未稳和能熟用分别处理，不因出现核心立即精通本命器物。核心可以支持更持续的炼制或作用，余量用尽仍需补给，核心受损则须修复结构。','参照[第398章](../literature/fanren/EVIDENCE.md#e-0398)，不普及金丹颜色、辅助药物或韩立成丹经过。','');
INSERT INTO "realm_profile" VALUES('nascent_spirit@1','在精密承接核心与神魂组织实际形成后，训练内在灵体的感知、维持与相互接续。','在精密承接核心与神魂组织实际形成后，训练内在灵体的感知、维持与相互接续。','具备相应方法时才可离体、带出必要主体状态并维持原身体；内在形态不必复制人类婴儿。离体后的来源、防护和可回接结构都须安排，未准备者仍可被困或终结。','参照[第488章](../literature/fanren/EVIDENCE.md#e-0488)及[第十一卷2189章](../literature/fanren/EVIDENCE.md#e-2189)，不把普通神念遥控当本人迁移；器物生命先天有主体也不因此直授元婴称号。','');
INSERT INTO "realm_profile" VALUES('spirit_transformation@1','训练从自身储备主导的施用，扩展到可辨认外界来源并协同调动；感知、筛选、控制和身体承接均要成长。','训练从自身储备主导的施用，扩展到可辨认外界来源并协同调动；感知、筛选、控制和身体承接均要成长。','可借环境承担部分持续负荷，贫灵、污染或封禁会改变能借多少，但自身已成结构不随地名清零。扩大探察不等于搜魂必成、无视屏蔽或得知所有人的真实想法。','参照[第1257章](../literature/fanren/EVIDENCE.md#e-1257)，具体协同模型为游戏解释。','');
INSERT INTO "realm_profile" VALUES('void_refining@1','本游戏拟将此阶段落实为内在组织可与更复杂的外部灵场循环接续，在移动、换来源或多处操持时保持已学关系。','本游戏拟将此阶段落实为内在组织可与更复杂的外部灵场循环接续，在移动、换来源或多处操持时保持已学关系。','外界来源实际进入、转换和散失，不能凭境界无限取能；能接续多个对象也不等于有多个独立意识。五行整合可是一类稳态方案，专精道路须另有成立条件。','参照[第1529章](../literature/fanren/EVIDENCE.md#e-1529)，不是小说已明言的统一结构或必修五行规则。','');
INSERT INTO "realm_profile" VALUES('integration@1','形成更充分的身魂与力量协同，在已知负荷、运动和环境变化下维持精细作用，减少先前必须停身调整的部分。','形成更充分的身魂与力量协同，在已知负荷、运动和环境变化下维持精细作用，减少先前必须停身调整的部分。','可承担更复杂工艺、护持或协作，但手段、练习和信息仍分别取得。全身协同损伤可能牵连多处，不能把同源伤势再次按境界跌落重复处罚；对同伴的协同也不授予所有权。','参照[第1757章](../literature/fanren/EVIDENCE.md#e-1757)，阶段的具体判据是游戏选择。','');
INSERT INTO "realm_profile" VALUES('great_completion@1','当身魂、来源接续与精密控制足以支撑重构，可尝试更成熟的形体/载体重整与大范围护持；实际要能保存本人可恢复主体状态，不能先毁净再凭外貌重生。','当身魂、来源接续与精密控制足以支撑重构，可尝试更成熟的形体/载体重整与大范围护持；实际要能保存本人可恢复主体状态，不能先毁净再凭外貌重生。','高阶可主持环境工程、传授、研究或远行，也可长期安居。离体神游、跨界与空间干预仍各学其法，不赠无限分身、无限距离或无来源再生。','参照[第十一卷2186、2189章](../literature/fanren/EVIDENCE.md#e-2186)，重构范围、稳定长生与社会位置分别判断。','');
CREATE TABLE recipe_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), output TEXT NOT NULL DEFAULT '', conditions TEXT NOT NULL DEFAULT '', steps TEXT NOT NULL DEFAULT '', partial_results TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "recipe_profile" VALUES('recipe_yangmai@1','养脉散','青芽草可用部分、相容基质与适配检验','分拣→提取→去杂→适配检验','废液、半成物和可回收材料各有真实去向','草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。');
INSERT INTO "recipe_profile" VALUES('recipe_wenji@1','稳基丹','相应活性材料、可控炉具及已学火候','分批处理、成形、检验与宿体适配','废液、半成物和可回收材料按工序保留','草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。');
INSERT INTO "recipe_profile" VALUES('recipe_spell_talisman@1','封术符','适配纤维、导引墨材、所会方法和真实力量','材料处理→成纹→输入力量→检验','未成纹、载体损伤和已封力量分别保留','具体配比/时长未定；不能凭字形生成作用');
INSERT INTO "recipe_profile" VALUES('recipe_treasure_talisman@1','符宝','真实器物与相应可转用方法，付实际代价','取得可转用作用→封入有限输出与操持安排→检验','器物/所载威能损耗与载体状态分别保留','没有还原原著完整制作流程，不设通用损耗率');
INSERT INTO "recipe_profile" VALUES('recipe_sword@1','导灵短剑','剑胚、适配导灵嵌件、握持界面与真实工具工艺','制胚→接合→成纹→装供给（若为外供版本）→检验','按部件、接合和已完成工序保留','具体材料名录、配比与工时未定');
INSERT INTO "recipe_profile" VALUES('recipe_anchor@1','阵器锚器','适配承力/导通材料及可用工艺工具','制作锚器/接续件/供给架→装配→检验方向、松脱、断供响应','已成器件与场地支撑实际保留','材料清单与具体构型未穷尽');
INSERT INTO "recipe_profile" VALUES('recipe_puppet@1','搬运傀儡','关节、抓持件、承重骨架、储灵件和可识别路径','按部件装配并检验承重/识别/断供响应','未完成或损坏部件按真实状态保留','本参照傀儡没有自主主体，暂停、检修、拆解针对实际部件；加入器灵是新增主体与关系问题，不因放入魂石就默认完成。断联可沿预设已成立的限供/停机安排收束，余载仍须支撑；断供不能把重物安全传回仓库。参照[第226章](../literature/fanren/EVIDENCE.md#e-0226)、[NE-10/11](../literature/fanren/GAP_EVIDENCE.md#ne-10)，具体器件与搬运行为是游戏原创。');
CREATE TABLE review_event(id INTEGER PRIMARY KEY, revision_id TEXT NOT NULL REFERENCES entry_revision(id), decision TEXT NOT NULL CHECK(decision IN ('adopt','reject')), milestone TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL);
INSERT INTO "review_event" VALUES(1,'anchor_device@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.852748+00:00');
INSERT INTO "review_event" VALUES(2,'ankle_history@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.864216+00:00');
INSERT INTO "review_event" VALUES(3,'artifact_path@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.874847+00:00');
INSERT INTO "review_event" VALUES(4,'ascension@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.883725+00:00');
INSERT INTO "review_event" VALUES(5,'blood_adaptation@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.898877+00:00');
INSERT INTO "review_event" VALUES(6,'body_path@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.907460+00:00');
INSERT INTO "review_event" VALUES(7,'breeding@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.914187+00:00');
INSERT INTO "review_event" VALUES(8,'checking_habit@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.924735+00:00');
INSERT INTO "review_event" VALUES(9,'companion_cooperation@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.933930+00:00');
INSERT INTO "review_event" VALUES(10,'compatible_medium@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.942178+00:00');
INSERT INTO "review_event" VALUES(11,'conducting_ink@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.951712+00:00');
INSERT INTO "review_event" VALUES(12,'core_formation@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.966202+00:00');
INSERT INTO "review_event" VALUES(13,'external_path@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.974689+00:00');
INSERT INTO "review_event" VALUES(14,'ferry_market@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.982459+00:00');
INSERT INTO "review_event" VALUES(15,'fiber_substrate@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.990612+00:00');
INSERT INTO "review_event" VALUES(16,'great_completion@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:24.999305+00:00');
INSERT INTO "review_event" VALUES(17,'greenbud@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.009564+00:00');
INSERT INTO "review_event" VALUES(18,'hauling_puppet@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.020089+00:00');
INSERT INTO "review_event" VALUES(19,'herb_garden@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.026794+00:00');
INSERT INTO "review_event" VALUES(20,'high_sanctuary@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.034544+00:00');
INSERT INTO "review_event" VALUES(21,'human@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.046579+00:00');
INSERT INTO "review_event" VALUES(22,'insect_room@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.056349+00:00');
INSERT INTO "review_event" VALUES(23,'integration@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.064040+00:00');
INSERT INTO "review_event" VALUES(24,'intrusion_care@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.071152+00:00');
INSERT INTO "review_event" VALUES(25,'lamp_spirit@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.078348+00:00');
INSERT INTO "review_event" VALUES(26,'low_detection@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.086185+00:00');
INSERT INTO "review_event" VALUES(27,'market_background@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.095865+00:00');
INSERT INTO "review_event" VALUES(28,'marsh_fin@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.104814+00:00');
INSERT INTO "review_event" VALUES(29,'material_training@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.117753+00:00');
INSERT INTO "review_event" VALUES(30,'mortal@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.126058+00:00');
INSERT INTO "review_event" VALUES(31,'mountain_background@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.134924+00:00');
INSERT INTO "review_event" VALUES(32,'nascent_spirit@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.145999+00:00');
INSERT INTO "review_event" VALUES(33,'natal_item@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.160674+00:00');
INSERT INTO "review_event" VALUES(34,'occupancy_1@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.172877+00:00');
INSERT INTO "review_event" VALUES(35,'occupancy_2@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.183238+00:00');
INSERT INTO "review_event" VALUES(36,'occupancy_3@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.196066+00:00');
INSERT INTO "review_event" VALUES(37,'occupancy_4@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.204689+00:00');
INSERT INTO "review_event" VALUES(38,'occupancy_5@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.214776+00:00');
INSERT INTO "review_event" VALUES(39,'occupancy_6@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.225875+00:00');
INSERT INTO "review_event" VALUES(40,'occupancy_7@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.236416+00:00');
INSERT INTO "review_event" VALUES(41,'pill_wenji@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.245796+00:00');
INSERT INTO "review_event" VALUES(42,'pill_yangmai@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.256370+00:00');
INSERT INTO "review_event" VALUES(43,'plant_path@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.268896+00:00');
INSERT INTO "review_event" VALUES(44,'powered_sword@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.277698+00:00');
INSERT INTO "review_event" VALUES(45,'public_protection@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.288732+00:00');
INSERT INTO "review_event" VALUES(46,'qi_refining@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.301350+00:00');
INSERT INTO "review_event" VALUES(47,'qinglin_lizard@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.312188+00:00');
INSERT INTO "review_event" VALUES(48,'recipe_anchor@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.323770+00:00');
INSERT INTO "review_event" VALUES(49,'recipe_puppet@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.333252+00:00');
INSERT INTO "review_event" VALUES(50,'recipe_wenji@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.342960+00:00');
INSERT INTO "review_event" VALUES(51,'recipe_yangmai@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.355423+00:00');
INSERT INTO "review_event" VALUES(52,'residence@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.367544+00:00');
INSERT INTO "review_event" VALUES(53,'restricted_gate@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.378463+00:00');
INSERT INTO "review_event" VALUES(54,'river_settlement@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.386224+00:00');
INSERT INTO "review_event" VALUES(55,'rock_receptivity@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.395411+00:00');
INSERT INTO "review_event" VALUES(56,'rootwood@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.407256+00:00');
INSERT INTO "review_event" VALUES(57,'shape_change@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.419822+00:00');
INSERT INTO "review_event" VALUES(58,'shared_breath@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.428980+00:00');
INSERT INTO "review_event" VALUES(59,'soul_care@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.437244+00:00');
INSERT INTO "review_event" VALUES(60,'spirit_gathering@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.445732+00:00');
INSERT INTO "review_event" VALUES(61,'spirit_sensing@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.455628+00:00');
INSERT INTO "review_event" VALUES(62,'spirit_sword@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.474876+00:00');
INSERT INTO "review_event" VALUES(63,'spirit_transformation@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.483009+00:00');
INSERT INTO "review_event" VALUES(64,'stone_body@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.490244+00:00');
INSERT INTO "review_event" VALUES(65,'supply_fatigue@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.498776+00:00');
INSERT INTO "review_event" VALUES(66,'tissue_care@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.506620+00:00');
INSERT INTO "review_event" VALUES(67,'travel_plan@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.513227+00:00');
INSERT INTO "review_event" VALUES(68,'treasure_talisman@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.520655+00:00');
INSERT INTO "review_event" VALUES(69,'void_refining@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.528832+00:00');
INSERT INTO "review_event" VALUES(70,'waterworks@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.536949+00:00');
INSERT INTO "review_event" VALUES(71,'wind_step@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.543920+00:00');
INSERT INTO "review_event" VALUES(72,'wood_sensitivity@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.553811+00:00');
INSERT INTO "review_event" VALUES(73,'workshop@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.561207+00:00');
INSERT INTO "review_event" VALUES(74,'workshop_duty@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.569687+00:00');
INSERT INTO "review_event" VALUES(75,'dual_anchor@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.577624+00:00');
INSERT INTO "review_event" VALUES(76,'fireball@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.585967+00:00');
INSERT INTO "review_event" VALUES(77,'foundation@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.596252+00:00');
INSERT INTO "review_event" VALUES(78,'inner_path@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.604632+00:00');
INSERT INTO "review_event" VALUES(79,'lineage_sect@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.613427+00:00');
INSERT INTO "review_event" VALUES(80,'object_control@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.620945+00:00');
INSERT INTO "review_event" VALUES(81,'recipe_sword@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.627952+00:00');
INSERT INTO "review_event" VALUES(82,'recipe_treasure_talisman@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.636125+00:00');
INSERT INTO "review_event" VALUES(83,'spell_talisman@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.644442+00:00');
INSERT INTO "review_event" VALUES(84,'recipe_spell_talisman@1','adopt','M110','用户：全部审核通过；具体设计可频繁变化，规则默认稳定','2026-10-22T14:12:25.655131+00:00');
CREATE TABLE revision_rule(revision_id TEXT NOT NULL REFERENCES entry_revision(id), baseline_id TEXT NOT NULL, code TEXT NOT NULL, PRIMARY KEY(revision_id,baseline_id,code), FOREIGN KEY(baseline_id,code) REFERENCES rule_reference(baseline_id,code));
INSERT INTO "revision_rule" VALUES('human@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('human@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('human@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('human@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('human@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('human@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('human@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('qinglin_lizard@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('qinglin_lizard@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('qinglin_lizard@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('qinglin_lizard@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('qinglin_lizard@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('qinglin_lizard@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('qinglin_lizard@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('marsh_fin@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('marsh_fin@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('marsh_fin@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('marsh_fin@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('marsh_fin@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('marsh_fin@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('marsh_fin@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('rootwood@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('rootwood@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('rootwood@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('rootwood@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('rootwood@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('rootwood@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('rootwood@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('lamp_spirit@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('lamp_spirit@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('lamp_spirit@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('lamp_spirit@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('lamp_spirit@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('lamp_spirit@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('lamp_spirit@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('mortal@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('qi_refining@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('foundation@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('core_formation@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('nascent_spirit@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('spirit_transformation@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('void_refining@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('integration@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('great_completion@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('body_path@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('plant_path@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('external_path@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('spirit_gathering@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('stone_body@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('fireball@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('wind_step@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('object_control@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('spirit_sensing@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('dual_anchor@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('shape_change@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('blood_adaptation@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-05');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-06');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-11');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-24');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','GW-26');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('shared_breath@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('supply_fatigue@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('supply_fatigue@1','rules-m107','GW-09');
INSERT INTO "revision_rule" VALUES('supply_fatigue@1','rules-m107','GW-25');
INSERT INTO "revision_rule" VALUES('supply_fatigue@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('supply_fatigue@1','rules-m107','GW-42');
INSERT INTO "revision_rule" VALUES('supply_fatigue@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('supply_fatigue@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('tissue_care@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('tissue_care@1','rules-m107','GW-09');
INSERT INTO "revision_rule" VALUES('tissue_care@1','rules-m107','GW-25');
INSERT INTO "revision_rule" VALUES('tissue_care@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('tissue_care@1','rules-m107','GW-42');
INSERT INTO "revision_rule" VALUES('tissue_care@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('tissue_care@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('soul_care@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('soul_care@1','rules-m107','GW-09');
INSERT INTO "revision_rule" VALUES('soul_care@1','rules-m107','GW-25');
INSERT INTO "revision_rule" VALUES('soul_care@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('soul_care@1','rules-m107','GW-42');
INSERT INTO "revision_rule" VALUES('soul_care@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('soul_care@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('intrusion_care@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('intrusion_care@1','rules-m107','GW-09');
INSERT INTO "revision_rule" VALUES('intrusion_care@1','rules-m107','GW-25');
INSERT INTO "revision_rule" VALUES('intrusion_care@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('intrusion_care@1','rules-m107','GW-42');
INSERT INTO "revision_rule" VALUES('intrusion_care@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('intrusion_care@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('greenbud@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('pill_yangmai@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('spell_talisman@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('spirit_sword@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('anchor_device@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('residence@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('river_settlement@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('ferry_market@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('lineage_sect@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('high_sanctuary@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('restricted_gate@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('mountain_background@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('mountain_background@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('mountain_background@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('mountain_background@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('mountain_background@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('mountain_background@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('mountain_background@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('market_background@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('market_background@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('market_background@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('market_background@1','rules-m107','GW-23');
INSERT INTO "revision_rule" VALUES('market_background@1','rules-m107','GW-27');
INSERT INTO "revision_rule" VALUES('market_background@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('market_background@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('inner_path@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('artifact_path@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-02');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-03');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-04');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-07');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-10');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-16');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-17');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','GW-19');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','NS-04');
INSERT INTO "revision_rule" VALUES('ascension@1','rules-m107','NS-09');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('herb_garden@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('pill_wenji@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('compatible_medium@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('recipe_yangmai@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('recipe_wenji@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('treasure_talisman@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('fiber_substrate@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('conducting_ink@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('recipe_spell_talisman@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('recipe_treasure_talisman@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('powered_sword@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('natal_item@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('recipe_sword@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('hauling_puppet@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('recipe_anchor@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('recipe_puppet@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('insect_room@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('workshop@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-01');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-12');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-13');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-21');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-29');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-40');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','GW-41');
INSERT INTO "revision_rule" VALUES('breeding@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('waterworks@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-08');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-14');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-15');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-18');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-22');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-31');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-32');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-33');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-37');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','GW-38');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','NS-01');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','NS-06');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','NS-07');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','NS-08');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('companion_cooperation@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('travel_plan@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('public_protection@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('wood_sensitivity@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('wood_sensitivity@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('rock_receptivity@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('rock_receptivity@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('low_detection@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('low_detection@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('material_training@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('material_training@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('workshop_duty@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('workshop_duty@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('ankle_history@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('ankle_history@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('checking_habit@1','rules-m107','NS-02');
INSERT INTO "revision_rule" VALUES('checking_habit@1','rules-m107','NS-03');
INSERT INTO "revision_rule" VALUES('occupancy_1@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('occupancy_1@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('occupancy_2@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('occupancy_2@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('occupancy_3@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('occupancy_3@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('occupancy_4@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('occupancy_4@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('occupancy_5@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('occupancy_5@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('occupancy_6@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('occupancy_6@1','rules-m107','NS-10');
INSERT INTO "revision_rule" VALUES('occupancy_7@1','rules-m107','NS-05');
INSERT INTO "revision_rule" VALUES('occupancy_7@1','rules-m107','NS-10');
CREATE TABLE rule_baseline(id TEXT PRIMARY KEY, label TEXT NOT NULL, version TEXT NOT NULL);
INSERT INTO "rule_baseline" VALUES('rules-m107','世界M101/M104及系统M107批准基线','522e4f7e3ba33bf506c37713d90c825274a33359');
CREATE TABLE rule_reference(baseline_id TEXT NOT NULL REFERENCES rule_baseline(id), code TEXT NOT NULL, locator TEXT NOT NULL, PRIMARY KEY(baseline_id,code));
INSERT INTO "rule_reference" VALUES('rules-m107','GW-01','docs/design/world/WORLD_FOUNDATIONS.md#gw-01');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-02','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-02');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-03','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-03');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-04','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-04');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-05','docs/design/world/WORLD_FOUNDATIONS.md#gw-05');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-06','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-06');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-07','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-07');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-08','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-08');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-09','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-09');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-10','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-10');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-11','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-11');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-12','docs/design/world/WORLD_FOUNDATIONS.md#gw-12');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-13','docs/design/world/WORLD_FOUNDATIONS.md#gw-13');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-14','docs/design/world/WORLD_FOUNDATIONS.md#gw-14');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-15','docs/design/world/WORLD_CYCLES.md#gw-15');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-16','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-16');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-17','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-17');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-18','docs/design/world/WORLD_CYCLES.md#gw-18');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-19','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-19');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-20','docs/design/world/WORLD_FOUNDATIONS.md#gw-20');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-21','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-21');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-22','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-22');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-23','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-23');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-24','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-24');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-25','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-25');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-26','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-26');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-27','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-27');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-28','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-28');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-29','docs/design/world/WORLD_FOUNDATIONS.md#gw-29');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-30','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-30');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-31','docs/design/world/WORLD_FOUNDATIONS.md#gw-31');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-32','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-32');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-33','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-33');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-34','docs/design/world/WORLD_FOUNDATIONS.md#gw-34');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-35','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-35');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-36','docs/design/world/POWER_AND_WORLD_LIMITS.md#gw-36');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-37','docs/design/world/WORLD_CYCLES.md#gw-37');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-38','docs/design/world/WORLD_CYCLES.md#gw-38');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-39','docs/design/world/WORLD_FOUNDATIONS.md#gw-39');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-40','docs/design/world/WORLD_FOUNDATIONS.md#gw-40');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-41','docs/design/world/WORLD_FOUNDATIONS.md#gw-41');
INSERT INTO "rule_reference" VALUES('rules-m107','GW-42','docs/design/world/LIFE_AND_CONSCIOUSNESS.md#gw-42');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-01','docs/design/systems/CORE_LOOP.md#ns-01');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-02','docs/design/systems/CHARACTER_CREATION.md#ns-02');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-03','docs/design/systems/CHARACTER_MODEL.md#ns-03');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-04','docs/design/systems/PROGRESSION_AND_RESEARCH.md#ns-04');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-05','docs/design/systems/ABILITIES_AND_COMBAT.md#ns-05');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-06','docs/design/systems/RESOURCES_AND_FACILITIES.md#ns-06');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-07','docs/design/systems/NPC_AND_SOCIETY.md#ns-07');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-08','docs/design/systems/INTERFACE_AND_PRESENTATION.md#ns-08');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-09','docs/design/systems/DEATH_AND_CONTINUITY.md#ns-09');
INSERT INTO "rule_reference" VALUES('rules-m107','NS-10','docs/design/systems/SYSTEM_CONTRACTS.md#ns-10');
CREATE TABLE snapshot_entry(snapshot_id TEXT NOT NULL REFERENCES content_snapshot(id), entry_id TEXT NOT NULL REFERENCES entry(id), revision_id TEXT NOT NULL REFERENCES entry_revision(id), PRIMARY KEY(snapshot_id,entry_id));
INSERT INTO "snapshot_entry" VALUES('content-m110','human','human@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','qinglin_lizard','qinglin_lizard@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','marsh_fin','marsh_fin@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','rootwood','rootwood@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','lamp_spirit','lamp_spirit@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','mortal','mortal@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','qi_refining','qi_refining@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','foundation','foundation@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','core_formation','core_formation@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','nascent_spirit','nascent_spirit@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','spirit_transformation','spirit_transformation@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','void_refining','void_refining@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','integration','integration@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','great_completion','great_completion@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','body_path','body_path@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','plant_path','plant_path@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','external_path','external_path@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','spirit_gathering','spirit_gathering@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','stone_body','stone_body@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','fireball','fireball@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','wind_step','wind_step@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','object_control','object_control@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','spirit_sensing','spirit_sensing@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','dual_anchor','dual_anchor@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','shape_change','shape_change@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','blood_adaptation','blood_adaptation@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','shared_breath','shared_breath@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','supply_fatigue','supply_fatigue@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','tissue_care','tissue_care@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','soul_care','soul_care@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','intrusion_care','intrusion_care@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','greenbud','greenbud@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','pill_yangmai','pill_yangmai@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','spell_talisman','spell_talisman@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','spirit_sword','spirit_sword@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','anchor_device','anchor_device@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','residence','residence@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','river_settlement','river_settlement@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','ferry_market','ferry_market@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','lineage_sect','lineage_sect@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','companion_cooperation','companion_cooperation@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','high_sanctuary','high_sanctuary@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','restricted_gate','restricted_gate@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','mountain_background','mountain_background@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','market_background','market_background@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','inner_path','inner_path@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','artifact_path','artifact_path@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','ascension','ascension@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','herb_garden','herb_garden@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','pill_wenji','pill_wenji@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','compatible_medium','compatible_medium@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','recipe_yangmai','recipe_yangmai@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','recipe_wenji','recipe_wenji@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','treasure_talisman','treasure_talisman@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','fiber_substrate','fiber_substrate@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','conducting_ink','conducting_ink@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','recipe_spell_talisman','recipe_spell_talisman@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','recipe_treasure_talisman','recipe_treasure_talisman@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','powered_sword','powered_sword@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','natal_item','natal_item@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','recipe_sword','recipe_sword@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','hauling_puppet','hauling_puppet@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','recipe_anchor','recipe_anchor@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','recipe_puppet','recipe_puppet@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','insect_room','insect_room@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','workshop','workshop@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','breeding','breeding@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','waterworks','waterworks@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','travel_plan','travel_plan@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','public_protection','public_protection@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','wood_sensitivity','wood_sensitivity@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','rock_receptivity','rock_receptivity@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','low_detection','low_detection@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','material_training','material_training@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','workshop_duty','workshop_duty@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','ankle_history','ankle_history@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','checking_habit','checking_habit@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','occupancy_1','occupancy_1@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','occupancy_2','occupancy_2@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','occupancy_3','occupancy_3@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','occupancy_4','occupancy_4@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','occupancy_5','occupancy_5@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','occupancy_6','occupancy_6@1');
INSERT INTO "snapshot_entry" VALUES('content-m110','occupancy_7','occupancy_7@1');
CREATE TABLE source_document(id TEXT PRIMARY KEY, title TEXT NOT NULL, version TEXT NOT NULL, locator TEXT NOT NULL, sha256 TEXT NOT NULL, body TEXT NOT NULL);
INSERT INTO "source_document" VALUES('m108','M108完整具体内容提案','80e1869a2f69fdbb39e6cabf900132d91fa9da43','docs/design/CONTENT_DESIGN.md','a8588c035135bd2e120d08101433c5dbe5bf8796a9cc8856289062386fe92fe2','# 参考原著的具体内容设计：首批整批审阅稿

更新：2026-10-22（Asia/Shanghai），M108。**状态：43项具体内容提案，整批待审，尚未采用。** 用户在了解未决事项后确认“好的，这些也可以借鉴原著”。本批据此深化已通过的世界规则与系统设计；新族群、境界对应、法门与社会内容仍须审阅，不能把参考许可写成新方案已获批。

## 本批目标与取舍

让“什么人、凭什么条件、能学什么、怎样生活和改变处境”有具体对象可讨论。先贯通生命起点、修炼道路和法门，再说明身体救治、生产设施、探索与社会怎样承接。以[世界规则](world/README.md)为约束、[现行系统](systems/README.md)为活动框架、[产品定义](../product/PRODUCT_DEFINITION.md)为目标，不以一个引热案例代替全部修仙内容。

| 可选处理 | 收益与代价 | 本批取舍 |
|---|---|---|
| 逐项移植小说名录与制度 | 称谓熟悉，但会继承主角条件、地方制度及研究尚未核尽的前提 | 只保留有价值的称谓和有出处的联系 |
| 全部另造名称与机制 | 原创空间大，但会丢掉用户希望保留的修仙经验，增加理解负担 | 用于具体族群、方法结构和必要差异，不把所有术语重命名 |
| 依据本游戏规则改写对应内容 | 能保留传承、积累、御器、材料和宗门联系，同时让不同生命各有条件 | 本批采用的起草方法；逐项注明原著依据、游戏选择及缺口 |

完整长期愿景保持单机PC第三人称3D开放世界沙盒修仙RPG、键鼠与手柄、多地域多种族、未入修行至高阶、个人与组织、能力研究、生产与建造。本批是跨领域的首批内容设计，数量不代表全产品名录、首版范围或实现承诺。各对象可以继续扩展；本批不填游戏数值、配方比例、寿元表、地图、键位、算法、引擎或代码，不编逐动作玩法脚本或纸面功能测试。

| 主题 | 提案编号 | 数量 |
|---|---|---|
| [具体生命与未入道起点](#life) | CN-L01—L05 | 5 |
| [内修境界及其他道路](#realms) | CN-R01—R12 | 12 |
| [法门、术法与可研究部分](#methods) | CN-M01—M10 | 10 |
| [占用、伤损与救治](#health) | CN-H01—H04 | 4 |
| [资源、工艺与设施](#production) | CN-P01—P06 | 6 |
| [探索、交往与社会事务](#society) | CN-S01—S06 | 6 |

## 原著依据与证据性质

事实仍以[原著规则、E证据及NE札记](../literature/fanren/README.md)的卷章、原始行号、上下文与限制为准；本稿不复制原文或另造证据号。正文中的“参照”只说明联系来自哪里，**所有CN内容均为游戏提案**。特别是新族群、修行结构、配方与地方制度，属于逻辑扩展，不能作为原著结论引用。

| 本批实际参照 | 原著中已核对的内容与性质 | 游戏扩展的边界 |
|---|---|---|
| [第7、67章](../literature/fanren/EVIDENCE.md#e-0007) | 同诀结果不同，有法力仍须学习术法；事件与韩立误认分开 | 不采用全能资质总分，也不按韩立用时填写学习曲线 |
| [第1196、1267章](../literature/fanren/EVIDENCE.md#e-1196) | 天澜分身介绍凡人炼体；灵具使用、镶灵石为事件；渊源解释含推测 | 本游戏无常见灵根的其他道路须有实际供给，不推广“原著人人可长生” |
| [第127章](../literature/fanren/EVIDENCE.md#e-0127) | 少年介绍灵根、境界与社会，部分是传言；S1/S2组合文句冲突 | 可参考分类意识，不在此裁定原著雷/冰组合或固定遗传表 |
| [第215—217、398章](../literature/fanren/EVIDENCE.md#e-0215) | 持续材料支持炼丹、药力炼化、突破和未稳固；有叙述纠正主角误判 | 不普及小瓶供应、连服数量、成功概率或原著筑基丹全部作用 |
| [第1257、1529、1757章](../literature/fanren/EVIDENCE.md#e-1257)及[第十一卷2186、2189章](../literature/fanren/EVIDENCE.md#e-2186) | 化神、炼虚、合体、大乘与离体的具体事件/回顾，部分能力评估属人物判断 | 本稿对各阶段的结构解释是游戏选择，不把个案增幅、神游距离或准备变成通则 |
| [第74、148、226、872章](../literature/fanren/EVIDENCE.md#e-0074) | 自身陆行、载人器物、残版阵器、虚天鼎专属法诀；介绍与实际效果分开 | 不把所有遁法、器物和阵法设成同一输入、口诀或品级门槛 |
| [NE-01—12](../literature/fanren/GAP_EVIDENCE.md#ne-01) | 培育、化形、真血、合修、器灵与傀儡的局部现象；银月明确特殊 | 植生/水栖/器物生命的具体开局由游戏定义；化形不等于人格产生，认主不等于忠诚 |
| [第138、164、220、1326章](../literature/fanren/EVIDENCE.md#e-0138)及[NE-04](../literature/fanren/GAP_EVIDENCE.md#ne-04) | 制符材料/经验、符宝介绍、灵地与洞府、地域丹方路线 | 原著没有提供本稿新配方和设施的完整工艺，不能冒称据书还原 |
| [第134、144、641、673、1320章](../literature/fanren/EVIDENCE.md#e-0134) | 招收分配、名誉/亲属、资源庇护、地方灵地争夺 | 门派招收、产权与退出在本游戏按具体制度定义，不照搬全界通行 |
| [第十一卷2429—2430章](../literature/fanren/EVIDENCE.md#e-2429)及[NE-15—25](../literature/fanren/GAP_EVIDENCE.md#ne-15) | 核约事件，命牌后续追寻、环境限制、心境与外魔等；保证/推断和实际效果分开 | 普通承诺、超凡约束与消息所得分别处理；牌碎不补全部死因，不证明预言读到写定未来 |

本轮复核既有E/NE资料，并局部回查S1已有证据范围，未新增证据条目或章号覆盖统计；主稿52条、114项E、26项NE及累计158章号局部回读保持，不宣称全书核尽。第十一卷《真仙降世》是本传2171—2446章，引用本卷时单列；独立续作不参与本批机制或境界补全，动画、游戏、百科与模型记忆不作原著证据。

<a id="life"></a>
## 一、具体生命与未入道起点

依据GW-02/07/21—24/27/28与NS-02/03。族群由具体身体、形成与繁育、成长阶段、感知行动和供养定义；文化、职业、修为、外形与人格另述。本批拟人族及四种具体生命方案，不恢复“人/妖/灵”三个筐包办全部差异。除人族称谓外，下列族名和生理结构均为游戏原创候选。

所有开局已有日常行动、沟通和可解释的基本生计条件，尚未完成对应道路的第一次主动修行重组。天然有灵性或器物供能不自动计作炼气/元婴。创建实际资质在入世时固定，检测揭示已有条件；模板和自定义共用预算、生命时间与来源约束，点数与年龄跨度另定。

### 创建选项怎样形成真实得失

以下配套选择同属本批待审内容。沿CC-01/RC-02的分类预算与真实时间约束，先说明得到/失去什么，再决定成本；不在本批填点数。族群固有身体条件已纳入对应起点，不能又作为个人短板重复换取优势。人格/习惯只描述倾向，玩家仍可自主选择。

| 内容候选 | 实际条件与取得的价值 | 限制、来源与以后怎样改变 |
|---|---|---|
| 草木性来源较易感应 | 对本地一类植物相关灵气变化较容易察觉，适合先学习相容引纳 | 不提高全部灵根/悟性；承接与控制另有条件，换地域可缺对应来源 |
| 岩性承接组织较稳 | 在相容方法下较容易承受持续负荷，有利于对应身体训练 | 不自动有大储备/精细操持；跨源修炼仍需适配，不给全系减伤 |
| 常见检测低显应 | 只确认该检测下反应微弱，初始不能宣称已具常规内修条件 | 自愿选这种限制须公开已知取舍；没有保底隐藏神体，其他道路要实际找方法 |
| 学过药材分拣或器具保养 | 经历中有材料、工具和教习，起点能熟练做相应普通工作 | 占真实学习时间，不连带精通炼丹/阵法；可再进修，也可能判断陌生物错误 |
| 承担共有工坊值守 | 以明确时段的实际工作换取住所/工具使用，增加熟人和学习接触 | 工具属共有，出行须交接或承担真实后果；既非免费资产，也不强制本人终身留下 |
| 曾有踝部旧伤 | 对某些落脚/攀附有实际限制，能通过姿态、装备或照料改变部分困难 | 不能再按同源“不擅跑/易失衡”重复返利，不保证伤永不治愈以维持预算平衡 |
| 熟悉后偏向先核对步骤 | NPC更可能使用已熟清单和求证，来源于具体习惯/经历 | 紧迫、价值和认识可改变取舍；不强制玩家确认全部步骤，不直接附成功率加成 |

资质参照[第127、1196章](../literature/fanren/EVIDENCE.md#e-0127)的讨论与不同道路，具体源类适配是本游戏设计；经历/特质沿已批准PD-02/12，不冒称小说有创建预算或人格分面机制。默认已知资质与自愿未知模式保持，未知模式实际条件入世时固定、检测只揭示，不因反复读档重新生成。

<a id="cn-l01"></a>

### CN-L01 · 人族：山乡与坊市的两种背景

**身体与来历：** 血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。

**具体起点：** 山乡出身可学采药、辨路或耕作，选择与实际师长相符的一项熟悉技艺；坊市匠户出身可识别常用材料、保养工具并接触工艺用语。两者都可选择未测资质；前者不固定贫苦善良，后者不免费继承法门、店铺和人脉。家中物资须扣除已使用/共有部分，家人仍有自己的生活。

**限制与改变：** 会采药不等于会炼丹，会读账不等于懂符文。初次引灵按CN-M01学习；无适配条件时可学习CN-M02、工艺或灵具使用，能否入道看实际机会。参照[第7、127、128章](../literature/fanren/EVIDENCE.md#e-0127)，背景内容与取舍为游戏设计。

<a id="cn-l02"></a>

### CN-L02 · 青鳞蜥族：岩谷行走的血肉生命

**身体与生命史：** 卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。

**具体起点：** 可选择崖道巡护学徒或石料搬运背景，已有抓握攀附与当地路线经验；身体尺寸、爪形、工具把手和狭窄通路共同限制搬运。用已有发声和标记沟通，学习人类语言需要接触；鳞皮不自带御火、毒液或全身免疫。

**修行与关系：** 初期采用适配四肢/尾根的CN-M02或有对应承灵组织的CN-M01变体。化形可作为后天研究目标，不是获得人格或进入社会的前提。参照[NE-03](../literature/fanren/GAP_EVIDENCE.md#ne-03)与[NE-05](../literature/fanren/GAP_EVIDENCE.md#ne-05)的变化/适配问题；本族生理、孵育和文化均为原创。

<a id="cn-l03"></a>

### CN-L03 · 泽鳍族：有肢水栖生命

**身体与生命史：** 亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。

**具体起点：** 可有养殖、渡口水下检修或浅水采集经历，已学当地交流方式和基本工具使用。陆上学习、交易可经水槽接待处或真实通信安排；水栖不等于天生会控水、能承受任意水压或能在所有毒水生活。

**变化与救护：** 鳃部受堵先影响交换，及时清理和洁净水供养可能救治，不能仅加灵力恢复。练法须适配水中换气和动作；借陆行器物不自动长出肺。参照[NE-01/03/23](../literature/fanren/GAP_EVIDENCE.md#ne-01)的生命史、形体与共同社会方向，具体生理全部是游戏扩展。

<a id="cn-l04"></a>

### CN-L04 · 移根木髓族：能缓慢迁移的植生生命

**身体与形成：** 由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。

**具体起点：** 光照、土水与可吸收营养维持生长，主体依托活髓与相应有序结构，微振/接触和有限表面感光提供日常所得。缺光可先耗储备、减活动，不统一瞬间消亡。可有苗圃照料、土壤观察经历，沟通依学过的触振、符号或发声器，不自动读懂所有植物。

**改变与代价：** 换土、分离病组织与支架搬运都可有用，但伤及核心活髓不能靠补水保证复原；新建迁移器需要图样、装配与自身可学的操持。参照[NE-12](../literature/fanren/GAP_EVIDENCE.md#ne-12)只借非血肉主体方向；本族的繁育、感知与移动并非原著已证设定。

<a id="cn-l05"></a>

### CN-L05 · 灯芯寄身族：器物承托的新生主体

**形成与身体：** 已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。

**具体起点：** 灯座的感光/触振部件提供有限认识，钩足与吊索提供缓慢位移，表达靠灯面符号及已学节奏，不能凭“器灵”控制整间屋。相容储灵件承担主体日常维持，照明另耗灯油；熄掉照明不等于主体死亡，卸下主体供给却可能使其失能。初始储备、工具、照料关系与续供来源须列入背景。

**产权与救治：** 本人存在、灯座产权、房屋归属和对外操持权限分开。修复感光片可恢复感知，换灯油不能重建已毁主体；转移要有接收结构与实际过程。参照[NE-09/12](../literature/fanren/GAP_EVIDENCE.md#ne-09)，银月特殊经历不普及；本族形成工艺及低能起点是原创提案。

<a id="realms"></a>
## 二、内修境界及其他道路

依据GW-02—04/07—10/16/17/19与NS-03/04/09。建议沿用熟悉的炼气、筑基、结丹、元婴、化神、炼虚、合体、大乘称谓，先定义一条**适合有相应承灵组织者的内修道路**。下面是本游戏对阶段的功能设计，不宣称还原原著每阶必要充分条件，也不强制所有族群按相同器官形态进阶。

每次转变都须有已学方法、合适身体、实际来源与维持条件；准备、形成、稳固分别承接。不把某称谓作为全部能力的授予开关，别人依所知判断境界也可以出错。结构与本领足以稳定长生时，允许长寿，不以境界表额外征收魂龄债或强制周期清场。

<a id="cn-r01"></a>

### CN-R01 · 未入道：日常本领已有，修行结构尚未形成

五类起点都可谋生、交往、学习和使用符合条件的普通工具。学习文字、听过法诀、天然感灵或使用外供器物，不等于已完成内修。首次主动引纳能否形成可用法力，须经CN-M01；没有共同经验条把搬货、交谈直接累计成炼气。参照[第7、67章](../literature/fanren/EVIDENCE.md#e-0067)，本条是共同起点的游戏定义。

<a id="cn-r02"></a>

### CN-R02 · 炼气：取得并学会使用自身炼化的力量

适配组织能感应、引入、炼化并保留可用力量，学会低负荷起止；形成后可分别学习火弹、御器等具体术法。此阶段的控制仍常需主动校正，移动或分心可能影响稳定。储备耗尽先使施用受限，知识保留；盲目继续引入可伤承接组织。参照[第7、67章](../literature/fanren/EVIDENCE.md#e-0007)，不移植原著层数或所有法术准入表。

<a id="cn-r03"></a>

### CN-R03 · 筑基：形成能稳定承接的内在循环

在身体适应、运转已熟与来源可控时，尝试把反复主动校正的部分固定为相互支持的承接结构。成功后日常姿态变化较易维持熟悉运转，腾出注意学习新操持；尚未稳固时仍需调养。稳基丹可辅助适配与形成，但不能代替未会操持，也不定为所有人唯一门票。参照[第215—216章](../literature/fanren/EVIDENCE.md#e-0216)，结构解释及丹药职能为游戏改写。

<a id="cn-r04"></a>

### CN-R04 · 结丹：形成更集中而可长期维持的力量核心

已有稳定循环后，按法门把部分储备与运转组织成可承受更高输出的核心；本路线可呈凝丹形态，其他身体须另作承托转译。凝成、未稳和能熟用分别处理，不因出现核心立即精通本命器物。核心可以支持更持续的炼制或作用，余量用尽仍需补给，核心受损则须修复结构。参照[第398章](../literature/fanren/EVIDENCE.md#e-0398)，不普及金丹颜色、辅助药物或韩立成丹经过。

<a id="cn-r05"></a>

### CN-R05 · 元婴：建立可承托自身部分活动的内在灵体

在精密承接核心与神魂组织实际形成后，训练内在灵体的感知、维持与相互接续。具备相应方法时才可离体、带出必要主体状态并维持原身体；内在形态不必复制人类婴儿。离体后的来源、防护和可回接结构都须安排，未准备者仍可被困或终结。参照[第488章](../literature/fanren/EVIDENCE.md#e-0488)及[第十一卷2189章](../literature/fanren/EVIDENCE.md#e-2189)，不把普通神念遥控当本人迁移；器物生命先天有主体也不因此直授元婴称号。

<a id="cn-r06"></a>

### CN-R06 · 化神：神魂组织与外界灵气形成稳定协同

训练从自身储备主导的施用，扩展到可辨认外界来源并协同调动；感知、筛选、控制和身体承接均要成长。可借环境承担部分持续负荷，贫灵、污染或封禁会改变能借多少，但自身已成结构不随地名清零。扩大探察不等于搜魂必成、无视屏蔽或得知所有人的真实想法。参照[第1257章](../literature/fanren/EVIDENCE.md#e-1257)，具体协同模型为游戏解释。

<a id="cn-r07"></a>

### CN-R07 · 炼虚：把内外供给与多处作用组织为可维持整体

本游戏拟将此阶段落实为内在组织可与更复杂的外部灵场循环接续，在移动、换来源或多处操持时保持已学关系。外界来源实际进入、转换和散失，不能凭境界无限取能；能接续多个对象也不等于有多个独立意识。五行整合可是一类稳态方案，专精道路须另有成立条件。参照[第1529章](../literature/fanren/EVIDENCE.md#e-1529)，不是小说已明言的统一结构或必修五行规则。

<a id="cn-r08"></a>

### CN-R08 · 合体：身体、灵体与外部运转能协调承受变化

形成更充分的身魂与力量协同，在已知负荷、运动和环境变化下维持精细作用，减少先前必须停身调整的部分。可承担更复杂工艺、护持或协作，但手段、练习和信息仍分别取得。全身协同损伤可能牵连多处，不能把同源伤势再次按境界跌落重复处罚；对同伴的协同也不授予所有权。参照[第1757章](../literature/fanren/EVIDENCE.md#e-1757)，阶段的具体判据是游戏选择。

<a id="cn-r09"></a>

### CN-R09 · 大乘：成熟重构自身并承担更大范围的持续作用

当身魂、来源接续与精密控制足以支撑重构，可尝试更成熟的形体/载体重整与大范围护持；实际要能保存本人可恢复主体状态，不能先毁净再凭外貌重生。高阶可主持环境工程、传授、研究或远行，也可长期安居。离体神游、跨界与空间干预仍各学其法，不赠无限分身、无限距离或无来源再生。参照[第十一卷2186、2189章](../literature/fanren/EVIDENCE.md#e-2186)，重构范围、稳定长生与社会位置分别判断。

<a id="cn-r10"></a>

### CN-R10 · 炼体道路：从已有身体训练到承灵重塑

参照[第9章](../literature/fanren/EVIDENCE.md#e-0009)和[第1196、1267章](../literature/fanren/EVIDENCE.md#e-1196)，先区分普通出力/技艺、相容外供下的组织适应、全身协同与真实可修复/重塑条件；本批用这些变化描述道路，不另套一个同倍率等级条。CN-M02先从负荷、动作与恢复入门；灵具提供外部作用，不能替人长出全部承灵组织。

没有常见灵根者可以依实际途径发展身体或借器物；是否最终延寿、生成新承接结构，要找到并学会相应方法。原著人物关于凡人上限与后天灵根机缘保留人物说明性质，本游戏不规定无根者永远不得长生，也不保证每个开局已有通往全部高阶的路线。

<a id="cn-r11"></a>

### CN-R11 · 植生与器物道路：按自己的载体建立对应变化

CN-L04从活髓、营养运输与灵能承接形成稳定组织，不复制人类经脉；CN-L05从主体供给、感知、控制接口与寄身结构分别学习改造，不把换昂贵灯座等同本人突破。两者可以形成承接核心与有条件脱离原载体的能力，认定阶段看实际形成的条件，名称可按传承另称并附已知对应。

照抄人族丹方、搬入灵池或更换工具都可能无效。血肉转植生、植生变器物、化形与主体迁移各是另有过程的改变，不能免费互换模板。参照[NE-09/12](../literature/fanren/GAP_EVIDENCE.md#ne-12)，具体道路及跨族对照由游戏原创，不声称小说已有完整对应表。

<a id="cn-r12"></a>

### CN-R12 · 外物精修与飞升：能力来源和地域事件分别承接

符师、炼器者、阵师和灵具使用者可以靠技艺、设施及外供改变生活；器物高阶不自动提高操持者境界。大规模协作或设施能提供部分强效条件，不能保证任何境界差都能用数量补齐。本人修行、已会工艺、设施规模与职位分别记录，允许低内修而高工艺，也允许高修为尚不懂炼丹。

飞升是有条件的跨界通行，不列成每条道路必刷的额外等级；本传终章只提供一次抵达事件，独立续作的后续阶梯不由此补入。准备要覆盖通路、防护、人和物的适应、随行者供养与落点认识；可以选择留下。参照[第1267章](../literature/fanren/EVIDENCE.md#e-1267)、[第十一卷2445—2446章](../literature/fanren/EVIDENCE.md#e-2446)，不移植韩立秘术、飞升劫参数或仙界后续制度。

<a id="methods"></a>
## 三、法门、术法与可研究部分

依据GW-04—06/11—13/23—26/29/30/36与NS-04/05/08。原著名称保留的是识别线索，下列作用定义均为本游戏版本。新拟名称只是内容候选；现有BM引热/辨热/推送/护持等批准继续有效，新方法不替换它们。

<a id="cn-m01"></a>

### CN-M01 · 养元引灵法：从辨认相容来源到稳定收纳

**条件与学习：** 先有能感应和承接所用灵气的组织、可理解的口诀/示范与低负荷来源。初学依次辨认所感、试引入、炼化和收归，教师可纠偏与断开外供；自学者须有可用说明和自己能感知的警兆。未能辨认来源时，不能用面板选项替代感应。

**所得与停止：** 初次形成只得到对应运转，不自动学会火弹。失稳时先减引入并收归已炼化部分，无法安全继续的实际残留须照料；耗力、刺痛和外供中断的可感表现分别反馈。研究可改变取样、引入与收归顺序或借用已会的稳定器物，但本人不会的内在操持须先学。参照[第7、67、235章](../literature/fanren/EVIDENCE.md#e-0235)，具体练习结构为游戏设计。

<a id="cn-m02"></a>

### CN-M02 · 石衣锻体法：外供与身体负荷共同训练

**条件与学习：** 名称原创。按本人骨、腱、鳞或相应承重组织选择姿态，先以可承受负荷练动作与恢复，再用适配外供辅助组织改变。普通食物提供生长材料，辅助药物依已识药性使用，不能用灵石直接补齐血肉或把疼痛当必然有效。

**所得与停止：** 练成的承受与动作只作用于实际训练部分；能搬重物不等于会精密御器。过载前可卸重、降供，已发生撕裂需CN-H02处理。陌生身体须重新选择接触与支撑，熟练者可研究更省力姿态/供给接续，不能跳过身体适应。参照[第9、1196章](../literature/fanren/EVIDENCE.md#e-0009)，不复制金刚诀层数、极限与普遍痛苦门槛。

<a id="cn-m03"></a>

### CN-M03 · 火弹术：成形、投出与余火分开

**条件与作用：** 学会将自身可用力量转为受控热作用，建立能承载并传出的火团；先练成形和停止，再练投出与有限引导。点燃普通燃料需实际可燃物和条件，离开供给后没有燃料的部分消退，已点燃的物件继续燃烧；能否在水中维持由已会结构决定，不设见水必熄或万物必燃。

**研究与停止：** 可试成形稳定、投出方向、释放方式以及自己已会的持续供给，改变后仍需实际成形与传递。尚在手边可收束所控供给，已经投出的作用不能按取消回到手中；掩体只按其实际耐受/遮挡保护。先观察热、光与目标变化，失败不免费透露全部抗性。参照[第67章](../literature/fanren/EVIDENCE.md#e-0067)，不普及其强描述、温度或威力。

<a id="cn-m04"></a>

### CN-M04 · 御风诀：对自身建立陆行辅助

**条件与作用：** 已有能在行动时维持的供给与相应控制，以灵能作用减轻或辅助身体行进；落脚、平衡和制动仍依自身动作。不同身体分别训练转向，不能由学会口诀直接得空中悬停、载人或穿墙。本方法只作用本人，帮助同伴要有另一种已定义手段。

**停止与反馈：** 可减供并回到原有行进，已经形成的速度不凭停止瞬间归零；失供后脚下地形与实际支撑决定后果。研究可围绕已会范围调整推助方向与步态配合，不能免费生成飞行器。参照[第74章](../literature/fanren/EVIDENCE.md#e-0074)，保留陆行与持续耗法力的区别，原著对体力的强描述不照搬为无限耐受。

<a id="cn-m05"></a>

### CN-M05 · 控物与御器：对象联系先于远处执行

**条件与作用：** 先能辨认并接触建立联系的对象，学会相应驱动；普通控物侧重位置/受力，法器还检查内部结构与权限，飞行载具另要实际承重和防护。先练低负荷起止和回收，再练移动与不同对象；仅看见宝物不解旧禁制，会举石头也不等于会驱全部飞剑。

**中断与研究：** 断联后，惯性、支撑和器内自稳分别承接；能安全落下的安排须事先具备，不统一瞬间入背包。可研究已会对象的轨迹、持位与供给接续，精细多物仍增加实际操持负担；换器物、修复和祭炼不是改名字。参照[第67、148、872章](../literature/fanren/EVIDENCE.md#e-0148)，不推广虚天鼎专属口诀或低阶器物规则到全部器物。

<a id="cn-m06"></a>

### CN-M06 · 敛神探察法：主动取样和收敛各有代价

**条件与作用：** 依已有神识组织训练向可到达部分取样，辨认可感的灵气变化、器物响应或异常干扰；一次取样保留来源、时间和判断。屏蔽、伪装与对抗可能限制所得，探不到不等于空无一物；对方也可能察觉探查。

**选择与收束：** 扩大范围、延长观察、提高辨别和维持隐蔽可能争用本领，先按实际条件选择。收敛减少自身暴露，同时失去对应预警，不免费两全。神识疲劳可休整，实际魂伤另治；本法不包含搜魂、读心、远程诊断全部器官或命牌定位。参照[第891、1098章](../literature/fanren/EVIDENCE.md#e-0891)及[第676章](../literature/fanren/EVIDENCE.md#e-0676)，不把对手猜测当真实功法。

<a id="cn-m07"></a>

### CN-M07 · 双锚护阵：有限场地的持续遮挡

**条件与布置：** 名称、结构原创。两处锚器固定遮挡区边界，一处供给件沿已接续通路维持对指定来向实物/对应灵力作用的偏转；支撑地基与适配纹路共同承载。须携器、固定、接续并检查方向，部署完成与启用分开；阵器可降低布置门槛，不能让使用者自动学会阵理。

**破坏与改变：** 锚器松脱先改变所依覆盖，供给断开使持续作用消退，已偏转物仍继续运动。开放缺口、改变朝向或改拦截对象需要对应可改结构，不能拿同一按钮同时禁空、遮识和困魂。可收束后拆迁，已损地基不自动恢复。参照[第226、271章](../literature/fanren/EVIDENCE.md#e-0226)，不冒称小说阵法的完整构造或万能防御。

<a id="cn-m08"></a>

### CN-M08 · 定形化形法：逐部分重塑并保持维持

**条件与作用：** 名称原创。先以可感知且能维持的小范围形体改变训练，身体材料、承灵路径、感官与支撑都要相容，再研究较大形体变化。伪装表面、临时变形和永久组织重塑各留对应记录，不因人形出现便改族属、语言或身份。

**退出与研究：** 临时变化结束时沿已学恢复过程重组；永久改变不靠取消直接撤销。若原材料另有寄存，要有真实承托与回接路径，不能把质量藏进未定义空间。器物/植生生命不能照抄血肉法，受损或材料不足可中止并修复已成部分。参照[NE-03](../literature/fanren/GAP_EVIDENCE.md#ne-03)，不采用全族同一化形阶级或每次化形必渡统一雷劫。

<a id="cn-m09"></a>

### CN-M09 · 炼血适形法：材料适配与稳定激发分别完成

**条件与作用：** 名称原创。取得来源可查的血脉材料后，先辨认可用部分与宿体相容性，以能隔离/观察的试制学习处理，再把目标结构或暂时作用接入本人已有承托。材料带来特定适配机会，不能以喝血获得对方完整记忆、文化与修为。

**风险与停止：** 未接入可停止处理并封存，已形成的依赖须逐项稳固、解除或修复；出现排斥先按真实身体变化救治，不另加“血脉冲突值”统一罚。可研究替代材料或跨族改法，一次成功只支持当次身体/工艺。参照[NE-05/06](../literature/fanren/GAP_EVIDENCE.md#ne-05)，不给韩立真血改法套全族通用成功率。

<a id="cn-m10"></a>

### CN-M10 · 同息合修法：协作工作与授权保持分明

**条件与作用：** 名称原创。参与者各自会对应运转，通过一条可控制的外部接续共同稳住供给，一方承担引入/平整，一方承担自身炼化，或按已学方式交换；各自必须具备实际可做部分。开始前说明投入、可接触对象、警兆与停止办法，关系身份不代替同意。

**停止与所得：** 可先减共同供给再各自收归，断联后处理本人的余能与已成结构；不会收束者不能以“取消合作”安全退出所有后果。协调熟练与各自身体成长分别积累，亲密、结婚或领灵契不自动加修为。强制夺取是另有作用和伤害的办法，不混称共同授权。参照[NE-08](../literature/fanren/GAP_EVIDENCE.md#ne-08)，特定体质赠予的条件不推广为所有合修。

<a id="health"></a>
## 四、占用、伤损与救治

依据GW-07/09/10/25/27/42与NS-05/09。以下为判断具体内容相容所需的动作与医疗关系，不是按键表、人体字段或全材料/医学仿真；非人身体使用对应组织解释。

| 具体活动 | 建立/维持实际占用 | 可以怎样分担 | 中断保留什么 |
|---|---|---|---|
| 引灵与突破 | 初学需稳定姿态、观察自身警兆与主动校正；突破另占新结构形成所需部分 | 护法警戒、设施平整外供；自稳后才能腾出已接替部分 | 已炼化储备、未完成组织、残余药力与损伤 |
| 火弹成形/投出 | 建立时需相应发力/操持与目标方向；持续引导另占本领 | 已学预制结构可承接特定维持，不替人决定所有新目标 | 在途作用、余热和点燃物，不因换操控消失 |
| 御风陆行 | 走跑姿态、落脚、平衡与维持供给 | 已成自稳减少熟悉校正，不能代替实际观察地形 | 当前速度、位置、失供后的支撑 |
| 控物/御器 | 对象联系、路径与精细调节；载人另占承重/防护 | 场地固定或器物自稳可接替已定义持位，同伴可分管另一对象 | 惯性、落点、器内余能与真实归属 |
| 神识探察 | 注意与可到达的感应路径，精细观察可能影响同时控制 | 他人报告可补信息，但仍需收到且保留来源 | 旧样本与认识，不自动刷新成当前真相 |
| 阵器/生产操作 | 身体可到达的器件、工具或炉位，现场调整占实际工作位置 | 独立帮工或可靠结构接手明确步骤，需要许可与工具 | 半成品、布局、热态、污染与已付材料 |
| 形体重塑/合修 | 相关身体结构、共同接续与各自操持 | 能力合适者提供外部稳定，不能凭同意替人完成全部内在工作 | 已改变部分、各自剩余结构与未收束联系 |

<a id="cn-h01"></a>

### CN-H01 · 供给耗尽、疲劳与透支分别诊察

先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。

救助者须有识别办法、实际到达并取得接触条件；无法判断时可采取已知低风险护持或求医，不能保证都有可负担解法。参照[第1098章](../literature/fanren/EVIDENCE.md#e-1098)和[NE-06](../literature/fanren/GAP_EVIDENCE.md#ne-06)，不照搬恢复时长或统一烧精血代价。

<a id="cn-h02"></a>

### CN-H02 · 肢体与承灵组织损伤：稳定、修复、适应

肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。

修复须真正形成相应组织与连接，功能恢复后仍可需重新适应，旧知识不自动消失。辅助药物按目标组织作用，灵具可代替一项行动功能，不必然治愈原伤。参照[第9章](../literature/fanren/EVIDENCE.md#e-0009)、GW-07/25与BM-04；具体鳃/活髓医学为游戏原创，不能泛化为原著治疗体系。

<a id="cn-h03"></a>

### CN-H03 · 神魂载体受损：保存可恢复主体状态

先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。

神魂干预需作用路径，不能借关心或心理支持直接补全结构。保住主体却未恢复行动也是真实结果；原主体已不可恢复时，另造相似者按新主体。参照[第566—567章](../literature/fanren/EVIDENCE.md#e-0566)及[第十一卷2312、2321章](../literature/fanren/EVIDENCE.md#e-2321)，阶段性恢复和稳固分别保留，不把半鬼/还魂个案变成全民复活。

<a id="cn-h04"></a>

### CN-H04 · 外来魔念与内在心境：先辨来源再处理

可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。

心境波动、修法改情感、记忆扰动与独立外魔分开，休整和心理支持可能帮助前者，不能凭安慰必然驱除后者。普通成功夺舍仍沿RC-14、局部控制沿MD-14/15、彻底死亡沿RC-17，本批不改。参照[NE-21/25](../literature/fanren/GAP_EVIDENCE.md#ne-25)及[第十一卷2183章](../literature/fanren/EVIDENCE.md#e-2183)，心劫不改写过去。

<a id="production"></a>
## 五、资源、工艺与设施

依据GW-01/12—14/21/27—29/39—41及NS-06。以下材料和工艺名称除原著通用称谓外均为原创候选；这是足以比较工序与依赖的内容设计，不是假称原著已有配方，也不提供实际药物配制说明。共同要求为真实物资、工具、操持、权利和工序结果，具体配比、量与耗时留后续。

<a id="cn-p01"></a>

### CN-P01 · 药园：青芽草的采种、养护与检验

拟青芽草为需含灵土水和适当光照的药材，根部可提供某种组织调养成分；成分形成、体积增长和种子成熟分别发生。取得种苗、检查来源与地力、安排水路和除病后才能持续生长，拔根采收会改变活株，留种须等真实成熟。表观长大不保证药性或繁殖能力齐全。

检验可辨某些成熟表现与已知杂质，不能凭年份标签知全部药性。普通农艺与灵能辅助各补其能补的条件，人工繁育真实成功后可扩大供给；土水需续供，不凭小瓶特例普遍瞬时催药。参照[第25—26、220章](../literature/fanren/EVIDENCE.md#e-0026)与[NE-01](../literature/fanren/GAP_EVIDENCE.md#ne-01)，本草名称和药用方向为原创。

<a id="cn-p02"></a>

### CN-P02 · 养脉散与稳基丹：日常调养和突破辅助分工

拟养脉散使用青芽草可用部分与相容基质，经过分拣、提取、去杂与适配检验，辅助受损承灵组织调养，不替人形成全部筑基结构。拟稳基丹在相应活性材料、可控炉具及已学火候下分批处理和成形，帮助特定养元路线重整承接；服后须实际运转吸收，残余药力另处理，不能连服自动保证突破。

草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。

<a id="cn-p03"></a>

### CN-P03 · 封术符与符宝：储存、激发和实际损耗

拟基础封术符以适配纤维载体、导引墨材和对应纹路，封存CN-M03的有限成形/释放安排。材料处理、成纹、输入力量与检验分开，字形相似不等于已形成作用；使用者须能识别方向、触发且承受实际接触，纸符不能无限保存无限力量。

符宝另从真实器物取得可转用作用，需制作者有相应方法并付出器物或所载威能的实际代价；本批只拟继承有限输出与操持安排，耗尽不能靠改名恢复。补给、载体修复和重新封入分别判断，不设全符类共同损耗率。参照[第138、164章](../literature/fanren/EVIDENCE.md#e-0164)与[NE-26](../literature/fanren/GAP_EVIDENCE.md#ne-26)，成纹和封术构造为原创，未完整还原原著符宝制作。

<a id="cn-p04"></a>

### CN-P04 · 导灵短剑与本命器物：器身、供给和联系分别养成

拟导灵短剑以实际剑胚承力、导灵嵌件引入相容力量、握持界面传递使用意图；外供灵具版本再加储灵件与限供结构，使用者不必先有完整内修，但须学会安全激发与停止。制胚、接合、成纹、装供给与检验依部件发生，能发光不证明刃体已足够承力。

本命版本还需本人长期祭炼形成真实接续，适配可能更好，也增加某些伤损牵连；具体牵连范围随构造，不统一器碎人亡。转用别人的器物要处理旧联系与新适配，不照搬固定折损率。参照[第148、392、504、872章](../literature/fanren/EVIDENCE.md#e-0504)及[第1267章](../literature/fanren/EVIDENCE.md#e-1267)，不把古宝/本命/灵具作全场绝对排名。

<a id="cn-p05"></a>

### CN-P05 · 阵器与搬运傀儡：固定控制和现场判断的区别

为CN-M07制作锚器、接续件与供给架，须选适配承力与导通材料，装配后检验方向、松脱和断供响应。另拟搬运傀儡以关节、抓持件、承重骨架、储灵件和可识别路径完成已定义搬运；须真实提供物资并具备可用装卸点，借用仓位另查权限，物体超出识别/承载就按条件受阻，不现场发明新工艺。

本参照傀儡没有自主主体，暂停、检修、拆解针对实际部件；加入器灵是新增主体与关系问题，不因放入魂石就默认完成。断联可沿预设已成立的限供/停机安排收束，余载仍须支撑；断供不能把重物安全传回仓库。参照[第226章](../literature/fanren/EVIDENCE.md#e-0226)、[NE-10/11](../literature/fanren/GAP_EVIDENCE.md#ne-10)，具体器件与搬运行为是游戏原创。

<a id="cn-p06"></a>

### CN-P06 · 洞府、虫室与协作工坊：一处住所的不同条件

候选洞府按实际需求设修行室、药园、虫室、工坊和接待处，不强制全部建齐。先查地权、灵气/水路、通风、可达与邻近影响，再按基础、隔离、供给和设施投入施工；室名不能自动生成湿度、药材、饲料或防护。

虫室需按已选虫种安排繁殖、食物和不中断过程，成熟、灵智和训练分别变化；同伴若有自主主体按关系协作。熟悉维护可沿真实库存和已批准权限持续，缺料可购、求助、减产或停用，不能越权换珍物；搬迁只带可拆部分，地脉/地权和他人选择不打包。参照[第1326章](../literature/fanren/EVIDENCE.md#e-1326)、[NE-01/02](../literature/fanren/GAP_EVIDENCE.md#ne-02)，设施布置与权限内容为游戏设计。

<a id="society"></a>
## 六、探索、交往与社会事务

依据GW-08/14/15/18/21/22/31—38与NS-01/06/07/08/10。以下是可在不同地域形成的内容类型，名称均为候选，不确定正式地图、固定剧情或玩家必经顺序。人物先有供养、认识、追求与安排，再回应玩家；本批不给人物写全人格参数或锁死反应。

<a id="cn-s01"></a>

### CN-S01 · 河谷联居：普通生活与多种身体的协作

拟由耕作者、运输者、诊疗者和修行者共同使用灌溉/防洪设施，泽鳍族可参与水下检修，木髓族可参与土水观察，但职业不由族属强定。每人有住所/日常供给、实际技能、正在进行的工作和具体牵挂，失修源于材料、人员或环境变化，不能为玩家进村固定触发灾难。

玩家可询问旧水路、检查现场、提出帮工/交易或不参与；能学会什么须有人会且愿教。共同出资只形成原约定的设施使用权，不自动买下全村，修好水路允许长期稳定受益。探索所得可以是可用通路、真实工艺或被纠正的误认，不必生成任务完成奖励。参照[NE-22/23](../literature/fanren/GAP_EVIDENCE.md#ne-22)，具体共同体及族际劳动分工为原创。

<a id="cn-s02"></a>

### CN-S02 · 渡市与同行：散修交换、证据和真实运输

拟渡市交易材料、成熟法门文本、代工与运输服务，货源来自实际生产/来货，摊位报价可因认识、库存与议价变化。人物可查看样品、请人检验、担保、赊借或拒绝，文本真伪与是否真的持有使用许可分开；买到传闻不能保证目的地仍开放。

同行以目的地、运力、照料、费用和可承受风险订计划，途中变化按原授权或重新商议，迟到消息不倒改原期限。离开市场不刷新库存，对方可能另做交易；诈骗后果依证人、证据、身份和当地执行能力，不全界同步标敌。参照[第128、130、131章](../literature/fanren/EVIDENCE.md#e-0130)，不照搬原摊位价格、固定大会周期或散修必抱团。

<a id="cn-s03"></a>

### CN-S03 · 山门传承团：授法、资源、职责与退出

拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。

成员可请求补篇、借室、申请材料、换职责或退出；答复看实际库存、所信、承诺与关系，既可能通融也可能拒绝。退出须交还借物、处理未完成事务与已有约束，已学知识不凭身份消失；若有真禁制须另有方法。参照[第134、144、217章](../literature/fanren/EVIDENCE.md#e-0144)，不把筑基丹分配争执或升仙令变成所有门派统一制度。

<a id="cn-s04"></a>

### CN-S04 · 异族同伴与灵兽合作：照料、训练和强制分开

拟同伴可共同采集、看护、研究、运输或守备，先看能沟通和真正会做什么。未具人物层自主的动物也有实际感知与学习，训练从它能理解的信号开始；有自主主体的兽类/器灵则可谈判、误解、拒绝或长期合作。共同相处与灵契记录不同事实，不用一条忠诚值替代全部关系。

捕捉、照料、伤害和解除约束各留下经历，成熟后需求或控制负担变化须重议安排。普通雇用不给读心/绝对服从；强制方法若真实成立按作用保留，解除不自动恢复信任。人物不因非人形而永远不可交涉，也不因已入队而变成玩家可随意分配的全部财产。参照[NE-02/09/12](../literature/fanren/GAP_EVIDENCE.md#ne-02)，不普及噬金虫成本或银月自由条件。

<a id="cn-s05"></a>

### CN-S05 · 高阶洞府与公共庇护：从个人成长到历史改变

拟高阶人物能提供某种真实守护、工艺或教学，换取场地、材料、清静或制度参与；其关切可为亲友、研究、安居或权力，不固定全部争天下。起始安排须交代资源由谁取得、传承怎样分布、谁实际执行及哪些历史矛盾仍存，不用“强者都不关心”补世界空白。

庇护者长期安居、退让、死亡或公开技艺都会改变供应与议价，但结果经真实消息、组织调整和财产权利形成；不保证某次闭关必改朝换代。成熟工艺降低稀缺后，允许供给改善、旧生意转型和玩家转向传授/创造/交往，不后台回收丰裕。参照[第641、673章](../literature/fanren/EVIDENCE.md#e-0673)，未来威慑年限仍是人物预测；本条不能证明长期经济稳定。

<a id="cn-s06"></a>

### CN-S06 · 禁地与跨界通路：认识、时机、约定和适应

拟一处旧阵通路有真实供给与封禁对象，开闭由相应条件变化，得知地点、找到入口、确认窗口、取得许可与真正通行分别成立。玩家可调查旧图、观察现场、请教、维修或暂缓，但无可行路径时允许受阻；禁御器不自动禁步行/神识/所有空间手段，各按具体作用检查。

联络须走实际渠道，命牌提供其能取得的状态而不补定位与死因。跨界先核本人、物资与同伴的适应和后勤，净化可真解决某类问题，地方任职安排只是一种制度。闭关/远行前可复用供养、留实际联络人并设已知关注，期限继续沿TC-01—05，失联不自动改期。参照[第271章](../literature/fanren/EVIDENCE.md#e-0271)、[NE-15—18/24](../literature/fanren/GAP_EVIDENCE.md#ne-16)，第十一卷命牌后续按NE-15单列，具体通路与制度为原创。

## 跨题联系与尚未采用的扩展

这些联系用于说明同一事实如何改变其他活动，不设固定主线、首版流程或保证成功的情境。普通短玩也可以只取得一项真实认识、完成一段工序或作出生活选择；不要求每次都经历全部系统。

| 已提出的具体内容 | 怎样改变别的活动 | 边界 |
|---|---|---|
| 泽鳍族的水中感知/呼吸 | 改变探察、工作位、救治、陆上接待与同行安排 | 职业不由族属决定；世界不会为它自动生成安全水路 |
| 木髓/灯芯生命的主体依托 | 改变修炼载体、材料适配、迁居与救护 | 修器物不包办魂伤，复制记录不延续本人 |
| 筑基/自稳与低负荷熟悉方法 | 减少熟悉运转的校正，可腾出操持学习别的方法 | 只接替已形成的部分，不能凭境界全工艺自动化 |
| 药园、丹药和法门学习 | 连续供给支持练习，调养和稳定辅助可减少真实缺口 | 材料丰富也不能代替不会的操持；草药年龄不包办药性 |
| 御器、阵器、傀儡与协作 | 改变运输、防护、工坊和高阶公共工程 | 本人境界、器物威能、控制负担及同伴同意分别保持 |
| 宗门、渡市与共同设施 | 提供资料、材料、教习、庇护与日常生计，形成真实义务 | 接受机会不固定人生道路；退出与取消关注不抹承诺 |
| 长寿、成熟生产与开放传承 | 可真正改善普通生活，让知识/制度与权力分布改变 | 不保证无限新瓶颈、必然均势或所有人永远有事做 |
| 禁地、跨界与有限消息 | 改变可达地域、物流、联络与约定能否履行 | TC已明，不因新内容重开F01；晚知不倒改世界历史 |

**可选扩展的本批建议：** 暂不把“死亡后换无关新人物继承进度”纳入默认人生，保留RC-17。多主体同时操作、记忆读取和共存寄宿可在具体方法需要时单独定义；本批没有给出可采用的完整新方法，不把列出名称当作已设计完成或已批准。这些扩展不阻塞本批普通生命与修行内容。

## 未决事项的实际推进与保留

| 原事项 | 本批推进到哪里 | 仍缺什么 |
|---|---|---|
| C01 起点与人物生活 | 五类具体身体/生命史，明确背景得失、生计、交流和维持；山乡/坊市等不同经历 | 完整族群/背景/特质库、全人生阶段范围与创建点数；具体NPC个体仍需创作 |
| C02 可改法门与学习 | 十种方法有条件、练习、作用、改动对象、停止/遗留；入门、工艺与研究取得知识分开 | 全法门库、具体教学内容的继续扩展与真实研究系统；不承诺任意自然语言造法 |
| C03 占用与恢复 | 动作占用/分担表及四类具体救治，覆盖不同生命的实际组织 | 全动作/伤损与医学内容、几何/时序/量、操作与救治体验 |
| C04 环境与探索 | 河谷/渡市/通路中的资源、生活、线索来源及可实际选择的事务 | 正式地图、地形/历史与地点、人物、资源的完整配置 |
| C05 社会/工艺/建设 | 六类工艺设施、具体交易/同行、宗门请求/职责/退出与协作关系 | 全配方/工序/建筑/政体内容、具体成本与实际可用的交互 |
| C06 跨人生/异种/高阶 | 五类生命和九个内修起点/阶段、三组道路承接，长期供养/庇护与跨界内容 | 各道路更完整的高阶具体法门、环境/生命史与联合时间尺度；飞升后完整世界未创作 |
| R01 长活动与关系 | 按身体供养、真实通信、共同安排与安全收束解释可组织的条件 | 具体耗时、寿命与联络的联合校准及实际错失压力验证 |
| R02 高阶、技术与选择 | 提出生产改善、开放知识和公共事务可改变生活/制度的具体联系 | 起始世界史和长期演化内容；经济、人口与自愿追求的实际证据 |
| R03 因果与制作负担 | 只深化影响选择/差异/持续后果的对象，保留熟悉安排与有限反馈 | 输入/界面、NPC算法、调度/近远精度、完整保存、制作成本与性能实证 |
| 原著证据缺口 | 按原证据边界使用，新增结构逐项归为游戏原创 | 器物成灵、传承/榜录完整机理、遗传/跨族、契约/特殊空间和全配方仍未核尽；第127章版本冲突不在此裁定 |

DESIGN-003/010、VALID-001、RESEARCH-001/002等旧状态保持；其中已停的纹路检视/纸面测试不恢复为当前前置。C项本轮是形成可审阅的具体内容提案，尚不登记全部关闭；R项是需要后续证据的风险，不能由文档数量或原型回归判为解决。游戏算法、引擎、性能与用户输入体验也不能从小说中直接推出答案。

## 整批审阅范围

请统一审阅43项CN提案：这些生命是否各自能生活，境界是否产生真实变化，法门/工艺的取得和使用是否有差别，生产与组织是否能相互支持，长期成长是否仍允许选择自己的生活。名称可以修改；若改的是条件或结果，应同时核对相连条款，不以换名隐藏机制变化。

本批未获批准前，M107的NS及已通过世界规则仍是现行正文，不将候选族群、境界表、配方和地方制度直接归入已采用名录。通过后按主题归并，并保留独有的原著参照与取舍；索引只导航、基线只登记范围，过程稿不长期复制维护。批准本批也不自动启动数值表、地图、实施计划或代码。
');
CREATE TABLE source_fragment(id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES source_document(id), heading TEXT NOT NULL, body TEXT NOT NULL, sha256 TEXT NOT NULL);
INSERT INTO "source_fragment" VALUES('CN-L01','m108','人族：山乡与坊市的两种背景','**身体与来历：** 血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。

**具体起点：** 山乡出身可学采药、辨路或耕作，选择与实际师长相符的一项熟悉技艺；坊市匠户出身可识别常用材料、保养工具并接触工艺用语。两者都可选择未测资质；前者不固定贫苦善良，后者不免费继承法门、店铺和人脉。家中物资须扣除已使用/共有部分，家人仍有自己的生活。

**限制与改变：** 会采药不等于会炼丹，会读账不等于懂符文。初次引灵按CN-M01学习；无适配条件时可学习CN-M02、工艺或灵具使用，能否入道看实际机会。参照[第7、127、128章](../literature/fanren/EVIDENCE.md#e-0127)，背景内容与取舍为游戏设计。','e757feb15e9b50c4262d6cb28aeb2b6cfa809533f7285db6074eb159ce08ef04');
INSERT INTO "source_fragment" VALUES('CN-L02','m108','青鳞蜥族：岩谷行走的血肉生命','**身体与生命史：** 卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。

**具体起点：** 可选择崖道巡护学徒或石料搬运背景，已有抓握攀附与当地路线经验；身体尺寸、爪形、工具把手和狭窄通路共同限制搬运。用已有发声和标记沟通，学习人类语言需要接触；鳞皮不自带御火、毒液或全身免疫。

**修行与关系：** 初期采用适配四肢/尾根的CN-M02或有对应承灵组织的CN-M01变体。化形可作为后天研究目标，不是获得人格或进入社会的前提。参照[NE-03](../literature/fanren/GAP_EVIDENCE.md#ne-03)与[NE-05](../literature/fanren/GAP_EVIDENCE.md#ne-05)的变化/适配问题；本族生理、孵育和文化均为原创。','16ab70f962ba657c5619c76e8c5b7ea1b11836621fa31d1355add0a876c4361f');
INSERT INTO "source_fragment" VALUES('CN-L03','m108','泽鳍族：有肢水栖生命','**身体与生命史：** 亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。

**具体起点：** 可有养殖、渡口水下检修或浅水采集经历，已学当地交流方式和基本工具使用。陆上学习、交易可经水槽接待处或真实通信安排；水栖不等于天生会控水、能承受任意水压或能在所有毒水生活。

**变化与救护：** 鳃部受堵先影响交换，及时清理和洁净水供养可能救治，不能仅加灵力恢复。练法须适配水中换气和动作；借陆行器物不自动长出肺。参照[NE-01/03/23](../literature/fanren/GAP_EVIDENCE.md#ne-01)的生命史、形体与共同社会方向，具体生理全部是游戏扩展。','b65dfef0e0e52b2d9ede19d9d4a67fd3f489ff4817ffb032f9b1258c10c13d80');
INSERT INTO "source_fragment" VALUES('CN-L04','m108','移根木髓族：能缓慢迁移的植生生命','**身体与形成：** 由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。

**具体起点：** 光照、土水与可吸收营养维持生长，主体依托活髓与相应有序结构，微振/接触和有限表面感光提供日常所得。缺光可先耗储备、减活动，不统一瞬间消亡。可有苗圃照料、土壤观察经历，沟通依学过的触振、符号或发声器，不自动读懂所有植物。

**改变与代价：** 换土、分离病组织与支架搬运都可有用，但伤及核心活髓不能靠补水保证复原；新建迁移器需要图样、装配与自身可学的操持。参照[NE-12](../literature/fanren/GAP_EVIDENCE.md#ne-12)只借非血肉主体方向；本族的繁育、感知与移动并非原著已证设定。','13787f72229a42237773e1a17860a8fb8e71dc7a975c4d51dfe22b6a8714cc34');
INSERT INTO "source_fragment" VALUES('CN-L05','m108','灯芯寄身族：器物承托的新生主体','**形成与身体：** 已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。

**具体起点：** 灯座的感光/触振部件提供有限认识，钩足与吊索提供缓慢位移，表达靠灯面符号及已学节奏，不能凭“器灵”控制整间屋。相容储灵件承担主体日常维持，照明另耗灯油；熄掉照明不等于主体死亡，卸下主体供给却可能使其失能。初始储备、工具、照料关系与续供来源须列入背景。

**产权与救治：** 本人存在、灯座产权、房屋归属和对外操持权限分开。修复感光片可恢复感知，换灯油不能重建已毁主体；转移要有接收结构与实际过程。参照[NE-09/12](../literature/fanren/GAP_EVIDENCE.md#ne-09)，银月特殊经历不普及；本族形成工艺及低能起点是原创提案。','40dbfe6433cd744c3b289ca2f65ece79827d30dc9f4c7757e148ef7d0201da1c');
INSERT INTO "source_fragment" VALUES('CN-R01','m108','未入道：日常本领已有，修行结构尚未形成','五类起点都可谋生、交往、学习和使用符合条件的普通工具。学习文字、听过法诀、天然感灵或使用外供器物，不等于已完成内修。首次主动引纳能否形成可用法力，须经CN-M01；没有共同经验条把搬货、交谈直接累计成炼气。参照[第7、67章](../literature/fanren/EVIDENCE.md#e-0067)，本条是共同起点的游戏定义。','6dcfe2c408358513ccf49bef7bb4bfa292e2873fe40a0574a08c3cb7f5bc8511');
INSERT INTO "source_fragment" VALUES('CN-R02','m108','炼气：取得并学会使用自身炼化的力量','适配组织能感应、引入、炼化并保留可用力量，学会低负荷起止；形成后可分别学习火弹、御器等具体术法。此阶段的控制仍常需主动校正，移动或分心可能影响稳定。储备耗尽先使施用受限，知识保留；盲目继续引入可伤承接组织。参照[第7、67章](../literature/fanren/EVIDENCE.md#e-0007)，不移植原著层数或所有法术准入表。','2acad28bd3c353f13641edd074b9ff38e26d9f934222cd7fc665a1a07fd8995a');
INSERT INTO "source_fragment" VALUES('CN-R03','m108','筑基：形成能稳定承接的内在循环','在身体适应、运转已熟与来源可控时，尝试把反复主动校正的部分固定为相互支持的承接结构。成功后日常姿态变化较易维持熟悉运转，腾出注意学习新操持；尚未稳固时仍需调养。稳基丹可辅助适配与形成，但不能代替未会操持，也不定为所有人唯一门票。参照[第215—216章](../literature/fanren/EVIDENCE.md#e-0216)，结构解释及丹药职能为游戏改写。','b11dbe6309493d135ca08d2ee98e5c892a6fea5b35b12e8bda5b596493f8f360');
INSERT INTO "source_fragment" VALUES('CN-R04','m108','结丹：形成更集中而可长期维持的力量核心','已有稳定循环后，按法门把部分储备与运转组织成可承受更高输出的核心；本路线可呈凝丹形态，其他身体须另作承托转译。凝成、未稳和能熟用分别处理，不因出现核心立即精通本命器物。核心可以支持更持续的炼制或作用，余量用尽仍需补给，核心受损则须修复结构。参照[第398章](../literature/fanren/EVIDENCE.md#e-0398)，不普及金丹颜色、辅助药物或韩立成丹经过。','6e39300e2be8a05c4166d5a0703154ef4595452194a5a036afc892aa525a4651');
INSERT INTO "source_fragment" VALUES('CN-R05','m108','元婴：建立可承托自身部分活动的内在灵体','在精密承接核心与神魂组织实际形成后，训练内在灵体的感知、维持与相互接续。具备相应方法时才可离体、带出必要主体状态并维持原身体；内在形态不必复制人类婴儿。离体后的来源、防护和可回接结构都须安排，未准备者仍可被困或终结。参照[第488章](../literature/fanren/EVIDENCE.md#e-0488)及[第十一卷2189章](../literature/fanren/EVIDENCE.md#e-2189)，不把普通神念遥控当本人迁移；器物生命先天有主体也不因此直授元婴称号。','422c94c1de76d9a26d8995cadafa404a75cb60fe23c2855cd4b41b0afdc1e66e');
INSERT INTO "source_fragment" VALUES('CN-R06','m108','化神：神魂组织与外界灵气形成稳定协同','训练从自身储备主导的施用，扩展到可辨认外界来源并协同调动；感知、筛选、控制和身体承接均要成长。可借环境承担部分持续负荷，贫灵、污染或封禁会改变能借多少，但自身已成结构不随地名清零。扩大探察不等于搜魂必成、无视屏蔽或得知所有人的真实想法。参照[第1257章](../literature/fanren/EVIDENCE.md#e-1257)，具体协同模型为游戏解释。','88795b8f18386c88abd98dad500d2a9d82b01a22d06793e55a2140811661eccd');
INSERT INTO "source_fragment" VALUES('CN-R07','m108','炼虚：把内外供给与多处作用组织为可维持整体','本游戏拟将此阶段落实为内在组织可与更复杂的外部灵场循环接续，在移动、换来源或多处操持时保持已学关系。外界来源实际进入、转换和散失，不能凭境界无限取能；能接续多个对象也不等于有多个独立意识。五行整合可是一类稳态方案，专精道路须另有成立条件。参照[第1529章](../literature/fanren/EVIDENCE.md#e-1529)，不是小说已明言的统一结构或必修五行规则。','9d66bfd759729ab6f1d2b534030ad56e92dd0449a4049801d8e26579da0852d4');
INSERT INTO "source_fragment" VALUES('CN-R08','m108','合体：身体、灵体与外部运转能协调承受变化','形成更充分的身魂与力量协同，在已知负荷、运动和环境变化下维持精细作用，减少先前必须停身调整的部分。可承担更复杂工艺、护持或协作，但手段、练习和信息仍分别取得。全身协同损伤可能牵连多处，不能把同源伤势再次按境界跌落重复处罚；对同伴的协同也不授予所有权。参照[第1757章](../literature/fanren/EVIDENCE.md#e-1757)，阶段的具体判据是游戏选择。','a0b984585db5034938a0319c4e47aa60be688ed7522849b91fcc1d52c40f8b7c');
INSERT INTO "source_fragment" VALUES('CN-R09','m108','大乘：成熟重构自身并承担更大范围的持续作用','当身魂、来源接续与精密控制足以支撑重构，可尝试更成熟的形体/载体重整与大范围护持；实际要能保存本人可恢复主体状态，不能先毁净再凭外貌重生。高阶可主持环境工程、传授、研究或远行，也可长期安居。离体神游、跨界与空间干预仍各学其法，不赠无限分身、无限距离或无来源再生。参照[第十一卷2186、2189章](../literature/fanren/EVIDENCE.md#e-2186)，重构范围、稳定长生与社会位置分别判断。','e3656187844068a891a959de400f8014e7bac33b7f100e792ed24d1aca16e6e9');
INSERT INTO "source_fragment" VALUES('CN-R10','m108','炼体道路：从已有身体训练到承灵重塑','参照[第9章](../literature/fanren/EVIDENCE.md#e-0009)和[第1196、1267章](../literature/fanren/EVIDENCE.md#e-1196)，先区分普通出力/技艺、相容外供下的组织适应、全身协同与真实可修复/重塑条件；本批用这些变化描述道路，不另套一个同倍率等级条。CN-M02先从负荷、动作与恢复入门；灵具提供外部作用，不能替人长出全部承灵组织。

没有常见灵根者可以依实际途径发展身体或借器物；是否最终延寿、生成新承接结构，要找到并学会相应方法。原著人物关于凡人上限与后天灵根机缘保留人物说明性质，本游戏不规定无根者永远不得长生，也不保证每个开局已有通往全部高阶的路线。','805c0185a1012401acffe70152830d49e48d09a33225eb1027e368bfd35abaed');
INSERT INTO "source_fragment" VALUES('CN-R11','m108','植生与器物道路：按自己的载体建立对应变化','CN-L04从活髓、营养运输与灵能承接形成稳定组织，不复制人类经脉；CN-L05从主体供给、感知、控制接口与寄身结构分别学习改造，不把换昂贵灯座等同本人突破。两者可以形成承接核心与有条件脱离原载体的能力，认定阶段看实际形成的条件，名称可按传承另称并附已知对应。

照抄人族丹方、搬入灵池或更换工具都可能无效。血肉转植生、植生变器物、化形与主体迁移各是另有过程的改变，不能免费互换模板。参照[NE-09/12](../literature/fanren/GAP_EVIDENCE.md#ne-12)，具体道路及跨族对照由游戏原创，不声称小说已有完整对应表。','e0fb70f2f4b9c5f364c41aa94befe8176dbfddbc8ea5b291b23dce38071db6ad');
INSERT INTO "source_fragment" VALUES('CN-R12','m108','外物精修与飞升：能力来源和地域事件分别承接','符师、炼器者、阵师和灵具使用者可以靠技艺、设施及外供改变生活；器物高阶不自动提高操持者境界。大规模协作或设施能提供部分强效条件，不能保证任何境界差都能用数量补齐。本人修行、已会工艺、设施规模与职位分别记录，允许低内修而高工艺，也允许高修为尚不懂炼丹。

飞升是有条件的跨界通行，不列成每条道路必刷的额外等级；本传终章只提供一次抵达事件，独立续作的后续阶梯不由此补入。准备要覆盖通路、防护、人和物的适应、随行者供养与落点认识；可以选择留下。参照[第1267章](../literature/fanren/EVIDENCE.md#e-1267)、[第十一卷2445—2446章](../literature/fanren/EVIDENCE.md#e-2446)，不移植韩立秘术、飞升劫参数或仙界后续制度。','b878c33896a40b0ae6c9d3cd88f80ec8115d14d301906a24451d89d5f9ac5649');
INSERT INTO "source_fragment" VALUES('CN-M01','m108','养元引灵法：从辨认相容来源到稳定收纳','**条件与学习：** 先有能感应和承接所用灵气的组织、可理解的口诀/示范与低负荷来源。初学依次辨认所感、试引入、炼化和收归，教师可纠偏与断开外供；自学者须有可用说明和自己能感知的警兆。未能辨认来源时，不能用面板选项替代感应。

**所得与停止：** 初次形成只得到对应运转，不自动学会火弹。失稳时先减引入并收归已炼化部分，无法安全继续的实际残留须照料；耗力、刺痛和外供中断的可感表现分别反馈。研究可改变取样、引入与收归顺序或借用已会的稳定器物，但本人不会的内在操持须先学。参照[第7、67、235章](../literature/fanren/EVIDENCE.md#e-0235)，具体练习结构为游戏设计。','f8b97496d90e6f819c315cf005fa8b561376c612db0d7e3582dc4e938b3255fa');
INSERT INTO "source_fragment" VALUES('CN-M02','m108','石衣锻体法：外供与身体负荷共同训练','**条件与学习：** 名称原创。按本人骨、腱、鳞或相应承重组织选择姿态，先以可承受负荷练动作与恢复，再用适配外供辅助组织改变。普通食物提供生长材料，辅助药物依已识药性使用，不能用灵石直接补齐血肉或把疼痛当必然有效。

**所得与停止：** 练成的承受与动作只作用于实际训练部分；能搬重物不等于会精密御器。过载前可卸重、降供，已发生撕裂需CN-H02处理。陌生身体须重新选择接触与支撑，熟练者可研究更省力姿态/供给接续，不能跳过身体适应。参照[第9、1196章](../literature/fanren/EVIDENCE.md#e-0009)，不复制金刚诀层数、极限与普遍痛苦门槛。','77a92231ec9577fb40170f82a4ae90a3916f6e3b4cfa50c93e263003134dc20c');
INSERT INTO "source_fragment" VALUES('CN-M03','m108','火弹术：成形、投出与余火分开','**条件与作用：** 学会将自身可用力量转为受控热作用，建立能承载并传出的火团；先练成形和停止，再练投出与有限引导。点燃普通燃料需实际可燃物和条件，离开供给后没有燃料的部分消退，已点燃的物件继续燃烧；能否在水中维持由已会结构决定，不设见水必熄或万物必燃。

**研究与停止：** 可试成形稳定、投出方向、释放方式以及自己已会的持续供给，改变后仍需实际成形与传递。尚在手边可收束所控供给，已经投出的作用不能按取消回到手中；掩体只按其实际耐受/遮挡保护。先观察热、光与目标变化，失败不免费透露全部抗性。参照[第67章](../literature/fanren/EVIDENCE.md#e-0067)，不普及其强描述、温度或威力。','fb6399c9679c408c8d52b8e9e1f0d4b6baa98ae7239ea7749571cf8676eb34a5');
INSERT INTO "source_fragment" VALUES('CN-M04','m108','御风诀：对自身建立陆行辅助','**条件与作用：** 已有能在行动时维持的供给与相应控制，以灵能作用减轻或辅助身体行进；落脚、平衡和制动仍依自身动作。不同身体分别训练转向，不能由学会口诀直接得空中悬停、载人或穿墙。本方法只作用本人，帮助同伴要有另一种已定义手段。

**停止与反馈：** 可减供并回到原有行进，已经形成的速度不凭停止瞬间归零；失供后脚下地形与实际支撑决定后果。研究可围绕已会范围调整推助方向与步态配合，不能免费生成飞行器。参照[第74章](../literature/fanren/EVIDENCE.md#e-0074)，保留陆行与持续耗法力的区别，原著对体力的强描述不照搬为无限耐受。','85b3e602bd97e46fc295fb99c12f83e4de046eb0d248817cef5730297d5ce2b4');
INSERT INTO "source_fragment" VALUES('CN-M05','m108','控物与御器：对象联系先于远处执行','**条件与作用：** 先能辨认并接触建立联系的对象，学会相应驱动；普通控物侧重位置/受力，法器还检查内部结构与权限，飞行载具另要实际承重和防护。先练低负荷起止和回收，再练移动与不同对象；仅看见宝物不解旧禁制，会举石头也不等于会驱全部飞剑。

**中断与研究：** 断联后，惯性、支撑和器内自稳分别承接；能安全落下的安排须事先具备，不统一瞬间入背包。可研究已会对象的轨迹、持位与供给接续，精细多物仍增加实际操持负担；换器物、修复和祭炼不是改名字。参照[第67、148、872章](../literature/fanren/EVIDENCE.md#e-0148)，不推广虚天鼎专属口诀或低阶器物规则到全部器物。','45ac1c6cf18a036c00f7101b946323dcb2f5b6ea6f5077a1a7cf1057ac6c72a9');
INSERT INTO "source_fragment" VALUES('CN-M06','m108','敛神探察法：主动取样和收敛各有代价','**条件与作用：** 依已有神识组织训练向可到达部分取样，辨认可感的灵气变化、器物响应或异常干扰；一次取样保留来源、时间和判断。屏蔽、伪装与对抗可能限制所得，探不到不等于空无一物；对方也可能察觉探查。

**选择与收束：** 扩大范围、延长观察、提高辨别和维持隐蔽可能争用本领，先按实际条件选择。收敛减少自身暴露，同时失去对应预警，不免费两全。神识疲劳可休整，实际魂伤另治；本法不包含搜魂、读心、远程诊断全部器官或命牌定位。参照[第891、1098章](../literature/fanren/EVIDENCE.md#e-0891)及[第676章](../literature/fanren/EVIDENCE.md#e-0676)，不把对手猜测当真实功法。','842f116b876718822b99f450e9c8a7b5255cc93963f42347a5b130be6b7f180c');
INSERT INTO "source_fragment" VALUES('CN-M07','m108','双锚护阵：有限场地的持续遮挡','**条件与布置：** 名称、结构原创。两处锚器固定遮挡区边界，一处供给件沿已接续通路维持对指定来向实物/对应灵力作用的偏转；支撑地基与适配纹路共同承载。须携器、固定、接续并检查方向，部署完成与启用分开；阵器可降低布置门槛，不能让使用者自动学会阵理。

**破坏与改变：** 锚器松脱先改变所依覆盖，供给断开使持续作用消退，已偏转物仍继续运动。开放缺口、改变朝向或改拦截对象需要对应可改结构，不能拿同一按钮同时禁空、遮识和困魂。可收束后拆迁，已损地基不自动恢复。参照[第226、271章](../literature/fanren/EVIDENCE.md#e-0226)，不冒称小说阵法的完整构造或万能防御。','04068ba853f71c12b7d439b1207b4dbc53233c12d95066ec242ecee143fcd1f2');
INSERT INTO "source_fragment" VALUES('CN-M08','m108','定形化形法：逐部分重塑并保持维持','**条件与作用：** 名称原创。先以可感知且能维持的小范围形体改变训练，身体材料、承灵路径、感官与支撑都要相容，再研究较大形体变化。伪装表面、临时变形和永久组织重塑各留对应记录，不因人形出现便改族属、语言或身份。

**退出与研究：** 临时变化结束时沿已学恢复过程重组；永久改变不靠取消直接撤销。若原材料另有寄存，要有真实承托与回接路径，不能把质量藏进未定义空间。器物/植生生命不能照抄血肉法，受损或材料不足可中止并修复已成部分。参照[NE-03](../literature/fanren/GAP_EVIDENCE.md#ne-03)，不采用全族同一化形阶级或每次化形必渡统一雷劫。','1fe8369577a8919a8e9eb9997b3043a30c73f336a2f22ace298ddb67a0bab96c');
INSERT INTO "source_fragment" VALUES('CN-M09','m108','炼血适形法：材料适配与稳定激发分别完成','**条件与作用：** 名称原创。取得来源可查的血脉材料后，先辨认可用部分与宿体相容性，以能隔离/观察的试制学习处理，再把目标结构或暂时作用接入本人已有承托。材料带来特定适配机会，不能以喝血获得对方完整记忆、文化与修为。

**风险与停止：** 未接入可停止处理并封存，已形成的依赖须逐项稳固、解除或修复；出现排斥先按真实身体变化救治，不另加“血脉冲突值”统一罚。可研究替代材料或跨族改法，一次成功只支持当次身体/工艺。参照[NE-05/06](../literature/fanren/GAP_EVIDENCE.md#ne-05)，不给韩立真血改法套全族通用成功率。','e0a222bd434b48b3920e1e4d1c862b654437b7bd6e8e723124990aaefb3bd12f');
INSERT INTO "source_fragment" VALUES('CN-M10','m108','同息合修法：协作工作与授权保持分明','**条件与作用：** 名称原创。参与者各自会对应运转，通过一条可控制的外部接续共同稳住供给，一方承担引入/平整，一方承担自身炼化，或按已学方式交换；各自必须具备实际可做部分。开始前说明投入、可接触对象、警兆与停止办法，关系身份不代替同意。

**停止与所得：** 可先减共同供给再各自收归，断联后处理本人的余能与已成结构；不会收束者不能以“取消合作”安全退出所有后果。协调熟练与各自身体成长分别积累，亲密、结婚或领灵契不自动加修为。强制夺取是另有作用和伤害的办法，不混称共同授权。参照[NE-08](../literature/fanren/GAP_EVIDENCE.md#ne-08)，特定体质赠予的条件不推广为所有合修。','599d332301f59ac16c35e881b5f28153f119709b32544d13865f69d508a5fa43');
INSERT INTO "source_fragment" VALUES('CN-H01','m108','供给耗尽、疲劳与透支分别诊察','先分眼下储备不足、身体疲劳、神识疲劳和实际本源/结构损耗。已知耗空可补适配来源，疲劳可休整与减少占用；精血损耗要有营养、形成过程及必要治疗，补灵不包办。玩家先得到本人能感到的虚弱、迟滞或施用受阻，不免费获得内部完整诊断。

救助者须有识别办法、实际到达并取得接触条件；无法判断时可采取已知低风险护持或求医，不能保证都有可负担解法。参照[第1098章](../literature/fanren/EVIDENCE.md#e-1098)和[NE-06](../literature/fanren/GAP_EVIDENCE.md#ne-06)，不照搬恢复时长或统一烧精血代价。','2f975ca480479da1ef2c0531ab44d4d1133bef0a140a2c1c27f3569875b3a786');
INSERT INTO "source_fragment" VALUES('CN-H02','m108','肢体与承灵组织损伤：稳定、修复、适应','肢体撕裂先卸除受伤负荷、止血/固定并提供相容照料；鳃堵先恢复洁净交换，活髓病损先隔离可分部分。承灵组织受损则减少经过该处的运转，检查残留与可修复结构，必要时另建替代通路。能够继续呼吸、维持主体和能否施法分别判断。

修复须真正形成相应组织与连接，功能恢复后仍可需重新适应，旧知识不自动消失。辅助药物按目标组织作用，灵具可代替一项行动功能，不必然治愈原伤。参照[第9章](../literature/fanren/EVIDENCE.md#e-0009)、GW-07/25与BM-04；具体鳃/活髓医学为游戏原创，不能泛化为原著治疗体系。','ddb47ee71e2fc060b227ce6df6fe05d1bfb3430518d68be27e36b1ae80e0ef6d');
INSERT INTO "source_fragment" VALUES('CN-H03','m108','神魂载体受损：保存可恢复主体状态','先确认主体依托、供给中断还是承托组织实际受损；保护尚可恢复部分、隔绝进一步侵扰、稳定供养，再由会相应方法者接续和修复。器物生命的感光片坏、供给件断和核心主体损毁是三种伤，修灯油不通治。确有接收载体才可转移，搬一本履历不是救回本人。

神魂干预需作用路径，不能借关心或心理支持直接补全结构。保住主体却未恢复行动也是真实结果；原主体已不可恢复时，另造相似者按新主体。参照[第566—567章](../literature/fanren/EVIDENCE.md#e-0566)及[第十一卷2312、2321章](../literature/fanren/EVIDENCE.md#e-2321)，阶段性恢复和稳固分别保留，不把半鬼/还魂个案变成全民复活。','2d4c43ed0ca7a60756efe1bdd4eda9f3b8d358a62eaf6f2d487555059f8724e9');
INSERT INTO "source_fragment" VALUES('CN-H04','m108','外来魔念与内在心境：先辨来源再处理','可观察侵扰表现、检查接触与联系，具备隔离或反制方法者才作用于真正侵入部分。本人还能行动时可抗拒、断开某处联系或求助；失去局部控制时按双方现存主体与通路继续，不以一次恐惧判定全身成功夺舍。消灭本地侵入部分不隔空终结远方本体。

心境波动、修法改情感、记忆扰动与独立外魔分开，休整和心理支持可能帮助前者，不能凭安慰必然驱除后者。普通成功夺舍仍沿RC-14、局部控制沿MD-14/15、彻底死亡沿RC-17，本批不改。参照[NE-21/25](../literature/fanren/GAP_EVIDENCE.md#ne-25)及[第十一卷2183章](../literature/fanren/EVIDENCE.md#e-2183)，心劫不改写过去。','67e0ab0bca76c2331d5c52e243db1331598a51d64052af491456a6ec869b82d5');
INSERT INTO "source_fragment" VALUES('CN-P01','m108','药园：青芽草的采种、养护与检验','拟青芽草为需含灵土水和适当光照的药材，根部可提供某种组织调养成分；成分形成、体积增长和种子成熟分别发生。取得种苗、检查来源与地力、安排水路和除病后才能持续生长，拔根采收会改变活株，留种须等真实成熟。表观长大不保证药性或繁殖能力齐全。

检验可辨某些成熟表现与已知杂质，不能凭年份标签知全部药性。普通农艺与灵能辅助各补其能补的条件，人工繁育真实成功后可扩大供给；土水需续供，不凭小瓶特例普遍瞬时催药。参照[第25—26、220章](../literature/fanren/EVIDENCE.md#e-0026)与[NE-01](../literature/fanren/GAP_EVIDENCE.md#ne-01)，本草名称和药用方向为原创。','89e5eb9388041dbd3c4ec44d6498ed2031d064ac307fc85bb37dbb9914b1c67f');
INSERT INTO "source_fragment" VALUES('CN-P02','m108','养脉散与稳基丹：日常调养和突破辅助分工','拟养脉散使用青芽草可用部分与相容基质，经过分拣、提取、去杂与适配检验，辅助受损承灵组织调养，不替人形成全部筑基结构。拟稳基丹在相应活性材料、可控炉具及已学火候下分批处理和成形，帮助特定养元路线重整承接；服后须实际运转吸收，残余药力另处理，不能连服自动保证突破。

草本路线与含灵兽材料路线可分别开发，必须补足所需作用、去除有害成分并检验宿体，不按“同名丹”认定完全等效。失败留下实际废液、半成物或可回收材料；陌生身体先查适配。参照[第215—216、235章](../literature/fanren/EVIDENCE.md#e-0235)和[NE-04](../literature/fanren/GAP_EVIDENCE.md#ne-04)，两种新药与所定作用为游戏设计，原著筑基丹的全部效用不照搬。','0881a57c56d1e3e4602da7b69734e36ae2efc2e5092074e07886230e7ef12062');
INSERT INTO "source_fragment" VALUES('CN-P03','m108','封术符与符宝：储存、激发和实际损耗','拟基础封术符以适配纤维载体、导引墨材和对应纹路，封存CN-M03的有限成形/释放安排。材料处理、成纹、输入力量与检验分开，字形相似不等于已形成作用；使用者须能识别方向、触发且承受实际接触，纸符不能无限保存无限力量。

符宝另从真实器物取得可转用作用，需制作者有相应方法并付出器物或所载威能的实际代价；本批只拟继承有限输出与操持安排，耗尽不能靠改名恢复。补给、载体修复和重新封入分别判断，不设全符类共同损耗率。参照[第138、164章](../literature/fanren/EVIDENCE.md#e-0164)与[NE-26](../literature/fanren/GAP_EVIDENCE.md#ne-26)，成纹和封术构造为原创，未完整还原原著符宝制作。','0d5000516e945fd38a0bfcc4158a6083c9c16b0d4f5576a7432085e4d7e2560e');
INSERT INTO "source_fragment" VALUES('CN-P04','m108','导灵短剑与本命器物：器身、供给和联系分别养成','拟导灵短剑以实际剑胚承力、导灵嵌件引入相容力量、握持界面传递使用意图；外供灵具版本再加储灵件与限供结构，使用者不必先有完整内修，但须学会安全激发与停止。制胚、接合、成纹、装供给与检验依部件发生，能发光不证明刃体已足够承力。

本命版本还需本人长期祭炼形成真实接续，适配可能更好，也增加某些伤损牵连；具体牵连范围随构造，不统一器碎人亡。转用别人的器物要处理旧联系与新适配，不照搬固定折损率。参照[第148、392、504、872章](../literature/fanren/EVIDENCE.md#e-0504)及[第1267章](../literature/fanren/EVIDENCE.md#e-1267)，不把古宝/本命/灵具作全场绝对排名。','50388f07a948f1ac302e79a0aef2bd2c1d25da5452acd4db79c96d8f84471db3');
INSERT INTO "source_fragment" VALUES('CN-P05','m108','阵器与搬运傀儡：固定控制和现场判断的区别','为CN-M07制作锚器、接续件与供给架，须选适配承力与导通材料，装配后检验方向、松脱和断供响应。另拟搬运傀儡以关节、抓持件、承重骨架、储灵件和可识别路径完成已定义搬运；须真实提供物资并具备可用装卸点，借用仓位另查权限，物体超出识别/承载就按条件受阻，不现场发明新工艺。

本参照傀儡没有自主主体，暂停、检修、拆解针对实际部件；加入器灵是新增主体与关系问题，不因放入魂石就默认完成。断联可沿预设已成立的限供/停机安排收束，余载仍须支撑；断供不能把重物安全传回仓库。参照[第226章](../literature/fanren/EVIDENCE.md#e-0226)、[NE-10/11](../literature/fanren/GAP_EVIDENCE.md#ne-10)，具体器件与搬运行为是游戏原创。','0b4521a0c64b7f0918efa5aadae6eff2c0dc812f0a8b751a0b1126458c0c9185');
INSERT INTO "source_fragment" VALUES('CN-P06','m108','洞府、虫室与协作工坊：一处住所的不同条件','候选洞府按实际需求设修行室、药园、虫室、工坊和接待处，不强制全部建齐。先查地权、灵气/水路、通风、可达与邻近影响，再按基础、隔离、供给和设施投入施工；室名不能自动生成湿度、药材、饲料或防护。

虫室需按已选虫种安排繁殖、食物和不中断过程，成熟、灵智和训练分别变化；同伴若有自主主体按关系协作。熟悉维护可沿真实库存和已批准权限持续，缺料可购、求助、减产或停用，不能越权换珍物；搬迁只带可拆部分，地脉/地权和他人选择不打包。参照[第1326章](../literature/fanren/EVIDENCE.md#e-1326)、[NE-01/02](../literature/fanren/GAP_EVIDENCE.md#ne-02)，设施布置与权限内容为游戏设计。','419510568c38c29f322d09c2137ec798ac156815ce934ad058e272e123b45b5f');
INSERT INTO "source_fragment" VALUES('CN-S01','m108','河谷联居：普通生活与多种身体的协作','拟由耕作者、运输者、诊疗者和修行者共同使用灌溉/防洪设施，泽鳍族可参与水下检修，木髓族可参与土水观察，但职业不由族属强定。每人有住所/日常供给、实际技能、正在进行的工作和具体牵挂，失修源于材料、人员或环境变化，不能为玩家进村固定触发灾难。

玩家可询问旧水路、检查现场、提出帮工/交易或不参与；能学会什么须有人会且愿教。共同出资只形成原约定的设施使用权，不自动买下全村，修好水路允许长期稳定受益。探索所得可以是可用通路、真实工艺或被纠正的误认，不必生成任务完成奖励。参照[NE-22/23](../literature/fanren/GAP_EVIDENCE.md#ne-22)，具体共同体及族际劳动分工为原创。','3d1067fb048eb78d510dbf91b11c40a5884fa8893cc52b20c6d72e9c1b82d5c7');
INSERT INTO "source_fragment" VALUES('CN-S02','m108','渡市与同行：散修交换、证据和真实运输','拟渡市交易材料、成熟法门文本、代工与运输服务，货源来自实际生产/来货，摊位报价可因认识、库存与议价变化。人物可查看样品、请人检验、担保、赊借或拒绝，文本真伪与是否真的持有使用许可分开；买到传闻不能保证目的地仍开放。

同行以目的地、运力、照料、费用和可承受风险订计划，途中变化按原授权或重新商议，迟到消息不倒改原期限。离开市场不刷新库存，对方可能另做交易；诈骗后果依证人、证据、身份和当地执行能力，不全界同步标敌。参照[第128、130、131章](../literature/fanren/EVIDENCE.md#e-0130)，不照搬原摊位价格、固定大会周期或散修必抱团。','92aaaf82bdda48537197081e2da1d69058529d6b8cd07ad4136b4729cda05c28');
INSERT INTO "source_fragment" VALUES('CN-S03','m108','山门传承团：授法、资源、职责与退出','拟以保管法门、维护修行场地和培养成员为共同事务的宗门。招收可经公开考察、推荐或技艺交换，考察所需身体/经历与愿担职责，而非凡事只测灵根；录取与授哪部分法门分别决定。内外成员、师徒、工坊职位与长老议事权各有制度，修为提高可改变议价，不能无程序自动领取所有职权。

成员可请求补篇、借室、申请材料、换职责或退出；答复看实际库存、所信、承诺与关系，既可能通融也可能拒绝。退出须交还借物、处理未完成事务与已有约束，已学知识不凭身份消失；若有真禁制须另有方法。参照[第134、144、217章](../literature/fanren/EVIDENCE.md#e-0144)，不把筑基丹分配争执或升仙令变成所有门派统一制度。','97ab5520d36e3a2b5f2809703563278585266fc7a81b933e439e9f77e5dff815');
INSERT INTO "source_fragment" VALUES('CN-S04','m108','异族同伴与灵兽合作：照料、训练和强制分开','拟同伴可共同采集、看护、研究、运输或守备，先看能沟通和真正会做什么。未具人物层自主的动物也有实际感知与学习，训练从它能理解的信号开始；有自主主体的兽类/器灵则可谈判、误解、拒绝或长期合作。共同相处与灵契记录不同事实，不用一条忠诚值替代全部关系。

捕捉、照料、伤害和解除约束各留下经历，成熟后需求或控制负担变化须重议安排。普通雇用不给读心/绝对服从；强制方法若真实成立按作用保留，解除不自动恢复信任。人物不因非人形而永远不可交涉，也不因已入队而变成玩家可随意分配的全部财产。参照[NE-02/09/12](../literature/fanren/GAP_EVIDENCE.md#ne-02)，不普及噬金虫成本或银月自由条件。','fe90b86f0b95d75e53f71e37ebd6f580a2bf15ac3dca7c8f3f56a5dbe84c1f81');
INSERT INTO "source_fragment" VALUES('CN-S05','m108','高阶洞府与公共庇护：从个人成长到历史改变','拟高阶人物能提供某种真实守护、工艺或教学，换取场地、材料、清静或制度参与；其关切可为亲友、研究、安居或权力，不固定全部争天下。起始安排须交代资源由谁取得、传承怎样分布、谁实际执行及哪些历史矛盾仍存，不用“强者都不关心”补世界空白。

庇护者长期安居、退让、死亡或公开技艺都会改变供应与议价，但结果经真实消息、组织调整和财产权利形成；不保证某次闭关必改朝换代。成熟工艺降低稀缺后，允许供给改善、旧生意转型和玩家转向传授/创造/交往，不后台回收丰裕。参照[第641、673章](../literature/fanren/EVIDENCE.md#e-0673)，未来威慑年限仍是人物预测；本条不能证明长期经济稳定。','b3b62fed9af83ec363d416fce2d0ab73cb83713487eaf14fe7e09160316ecf03');
INSERT INTO "source_fragment" VALUES('CN-S06','m108','禁地与跨界通路：认识、时机、约定和适应','拟一处旧阵通路有真实供给与封禁对象，开闭由相应条件变化，得知地点、找到入口、确认窗口、取得许可与真正通行分别成立。玩家可调查旧图、观察现场、请教、维修或暂缓，但无可行路径时允许受阻；禁御器不自动禁步行/神识/所有空间手段，各按具体作用检查。

联络须走实际渠道，命牌提供其能取得的状态而不补定位与死因。跨界先核本人、物资与同伴的适应和后勤，净化可真解决某类问题，地方任职安排只是一种制度。闭关/远行前可复用供养、留实际联络人并设已知关注，期限继续沿TC-01—05，失联不自动改期。参照[第271章](../literature/fanren/EVIDENCE.md#e-0271)、[NE-15—18/24](../literature/fanren/GAP_EVIDENCE.md#ne-16)，第十一卷命牌后续按NE-15单列，具体通路与制度为原创。','80b768fed87f3c2dc759fd5855f26d09d584fdd582f0b767c5c26583cb0ce5cc');
INSERT INTO "source_fragment" VALUES('AUX-CREATION','m108','AUX-CREATION','以下配套选择同属本批待审内容。沿CC-01/RC-02的分类预算与真实时间约束，先说明得到/失去什么，再决定成本；不在本批填点数。族群固有身体条件已纳入对应起点，不能又作为个人短板重复换取优势。人格/习惯只描述倾向，玩家仍可自主选择。

| 内容候选 | 实际条件与取得的价值 | 限制、来源与以后怎样改变 |
|---|---|---|
| 草木性来源较易感应 | 对本地一类植物相关灵气变化较容易察觉，适合先学习相容引纳 | 不提高全部灵根/悟性；承接与控制另有条件，换地域可缺对应来源 |
| 岩性承接组织较稳 | 在相容方法下较容易承受持续负荷，有利于对应身体训练 | 不自动有大储备/精细操持；跨源修炼仍需适配，不给全系减伤 |
| 常见检测低显应 | 只确认该检测下反应微弱，初始不能宣称已具常规内修条件 | 自愿选这种限制须公开已知取舍；没有保底隐藏神体，其他道路要实际找方法 |
| 学过药材分拣或器具保养 | 经历中有材料、工具和教习，起点能熟练做相应普通工作 | 占真实学习时间，不连带精通炼丹/阵法；可再进修，也可能判断陌生物错误 |
| 承担共有工坊值守 | 以明确时段的实际工作换取住所/工具使用，增加熟人和学习接触 | 工具属共有，出行须交接或承担真实后果；既非免费资产，也不强制本人终身留下 |
| 曾有踝部旧伤 | 对某些落脚/攀附有实际限制，能通过姿态、装备或照料改变部分困难 | 不能再按同源“不擅跑/易失衡”重复返利，不保证伤永不治愈以维持预算平衡 |
| 熟悉后偏向先核对步骤 | NPC更可能使用已熟清单和求证，来源于具体习惯/经历 | 紧迫、价值和认识可改变取舍；不强制玩家确认全部步骤，不直接附成功率加成 |

资质参照[第127、1196章](../literature/fanren/EVIDENCE.md#e-0127)的讨论与不同道路，具体源类适配是本游戏设计；经历/特质沿已批准PD-02/12，不冒称小说有创建预算或人格分面机制。默认已知资质与自愿未知模式保持，未知模式实际条件入世时固定、检测只揭示，不因反复读档重新生成。','e4c18143849cc63cef55b9b5984b65e27ecbc4bc3a97c1b4d275c859f41b59d9');
INSERT INTO "source_fragment" VALUES('AUX-OCCUPANCY','m108','AUX-OCCUPANCY','依据GW-07/09/10/25/27/42与NS-05/09。以下为判断具体内容相容所需的动作与医疗关系，不是按键表、人体字段或全材料/医学仿真；非人身体使用对应组织解释。

| 具体活动 | 建立/维持实际占用 | 可以怎样分担 | 中断保留什么 |
|---|---|---|---|
| 引灵与突破 | 初学需稳定姿态、观察自身警兆与主动校正；突破另占新结构形成所需部分 | 护法警戒、设施平整外供；自稳后才能腾出已接替部分 | 已炼化储备、未完成组织、残余药力与损伤 |
| 火弹成形/投出 | 建立时需相应发力/操持与目标方向；持续引导另占本领 | 已学预制结构可承接特定维持，不替人决定所有新目标 | 在途作用、余热和点燃物，不因换操控消失 |
| 御风陆行 | 走跑姿态、落脚、平衡与维持供给 | 已成自稳减少熟悉校正，不能代替实际观察地形 | 当前速度、位置、失供后的支撑 |
| 控物/御器 | 对象联系、路径与精细调节；载人另占承重/防护 | 场地固定或器物自稳可接替已定义持位，同伴可分管另一对象 | 惯性、落点、器内余能与真实归属 |
| 神识探察 | 注意与可到达的感应路径，精细观察可能影响同时控制 | 他人报告可补信息，但仍需收到且保留来源 | 旧样本与认识，不自动刷新成当前真相 |
| 阵器/生产操作 | 身体可到达的器件、工具或炉位，现场调整占实际工作位置 | 独立帮工或可靠结构接手明确步骤，需要许可与工具 | 半成品、布局、热态、污染与已付材料 |
| 形体重塑/合修 | 相关身体结构、共同接续与各自操持 | 能力合适者提供外部稳定，不能凭同意替人完成全部内在工作 | 已改变部分、各自剩余结构与未收束联系 |','fa565b7f33719cfed13bcb990412cfc8179f828f8ce386ee8a8832add8b96ca1');
CREATE TABLE source_map(fragment_id TEXT NOT NULL REFERENCES source_fragment(id), entry_id TEXT NOT NULL REFERENCES entry(id), role TEXT NOT NULL, PRIMARY KEY(fragment_id,entry_id));
INSERT INTO "source_map" VALUES('CN-L01','human','正文实体');
INSERT INTO "source_map" VALUES('CN-L02','qinglin_lizard','正文实体');
INSERT INTO "source_map" VALUES('CN-L03','marsh_fin','正文实体');
INSERT INTO "source_map" VALUES('CN-L04','rootwood','正文实体');
INSERT INTO "source_map" VALUES('CN-L05','lamp_spirit','正文实体');
INSERT INTO "source_map" VALUES('CN-R01','mortal','正文实体');
INSERT INTO "source_map" VALUES('CN-R02','qi_refining','正文实体');
INSERT INTO "source_map" VALUES('CN-R03','foundation','正文实体');
INSERT INTO "source_map" VALUES('CN-R04','core_formation','正文实体');
INSERT INTO "source_map" VALUES('CN-R05','nascent_spirit','正文实体');
INSERT INTO "source_map" VALUES('CN-R06','spirit_transformation','正文实体');
INSERT INTO "source_map" VALUES('CN-R07','void_refining','正文实体');
INSERT INTO "source_map" VALUES('CN-R08','integration','正文实体');
INSERT INTO "source_map" VALUES('CN-R09','great_completion','正文实体');
INSERT INTO "source_map" VALUES('CN-R10','body_path','正文实体');
INSERT INTO "source_map" VALUES('CN-R11','plant_path','正文实体');
INSERT INTO "source_map" VALUES('CN-R12','external_path','正文实体');
INSERT INTO "source_map" VALUES('CN-M01','spirit_gathering','正文实体');
INSERT INTO "source_map" VALUES('CN-M02','stone_body','正文实体');
INSERT INTO "source_map" VALUES('CN-M03','fireball','正文实体');
INSERT INTO "source_map" VALUES('CN-M04','wind_step','正文实体');
INSERT INTO "source_map" VALUES('CN-M05','object_control','正文实体');
INSERT INTO "source_map" VALUES('CN-M06','spirit_sensing','正文实体');
INSERT INTO "source_map" VALUES('CN-M07','dual_anchor','正文实体');
INSERT INTO "source_map" VALUES('CN-M08','shape_change','正文实体');
INSERT INTO "source_map" VALUES('CN-M09','blood_adaptation','正文实体');
INSERT INTO "source_map" VALUES('CN-M10','shared_breath','正文实体');
INSERT INTO "source_map" VALUES('CN-H01','supply_fatigue','正文实体');
INSERT INTO "source_map" VALUES('CN-H02','tissue_care','正文实体');
INSERT INTO "source_map" VALUES('CN-H03','soul_care','正文实体');
INSERT INTO "source_map" VALUES('CN-H04','intrusion_care','正文实体');
INSERT INTO "source_map" VALUES('CN-P01','greenbud','正文实体');
INSERT INTO "source_map" VALUES('CN-P02','pill_yangmai','正文实体');
INSERT INTO "source_map" VALUES('CN-P03','spell_talisman','正文实体');
INSERT INTO "source_map" VALUES('CN-P04','spirit_sword','正文实体');
INSERT INTO "source_map" VALUES('CN-P05','anchor_device','正文实体');
INSERT INTO "source_map" VALUES('CN-P06','residence','正文实体');
INSERT INTO "source_map" VALUES('CN-S01','river_settlement','正文实体');
INSERT INTO "source_map" VALUES('CN-S02','ferry_market','正文实体');
INSERT INTO "source_map" VALUES('CN-S03','lineage_sect','正文实体');
INSERT INTO "source_map" VALUES('CN-S04','companion_cooperation','正文实体');
INSERT INTO "source_map" VALUES('CN-S05','high_sanctuary','正文实体');
INSERT INTO "source_map" VALUES('CN-S06','restricted_gate','正文实体');
INSERT INTO "source_map" VALUES('CN-L01','mountain_background','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-L01','market_background','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-R02','inner_path','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-R11','artifact_path','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-R12','ascension','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P01','herb_garden','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P02','pill_wenji','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P02','compatible_medium','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P02','recipe_yangmai','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P02','recipe_wenji','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P03','treasure_talisman','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P03','fiber_substrate','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P03','conducting_ink','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P03','recipe_spell_talisman','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P03','recipe_treasure_talisman','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P04','powered_sword','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P04','natal_item','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P04','recipe_sword','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P05','hauling_puppet','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P05','recipe_anchor','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P05','recipe_puppet','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P06','insect_room','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P06','workshop','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-P06','breeding','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-S01','waterworks','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-S02','travel_plan','复合内容拆分');
INSERT INTO "source_map" VALUES('CN-S05','public_protection','复合内容拆分');
INSERT INTO "source_map" VALUES('AUX-CREATION','wood_sensitivity','配套具体创建选项');
INSERT INTO "source_map" VALUES('AUX-CREATION','rock_receptivity','配套具体创建选项');
INSERT INTO "source_map" VALUES('AUX-CREATION','low_detection','配套具体创建选项');
INSERT INTO "source_map" VALUES('AUX-CREATION','material_training','配套具体创建选项');
INSERT INTO "source_map" VALUES('AUX-CREATION','workshop_duty','配套具体创建选项');
INSERT INTO "source_map" VALUES('AUX-CREATION','ankle_history','配套具体创建选项');
INSERT INTO "source_map" VALUES('AUX-CREATION','checking_habit','配套具体创建选项');
INSERT INTO "source_map" VALUES('AUX-OCCUPANCY','occupancy_1','配套动作占用');
INSERT INTO "source_map" VALUES('AUX-OCCUPANCY','occupancy_2','配套动作占用');
INSERT INTO "source_map" VALUES('AUX-OCCUPANCY','occupancy_3','配套动作占用');
INSERT INTO "source_map" VALUES('AUX-OCCUPANCY','occupancy_4','配套动作占用');
INSERT INTO "source_map" VALUES('AUX-OCCUPANCY','occupancy_5','配套动作占用');
INSERT INTO "source_map" VALUES('AUX-OCCUPANCY','occupancy_6','配套动作占用');
INSERT INTO "source_map" VALUES('AUX-OCCUPANCY','occupancy_7','配套动作占用');
CREATE TABLE source_reference(id TEXT PRIMARY KEY, locator TEXT NOT NULL, version TEXT NOT NULL, domain TEXT NOT NULL CHECK(domain IN ('main_novel','sequel','game_design')), nature TEXT NOT NULL);
INSERT INTO "source_reference" VALUES('E-0127','docs/literature/fanren/EVIDENCE.md#e-0127','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第127章《灵根之说》，L4534—4581 | 少年讲述中的境界、寿元、灵根分类、家族血缘和门派。化神去向有明示传言/不知；灵根组合存在S1/S2差异，不能以叙述转述形式抹去人物来源。 |');
INSERT INTO "source_reference" VALUES('NE-03','docs/literature/fanren/GAP_EVIDENCE.md#ne-03','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','妖兽化形与化形劫

**S1定位：** 第四卷 风起海外 第五百二十章 化形之劫，L24501—24511。

**核对所得：** 巨龟正在渡雷劫；叙述介绍七级至八级时的化形雷劫与部分转为人形。十级完全似人则以“据说”出现。

**性质：** 雷劫事件/解释性叙述；十级表现为传闻。

**条件/未证实：** 不能把化为人形等于获得人格、变成人族或比所有非人形生命更高级；该处等阶不能直接套全部异族。');
INSERT INTO "source_reference" VALUES('NE-05','docs/literature/fanren/GAP_EVIDENCE.md#ne-05','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','真血炼化、变化神通与跨族适配

**S1定位：** 第九卷 灵界百族 第一千四百二十五章 惊蛰十二变，L74935—74950；第十卷 魔界之战 第一千七百六十章 真血隐忧，L99206—99214。

**核对所得：** 惊蛰诀的口诀与相应真血分别是条件；红云的研究与真血反噬有叙述说明。韩立后来发现对人族的炼化不完善，残余真血在继续吸取时可能出问题，并寻找人族法门作参照。

**性质：** 叙述/韩立当时研究判断；具体未来风险不当已发生事实。

**条件/未证实：** 不推广为喝血即得对方全部能力、所有血脉都可叠加，或取得血脉就自动获得功法和文化。');
INSERT INTO "source_reference" VALUES('NE-01','docs/literature/fanren/GAP_EVIDENCE.md#ne-01','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','灵兽灵虫的繁育、成熟与培育条件

**S1定位：** 第四卷 风起海外 第五百二十二章 五色珠与新噬金虫，L24608—24616；第四卷 风起海外 第五百二十二章 五色珠与新噬金虫，L24630—24640；第八卷 初入灵界 第一千三百五十七章 灵虫大成，L70129—70132；第八卷 初入灵界 第一千三百五十七章 灵虫大成，L70161—70163。

**核对所得：** 噬金虫吞食铁火蚁后所产虫卵有异样，韩立先猜测、再观察后代；金丝蚕虽产卵却全是死卵。后期成熟体还依赖长期喂养、特定催熟秘术与不中断的过程。

**性质：** 事件/韩立判断；不能把其进化成因推测一开始就当定论。

**条件/未证实：** 噬金虫和金丝蚕是特定虫种；不可推出所有灵兽可用同药催熟、同年限成熟，或繁殖必成功。');
INSERT INTO "source_reference" VALUES('NE-12','docs/literature/fanren/GAP_EVIDENCE.md#ne-12','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','器物成灵与非血肉生命的形成史

**S1定位：** 第十卷 魔界之战 第一千八百三十三章 夜议，L103996—104003；第十一卷 真仙降世 第两千两百六十二章 灵天要塞，L131760—131764；第八卷 初入灵界 第一千三百零一章 灵族援军，L66049—66056。

**核对所得：** 千秋圣女自称本体为前人宝物，主人陨落多年后开灵智；莫简离也以器物成灵解释器灵族。族群另有自身利益与外敌关系。

**性质：** 个体自述/人物常识说明；没有完整形成机理。

**条件/未证实：** 不能推出所有久存器物必然开智、所有器灵族出自相同原料，或灵智等同对旧主忠诚。');
INSERT INTO "source_reference" VALUES('NE-09','docs/literature/fanren/GAP_EVIDENCE.md#ne-09','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','器灵依附、转移与主体诉求

**S1定位：** 第五卷 名震一方 第六百一十六章 主仆与器灵，L29172—29174；第五卷 名震一方 第六百一十六章 主仆与器灵，L29185—29200。

**核对所得：** 银月解释自身器灵状态、寄身器物与身体的联系，提出迁出主元神成为飞剑器灵，并以未来自由为诉求。她明确称自己与普通器灵不同。

**性质：** 银月自述/谈判；不能把其预测的自由条件当已经应验的普遍法则。

**条件/未证实：** 不得推广为所有法宝都有器灵、器灵都能脱离器物，或都能读取使用者全部心思。');
INSERT INTO "source_reference" VALUES('E-0067','docs/literature/fanren/EVIDENCE.md#e-0067','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第67章《火弹术》，L2303—2323 | 事件：已有法力仍不懂法术；理论、练习和配合不同。“天下无敌”等为早期感想/强描述，不外推。 |');
INSERT INTO "source_reference" VALUES('E-0007','docs/literature/fanren/EVIDENCE.md#e-0007','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第7章《修炼难》，L215—233 | 事件/内心：运功承受极限；韩立和张铁同口诀结果不同；韩立误把法力当内家真气。不要继承人物误认。 |');
INSERT INTO "source_reference" VALUES('E-0216','docs/literature/fanren/EVIDENCE.md#e-0216','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第216章《药力》，L8711—8743 | 真实回顾：洗髓、残余药力、气液变化、十三层顶层、连服风险；韩立对药效部分有自行判断。 |');
INSERT INTO "source_reference" VALUES('E-0398','docs/literature/fanren/EVIDENCE.md#e-0398','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第398章《结丹与法宝》，L18348—18368 | 结丹经过、未稳险崩、寿元五六百与丹火法宝；对几种辅助因素的真实因果没有逐一证实。 |');
INSERT INTO "source_reference" VALUES('E-0488','docs/literature/fanren/EVIDENCE.md#e-0488','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第488章《丹药之争》，L22944—22965 | 万天明元婴御剑瞬移，叙述指出损本命元气；对手利用其肉身牵制。 |');
INSERT INTO "source_reference" VALUES('E-2189','docs/literature/fanren/EVIDENCE.md#e-2189','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第2189章《神游万里》，卷名“真仙降世”，L126929—126957 | 韩立元婴离体，嘱照看肉身后试神游之术；证明该次可行，不是所有元神无限远离体。 |');
INSERT INTO "source_reference" VALUES('E-1257','docs/literature/fanren/EVIDENCE.md#e-1257','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第1257章《进阶化神》，L63133—63140、63164—63191 | 后期叙述：迷雾限制神识、金属性丹灵根、元磁修炼与化神调元气；慕沛灵心魔陨落。韩立多种辅助不可普及。 |');
INSERT INTO "source_reference" VALUES('E-1529','docs/literature/fanren/EVIDENCE.md#e-1529','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第1529章《祭炼》，L82627—82645 | 进阶炼虚后的回顾与试验：天地元气灌体、掌控与感知改变。材料配方、范围和增长倍数均为韩立个案。 |');
INSERT INTO "source_reference" VALUES('E-1757','docs/literature/fanren/EVIDENCE.md#e-1757','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第1757章《进阶合体（下）》，L98992—99010、99025—99046 | 突破、肉身元婴变化和元气操纵事件；巩固境界、韩立对越阶胜率的自估应区别。 |');
INSERT INTO "source_reference" VALUES('E-2186','docs/literature/fanren/EVIDENCE.md#e-2186','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第2186章《进阶大乘》，卷名“真仙降世”，L126732—126773 | 元神返回元婴、元婴回肉身、突破异象；人物解释重铸与韩立自察元婴大成。不能把个案幅度普及。 |');
INSERT INTO "source_reference" VALUES('E-0009','docs/literature/fanren/EVIDENCE.md#e-0009','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第9章《象甲功》，L287—305 | 事件：药物药浴辅助、突破受伤与治疗；张铁另练武功。象甲功高层威能部分为传闻。 |');
INSERT INTO "source_reference" VALUES('E-1196','docs/literature/fanren/EVIDENCE.md#e-1196','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第1196章《金刚诀和帝流浆》，L59365—59381、59395—59397 | 天澜分身说明凡人炼体、灵界/下界条件、后天生根和多个下界；对明王诀渊源部分是其推测。 |');
INSERT INTO "source_reference" VALUES('E-1267','docs/literature/fanren/EVIDENCE.md#e-1267','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第1267章《血咒文书与灵具》，L63797—63805、63820—63839 | 神识强但不能外放仍能受入语言；凡人炼体及灵具镶灵石；血咒效力部分为韩立估计。 |');
INSERT INTO "source_reference" VALUES('E-2446','docs/literature/fanren/EVIDENCE.md#e-2446','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第2446章《飞升仙界（大结局）》，卷名“真仙降临”，L144121—144203 | 渡飞升之劫、法力耗损、宝物断裂、界门接引/法则波动及抵北寒仙域事件；不继续推定仙界后续制度。 |');
INSERT INTO "source_reference" VALUES('E-0235','docs/literature/fanren/EVIDENCE.md#e-0235','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第235章《韩立的心思》，L9686—9689 | 叙述直接区分外来灵气/自身法力，服丹仍须炼化；越阶丹药可能使人爆体。 |');
INSERT INTO "source_reference" VALUES('E-0074','docs/literature/fanren/EVIDENCE.md#e-0074','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第74章《御风决》，L2583—2587 | 叙述：御风诀作用于自身，陆上加速、持续耗法力；区别耗体力的罗烟步。标题“决”与文中“诀”原样区分。 |');
INSERT INTO "source_reference" VALUES('E-0148','docs/literature/fanren/EVIDENCE.md#e-0148','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第148章《灰衣老者》，L5519—5526、5546—5562 | 载人飞行与入门器物；王师叔讲储物袋操作、容量、活物禁忌和低阶无认主。后期奇虫例外见E-0387。 |');
INSERT INTO "source_reference" VALUES('E-0891','docs/literature/fanren/EVIDENCE.md#e-0891','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第891章《危机》，L41345—41362 | 事件/韩立考虑：收敛神识防暴露却丧失远处预警，另辨探查可能被对方觉察；属受追踪的失法处境。 |');
INSERT INTO "source_reference" VALUES('E-0676','docs/literature/fanren/EVIDENCE.md#e-0676','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第676章《神识化形》，L31884—31891、31909—31926 | 神识对抗实演；吕洛按常理解释化形并猜韩立主修法；不能把猜测标为韩立真实功法事实。 |');
INSERT INTO "source_reference" VALUES('E-0226','docs/literature/fanren/EVIDENCE.md#e-0226','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第226章《颠倒五行阵》，L9238—9253、9260—9267 | 器具化阵法尚为残品；卖家承诺未来改善不能当已实现；叙述阵法师稀少及时间取舍。 |');
INSERT INTO "source_reference" VALUES('NE-08','docs/literature/fanren/GAP_EVIDENCE.md#ne-08','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','合修、特殊体质与采补的区别

**S1定位：** 第三卷 魔道入侵 第二百四十四章 双修，L10138—10156；第七卷 纵横人界 第一千一百五十七章 双修之议，L56859—56868；第七卷 纵横人界 第一千一百五十七章 双修之议，L56907—56909；第四卷 风起海外 第五百八十七章 通灵之气，L27802—27817。

**核对所得：** 双修助益与联姻利益在对话和制度中相连；韩立还判断同功法的双圣联手较强。通玉凤髓之气的赠予则有特定体质、自愿及一次性的说明，明确不等于强行采补即可取得。

**性质：** 人物介绍/叙述嵌典籍回忆；具体效果和比例不可统一。

**条件/未证实：** 不能将全部合作修炼归为性行为，也不能以婚姻身份自动授予力量或同意；特定体质条件不推广到所有生命。');
INSERT INTO "source_reference" VALUES('E-1098','docs/literature/fanren/EVIDENCE.md#e-1098','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第1098章《寒焰洗髓》，L52998—53000、53021—53023 | 叙述：多人法力调息恢复后神识仍疲劳；半日等时长属于该工况。 |');
INSERT INTO "source_reference" VALUES('NE-06','docs/literature/fanren/GAP_EVIDENCE.md#ne-06','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','精血、真元透支与秘术的恢复代价

**S1定位：** 第五卷 名震一方 第六百零五章 血影遁，L28645—28660；第六卷 通天灵宝 第九百零一章 船上，L41877—41879。

**核对所得：** 血影遁说明涉及精血燃烧、固定输出条件、保持平衡的翅膀；后来的过度使用与真元亏损伴随身体虚弱、修为大跌与恢复需要。

**性质：** 法诀介绍/实际后果；恢复年数依韩立此状态。

**条件/未证实：** 不是每次掉血都损寿，也不是所有遁法均烧精血；不可把法力补满视为精血与根基已恢复。');
INSERT INTO "source_reference" VALUES('E-0566','docs/literature/fanren/EVIDENCE.md#e-0566','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第566章《还魂术》，L26783—26798、26810—26812 | 元瑶/韩立说明养魂、神智损害、还魂与夺舍区别、施术条件和代价；章内是准备，非全部结果。 |');
INSERT INTO "source_reference" VALUES('E-2321','docs/literature/fanren/EVIDENCE.md#e-2321','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第2321章《赤融山脉》，卷名“真仙降世”，L135846—135856 | 韩立检查两女肉身仍不稳；妍丽解释两人以丹药逆转后还需冥河两种灵物和巩固。对未来大乘的期望非保证。 |');
INSERT INTO "source_reference" VALUES('NE-25','docs/literature/fanren/GAP_EVIDENCE.md#ne-25','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','天外魔念、心魔与外部侵入

**S1定位：** 第十卷 魔界之战 第一千八百六十章 金焰候，L105677—105678；第十卷 魔界之战 第一千九百八十八章 合体后期（四），L113875—113898；第十一卷 真仙降世 第两千一百八十一章 虫变，L126467—126469；第十一卷 真仙降世 第两千一百八十三章 心魔之劫，L126580—126589。

**核对所得：** 本传有天外魔念从神识海被驱逐的明确叙述，渡劫时也有外部鬼头虚影出现；心劫中另有记忆与身份体验扰动。青元子谈域外天魔则是其说明。

**性质：** 驱逐事件/叙述；人物威胁、知识与心劫体验分别标明。

**条件/未证实：** 不把所有心魔归为同一种外来者，不把幻境中的轮回当真实转世；魔头自称的本体实力与必然再临不视为已验证。');
INSERT INTO "source_reference" VALUES('E-2183','docs/literature/fanren/EVIDENCE.md#e-2183','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第2183章《心魔之劫》，卷名“真仙降世”，L126580—126590 | 心劫中韩立自认神念强仍遭记忆扰动；心魔关于反复经历找破绽的言语为威胁，不证真实轮回。 |');
INSERT INTO "source_reference" VALUES('E-0026','docs/literature/fanren/EVIDENCE.md#e-0026','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第26章《催药生》，L886—909 | 事件/实验判断：晴夜异象、产液、分配催药、移出保存及叠加使用；年份影响药材稀缺的叙述。 |');
INSERT INTO "source_reference" VALUES('NE-04','docs/literature/fanren/GAP_EVIDENCE.md#ne-04','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','妖丹作为不同地域的炼丹材料

**S1定位：** 第四卷 风起海外 第三百七十七章 丹方与妖丹，L17273—17288。

**核对所得：** 韩立在乱星海多店所见高阶丹方大量依赖妖兽内丹，与天南灵草路线不同；同名筑基丹也可有不同主材料。

**性质：** 实际购方/叙述；韩立称海兽不可能捕绝是其推想。

**条件/未证实：** 不能推出所有丹药必须妖丹，或海兽资源取之不尽。材料可替代不等于不同配方效果完全同一。');
INSERT INTO "source_reference" VALUES('E-0164','docs/literature/fanren/EVIDENCE.md#e-0164','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第164章《符宝之秘》，L6247—6268 | 田掌柜说明背景下的符宝制作、借用威能、修为差别、耗尽、法宝培炼与继承损失；不作为所有高阶符类同一规范。 |');
INSERT INTO "source_reference" VALUES('NE-26','docs/literature/fanren/GAP_EVIDENCE.md#ne-26','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','符宝与封存法宝威能

**S1定位：** 第二卷 初踏修仙路 第一百六十四章 符宝之秘，L6247—6268。

**核对所得：** 沿用首批E-0164：符宝涉及把法宝部分威能封入符纸，持有者修为影响可用程度，耗尽后失效，制作也有原器物与元气代价。

**性质：** 沿既有证据及人物说明，本条没有新增回读第164章。

**条件/未证实：** 不是普通符箓、永久法宝或免费复制全部威能；具体比例只属该处说明。

## 未据线索补成事实

第2422章《九劫现》在本轮读到的是“九劫灭灵大法”战斗线索，不能据标题证明宝物出世必遭九次天劫。第228章所选检索式没有回读到非空段落，未计实际回读。“药瘾”未命中不证明小说不存在任何相似后果。预测、誓言、角色威胁与章节标题均不单独当应验事件；具体炼制材料与数值不反写游戏默认。');
INSERT INTO "source_reference" VALUES('E-0504','docs/literature/fanren/EVIDENCE.md#e-0504','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第504章《古宝之威》，L23688—23714 | 事件/叙述：韩立本命剑培炼日短、效力尚不足，古宝用于补足当次争斗；不能据此作全品类绝对排序。 |');
INSERT INTO "source_reference" VALUES('NE-10','docs/literature/fanren/GAP_EVIDENCE.md#ne-10','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','傀儡的材料、供给、分神与精魂结构

**S1定位：** 第五卷 名震一方 第六百八十四章 魂石与上古傀儡术，L32268—32280；第六卷 通天灵宝 第九百六十八章 傀儡大成，L45075—45094。

**核对所得：** 天晶说明所获上古傀儡术需要珍贵材料和魂石；大衍裂魂融合傀儡的事件又有其特定条件，并不只是在普通器物内放灵石。

**性质：** 天晶说明/韩立推断；裂魂事件已有主表E-0968。

**条件/未证实：** 不是全部傀儡都用魂石或活人魂魄；更不能由能听命行动便断言它有完整人格。');
INSERT INTO "source_reference" VALUES('E-1326','docs/literature/fanren/EVIDENCE.md#e-1326','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第1326章《洞府》，L67840—67845、67849—67884 | 人物说明炼体路径；事件中选址、边界法旗、灵矿药地、两处洞府及药园虫室；具体感知/遁速非同阶标准。 |');
INSERT INTO "source_reference" VALUES('NE-02','docs/literature/fanren/GAP_EVIDENCE.md#ne-02','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','驭兽认主与成长后的控制负担

**S1定位：** 第四卷 风起海外 第五百二十二章 五色珠与新噬金虫，L24613—24616；第九卷 灵界百族 第一千三百七十三章 汇合，L71160—71178；第八卷 初入灵界 第一千三百二十八章 混沌万灵榜，L68031—68033。

**核对所得：** 虫卵在控神法阵中滴血认主；成熟噬金虫飞动且受驱使时吸取消耗驱虫神念，未成熟时没有同样现象；进阶啼魂表现出抗拒控制。

**性质：** 事件及叙述；韩立对控制风险的判断另列。

**条件/未证实：** 不能把幼虫认主推成所有生灵终身绝对服从，也不把成熟噬金虫的吸神念现象推广为全部驭兽成本。');
INSERT INTO "source_reference" VALUES('NE-22','docs/literature/fanren/GAP_EVIDENCE.md#ne-22','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','族际协议、兽潮与政治生态

**S1定位：** 第八卷 初入灵界 第一千二百七十六章 兽潮，L64430—64446。

**核对所得：** 韩立所阅典籍把兽潮与繁衍、地域竞争、低阶妖兽引导及两族高层协议联系起来；高阶不任意清剿包含制度原因。

**性质：** 典籍转述与解释性叙述；不视为实际验证全部历史因果。

**条件/未证实：** 不是所有野兽必袭城，也不是天地自动阻止高阶救人；典籍对族群利益的评价不是客观道德结论。');
INSERT INTO "source_reference" VALUES('E-0130','docs/literature/fanren/EVIDENCE.md#e-0130','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第130章《入伙》，L4694—4705 | 事件/韩立判断：散修结伙互助，力量差别影响合作价值；不是人人必须组队的规则。 |');
INSERT INTO "source_reference" VALUES('E-0144','docs/literature/fanren/EVIDENCE.md#e-0144','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第144章《筑基丹之争》，L5362—5400 | 门内分配争执：升仙令、亲属、异灵根优先、资质判断、名誉与自愿转让。概率是王师弟对韩立判断。 |');
INSERT INTO "source_reference" VALUES('E-0673','docs/literature/fanren/EVIDENCE.md#e-0673','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第673章《交易会》，L31766—31778 | 落云宗长老谈寿元、招揽元婴以护资源及失庇护后退让；未来威慑年限为其预测，不是保证。 |');
INSERT INTO "source_reference" VALUES('E-0271','docs/literature/fanren/EVIDENCE.md#e-0271','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','第271章《大挪移令和古传送阵》，L11441—11444、11464—11483 | 残阵不能用；大挪移令/空间压力为书中记载，造价与技术水平为当时当地认知；两功法同时进阶未证因果。 |');
INSERT INTO "source_reference" VALUES('NE-16','docs/literature/fanren/GAP_EVIDENCE.md#ne-16','522e4f7e3ba33bf506c37713d90c825274a33359','main_novel','异界气息、飞升者与后裔的适应压力

**S1定位：** 第八卷 初入灵界 第一千三百一十七章 飞升修士与天渊城，L67250—67255；第八卷 初入灵界 第一千三百一十七章 飞升修士与天渊城，L67267—67275；第八卷 初入灵界 第一千三百一十八章 赵无归，L67282—67297；第八卷 初入灵界 第一千三百一十八章 赵无归，L67317—67323。

**核对所得：** 韩立因异界气息与双色雷劫担忧；柳河道解释灭尘丹、初代与后裔的差别，并介绍天渊城供给和职责；赵无归随后实际安排身份与任职。

**性质：** 韩立经历/柳河道说明/任职事件；年代与代数不作全宇宙常数。

**条件/未证实：** 不能把异界气息写成所有跨界生命都必死，或把天渊城制度当灵界唯一社会；气息清洗与社会服役是有关联而非同一自然机制。');
CREATE TABLE species_profile(revision_id TEXT PRIMARY KEY REFERENCES entry_revision(id), body TEXT NOT NULL DEFAULT '', formation TEXT NOT NULL DEFAULT '', life_cycle TEXT NOT NULL DEFAULT '', perception TEXT NOT NULL DEFAULT '', action TEXT NOT NULL DEFAULT '', supply TEXT NOT NULL DEFAULT '', limitations TEXT NOT NULL DEFAULT '');
INSERT INTO "species_profile" VALUES('human@1','血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。','血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。','按正文所述生命阶段；未规定寿元数值','依身体中已说明的感知途径，不自动获得额外神通','山乡出身可学采药、辨路或耕作，选择与实际师长相符的一项熟悉技艺；坊市匠户出身可识别常用材料、保养工具并接触工艺用语。两者都可选择未测资质；前者不固定贫苦善良，后者不免费继承法门、店铺和人脉。家中物资须扣除已使用/共有部分，家人仍有自己的生活。','血肉身体，感知、肢体与承灵根基分别成立。幼年由家庭或实际照料者供养，成年前后的经历占真实时间；生育、衰老与伤病不由修为称号替代。普通饮食可维持日常，灵根检测未完成也不等于无人能识字、行医或习武。','会采药不等于会炼丹，会读账不等于懂符文。初次引灵按CN-M01学习；无适配条件时可学习CN-M02、工艺或灵具使用，能否入道看实际机会。参照[第7、127、128章](../literature/fanren/EVIDENCE.md#e-0127)，背景内容与取舍为游戏设计。');
INSERT INTO "species_profile" VALUES('qinglin_lizard@1','卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。','卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。','按正文所述生命阶段；未规定寿元数值','依身体中已说明的感知途径，不自动获得额外神通','可选择崖道巡护学徒或石料搬运背景，已有抓握攀附与当地路线经验；身体尺寸、爪形、工具把手和狭窄通路共同限制搬运。用已有发声和标记沟通，学习人类语言需要接触；鳞皮不自带御火、毒液或全身免疫。','卵生，由亲族照看孵化与幼体，幼成体已有自主判断和族内交流。四肢趾爪、尾部平衡和鳞皮参与行动；日常需食物、水与合适体温，冷环境先影响行动，不设天气一变就必死。周期换鳞是身体生长，不能当免费修复深部伤势。','初期采用适配四肢/尾根的CN-M02或有对应承灵组织的CN-M01变体。化形可作为后天研究目标，不是获得人格或进入社会的前提。参照[NE-03](../literature/fanren/GAP_EVIDENCE.md#ne-03)与[NE-05](../literature/fanren/GAP_EVIDENCE.md#ne-05)的变化/适配问题；本族生理、孵育和文化均为原创。');
INSERT INTO "species_profile" VALUES('marsh_fin@1','亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。','亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。','按正文所述生命阶段；未规定寿元数值','依身体中已说明的感知途径，不自动获得额外神通','可有养殖、渡口水下检修或浅水采集经历，已学当地交流方式和基本工具使用。陆上学习、交易可经水槽接待处或真实通信安排；水栖不等于天生会控水、能承受任意水压或能在所有毒水生活。','亲族共同照看水中卵与幼体，成体有可抓握前肢、鳍尾和依洁净含气水流工作的鳃部；感知以近处视觉和水流振动为主。浑水降低视觉，强紊流掩盖振动线索，不因此免费获得水下全图。离水可凭保湿和携水装具短暂活动，日常须返回合适水体。','鳃部受堵先影响交换，及时清理和洁净水供养可能救治，不能仅加灵力恢复。练法须适配水中换气和动作；借陆行器物不自动长出肺。参照[NE-01/03/23](../literature/fanren/GAP_EVIDENCE.md#ne-01)的生命史、形体与共同社会方向，具体生理全部是游戏扩展。');
INSERT INTO "species_profile" VALUES('rootwood@1','由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。','由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。','按正文所述生命阶段；未规定寿元数值','依身体中已说明的感知途径，不自动获得额外神通','光照、土水与可吸收营养维持生长，主体依托活髓与相应有序结构，微振/接触和有限表面感光提供日常所得。缺光可先耗储备、减活动，不统一瞬间消亡。可有苗圃照料、土壤观察经历，沟通依学过的触振、符号或发声器，不自动读懂所有植物。','由亲体分出的繁殖组织在适合土水中成长，形成自身维持、感知和记忆组织后才是新主体；分枝或插活一段木头不保证复制原人格。幼成体以短根移位，需实际收根、承重和重新扎根；没有随时拔根飞行的能力。','换土、分离病组织与支架搬运都可有用，但伤及核心活髓不能靠补水保证复原；新建迁移器需要图样、装配与自身可学的操持。参照[NE-12](../literature/fanren/GAP_EVIDENCE.md#ne-12)只借非血肉主体方向；本族的繁育、感知与移动并非原著已证设定。');
INSERT INTO "species_profile" VALUES('lamp_spirit@1','已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。','已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。','按正文所述生命阶段；未规定寿元数值','依身体中已说明的感知途径，不自动获得额外神通','灯座的感光/触振部件提供有限认识，钩足与吊索提供缓慢位移，表达靠灯面符号及已学节奏，不能凭“器灵”控制整间屋。相容储灵件承担主体日常维持，照明另耗灯油；熄掉照明不等于主体死亡，卸下主体供给却可能使其失能。初始储备、工具、照料关系与续供来源须列入背景。','已有匠作传统制作承托感知、记忆和自我维持的灯芯载体，由照料共同体养成独立主体；形成须真实耗材和过程，不能批量拷贝记录即复活旧人。此开局是新生命，未携带前代元婴或成熟法宝威能；出生有供能和自主性不等于已修炼。','本人存在、灯座产权、房屋归属和对外操持权限分开。修复感光片可恢复感知，换灯油不能重建已毁主体；转移要有接收结构与实际过程。参照[NE-09/12](../literature/fanren/GAP_EVIDENCE.md#ne-09)，银月特殊经历不普及；本族形成工艺及低能起点是原创提案。');
CREATE TRIGGER protect_entry_revision_update BEFORE UPDATE ON entry_revision WHEN (SELECT status FROM entry_revision WHERE id=OLD.id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_entry_revision_delete BEFORE DELETE ON entry_revision WHEN (SELECT status FROM entry_revision WHERE id=OLD.id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_species_profile_update BEFORE UPDATE ON species_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_species_profile_delete BEFORE DELETE ON species_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_species_profile_insert BEFORE INSERT ON species_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_background_profile_update BEFORE UPDATE ON background_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_background_profile_delete BEFORE DELETE ON background_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_background_profile_insert BEFORE INSERT ON background_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_realm_profile_update BEFORE UPDATE ON realm_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_realm_profile_delete BEFORE DELETE ON realm_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_realm_profile_insert BEFORE INSERT ON realm_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_path_profile_update BEFORE UPDATE ON path_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_path_profile_delete BEFORE DELETE ON path_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_path_profile_insert BEFORE INSERT ON path_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_method_profile_update BEFORE UPDATE ON method_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_method_profile_delete BEFORE DELETE ON method_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_method_profile_insert BEFORE INSERT ON method_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_material_profile_update BEFORE UPDATE ON material_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_material_profile_delete BEFORE DELETE ON material_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_material_profile_insert BEFORE INSERT ON material_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_item_profile_update BEFORE UPDATE ON item_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_item_profile_delete BEFORE DELETE ON item_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_item_profile_insert BEFORE INSERT ON item_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_recipe_profile_update BEFORE UPDATE ON recipe_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_recipe_profile_delete BEFORE DELETE ON recipe_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_recipe_profile_insert BEFORE INSERT ON recipe_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_facility_profile_update BEFORE UPDATE ON facility_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_facility_profile_delete BEFORE DELETE ON facility_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_facility_profile_insert BEFORE INSERT ON facility_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_organization_profile_update BEFORE UPDATE ON organization_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_organization_profile_delete BEFORE DELETE ON organization_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_organization_profile_insert BEFORE INSERT ON organization_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_place_profile_update BEFORE UPDATE ON place_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_place_profile_delete BEFORE DELETE ON place_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_place_profile_insert BEFORE INSERT ON place_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_care_profile_update BEFORE UPDATE ON care_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_care_profile_delete BEFORE DELETE ON care_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_care_profile_insert BEFORE INSERT ON care_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_activity_profile_update BEFORE UPDATE ON activity_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_activity_profile_delete BEFORE DELETE ON activity_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_activity_profile_insert BEFORE INSERT ON activity_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_field_provenance_update BEFORE UPDATE ON field_provenance WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_field_provenance_delete BEFORE DELETE ON field_provenance WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_field_provenance_insert BEFORE INSERT ON field_provenance WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_entry_source_update BEFORE UPDATE ON entry_source WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_entry_source_delete BEFORE DELETE ON entry_source WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_entry_source_insert BEFORE INSERT ON entry_source WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_entry_relation_update BEFORE UPDATE ON entry_relation WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_entry_relation_delete BEFORE DELETE ON entry_relation WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_entry_relation_insert BEFORE INSERT ON entry_relation WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_revision_rule_update BEFORE UPDATE ON revision_rule WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_revision_rule_delete BEFORE DELETE ON revision_rule WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_revision_rule_insert BEFORE INSERT ON revision_rule WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_path_stage_update BEFORE UPDATE ON path_stage WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_path_stage_delete BEFORE DELETE ON path_stage WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_path_stage_insert BEFORE INSERT ON path_stage WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_source_document_update BEFORE UPDATE ON source_document BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_source_document_delete BEFORE DELETE ON source_document BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_source_fragment_update BEFORE UPDATE ON source_fragment BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_source_fragment_delete BEFORE DELETE ON source_fragment BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_review_event_update BEFORE UPDATE ON review_event BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_review_event_delete BEFORE DELETE ON review_event BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_content_snapshot_update BEFORE UPDATE ON content_snapshot BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_content_snapshot_delete BEFORE DELETE ON content_snapshot BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_snapshot_entry_update BEFORE UPDATE ON snapshot_entry BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_snapshot_entry_delete BEFORE DELETE ON snapshot_entry BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_rule_baseline_update BEFORE UPDATE ON rule_baseline BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_rule_baseline_delete BEFORE DELETE ON rule_baseline BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_rule_reference_update BEFORE UPDATE ON rule_reference BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_rule_reference_delete BEFORE DELETE ON rule_reference BEGIN SELECT RAISE(ABORT,'historical record is immutable'); END;
CREATE TRIGGER protect_creation_option_update BEFORE UPDATE ON creation_option_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_creation_option_delete BEFORE DELETE ON creation_option_profile WHEN (SELECT status FROM entry_revision WHERE id=OLD.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
CREATE TRIGGER protect_creation_option_insert BEFORE INSERT ON creation_option_profile WHEN (SELECT status FROM entry_revision WHERE id=NEW.revision_id)='adopted' BEGIN SELECT RAISE(ABORT,'adopted revision is immutable'); END;
COMMIT;
