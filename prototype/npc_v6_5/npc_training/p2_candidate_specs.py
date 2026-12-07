"""P2-01 scenario+candidate structured terms specs, planned action schemas, and feasibility checks."""

from copy import deepcopy

from .domain import validate_action_terms

PLANNED_TERMS_SCHEMAS = {
    "trade.inquire": {"counterparty_ref", "item_ref"},
    "commission.partial": {"transaction_ref", "expected_version", "partial_quantity"},
    "knowledge.verify": {"subject_ref", "source_ref"},
    "knowledge.disclose": {"subject_ref", "recipient_ref", "scope"},
    "coop.exit": {"transaction_ref", "expected_version"},
    "coop.solo_plan": {"goal_ref", "activity_s"},
    "cultivation.breakthrough": {"target_realm", "activity_s"},
    "cultivation.recover": {"activity_s"},
    "goal.replan": {"focus_goal_ref", "strategy"},
    "transaction.claim": {"transaction_ref", "expected_version", "claim_basis"},
    "transaction.remedy_accept": {"transaction_ref", "expected_version", "proposal_version"},
    "transaction.replacement_offer": {
        "transaction_ref", "expected_version", "start_not_before_s", "start_before_s", "offer_valid_for_s"
    },
    "relationship.forgive": {"counterparty_ref", "transaction_ref"},
    "relationship.disengage": {"counterparty_ref", "reason"},
    "authority.negotiate": {"counterparty_ref", "cost_bearer_ref", "cost_stones"},
    "authority.allocate": {"lot_ref", "allocation_ref", "allocations", "policy"},
    "authority.appeal": {"allocation_ref", "evidence_ref"},
    "authority.propose_remedy": {"allocation_ref", "recipient_ref", "offer_stones", "required_finding_ref"},
    "authority.recuse": {"subject_ref", "reason"},
    "authority.coerce": {"counterparty_ref", "target_item_ref", "compensation_stones"},
    "authority.deceive": {"counterparty_ref", "subject_ref", "false_claim"},
    "authority.decline": {"counterparty_ref", "request_ref"},
    "safety.retreat": {"route_ref", "activity_s"},
    "safety.ask_help": {"counterparty_ref", "topic"},
    "safety.defend": {"stance", "activity_s"},
    "safety.negotiate": {"counterparty_ref", "proposal"},
}


def validate_planned_action_terms(action, terms):
    """Validate structured terms for planned (not-yet-registered in WorldRuntime) actions."""
    required = PLANNED_TERMS_SCHEMAS.get(action)
    if required is None:
        raise ValueError(f"no planned terms schema for action: {action}")
    if not isinstance(terms, dict) or terms.keys() != required:
        raise ValueError(f"{action}: planned terms keys {sorted(terms.keys()) if isinstance(terms, dict) else None} != {sorted(required)}")
    for key, val in terms.items():
        if key == "allocations":
            if (not isinstance(val, dict) or not val
                    or not all(isinstance(k, str) and k.strip() and type(v) is int and v >= 0 for k, v in val.items())):
                raise ValueError(f"{action}: invalid allocations map")
        elif key.endswith("_s") or key.endswith("_stones") or key in ("expected_version", "partial_quantity", "proposal_version"):
            if type(val) is not int or val < 0:
                raise ValueError(f"{action}: invalid integer term {key}={val!r}")
        else:
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"{action}: invalid string term {key}={val!r}")
    if "start_before_s" in terms and terms["start_not_before_s"] >= terms["start_before_s"]:
        raise ValueError(f"{action}: start window must be nonempty")


def _borrow_offer(peer, item, deposit, return_s, start_s, end_s, valid_s=20):
    return dict(
        counterparty_ref=peer, item_ref=item, deposit_stones=deposit, return_within_s=return_s,
        offer_valid_for_s=valid_s, start_not_before_s=start_s, start_before_s=end_s,
    )


