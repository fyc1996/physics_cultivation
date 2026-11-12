"""Build the P1-06 R01 Windows verification and release from the NPC project root."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from runpy import run_path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from npc_training.versioning import fingerprint, frozen_contract


OUT = Path("history/p1_06_r01_verification")
PRIOR = Path("history/p1_06_savegame_verification")
PACKAGE = OUT.parent / "p1_06_r01_release.zip"
RELEASE = "npc_v6_5 / P1-06-R01"
EXPECTED_CHANGES = {"P1_06_SAVEGAME.md", "history/README.md", "npc_training/savegame.py", "p1_tests/test_savegame.py"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_checksums(directory):
    checksums = (directory / "SHA256SUMS.txt").read_text(encoding="utf-8")
    for line in checksums.splitlines():
        sha, name = line.split("  ", 1)
        assert sha == digest(directory / name), name


def write_report(manifest):
    labels = {
        "savegame": "P1-06 存档专项", "p1": "P1 全量", "p0": "P0 全量", "schema": "Schema",
        "world": "World", "scenario": "Scenario", "acceptance": "Acceptance", "freeze": "P0-02 冻结核验",
        "posix_directory_sync": "POSIX 路径故障注入及 Windows 降级",
        "headless_20": "20 人无渲染存档续跑", "cross_process": "跨进程恢复与决策回放",
    }
    table = "\n".join(
        f"| {labels[row['name']]} | {row['actual_tests'] or 1} | 0 | [{row['log']}]({row['log']}) |"
        for row in manifest["runs"]
    )
    text = f"""# P1-06 R01 正式验收

**验收通过。** 发布版本为 {RELEASE}，开发基线为 20261206-123327。使用 Windows CPython 3.12.4 执行，P1-06 首轮报告及证据保持原样。

## 持久性与故障覆盖

- 文件 `flush()` 和文件 `fsync()` 均先于 `os.replace()`。POSIX 在替换前打开父目录，替换完成后同步目录项。
- 文件同步、父目录打开或替换失败时，原档逐字节一致且能正常读取，临时文件清理完毕。取消故障注入后可以重新保存并恢复。
- 目录同步报告不支持的错误码时保留文件同步与原子替换。模拟运行覆盖 `EINVAL`、`ENOTSUP` 及 `EOPNOTSUPP`。
- 替换后目录同步发生 `EIO` 时验证 `SaveDurabilityError`、错误号、目标路径、读回新档的世界快照及后续正常保存恢复。此时新档已提交，断电后的目录项持久性尚未确认。
- Windows 通过真实文件同步、原子替换和恢复读取验证。POSIX 路径通过故障注入验证控制流和状态。本次执行环境为 Windows，未执行原生 POSIX 文件系统同步验证与实机断电测试。

## 最终回归

| 检查 | 通过 | 失败 | 原始日志 |
| --- | ---: | ---: | --- |
{table}

独立的 20 人无渲染测试在进行中存档，恢复后完成 10 次研习和 10 次练功，复提决策未追加权威事件。跨进程测试逐项比对连续运行与读档续跑的快照、权威事件、个人观察、回执、评分日志及随机流。专项均纳入完整 P1 测试，表中数量有重叠。

## 发布指纹

| 对象 | SHA-256 |
| --- | --- |
| 90 个登记源码文件聚合 | `{manifest['source']['sha256']}` |
| 源码 ZIP | `{manifest['source_archive']['sha256']}` |
| P0-02 冻结指纹 | `{manifest['p0_02_fingerprint']['sha256']}` |

