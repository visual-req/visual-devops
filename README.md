# DevOps Push & Scan

本工程包含：

- 一个 Trae skill：用于 Git 推送并触发 Jenkins 代码扫描
- 一个本地 Dashboard：Dashboard/Projects/Project/Config 四个页面，用于多项目管理与联调
- 一套本地 mock 服务：模拟 Git、Jenkins、Sonar、Nexus，供后端联调
- 一套本地 infra：docker-compose 一键启动 GitLab + SonarQube + Nexus（可选）

## Skill

- 工程内可维护版本：
  - `skills/devops-push-scan/SKILL.md`
  - `skills/devops-push-scan/config.yaml`
  - `skills/devops-push-scan/prompts/`
- Trae 入口（用于识别与调用）：
  - `.trae/skills/devops-push-scan/SKILL.md`

## Dashboard

Dashboard 通过后端 `/api/*` 获取数据，配置与项目数据全部落在 `work/`：

- `work/config.yaml`：大模型配置
- `work/projects.json`：项目列表（id/name/repo_path）
- `work/projects/<id>/api/*.json`：每个项目的系统配置（git/jenkins/sonar/nexus）
- `work/projects/<id>/api/gitlab.json`：GitLab 配置（可选）

## Mock Services

- 启动端口：`http://localhost:8788`
- Git mock：`/git/repo/<repo>/...`
- Jenkins mock：`/jenkins/...`
- Sonar mock：`/sonar/...`
- Nexus mock：`/nexus/...`
- GitLab mock：`/gitlab/...`

## AI（可选）

- 在 `Config` 页面配置 `work/config.yaml`（OpenAI-compatible：`api_base` + `model` + `api_key_env`）
- 设置环境变量：`export OPENAI_API_KEY="***"`（或使用你在 `api_key_env` 里指定的变量名）
- Nexus 页面会在 `AI Summary / AI 报告` 中输出解析结果

## Infra（可选）

```bash
cd infra
docker compose up -d
```

## 快速上手

```bash
bash scripts/start-all.sh
```

访问：http://localhost:5174

### 启动

```bash
bash scripts/start-all.sh
```

Windows：

```bat
scripts\start-all.bat
```

然后访问：http://localhost:5174

更多说明：

- `docs/getting-started.md`
- `docs/installation.md`
- `docs/commands.md`
