# Manual

## 配置文件

- `skills/devops-push-scan/config.yaml`

关键配置：

- `mock.base_url`：mock 服务入口（默认 `http://127.0.0.1:8788`）
- `git.*`：支持 `provider: auto|local|mock`，`auto` 会优先使用本地 git 仓库，不可用时切到 mock
- `jenkins.*`：支持 `provider: auto|real|mock`，`auto` 在“未配置/不可连通”时自动切到 mock
- `sonar.*`：支持 `provider: auto|real|mock`，`auto` 在“未配置/不可连通”时自动切到 mock

## 环境变量

- Jenkins：由 `jenkins.auth.token_env` 指定（默认 `JENKINS_API_TOKEN`）
- SonarQube（可选）：由 `sonar.token_env` 指定（默认 `SONAR_TOKEN`）
- 使用 mock 默认不需要额外环境变量

## Dashboard 数据来源

- Git：`git.provider=local` 时在本机执行 `git`；`git.provider=mock` 时通过 HTTP 读取模拟仓库
- Jenkins：读取 `lastBuild/api/json`，触发 `buildWithParameters`
- SonarQube（可选）：读取质量门禁与 measures

## 常见问题

- Jenkins 401/403：检查 token 与用户名，确认使用了 `token_env` 或 `token_value`
- Jenkins job 404：检查 `jenkins.job_name` 的 folder/job 路径是否正确
- Sonar 没数据：确认 `sonar.enabled: true` 且 `project_key` 与 token 配置正确
- 看不到 mock 数据：确认 `mock_services/app.py` 已启动，且监听 `8788`
