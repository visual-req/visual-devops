# Workflow

## 1. 配置

- 编辑 `skills/devops-push-scan/config.yaml`
- 设置 Jenkins token 环境变量（以及可选的 Sonar token）

## 2. 启动 Dashboard

先启动后端（默认 http://localhost:8787）：

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
python backend/app.py
```

再启动前端开发模式（默认 http://localhost:5173，代理 `/api` 到 8787）：

```bash
cd dashboard
npm install
npm run dev
```

## 3. 在页面触发操作（按钮调用）

- 打开 Dashboard 页面
- 在“操作 / Actions”区域点击按钮触发：
  - Git push
  - 触发 Jenkins 扫描 job
  - 可选等待 Jenkins 完成并给出结果摘要

## 4. 可视化查看

- 在页面查看：
  - Git 提交历史与 graph
  - Jenkins 最近构建结果
  - SonarQube 质量门禁与指标（可选）