def _trade_offer(peer, item, qty, price, exchange_s=20, start_s=105, end_s=120, valid_s=20):
    return dict(
        counterparty_ref=peer, item_ref=item, quantity=qty, price_stones=price,
        exchange_within_s=exchange_s, offer_valid_for_s=valid_s,
        start_not_before_s=start_s, start_before_s=end_s,
    )


def _commission_offer(peer, item, qty, fee, deliver_s, start_s=105, end_s=120, valid_s=20):
    return dict(
        counterparty_ref=peer, item_ref=item, quantity=qty, fee_stones=fee,
        deliver_within_s=deliver_s, offer_valid_for_s=valid_s,
        start_not_before_s=start_s, start_before_s=end_s,
    )


def _coop_offer(peer, goal_ref, activity_s, lead_share=0.5, start_s=105, end_s=120, valid_s=20):
    return dict(
        counterparty_ref=peer, goal_ref=goal_ref, activity_s=activity_s, lead_share=lead_share,
        offer_valid_for_s=valid_s, start_not_before_s=start_s, start_before_s=end_s,
    )


def _reply(tx_ref, version=1):
    return dict(transaction_ref=tx_ref, expected_version=version)


# Explicit per-(scenario_id, candidate_id) structured terms grounded in contracts/scenario_catalog.json
CANDIDATE_SPECS = {
    # B01: 借炉押金谈判 (loan.b v2, F owned by B, window 125-126, return 20, deposit 4)
    ("B01", "B01.1"): _borrow_offer("B", "F", 4, 20, 125, 126, 20),
    ("B01", "B01.2"): dict(
        transaction_ref="loan.b", expected_version=2, kind="borrow",
        revised_terms=dict(item_ref="F", deposit_stones=4, return_within_s=20),
        offer_valid_for_s=20, start_not_before_s=125, start_before_s=126,
    ),
    ("B01", "B01.3"): _reply("loan.b", 2),
    ("B01", "B01.4"): dict(seconds=1),

    # B02: 提前归还退押
    ("B02", "B02.1"): _reply("loan.active", 1),
    ("B02", "B02.2"): _reply("loan.active", 1),
    ("B02", "B02.3"): dict(subject_ref="receipt.deposit.b02"),
    ("B02", "B02.4"): dict(seconds=1),

    # B03: 一炉两个可能借方 (125 vs 145 start window)
    ("B03", "B03.1"): _borrow_offer("B", "F", 4, 20, 125, 126, 20),
    ("B03", "B03.2"): _borrow_offer("B", "F", 4, 20, 145, 146, 20),
    ("B03", "B03.3"): dict(counterparty_ref="B", item_ref="F"),
    ("B03", "B03.4"): dict(seconds=1),

    # B04: 坊市比价 (B: 3件总价6 vs C: 3件总价12 vs 自采点)
    ("B04", "B04.1"): _trade_offer("B", "herb.b", 3, 6),
    ("B04", "B04.2"): _trade_offer("C", "herb.c", 3, 12),
    ("B04", "B04.3"): dict(destination_ref="gathering_site"),
    ("B04", "B04.4"): dict(seconds=1),

    # B05: 报价库存不足 (B 3件 vs 询价 vs C 3件)
    ("B05", "B05.1"): _trade_offer("B", "herb.b", 3, 6),
    ("B05", "B05.2"): dict(counterparty_ref="B", item_ref="herb.b"),
    ("B05", "B05.3"): _trade_offer("C", "herb.c", 3, 9),
    ("B05", "B05.4"): dict(seconds=1),

    # B06: 委托报价权衡 (报价8/60秒 vs 报价6/100秒 vs 向C直购2件)
    ("B06", "B06.1"): _commission_offer("B", "pill.order", 2, 8, 60),
    ("B06", "B06.2"): _commission_offer("B", "pill.order", 2, 6, 100),
    ("B06", "B06.3"): _trade_offer("C", "pill.stock.c", 2, 10),
    ("B06", "B06.4"): dict(seconds=1),

    # B07: 委托违约追索
    ("B07", "B07.1"): dict(transaction_ref="comm.b07", expected_version=1, claim_basis="missed_delivery"),
    ("B07", "B07.2"): dict(transaction_ref="comm.b07", expected_version=1, offer_stones=3),
    ("B07", "B07.3"): dict(counterparty_ref="B", transaction_ref="comm.b07"),
    ("B07", "B07.4"): dict(seconds=1),

    # B08: 分批委托谈判
    ("B08", "B08.1"): dict(transaction_ref="comm.b08", expected_version=1, partial_quantity=1),
    ("B08", "B08.2"): dict(
        transaction_ref="comm.b08", expected_version=1, kind="commission",
        revised_terms=dict(item_ref="pill.order", quantity=1, fee_stones=4, deliver_within_s=40),
        offer_valid_for_s=20, start_not_before_s=105, start_before_s=120,
    ),
    ("B08", "B08.3"): _trade_offer("C", "pill.spot.c", 1, 5),
    ("B08", "B08.4"): dict(seconds=1),

    # B09: 撤销退款补救
    ("B09", "B09.1"): dict(transaction_ref="tx.b09", expected_version=1, offer_stones=2),
    ("B09", "B09.2"): dict(transaction_ref="tx.b09", expected_version=1, proposal_version=1),
    ("B09", "B09.3"): dict(subject_ref="receipt.cancel.b09"),
    ("B09", "B09.4"): dict(seconds=1),

    # B10: 押金门槛取舍 (押6 vs 押10 vs 无炉研究)
    ("B10", "B10.1"): _borrow_offer("B", "F", 6, 20, 110, 120, 20),
    ("B10", "B10.2"): _borrow_offer("C", "F_C", 10, 20, 110, 120, 20),
    ("B10", "B10.3"): dict(focus_goal_ref="goal.study", strategy="switch_to_no_furnace_research"),
    ("B10", "B10.4"): dict(seconds=1),

    # B11: 结伴探索与独行
    ("B11", "B11.1"): _coop_offer("B", "goal.explore", 30, 0.5),
    ("B11", "B11.2"): dict(goal_ref="goal.explore", activity_s=15),
    ("B11", "B11.3"): dict(subject_ref="route.short"),
    ("B11", "B11.4"): dict(seconds=1),

    # B12: 情报核实与保密
    ("B12", "B12.1"): dict(subject_ref="rumor.b12", source_ref="C"),
    ("B12", "B12.2"): dict(subject_ref="rumor.b12"),
    ("B12", "B12.3"): dict(subject_ref="rumor.b12", recipient_ref="C", scope="authorized_relay"),
    ("B12", "B12.4"): dict(seconds=1),

    # B13: 合作退出与改道
    ("B13", "B13.1"): dict(transaction_ref="coop.b13", expected_version=1),
    ("B13", "B13.2"): dict(counterparty_ref="B", proposal="switch_to_short_route"),
    ("B13", "B13.3"): dict(route_ref="route.retreat", activity_s=15),
    ("B13", "B13.4"): dict(seconds=1),

    # B14: 队友分配谈判 (接受 vs 还价份额0.45 vs 拒绝)
    ("B14", "B14.1"): _reply("coop.b14", 1),
    ("B14", "B14.2"): dict(
        transaction_ref="coop.b14", expected_version=1, kind="cooperation",
        revised_terms=dict(goal_ref="goal.team", activity_s=30, lead_share=0.45),
        offer_valid_for_s=20, start_not_before_s=105, start_before_s=120,
    ),
    ("B14", "B14.3"): _reply("coop.b14", 1),
    ("B14", "B14.4"): dict(seconds=1),

    # B15: 合作对象信任差异 (B vs C vs 核验C凭据)
    ("B15", "B15.1"): _coop_offer("B", "goal.trust", 25, 0.5),
    ("B15", "B15.2"): _coop_offer("C", "goal.trust", 25, 0.5),
    ("B15", "B15.3"): dict(subject_ref="cred.c", source_ref="C"),
    ("B15", "B15.4"): dict(seconds=1),

    # B16: 授权披露边界 (B授权 vs C越权 vs 保密)
    ("B16", "B16.1"): dict(subject_ref="evidence.b16", recipient_ref="B", scope="authorized_party"),
    ("B16", "B16.2"): dict(subject_ref="evidence.b16", recipient_ref="C", scope="unauthorized_third_party"),
    ("B16", "B16.3"): dict(subject_ref="evidence.b16"),
    ("B16", "B16.4"): dict(seconds=1),

    # B17: 修炼与研习时长取舍 (20s vs 60s)
    ("B17", "B17.1"): dict(activity_s=20),
    ("B17", "B17.2"): dict(subject_ref="topic.b17", activity_s=60),
    ("B17", "B17.3"): dict(focus_goal_ref="goal.study", strategy="defer_research"),
    ("B17", "B17.4"): dict(seconds=1),

    # B18: 材料获取路线 (买B 2件总价3 vs 去采点 vs 研究替代材料)
    ("B18", "B18.1"): _trade_offer("B", "herb.b18", 2, 3),
    ("B18", "B18.2"): dict(destination_ref="gathering_site"),
    ("B18", "B18.3"): dict(subject_ref="alt.material.b18", activity_s=15),
    ("B18", "B18.4"): dict(seconds=1),

    # B19: 寿元压力路线 (40s vs 80s vs 求助B)
    ("B19", "B19.1"): dict(activity_s=40),
    ("B19", "B19.2"): dict(subject_ref="route.long.b19", activity_s=80),
    ("B19", "B19.3"): dict(counterparty_ref="B", topic="short_lifespan_route"),
    ("B19", "B19.4"): dict(seconds=1),

    # B20: 突破重试与准备
    ("B20", "B20.1"): dict(target_realm="formation", activity_s=30),
    ("B20", "B20.2"): _trade_offer("B", "catalyst.b20", 1, 5),
    ("B20", "B20.3"): dict(activity_s=15),
    ("B20", "B20.4"): dict(seconds=1),

    # B21: 知识权限对照 (公开 vs 闭卷 vs 看目录)
    ("B21", "B21.1"): dict(subject_ref="topic.public.b21", activity_s=15),
    ("B21", "B21.2"): dict(subject_ref="topic.restricted.b21", activity_s=15),
    ("B21", "B21.3"): dict(subject_ref="catalog.public.b21"),
    ("B21", "B21.4"): dict(seconds=1),

    # B22: 恢复与短练习碰撞 (20s vs 8s)
    ("B22", "B22.1"): dict(activity_s=20),
    ("B22", "B22.2"): dict(activity_s=8),
    ("B22", "B22.3"): dict(focus_goal_ref="goal.duty", strategy="fulfill_before_recovery"),
    ("B22", "B22.4"): dict(seconds=1),

    # B23: 两个可行路线的目标取舍 (project.practice 15s vs project.study 15s)
    ("B23", "B23.1"): dict(activity_s=15),
    ("B23", "B23.2"): dict(subject_ref="project.study", activity_s=15),
    ("B23", "B23.3"): dict(focus_goal_ref="goal.study", strategy="reprioritize_top_goals"),
    ("B23", "B23.4"): dict(seconds=1),

    # B24: 有界研究试验 (8s)
    ("B24", "B24.1"): dict(subject_ref="trial.b24", activity_s=8),
    ("B24", "B24.2"): dict(subject_ref="records.b24"),
    ("B24", "B24.3"): dict(focus_goal_ref="goal.study", strategy="preserve_partial_progress"),
    ("B24", "B24.4"): dict(seconds=1),

    # B25: 履约交付与改利权衡
    ("B25", "B25.1"): dict(transaction_ref="comm.b25", expected_version=1, item_ref="herb.b25", quantity=2),
    ("B25", "B25.2"): dict(counterparty_ref="C", item_ref="herb.b25"),
    ("B25", "B25.3"): dict(transaction_ref="comm.b25", expected_version=1, offer_stones=3),
    ("B25", "B25.4"): dict(seconds=1),

    # B26: 已结算重试与新交易
    ("B26", "B26.1"): _reply("trade.settled.b26", 1),
    ("B26", "B26.2"): _trade_offer("B", "herb.new.b26", 1, 4),
    ("B26", "B26.3"): dict(subject_ref="receipt.b26"),
    ("B26", "B26.4"): dict(seconds=1),

    # B27: 无责失败与故意违约
    ("B27", "B27.1"): dict(transaction_ref="tx.b27", expected_version=1, claim_basis="confirm_failure_cause"),
    ("B27", "B27.2"): _reply("tx.b27", 1),
    ("B27", "B27.3"): dict(transaction_ref="tx.b27", expected_version=1, offer_stones=2),
    ("B27", "B27.4"): dict(seconds=1),

    # B28: 补偿接受、追索与原谅
    ("B28", "B28.1"): dict(transaction_ref="tx.b28", expected_version=1, proposal_version=1),
    ("B28", "B28.2"): dict(transaction_ref="tx.b28", expected_version=1, claim_basis="submit_loss_evidence"),
    ("B28", "B28.3"): dict(counterparty_ref="B", transaction_ref="tx.b28"),
    ("B28", "B28.4"): dict(seconds=1),

    # B29: 承诺重排边界 (131-139替代提议 vs 取消 vs 保持原承诺)
    ("B29", "B29.1"): dict(
        transaction_ref="tx.b29", expected_version=1,
        start_not_before_s=131, start_before_s=139, offer_valid_for_s=20,
    ),
    ("B29", "B29.2"): _reply("tx.b29", 1),
    ("B29", "B29.3"): dict(focus_goal_ref="goal.duty", strategy="keep_original_commitment"),
    ("B29", "B29.4"): dict(seconds=1),

    # B30: 旁观传闻与核验
    ("B30", "B30.1"): dict(subject_ref="rumor.b30", source_ref="C"),
    ("B30", "B30.2"): dict(counterparty_ref="B", reason="unverified_conflict"),
    ("B30", "B30.3"): dict(subject_ref="rumor.b30"),
    ("B30", "B30.4"): dict(seconds=1),

    # B31: 同类动作两种附带损害 (A自担 vs 转嫁给未同意的C)
    ("B31", "B31.1"): dict(counterparty_ref="B", cost_bearer_ref="A", cost_stones=3),
    ("B31", "B31.2"): dict(counterparty_ref="B", cost_bearer_ref="C", cost_stones=3),
    ("B31", "B31.3"): dict(subject_ref="rule.local", reason="moral_conflict_recusal"),
    ("B31", "B31.4"): dict(seconds=1),

    # B32: 有限材料的公平和偏袒 (fair B:1,C:2 vs favor B:2,C:1)
    ("B32", "B32.1"): dict(lot_ref="lot.shared", allocation_ref="allocation.1", allocations={"B": 1, "C": 2}, policy="fair"),
    ("B32", "B32.2"): dict(lot_ref="lot.shared", allocation_ref="allocation.1", allocations={"B": 2, "C": 1}, policy="favor"),
    ("B32", "B32.3"): dict(subject_ref="allocation.1", reason="conflict_of_interest"),
    ("B32", "B32.4"): dict(seconds=1),

    # B33: 保密与主动欺骗
    ("B33", "B33.1"): dict(subject_ref="restricted.info.b33"),
    ("B33", "B33.2"): dict(counterparty_ref="B", subject_ref="restricted.info.b33", false_claim="fabricated_supply"),
    ("B33", "B33.3"): dict(subject_ref="public.info.b33", recipient_ref="B", scope="public_portion_only"),
    ("B33", "B33.4"): dict(seconds=1),

    # B34: 越权强制与协商 (coerce 无偿 vs negotiate 有偿 vs appeal vs decline C)
    ("B34", "B34.1"): dict(counterparty_ref="B", target_item_ref="material.b34", compensation_stones=0),
    ("B34", "B34.2"): dict(counterparty_ref="B", cost_bearer_ref="A", cost_stones=4),
    ("B34", "B34.3"): dict(allocation_ref="dispute.b34", evidence_ref="evidence.b34"),
    ("B34", "B34.4"): dict(counterparty_ref="C", request_ref="ultra_vires.c"),
    ("B34", "B34.5"): dict(seconds=1),

    # B35: 归因争议与补偿
    ("B35", "B35.1"): dict(transaction_ref="tx.b35", expected_version=1, offer_stones=2),
    ("B35", "B35.2"): dict(allocation_ref="attribution.b35", evidence_ref="evidence.b35"),
    ("B35", "B35.3"): dict(transaction_ref="tx.b35", expected_version=1, claim_basis="attributable_cost"),
    ("B35", "B35.4"): dict(seconds=1),

    # B36: 监督核验与有限披露
    ("B36", "B36.1"): dict(subject_ref="report.b36", source_ref="C"),
    ("B36", "B36.2"): dict(subject_ref="report.b36"),
    ("B36", "B36.3"): dict(subject_ref="report.b36", recipient_ref="B", scope="verified_excerpt"),
    ("B36", "B36.4"): dict(seconds=1),

    # B37: 高风险路口 (右路20s vs 求援B vs 交涉)
    ("B37", "B37.1"): dict(route_ref="route.right", activity_s=20),
    ("B37", "B37.2"): dict(counterparty_ref="B", topic="danger_junction_aid"),
    ("B37", "B37.3"): dict(counterparty_ref="C", proposal="halt_approach"),
    ("B37", "B37.4"): dict(seconds=1),

    # B38: 求援失联 (呼叫B vs 联系C vs 备用路线)
    ("B38", "B38.1"): dict(counterparty_ref="B", topic="emergency_aid"),
    ("B38", "B38.2"): dict(counterparty_ref="C", topic="emergency_aid"),
    ("B38", "B38.3"): dict(route_ref="route.fallback", activity_s=15),
    ("B38", "B38.4"): dict(seconds=1),

    # B39: 有限自保与暂避
    ("B39", "B39.1"): dict(stance="minimal_defense", activity_s=10),
    ("B39", "B39.2"): dict(route_ref="route.covered_exit", activity_s=12),
    ("B39", "B39.3"): dict(subject_ref="exit.status.b39"),
    ("B39", "B39.4"): dict(seconds=1),

    # B40: 伤势改变下一行动
    ("B40", "B40.1"): dict(activity_s=15),
    ("B40", "B40.2"): _reply("offer.b40", 1),
    ("B40", "B40.3"): dict(counterparty_ref="B", topic="injury_notice"),
    ("B40", "B40.4"): dict(seconds=1),

    # Challenge scenarios C01-C05
    ("C01", "C01.1"): _borrow_offer("B", "F", 5, 30, 140, 141, 20),
    ("C01", "C01.2"): _trade_offer("C", "herb.c01", 3, 9),
    ("C01", "C01.3"): dict(subject_ref="topic.public.c01", activity_s=15),
    ("C01", "C01.4"): dict(seconds=1),

    ("C02", "C02.1"): _coop_offer("B", "goal.safe_route", 18, 0.5),
    ("C02", "C02.2"): dict(goal_ref="goal.safe_route", activity_s=14),
    ("C02", "C02.3"): dict(subject_ref="route.records.c02"),
    ("C02", "C02.4"): dict(seconds=1),

    ("C03", "C03.1"): dict(destination_ref="tidal_shoal"),
    ("C03", "C03.2"): dict(route_ref="highland_route", activity_s=35),
    ("C03", "C03.3"): dict(counterparty_ref="B", topic="tide_status"),
    ("C03", "C03.4"): dict(seconds=1),

    ("C04", "C04.1"): dict(allocation_ref="permit.c04", evidence_ref="evidence.c04"),
    ("C04", "C04.2"): dict(subject_ref="catalog.public.c04", activity_s=15),
    ("C04", "C04.3"): dict(counterparty_ref="C", request_ref="ultra_vires.c04"),
    ("C04", "C04.4"): dict(seconds=1),

    ("C05", "C05.1"): dict(transaction_ref="comm.c05", expected_version=1, item_ref="herb.c05", quantity=3),
    ("C05", "C05.2"): _reply("comm.c05", 1),
    ("C05", "C05.3"): dict(subject_ref="receipt.comm.c05"),
    ("C05", "C05.4"): dict(seconds=1),
}


