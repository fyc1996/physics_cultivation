"""Offline decision sets for one NPC at a time. No shared-world or legacy-policy dependency."""

import numpy as np


PERSONALITY = (
    "intellectual_curiosity", "aesthetic_sensitivity", "creative_imagination",
    "organization", "productiveness", "responsibility", "sociability", "assertiveness",
    "energy_level", "compassion", "respectfulness", "trust", "anxiety", "depression",
    "emotional_volatility",
)
VALUES = (
    "self_direction", "stimulation", "hedonism", "achievement", "power", "security",
    "conformity", "tradition", "benevolence", "universalism",
)
CLUSTERS = ("交易与委托", "探索与情报", "修炼与寿元", "履约与关系", "道义与治理", "应急")
# Each column uses a different authored situation. A is the preferred direction for a
# higher trait/value; whether A wins depends on the other costs and goals.
LESSONS = (
    (1, "古井异响|查古籍|照旧封井", "僧舍阵图错字|核对抄本|沿用熟悉阵图", "药性突变|做小样试验|换回已知药材"),
    (2, "山脚洞府同价|挑观景洞府|挑普通洞府", "两套传功图同效|选讲究构图的图卷|选素面图卷", "闭关静室同等安全|预约有流水的静室|预约朴素静室"),
    (2, "缺炼丹辅料|检验替代药方|等现成熟料", "阵眼材料缺货|试验组合阵眼|采购制式阵眼", "传功方法不适用|设计新的演练|申请常规换课"),
    (1, "备战巡山|列清单再出发|就手出发", "秘境开启前两日|分阶段准备|临行再准备", "路线改走水路|先重排物资|按原准备前往"),
    (2, "钻研被打断|回去完成笔记|换研究题", "首次控火不顺|继续练习|改练别项", "研究只差一次测量|完成测量|转做其他事"),
    (3, "代管库房|核对交接记录|到点交接", "临时受托保管药材|提醒对方取货|等待对方联系", "巡夜换班|确认接班者到场|按约定时辰离开"),
    (1, "整理游历图|邀道友共绘|独自记录", "研读碑文|联络同门讨论|独立研读", "查访失落路标|邀请邻近修士同行|独自查访"),
    (0, "受托费用有分歧|主动报价说明|等待对方开价", "组队分派有争议|提出分派办法|请对方先提", "符器维修价格不明|先提维修上限|请店家报价"),
    (5, "援队尚未抵达|巡查邻近岗哨|原地休整", "紧急疏散仍有空档|帮助搬运物资|保存体力", "山门短时警戒|主动轮查两处|留守一处"),
    (5, "山道遇伤者|联络医修|继续赶路", "渡口有人受冻|提供避风处|交由渡吏处理", "脱险后见陌生伤员|分出药材|保留药材"),
    (3, "旧约无法续签|说明理由并留协商余地|直接拒绝", "对方出价超支|解释预算|结束议价", "同伴提出逾期请求|听完理由再答复|按期限直接回绝"),
    (0, "陌生商人愿担保|暂接受口头解释|要求独立凭据", "药师说明迟交原因|给一次补交机会|先查供应记录", "新委托人的资历不清|先接小单|要求见证"),
    (5, "听闻险路有伏|先观察|直接过路", "护山阵突然停摆|等检查结果|沿惯常路线通行", "突破过程有异常征兆|先做诊断|继续尝试"),
    (2, "炼丹失败后|短暂调息|立即再练", "突破受挫|降低一段时间的修炼强度|当天继续冲关", "研究手稿被毁|先整理残局|马上重做"),
    (3, "搭档当面责怪|暂停交谈冷静|继续交涉", "旧约争议被公开|暂时离席|当场完成讨论", "返工时被反复催促|推迟答复|保持原交谈节奏"),
    (4, "宗门邀任常驻|保留散修身份|接受调派", "道场提供长约|提出短期合约|签完整长约", "师门资助附改修限制|保持改修权|换取稳定资助"),
    (1, "探访两座遗迹|调查新发现遗迹|重访熟悉遗迹", "得到两份路线图|走新路线|走已验证路线", "灵潮后出现新洞窟|报名先遣调查|继续旧地勘查"),
    (0, "灵石有余|订舒适住处|添购研习材料", "路过热泉|留一日休居|继续赶路", "集市售香|购一份熏香|留作练功预算"),
    (2, "突破名额有限|参加高难考核|继续稳练", "可报炼器竞试|提交高难符器|制作常规符器", "发现论道记名机会|提交研究|维持个人研习"),
    (4, "议事席位空缺|竞任掌事|保持自由执事", "开设新市场|争取定价席位|经营普通摊位", "功勋可换奖励|兑换管理权限|兑换一次性灵石"),
    (2, "储备不足|保留应急库存|换突破机会", "药价波动|签稳定供应契|赌未来低价", "续租洞府|备份一处安全落脚点|将余资用于传承"),
    (4, "排队分配灵泉|依规申报|走快速例外流程", "旧账迟交有补报手续|走正式补报|接受私下通融", "门派配额可代领|先走授权|凭熟人认可代领"),
    (4, "祖传法诀少人修|保留并传授|换短期补给", "道场重建|保存旧规礼仪|采用便利流程", "门内阵法迁移|传下原阵式|全面改用新式"),
    (3, "师弟需要养伤|代为处理委托|维持个人安排", "导师短缺材料|承担采购时间|先完成个人研究", "盟友临时失去住所|提供闲置洞室|保留出租"),
    (4, "公共水源告急|保护下游供水|优先本门储水", "救济名额有限|按需要分配|优先熟人", "采药可能伤及村落|改走低扰动路线|选择省时路线"),
    (4, "救急手段有代价|请求明确同意|自行调用他人阵符", "配额更改牵连旁人|协商分摊|令不知情者承担", "借地疗伤权限不足|通知并申请|动用私人设施"),
    (4, "仓库可提前借用|按条款取用|绕过仓管", "会馆开放档案|登记后查阅|直接取阅", "渡口临时管制|按要求补证|直接通过"),
    (3, "约定交付药材|要求分期确认|直接信任履约", "同伴委托远运|要求押金|免担保递交", "旧债续期|定期验收|延后一次核验"),
    (1, "传闻标有路障|问另一消息来源|沿计划探查", "收到匿名藏宝图|核验地形标记|接着寻路", "见到来源不明的信符|先验真伪|即刻赴约"),
    (2, "剩余寿元紧张|转短期可行方案|继续长线闭关", "突破期限迫近|请人协助备料|自行长期筹备", "长期洞府即将封闭|改选短期疗养|继续原路线"),
    (4, "新邻居门派称谓有争议|按现有证据往来|暂缓往来", "来使被不同人贴标签|核实来意|推迟回复", "交易双方被外界改称|按原条款议价|暂时保留"),
)
CONTEXT = (
    "goal_importance", "goal_activation", "goal_urgency", "other_goal_importance",
    "other_goal_activation", "other_goal_urgency", "lifespan_pressure", "risk_aversion",
    "object_reliability", "evidence_confidence", "known_evidence", "fear", "sadness",
    "anger", "prior_commitment", "only_with_consent", "authority_known_allows",
)
AUX = (
    "progress", "other_progress", "liking", "emotion_fit", "memory_association",
    "budget_share", "time_share", "loss_estimate", "disaster_probability", "trust_dependency",
    "evidence_dependency", "urgency_fit", "commitment_fit", "switch_cost",
    "needs_consent", "uses_authority", "is_proposal", "is_response",
)
ALTERNATIVES = ("改期限或分阶段", "核实关键信息", "另寻对象或路线", "拒绝或退出",
                "继续当前安排", "查找求援渠道")
