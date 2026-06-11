# Commands

## Dashboard（dashboard/）

在 `dashboard` 目录执行。

- `npm install`：安装依赖
- `npm run dev`：启动前端开发服务器（默认 http://localhost:5173，自动代理 `/api` 到 8787）
- `npm run build`：构建前端产物到 `dashboard/dist`
- `npm run preview`：预览构建产物（默认 http://localhost:4173）

## Backend（backend/）

在工程根目录执行。

- `python -m venv .venv`
- `. .venv/bin/activate`
- `pip install -r backend/requirements.txt`
- `python backend/app.py`：启动后端 API（http://localhost:8787）

## 环境变量

- `DEVOPS_CONFIG`：可选，覆盖默认配置路径（默认 `skills/devops-push-scan/config.yaml`）
