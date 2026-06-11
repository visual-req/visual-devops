# Dashboard

Dashboard 用于展示：

- Git 提交/推送历史（近 N 条）
- Git Graph（`git log --graph` 的可视化文本）
- Jenkins 最近一次构建状态
- SonarQube 质量门禁与关键指标（可选）

## 数据来源

- Git：在工程根目录执行本机 `git` 命令获取
- Jenkins：通过 Jenkins HTTP API 获取 `lastBuild` 信息
- SonarQube（可选）：通过 SonarQube API 获取 quality gate 与 measures

## 配置

默认读取：`skills/devops-push-scan/config.yaml`

## 技术栈

- 前端：Vue 3 + Ant Design Vue
- API：Python（Flask，`backend/app.py`）

## 启动

后端（先启动，默认 http://localhost:8787）：

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
python backend/app.py
```

前端开发模式（默认 http://localhost:5173，代理 `/api` 到 8787）：

```bash
cd dashboard
npm install
npm run dev
```

## 环境变量

- `JENKINS_API_TOKEN`：Jenkins API token（变量名可配置）
- `SONAR_TOKEN`：SonarQube token（变量名可配置）
