目标：从 SonarQube 拉取质量门禁与关键指标（可选），用于展示与门禁判断。

输入：读取 `skills/devops-push-scan/config.yaml` 的 `sonar.*`。

启用条件：

- `sonar.enabled: true`
- 环境变量存在：`sonar.token_env`

接口建议：

- 质量门禁：`/api/qualitygates/project_status?projectKey=<project_key>`
- 指标：`/api/measures/component?component=<project_key>&metricKeys=<metrics...>`

认证：

- SonarQube token 作为 Basic Auth 的用户名（`token:`），禁止打印 token

输出：

- quality gate（OK/ERROR）
- metrics（按配置列表输出）
- 若未启用或未配置：明确返回“未启用/未配置”的原因
