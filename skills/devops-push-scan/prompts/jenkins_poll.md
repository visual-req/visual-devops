目标：轮询 Jenkins 构建状态直到完成或超时，并输出结果摘要。

输入：读取 `skills/devops-push-scan/config.yaml` 的 `jenkins.*`。

步骤：

1. 获取 build 信息接口：`.../api/json`（例如 `lastBuild/api/json` 或具体 build number）。
2. 以 `jenkins.poll_interval_seconds` 为间隔轮询，直到：
   - 构建完成（`building=false`），或
   - 超过 `jenkins.timeout_seconds`
3. 完成后输出：
   - result（SUCCESS/FAILURE/ABORTED/UNSTABLE 等）
   - build URL
   - 关键参数与时间信息（避免输出任何密钥）
4. 若失败或超时：给出可行动的排查建议（权限、job 路径、网络、参数缺失）。