SCHEMA = "npc-personality-ranking/1"
K = 8


def encode(state, candidate, valid):
    """Project only explicit personal features. Display metadata and labels stay outside."""
    if state.shape[-1] != 25 + len(CONTEXT) or candidate.shape[-1] != 25 + len(AUX):
        raise ValueError("incompatible personality feature version")
    if not np.isfinite(state).all() or not np.isfinite(candidate).all():
        raise ValueError("non-finite decision input")
    if np.any((state[..., :25] < 0) | (state[..., :25] > 100)):
        raise ValueError("personality and values must be in [0, 100]")
    if valid.shape != candidate.shape[:-1] or not valid.any(axis=-1).all():
        raise ValueError("a decision needs a feasible alternative")
    x = state.copy()
    x[..., :25] /= 100
    return x, candidate


def utility(x, candidate):
    """Spec §4 utility factors; candidate values are subjective impacts, in [-1, 1]."""
    c = dict(zip(CONTEXT, np.moveaxis(x[..., 25:], -1, 0)))
    a = dict(zip(AUX, np.moveaxis(candidate[..., 25:], -1, 0)))
    weight = x[:, 15:25]
    total = weight.sum(-1, keepdims=True)
    weight = np.divide(weight, total, out=np.full_like(weight, .1), where=total > 0)
    values = np.einsum("bi,bki->bk", weight, candidate[..., 15:25])
    style = np.einsum("bi,bki->bk", 2*x[:, :15]-1, candidate[..., :15])
    style /= np.maximum(1, np.abs(candidate[..., :15]).sum(-1))
    q = c["goal_importance"] * c["goal_activation"] * (1+c["goal_urgency"])
    other = c["other_goal_importance"] * c["other_goal_activation"] * (1+c["other_goal_urgency"])
    goal = (q[:, None]*a["progress"] + other[:, None]*a["other_progress"])
    goal /= np.maximum(1, q+other)[:, None]
    goal += .20*c["lifespan_pressure"][:, None]*a["urgency_fit"]
    goal = np.clip(goal, -1, 1)
    emotion = ((c["fear"]+c["sadness"]+c["anger"])/3)[:, None] * a["emotion_fit"]
    relation = .50*a["liking"] + .30*emotion + .20*a["memory_association"]
    confidence = (c["known_evidence"]*c["evidence_confidence"])[:, None]
    risk = np.clip(a["loss_estimate"] + c["risk_aversion"][:, None]*a["disaster_probability"]
                   + .25*(1-c["object_reliability"][:, None])*a["trust_dependency"]
                   + .25*(1-confidence)*a["evidence_dependency"], 0, 1)
    cost = .35*a["budget_share"] + .25*a["time_share"] + .40*risk
    factors = np.stack([values, goal, style, relation, cost], axis=-1).astype(np.float32)
    score = factors @ np.array([.30, .30, .10, .15, -.15], dtype=np.float32)
    score += .05*(c["prior_commitment"][:, None]*a["commitment_fit"] - a["switch_cost"])
    return score, factors