[发布清单与实际命令](manifest.json) · [源码 ZIP](source.zip) · [源码逐项指纹](SOURCE_SHA256SUMS.txt) · [归档逐项指纹](SHA256SUMS.txt) · [完整发布包](../p1_06_r01_release.zip) · [首轮历史验收](../p1_06_savegame_verification/report.md)
"""
    (OUT / "report.md").write_text(text, encoding="utf-8", newline="\n")


def main():
    assert sys.platform == "win32" and sys.implementation.name == "cpython"
    assert sys.version_info[:3] == (3, 12, 4)
    prior = load(PRIOR / "manifest.json")
    verify_checksums(PRIOR)
    previous_fingerprint = digest(PRIOR / "SHA256SUMS.txt")
    frozen = frozen_contract()["fingerprint"]
    assert frozen == prior["p0_02_fingerprint"]
    current = fingerprint(Path.cwd(), prior["source"]["files"])
    assert len(current["files"]) == 90
    assert {name for name, sha in prior["source"]["files"].items() if current["files"][name] != sha} == EXPECTED_CHANGES

    legacy = run_path(str(PRIOR / "run_verification.py"))
    run = legacy["run"]
    run.__globals__["OUT"] = OUT
    checks = dict(legacy["CHECKS"])
    checks["savegame"] = (16, checks["savegame"][1])
    checks["p1"] = (236, checks["p1"][1])
    checks.update({
        "posix_directory_sync": (7, ["-m", "unittest", "p1_tests.test_savegame.SaveDurabilityTest", "-v"]),
        "headless_20": (1, ["-m", "unittest", "p1_tests.test_savegame.SaveGameTest."
                            "test_twenty_npcs_resume_utility_work_and_keep_decision_ids", "-v"]),
        "cross_process": (1, ["-m", "unittest", "p1_tests.test_savegame.SaveGameTest."
                               "test_cross_process_trade_and_rule_decisions_match_uninterrupted_replay", "-v"]),
    })
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, checks.items()))
    for row in results:
        print(row["name"], row["status"], row["actual_tests"], row["exit_code"], flush=True)
    assert all(row["status"] == "passed" for row in results)
    assert frozen == load(OUT / "freeze.txt")
    assert current == fingerprint(Path.cwd(), current["files"])
    verify_checksums(PRIOR)
    assert digest(PRIOR / "SHA256SUMS.txt") == previous_fingerprint

    archive = OUT / "source.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as output:
        for name in current["files"]:
            output.write(name, name)
    with ZipFile(archive) as output:
        assert len(output.namelist()) == 90
        assert {n: hashlib.sha256(output.read(n)).hexdigest() for n in output.namelist()} == current["files"]
    manifest = dict(stage="P1-06", revision="R01", release=RELEASE, baseline="20261206-123327", status="passed",
                    tasks={f"R01-0{i}": "passed" for i in range(1, 6)},
                    environment=dict(python=sys.version, platform=sys.platform, executable=sys.executable),
                    p0_02_fingerprint=frozen, source=current,
                    prior_manifest_sha256=digest(PRIOR / "manifest.json"), prior_checksums_sha256=previous_fingerprint,
                    source_archive=dict(path=archive.name, sha256=digest(archive)), runs=results,
                    limits=dict(native_posix={"status": "not_run", "reason": "Windows host; POSIX branch tested by mocks"},
                                physical_power_loss={"status": "not_run", "reason": "Software fault injection only"}))
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "SOURCE_SHA256SUMS.txt").write_text(
        "".join(f"{sha}  {name}\n" for name, sha in current["files"].items()), encoding="utf-8", newline="\n")
    write_report(manifest)
    members = sorted(
        [OUT / name for name in ("manifest.json", "report.md", "SOURCE_SHA256SUMS.txt", "run_verification.py", "source.zip")]
        + [OUT / row["log"] for row in results]
    )
    checksum_file = OUT / "SHA256SUMS.txt"
    checksum_file.write_text("".join(f"{digest(path)}  {path.name}\n" for path in members),
                             encoding="utf-8", newline="\n")
    verify_checksums(OUT)
    members.append(checksum_file)
    with ZipFile(PACKAGE, "w", ZIP_DEFLATED) as output:
        for path in members:
            output.write(path, path.name)
    with ZipFile(PACKAGE) as output:
        assert len(output.namelist()) == len(members)
        assert all(hashlib.sha256(output.read(path.name)).hexdigest() == digest(path) for path in members)
    PACKAGE.with_suffix(".zip.sha256").write_text(f"{digest(PACKAGE)}  {PACKAGE.name}\n",
                                                    encoding="ascii", newline="\n")
    print("source", current["sha256"], "package", digest(PACKAGE), flush=True)


if __name__ == "__main__":
    main()
