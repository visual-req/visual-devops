输出格式（统一摘要）：

- Git
  - remote: <remote_name>
  - branch: <branch>
  - commit: <sha>
- Jenkins
  - job: <job_name>
  - build: <build_url>
  - result: <result|timeout|not_triggered>
- SonarQube（可选）
  - project: <project_key>
  - quality_gate: <OK|ERROR|not_configured>
  - metrics: <key=value, ...>

规则：

- 任何 token/密码都不能输出到日志或最终摘要
- 当失败时，摘要里仍必须包含可点击的 build URL（若可获得）
