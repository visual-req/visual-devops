目标：把当前工作区的代码推送到远端，并输出可追踪的 commit 信息。

输入：读取 `skills/devops-push-scan/config.yaml` 的 `git.*`。

步骤：

1. 校验当前目录是 Git 仓库；若不是，停止并给出 `git init` 与 `git remote add` 的建议命令。
2. 运行 `git status --porcelain` 判断是否干净：
   - 若 `git.require_clean_worktree: true` 且有变更，停止并提示用户先提交或暂存。
3. 若 `git.auto_commit.enabled: true`：
   - 按 `git.auto_commit.add_paths` 执行 `git add`
   - 用 `git.auto_commit.message` 执行 `git commit -m`
4. 获取当前 commit SHA（例如 `git rev-parse HEAD`）。
5. 执行 `git push <git.remote_name> <git.branch>`，并附加 `git.push_options`（若有）。

输出：

- remote/branch
- commit SHA
- push 是否成功与错误原因（若失败）
