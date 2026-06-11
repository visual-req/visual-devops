# Concept

## Skill（devops-push-scan）

该 skill 的目标是把“推送代码 + 触发扫描”作为一个可重复的 DevOps 动作。

- Git push：把本地代码推送到远端分支
- Jenkins scan：触发 Jenkins job 执行扫描/门禁
- SonarQube（可选）：读取质量门禁与关键指标用于汇总与展示

![Skill 概览](./assets/concept-skill-overview.svg)

## 配置分层

- 非敏感配置：写入 `skills/devops-push-scan/config.yaml`
- 敏感信息：只通过环境变量提供（Jenkins/Sonar token）

![配置分层](./assets/concept-config-layering.svg)

## Dashboard

Dashboard 分两部分：

- API 服务：`backend/app.py`，负责执行本机 git 命令并调用 Jenkins/Sonar API
- 前端 UI：Vue 3 + Ant Design Vue，通过 `/api/*` 获取数据并渲染

![Dashboard 数据流](./assets/concept-dashboard-dataflow.svg)

## 审计能力

审计用于回答“谁在什么时间做了什么变更/发布，并且带来什么影响”。

- 制品仓库审计：追踪构建产物（例如 jar/image）从生成、上传、下载到部署的关键记录（制品版本、仓库、发布者、时间、来源构建）。
- 配置文件审计：追踪 `config.yaml` 等配置的变更记录（差异、提交者、时间、变更原因），并能关联到对应的发布/扫描结果。
- 配置管理系统审计（如存在）：若配置不直接来自文件，而来自配置管理系统（例如 GitOps/配置中心），应接入其审计日志与变更历史（发布单、灰度、回滚、审批链）。

![审计能力概览](./assets/concept-audit.svg)