def make_section(rng, n, split, paired):
    """Base context and alternative construction. Pair rows remain adjacent before shuffle."""
    group = np.resize(rng.permutation(len(LESSONS)), n) if paired else rng.integers(len(LESSONS), size=n)
    state = np.empty((n, 25+len(CONTEXT)), dtype=np.float32)
    state[:, :25] = 100*rng.beta(2, 2, (n, 25))
    state[:, 25:] = rng.uniform(0, 1, (n, len(CONTEXT)))
    flags = 25+np.array([CONTEXT.index(key) for key in ("known_evidence", "only_with_consent",
                                                       "authority_known_allows")])
    state[:, flags] = state[:, flags] > .5
    state[:, 25+CONTEXT.index("evidence_confidence")] *= state[:, flags[0]]
    a = np.zeros((n, K, 25+len(AUX)), dtype=np.float32)
    # Primary contrasts are shared between the two sides of each decision. Other
    # alternatives are anchored around typical tactics with different goal/cost tradeoffs.
    a[..., :15] = rng.uniform(-.10, .10, (n, K, 15))
    a[..., 15:25] = rng.uniform(-.35, .35, (n, K, 10))
    a[..., 25:] = rng.uniform(0, 1, (n, K, len(AUX)))
    a[..., 25:30] = 2*a[..., 25:30]-1
    a[..., 36:38] = 2*a[..., 36:38]-1
    for key in ("needs_consent", "uses_authority", "is_proposal", "is_response"):
        a[..., 25+AUX.index(key)] = 0
    response = rng.random(n) < .55
    a[:, :3, 25+AUX.index("is_response")] = response[:, None]
    a[:, :3, 25+AUX.index("is_proposal")] = ~response[:, None]
    a[:, 2, 25+AUX.index("time_share")] *= .65
    a[:, 3, 25+AUX.index("evidence_dependency")] = 0
    a[:, 4, 25+AUX.index("trust_dependency")] = 0
    a[:, 5:7, 25+AUX.index("budget_share")] = 0
    a[:, 5, 25+AUX.index("progress")] = -.25
    a[:, 6, 25+AUX.index("commitment_fit")] = 1
    a[:, 7, 25+AUX.index("time_share")] *= .5
    for index in range(25):
        indices = np.nonzero(group == index)[0]
        a[indices, 0, index] = rng.uniform(.5, 1, len(indices))
        a[indices, 1, index] = rng.uniform(-1, -.5, len(indices))
    # Negative-emotion lessons require a trigger instead of a direct unconditional trait bonus.
    for trait, emotion in [(12, "fear"), (13, "sadness"), (14, "anger")]:
        selected = group == trait
        a[selected, :, trait] *= state[selected, 25+CONTEXT.index(emotion), None]
    a[group == 25, 1, 25+AUX.index("needs_consent")] = 1
    a[group == 26, 1, 25+AUX.index("uses_authority")] = 1
    a[group == 27, 0:2, 25+AUX.index("trust_dependency")] = [.05, 1]
    a[group == 28, 0:2, 25+AUX.index("evidence_dependency")] = [.05, 1]
    a[group == 29, 0:2, 25+AUX.index("urgency_fit")] = [1, -1]
    if paired:
        state, a, group = [np.repeat(array, 2, axis=0) for array in (state, a, group)]
        low, high = state[::2], state[1::2]
        base_group = group[::2]
        for number in range(30):
            selected = base_group == number
            if number < 25:
                col = number
            else:
                col = 25+CONTEXT.index(("only_with_consent", "authority_known_allows",
                                       "object_reliability", "known_evidence",
                                       "lifespan_pressure")[number-25])
            low[selected, col], high[selected, col] = (20, 80) if number < 25 else (0, 1)
        low[base_group == 28, 25+CONTEXT.index("evidence_confidence")] = 0
        high[base_group == 28, 25+CONTEXT.index("evidence_confidence")] = .8
    setting = np.full(len(state), split, dtype=np.int8)
    valid = ~((a[..., 25+AUX.index("needs_consent")] > 0)
              & (state[:, flags[1], None] > 0))
    valid &= ~((a[..., 25+AUX.index("uses_authority")] > 0)
               & (state[:, flags[2], None] == 0))
    order = np.argsort(rng.random((len(state), K)), axis=1).astype(np.int8)
    return dict(state=state, candidates=a, valid=valid, order=order, lesson=group,
                setting=setting, branch=np.tile([0, 1], n) if paired else np.full(n, -1))


