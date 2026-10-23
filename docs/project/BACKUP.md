# Git、同步与备份

更新：2026-10-23（Asia/Shanghai），M111。日常修改按任务提交/同步；重要里程碑再做独立备份与恢复检查，避免每次小修改重复完整恢复。旧恢复事实保留在[项目日志](../../PROJECT_LOG.md)，精简前细则见[固定版本](https://github.com/fyc1996/physics_cultivation/blob/bb1757127b04906c8576e5bfb312721a2d384a13/docs/project/BACKUP.md)。

## 三层保存

| 层次 | 何时做 | 成功证据 |
|---|---|---|
| 本地Git提交 | 每个可恢复、可审查的小目标 | status/diff核对；提交SHA与任务状态 |
| 远端任务分支 | 提交后、离开临时环境或交接前 | 正常push成功，远端分支SHA与本地一致 |
| 独立bundle/ZIP及恢复 | 重要里程碑、结构迁移或大规模清理前后 | bundle验证、独立目录恢复、正确HEAD及相应检查 |

源码、设计库、资料及Git历史由Git覆盖；运行存档、日志、凭据、本机配置和忽略文件不在其中。大型素材引入时明确来源、许可及存储策略；使用LFS/外部素材存储后，另验证这些对象可恢复，不能仅凭bundle宣称全部资源已备份。

本地.backups与项目同盘，不能抵御磁盘损坏；临时云环境也可能消失。任务分支应及时同步，里程碑备份需复制到独立持久存储。外部目的地未配置时如实说明，不假称异地备份完成。不擅自清理旧备份或创建周期任务。

## 日常提交与同步

先按[协作流程](DEVELOPMENT_WORKFLOW.md)完成检查，查看git status与diff，只暂存明确文件。未验收完也可保存工作提交，但任务保持待验证。默认任务分支，不直接推main；合并、发布或标签范围以用户明确授权为准。

```bash
git status --short
git diff --check
git branch --show-current
git log -1 --oneline
```

确认当前确为本任务分支后：

```bash
git push -u origin HEAD
```

此命令把当前分支推到同名远端，执行前必须确认没有停在main。随后用git ls-remote或GitHub连接核对精确分支和SHA，记录本地提交/远端同步/CI分别是否成功。远端有新提交先检查再整合，不强推、不覆盖别人工作，不将人工快照根推成真实主线；历史snapshot分支保留但不上传覆盖main。

仓库远端为https://github.com/fyc1996/physics_cultivation.git；首次认证使用官方凭据机制，不把令牌写入文件/命令或对话。环境无认证/网络或权限受限时保存已完成工作和具体错误，不反复尝试覆盖权限。已有授权不消除平台权限限制。

## 创建里程碑备份

已有Windows脚本要求工作区干净，生成唯一命名的bundle和ZIP并验证bundle：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\backup.ps1
```

仅本次进程绕过脚本执行策略，不改变系统策略。Linux/无PowerShell环境可使用现有Git命令（先提交；每次选新目录，不能复用覆盖旧备份）：

```bash
git status --short
mkdir -p .backups
mkdir .backups/milestone-example
git bundle create .backups/milestone-example/repository.bundle --all
git bundle verify .backups/milestone-example/repository.bundle
git archive --format=zip --output=.backups/milestone-example/source.zip HEAD
```

`milestone-example`是示例名，已有则停止并选新名；命令逐条确认成功后再继续。bundle保存其引用可达的Git历史，不保存远端配置、钩子和凭据；ZIP只保存HEAD已跟踪源码。SQLite在线备份与SQL恢复用[内容维护命令](../../content/README.md)，数据库维护必须串行。

## 独立恢复检查

在新的空路径恢复，保留原项目，分支名替换成备份时记录的实际分支：

```bash
git clone --branch docs/example-task /absolute/path/repository.bundle /new/empty/restore-directory
git -C /new/empty/restore-directory rev-parse HEAD
git -C /new/empty/restore-directory status --short
```

核对恢复HEAD等于预期提交，进入恢复目录运行`python scripts/check.py`。当前无游戏运行时，不执行已删除的backend.main；未来游戏加入后，再补对应启动/加载验证。检查ZIP关键文件；需要确认完整快照时解压到另一空目录并执行同一检查。执行位置、实际命令、结果及未覆盖部分记交付或恢复回执。

bundle恢复后的origin指向本地bundle，若要继续开发须核对后改回真实远端。也可从GitHub正常克隆独立恢复；已有可恢复工作区不能被覆盖。恢复成功不等于游戏功能或性能已验证。
