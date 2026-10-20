# Git 与备份操作

## 范围与当前状态

本机制保存源代码、玩法配置、项目文档及 Git 提交历史。运行存档、日志、密钥和本机设置由 `.gitignore` 排除；GitHub 和本脚本不会备份这些文件。

GitHub 私有仓库连接状态、最新备份及恢复验证以 `PROJECT_LOG.md` 为准。仅建立本地提交不代表已上传 GitHub。本地 `.backups` 位于同一磁盘，应另行复制到其他介质才能抵御磁盘故障。

本项目 origin 为 `https://github.com/fyc1996/physics_cultivation.git`。2026-10-03 已通过 GitHub API 确认私有属性，完成官方登录、main 与基线标签上传，并从远端独立克隆验证恢复。本地 main 跟踪 origin/main。后续每次上传仍需核对结果，不能把本次成功当作未来提交已同步。

## 每个小目标完成时

1. 完成适当验证，更新任务表与项目日志。
2. 检查 `git status --short` 和 `git diff`，只提交属于本目标的文件；检查新增文件是否含凭据。
3. 使用明确文件路径 `git add`，再用 `git commit -m "目标说明"` 建立提交。
4. 远端已配置且身份验证成功时执行 `git push origin main`；需同步标签时执行 `git push origin --tags`。失败就记录尚未同步，不能宣称备份完成。
5. 执行本地备份脚本；稳定可玩版本用独立标签记录。

代码完成但尚未验收，可以提交并明确状态，不能标记为功能已完成。远端有别人新增的提交时，先检查差异再整合，不使用强制推送覆盖历史。

## 创建本地备份

在项目根目录执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\backup.ps1
```

`ExecutionPolicy Bypass` 仅允许本次进程执行本项目脚本，不更改系统执行策略；首次运行仍可能需要环境授权。脚本要求工作区没有未提交的非忽略改动，并生成两个文件：

- `.bundle`：所有本地分支与标签所能引用的 Git 历史，可用于恢复版本库；不保存远端配置、钩子或凭据。
- `.zip`：当前 HEAD 已跟踪文件的源码快照，可解压后直接查看。

脚本验证 bundle 格式，但完整恢复还需在独立目录 clone 并检查。失败时保留输出供诊断，失败产物不能视为有效备份。脚本不删除旧备份。

## 从备份恢复

选择新的空目标路径，保留原项目：

```powershell
git clone "D:\AI\physics_cultivation\.backups\实际文件名.bundle" "D:\AI\physics_cultivation-restored"
```

检查 `git log -1`、`git status` 和关键文件，进入恢复目录执行 `python -m backend.main`，确认能启动。bundle 恢复后 `origin` 指向本地 bundle；要恢复远端同步需将其改为实际 GitHub 仓库地址。

GitHub 备份成功后也可以在新目录通过 `git clone 实际仓库地址` 恢复。重新安装运行环境，再做启动和流程验证。

## GitHub 连接

创建私有空仓库后提供链接。连接方式为设置 `origin` 并推送 `main`；首次 HTTPS 推送通常通过 Git Credential Manager 完成登录。身份验证由用户在官方页面或系统凭据窗口操作，不把密码或令牌写入项目、日志或对话。

尚无周期性自动备份任务。当前使用每个小目标完成后的提交、同步与本地备份流程；如需定时备份，再另行配置和验证。

## 本轮恢复真实历史的接续

2026-10-20本轮已取回GitHub真实历史；确认远端main为797d44f、其文件树与原人工快照一致后，main从该真实提交正常接续累计设计文档。此前人工根及本地设计提交保留在`snapshot/main-pre-sync-cce41c4`，不推送该分支覆盖远端；本轮同步实际结果见PROJECT_LOG和DOC-SYNC-002。新bundle可能同时含main真实历史与该明确归档的本地历史，恢复后应以main和回执核对，不把归档分支当成远端main。
