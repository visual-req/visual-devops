# Installation

## 依赖

- Git
- Node.js 18+
- npm
- Python 3.10+

## 安装 Dashboard 依赖

```bash
cd dashboard
npm install
```

## 安装 Backend 依赖

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
```

## 可选环境变量

```bash
export JENKINS_API_TOKEN="***"
export SONAR_TOKEN="***"
```