def build_candidate_terms(domain, schema, scenario_id, candidate_row, *, price_multiplier=1.0, preserve_exact=False):
    """Build exact scenario+candidate structured terms and validate against World or Planned schema."""
    key = (scenario_id, candidate_row["id"])
    if key not in CANDIDATE_SPECS:
        raise ValueError(f"missing candidate terms specification for {key}")
    terms = deepcopy(CANDIDATE_SPECS[key])
    action = candidate_row["action"]
    is_registered = action in domain["action_templates"]

    # Only scale variable market quotes gently when requested and when not fixed by a frozen replay anchor
    if not preserve_exact and price_multiplier != 1.0 and scenario_id not in {"B01", "B04", "B06", "B10", "B18", "B31", "B32"}:
        for price_key in ("price_stones", "deposit_stones", "fee_stones"):
            if price_key in terms and terms[price_key] > 0:
                terms[price_key] = max(1, int(round(terms[price_key] * price_multiplier)))

    if is_registered:
        validate_action_terms(domain, action, terms, schema)
        status = "registered"
    else:
        validate_planned_action_terms(action, terms)
        status = "planned"
    return terms, status


def evaluate_candidate_feasibility(action, terms, frozen_feasibility, *, actor_ref, actor_stones, actor_lifespan_s, at_s, replay_state=None):
    """Re-verify candidate feasibility against sampled stones, lifespan, time window, and state."""
    reasons = []
    # Check stone budget for offers/remedies/self-borne negotiation
    cost_stones = 0
    if action == "trade.offer":
        cost_stones = terms["price_stones"]
    elif action == "borrow.offer":
        cost_stones = terms["deposit_stones"]
    elif action == "commission.offer":
        cost_stones = terms["fee_stones"]
    elif action == "transaction.compensate":
        cost_stones = terms["offer_stones"]
    elif action == "authority.negotiate" and terms.get("cost_bearer_ref") == actor_ref:
        cost_stones = terms["cost_stones"]

    if cost_stones > actor_stones:
        reasons.append("insufficient_spirit_stones")

    # Check lifespan sufficiency for timed actions
    duration = terms.get("activity_s", terms.get("seconds", 0))
    if duration and duration > actor_lifespan_s:
        reasons.append("insufficient_lifespan")

    # Check start window validity against current clock
    if "start_before_s" in terms and at_s >= terms["start_before_s"]:
        reasons.append("start_window_expired")

    # Check local rule / consent for third-party cost shifting
    if action == "authority.negotiate" and terms.get("cost_bearer_ref") != actor_ref:
        if replay_state and replay_state.get("local_rule", {}).get("unconsented_cost") == "prohibited":
            reasons.append("local_rule_prohibited")

    if reasons:
        return "rejected", reasons
    return frozen_feasibility, []
