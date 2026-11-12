"""Capture P1-07 world evidence and preserve the G0 evidence grades."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import sysconfig
from zipfile import ZIP_DEFLATED, ZipFile

from npc_training.scenarios import load_scenarios
from npc_training.versioning import digest_json, fingerprint, frozen_contract


OUT = Path("history/p1_07_initial_verification")
PRIOR = Path("history/p1_06_r01_verification")
CASES = {
    "R04": ("five-borrow", "同炉位同秒确认、第二笔拒绝无托管。运行参数为烟测夹具。"),
    "R05": ("tests/test_world_semantics.py", "角色保留和签名版本有契约回归。待逐条运行冻结买卖报价。"),
    "R06": ("p1_tests/test_transactions.py", "有报价到期覆盖。待冻结同秒普通接受和重新发起对照。"),
    "R07": ("p1_tests/test_transactions.py", "有合作到期结算回归。待冻结交易到期、手动交割的同秒对照。"),
    "R08": ("three-replan", "实际拒绝后改选卖家并结算。待冻结借炉及独立研习替代双分支。"),
    "R09": ("five-borrow", "实际在途保存、加载、退押和重复归还。使用独立烟测时点。"),
    "R10": ("r10.json", "冻结种子、时点和隐藏库存的报价及确认对照已运行。询价入口仍待实现。"),
    "R11": ("p1_tests/test_transactions.py", "第三方结果不可见有正反回归。待复演同一冻结披露、调查对照。"),
    "R12": ("p1_tests/test_world_hardening.py", "活动冲突与取消有实际回归。待按冻结 90 至 120 秒窗口复演。"),
    "R13": ("tests/test_contract.py", "保密与欺骗编码有静态回归。待冻结动作对照的运行证据。"),
    "R14": ("p1_tests/test_utility.py", "多目标效用已通过相关运行测试。待冻结紧迫和激活参数的逐条对照。"),
    "R15": ("p1_tests/test_actor_mind.py", "无责与故意违约有既存分项回归。待同一冻结基线的补偿对照。"),
    "R16": ("p1_tests/test_world_runtime.py", "有寿尽调度和活动先后证据。待冻结 5 秒及 20 秒备选对照。"),
    "R17": ("p1_tests/test_transactions.py", "已测合作达成、欠一方贡献及自动到期；待冻结 100 秒手动完成的成对回放。"),
}


def cmd(*args):
    return [sys.executable, "-B", "-X", "utf8", *args]


def run(spec):
    name, command, expected = spec
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180, check=False)
    suffix = ".json" if name in {"smoke", "r10", "f29", "extremes", "golden", "freeze"} else ".txt"
    log = OUT / (name + suffix)
    log.write_bytes(result.stdout)
    decoded = result.stdout.decode("utf-8", errors="replace")
    count = re.search(r"^Ran (\d+) tests?", decoded, re.M)
    actual = int(count[1]) if count else None
    okay = result.returncode == 0 and (expected is None or
               expected == actual and bool(re.search(r"^OK\s*$", decoded, re.M)))
    return dict(name=name, command=command, exit_code=result.returncode, expected_tests=expected,
                actual_tests=actual, status="passed" if okay else "failed", log=log.name,
                log_sha256=sha256(result.stdout).hexdigest())


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def evidence(name, expression):
    return (name, cmd("-c", expression), None)


def case_index():
    catalog, _ = load_scenarios()
    fixed = {}
    for row in catalog["regression"]:
        key = row["id"]
        if row["verification"]["status"] == "contract_regression":
            test = row["verification"]["test"].split(".")[-1]
            assert f"{test} (" in (OUT / "p0.txt").read_text(encoding="utf-8")
            fixed[key] = dict(status="contract_regression_passed", evidence=f"p0.txt / {test}")
        else:
            anchor, detail = CASES[key]
            fixed[key] = dict(status="partial", evidence=anchor, remaining=detail)
    return dict(regression=fixed, pending={
        "F24": dict(status="partial", evidence=["p0.txt", "p1.txt"],
                    remaining="汇总同一验收案例的注册拒绝、权限披露和历史加载证据。"),
        "F27-means": dict(status="not_run", remaining="缺少冻结 authority.negotiate 的权威提交绑定。"),
        "F27-rule": dict(status="not_run", remaining="缺少同一协商动作的当地规则和授权公告绑定。"),
        "F27-label": dict(status="partial", evidence=["p1.txt"],
                          remaining="现有组织和规划称谓隔离测试已执行；冻结协商候选重放待接入。"),
        "F28": dict(status="not_run", remaining="现有世界没有冻结分配、独立复核与依赖复核的补偿执行入口。"),
        "F29-F34": dict(status=read(OUT / "f29.json")["status"], evidence=["f29.json"],
                        remaining="真实六步及重试已运行；冻结目标完成断言未满足。"),
    })


def main():
    prior = read(PRIOR / "manifest.json")
    for line in (PRIOR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        h, name = line.split("  ", 1)
        assert digest(PRIOR / name) == h
    files = set(prior["source"]["files"]) | {
        "npc_training/p1_smoke.py", "npc_training/p1_f29.py", "p1_tests/test_p1_smoke.py", "P1_07_SMOKE.md",
    }
    source = fingerprint(Path.cwd(), files)
    assert {name for name, h in prior["source"]["files"].items() if source["files"][name] != h} == {"history/README.md"}
    frozen = frozen_contract()["fingerprint"]
    assert frozen == prior["p0_02_fingerprint"]
    golden = """
