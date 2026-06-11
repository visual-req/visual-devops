# Getting Started

## 前置条件

- Node.js 18+（用于 Dashboard，需支持内置 `fetch`）
- Python 3.10+

## 配置

编辑配置文件：

- `skills/devops-push-scan/config.yaml`

默认已经配置为本地 mock 模式：

```bash
mock.base_url: http://127.0.0.1:8788
git.provider: auto
jenkins.provider: auto
sonar.provider: auto
```

如果切回真实服务，再按 `jenkins.auth.token_env` 与 `sonar.token_env` 设置环境变量。

## 启动 Dashboard

先启动 mock 服务（默认 `http://localhost:8788`）：

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
python mock_services/app.py
```

再启动后端（默认 `http://localhost:8787`）：

```bash
. .venv/bin/activate
python backend/app.py
```

再启动前端开发模式（默认 `http://localhost:5174`，代理 `/api` 到 8787）：

```bash
cd dashboard
npm install
npm run dev -- --port 5174
```

访问：http://localhost:5174

## 快速自检

- Git 数据：打开页面后应能看到提交历史与 git graph
- Jenkins 数据：应能看到 mock 最近一次构建状态
- Sonar 数据：应能看到 mock quality gate 与指标
