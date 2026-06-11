目标：触发 Jenkins 扫描流水线构建，并返回 build URL（或 queue item URL）。

输入：读取 `skills/devops-push-scan/config.yaml` 的 `jenkins.*`。

前置校验：

- 环境变量存在：`jenkins.auth.token_env`
- `jenkins.base_url`、`jenkins.job_name` 不为空

Jenkins API 约定：

- 触发端点：`<base_url>/<job_path>/<build_endpoint>`
- 其中 `<job_path>` 由 `jenkins.job_name` 按 `/` 分段后拼成 `job/<seg>/job/<seg>/...`
- `jenkins.parameters` 作为 build parameters 传入
- 认证：Basic Auth，用户名为 `jenkins.auth.user`，密码为对应 token

输出：

- queue item URL（若返回）
- 可能的 build URL（若可推导或可查询）
- 触发失败时的 HTTP 状态与错误摘要（禁止输出 token）