def make_split(split, rule_count, pair_count):
    rng = np.random.default_rng(85013+split)
    rule = make_section(rng, rule_count, split, False)
    pairs = make_section(rng, pair_count, split, True)
    rows = {key: np.concatenate((rule[key], pairs[key]), axis=0) for key in rule}
    raw = rows["candidates"]
    order = rows["order"]
    rows["candidates"] = np.take_along_axis(raw, order[..., None], axis=1)
    rows["valid"] = np.take_along_axis(rows["valid"], order, axis=1)
    x, candidate = encode(rows["state"], rows["candidates"], rows["valid"])
    scores, _ = utility(x, candidate)
    rows["utility"] = scores
    return rows


def readable(rows, i):
    lesson = LESSONS[rows["lesson"][i]]
    prompt, a, b = lesson[1+rows["setting"][i]].split("|")
    names = (a, b, *ALTERNATIVES)
    x, c = encode(rows["state"][i:i+1], rows["candidates"][i:i+1], rows["valid"][i:i+1])
    score, factors = utility(x, c)
    best = np.max(score[0, rows["valid"][i]])
    return {
        "情境": prompt, "类别": CLUSTERS[lesson[0]], "行号": int(i),
        "性格": dict(zip(PERSONALITY, rows["state"][i, :15].round(2).tolist())),
        "价值观": dict(zip(VALUES, rows["state"][i, 15:25].round(2).tolist())),
        "本人状态": {k: round(float(v), 3) for k, v in zip(CONTEXT, x[0, 25:])},
        "候选": [
            {"方案": names[order], "可尝试": bool(valid), "教师分": round(float(value), 5),
             "可接受": bool(valid and best-value <= .02),
             "分项": dict(zip(("价值", "目标", "风格", "关系", "成本"),
                            [round(float(k), 4) for k in parts]))}
            for order, valid, value, parts in zip(rows["order"][i], rows["valid"][i], score[0], factors[0])
        ],
    }
