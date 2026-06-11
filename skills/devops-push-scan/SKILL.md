---
name: "devops-push-scan"
description: "推送代码并触发 Jenkins 代码扫描流水线。用户要求 git push、触发扫描、或发布/合并前做安全扫描与质量门禁时调用。"
---

# DevOps Push & Scan

该 skill 覆盖两类动作：

- Git：提交/推送到远端
- Jenkins：触发代码扫描流水线，并可等待完成拿到扫描结论

Jenkins、Git（以及可选的 SonarQube）配置统一从同目录的 `config.yaml` 读取；命令拆分后的提示词在 `prompts/` 目录下。

## 文件结构

- `skills/devops-push-scan/SKILL.md`
- `skills/devops-push-scan/config.yaml`
- `skills/devops-push-scan/prompts/`

## prompts（按命令拆分）

- `prompts/git_push.md`：检查工作区、可选 auto commit、执行 push
- `prompts/jenkins_trigger.md`：触发 Jenkins 扫描 job
- `prompts/jenkins_poll.md`：轮询 Jenkins 构建并汇总结果
- `prompts/sonar_fetch.md`：从 SonarQube 拉取质量门禁与关键指标（可选）
- `prompts/summary.md`：输出统一的结果摘要格式（commit、build url、gate）
