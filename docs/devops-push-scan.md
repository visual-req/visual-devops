# devops-push-scan

## 目录

- `skills/devops-push-scan/SKILL.md`
- `skills/devops-push-scan/config.yaml`
- `skills/devops-push-scan/prompts/`

## 配置

配置文件为 `skills/devops-push-scan/config.yaml`。

- Git：`git.provider`、`git.base_url`、`git.repo`、`git.remote_name`、`git.branch`、`git.require_clean_worktree`、`git.auto_commit.*`
- Jenkins：`jenkins.base_url`、`jenkins.job_name`、`jenkins.auth.*`、`jenkins.parameters`
- SonarQube（可选）：`sonar.enabled`、`sonar.base_url`、`sonar.project_key`、`sonar.token_env`、`sonar.token_value`、`sonar.metrics`

敏感信息只通过环境变量传入：

- Jenkins token：`jenkins.auth.token_env`
- Sonar token：`sonar.token_env`

## Mock 联调

- 默认配置为“自动回退”：配置不全或不可连通时自动切到本地 mock 服务（由 `mock.base_url` 指定）
- Git mock 入口：`http://127.0.0.1:8788/git/repo/default/...`
- Jenkins mock 入口：`http://127.0.0.1:8788/jenkins/...`
- Sonar mock 入口：`http://127.0.0.1:8788/sonar/...`
- 启动顺序：`mock_services/app.py` -> `backend/app.py` -> `dashboard`