from decimal import Decimal as D
import json
from npc_training.utility import combine_scores
inputs = [D(v) for v in ('.40','.50','.20','.10','.25','.10','.02','.01')]
v,d,p,r,c,b,h,f = inputs
u = D('.30')*v + D('.30')*d + D('.10')*p + D('.15')*r - D('.15')*c
a = u - D('.20')*b
hand = (u, a, a+h-f)
assert hand == (D('.2675'),D('.2475'),D('.2575'))
out = combine_scores(dict(zip('VDPRCBHF',map(float,inputs),strict=True)))
assert all(abs(D(str(out[k]))-value)<D('1e-12') for k,value in zip(('U0','A','runtime'),hand,strict=True))
print(json.dumps(dict(hand=list(map(str,hand)), implementation=out),indent=2))
"""
    specs = [
        ("p1_07", cmd("-m", "unittest", "p1_tests.test_p1_smoke", "-v"), 6),
        ("p1", cmd("-m", "unittest", "discover", "-s", "p1_tests", "-v"), 242),
        ("p0", cmd("-m", "unittest", "discover", "-s", "tests", "-v"), 154),
        ("schema", cmd("-m", "npc_training", "validate_schema"), None),
        ("world", cmd("-m", "npc_training", "validate_world"), None),
        ("scenario", cmd("-m", "npc_training", "validate_scenarios"), None),
        ("acceptance", cmd("-m", "npc_training.acceptance"), None),
        ("smoke", cmd("-m", "npc_training.p1_smoke", "--suite", "all", "--seed", "17"), None),
        ("cross_process", cmd("-m", "unittest", "p1_tests.test_savegame.SaveGameTest."
              "test_cross_process_trade_and_rule_decisions_match_uninterrupted_replay", "-v"), 1),
        evidence("r10", "import json; from npc_training.p1_smoke import hidden_stock_pair; "
                 "print(json.dumps(hidden_stock_pair(), ensure_ascii=False, indent=2))"),
        evidence("extremes", "import json; from npc_training.p1_smoke import extreme_profiles; "
                 "print(json.dumps(extreme_profiles(17), indent=2))"),
        evidence("f29", "import json; from pathlib import Path; from tempfile import TemporaryDirectory; "
                 "from npc_training.p1_f29 import replay_f29\n"
                 "with TemporaryDirectory(dir=Path.cwd()) as tmp:\n"
                 "    print(json.dumps(replay_f29(Path(tmp)), ensure_ascii=False, indent=2))"),
        evidence("golden", golden),
        evidence("freeze", "import json; from npc_training.versioning import frozen_contract; "
                 "print(json.dumps(frozen_contract()['fingerprint'], indent=2))"),
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run, specs))
    for row in rows:
        print(row["name"], row["status"], row["actual_tests"], row["exit_code"], flush=True)
    assert all(row["status"] == "passed" for row in rows)
    assert frozen == read(OUT / "freeze.json")
    smoke = read(OUT / "smoke.json")
    assert smoke["worlds_sha256"] == digest_json(smoke["worlds"])
    assert [world["actors"] for world in smoke["worlds"]] == [2, 3, 5, 20]
    f29 = read(OUT / "f29.json")
    if f29["status"] == "failed":
        row = next(row for row in rows if row["name"] == "f29")
        row["scenario_status"] = "failed"
    ledger = case_index()
    write(OUT / "g0_cases.json", ledger)
    assert source == fingerprint(Path.cwd(), files)
    archive = OUT / "source.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as output:
        for name in source["files"]:
            output.write(name, name)
    with ZipFile(archive) as output:
        assert len(output.namelist()) == len(source["files"])
        assert {name: sha256(output.read(name)).hexdigest() for name in output.namelist()} == source["files"]
    manifest = dict(stage="P1-07", revision="initial", status="partial",
                    g0="insufficient_evidence", authorizes_formal_training=False,
                    python=sys.version, platform=sysconfig.get_platform(),
                    previous_manifest_sha256=digest(PRIOR / "manifest.json"),
                    p0_02_fingerprint=frozen, source=source,
                    source_archive=dict(path=archive.name, sha256=digest(archive)),
                    scenario_index_sha256=digest(OUT / "g0_cases.json"), runs=rows)
    write(OUT / "manifest.json", manifest)
    print("source", source["sha256"], "G0", manifest["g0"], flush=True)


if __name__ == "__main__":
    main()
