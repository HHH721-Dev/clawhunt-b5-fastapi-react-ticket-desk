# 客服工单工作台（Ticket Desk）

内部 IT 服务台的工单管理页面：FastAPI + SQLite 后端，React + Vite 前端。

## 目录

- `backend/`：FastAPI 应用（`app/main.py` 路由、`app/repository.py` 数据访问、`app/db.py` SQLite 初始化与种子数据）。
- `frontend/`：React 单页应用。
- `backend/data/seed_tickets.json`：15 条种子工单和 2 条种子评论。

## 本地运行

后端（默认 8000 端口）：

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

前端开发模式（代理 `/api` 到 8000）：`cd frontend && npm install && npm run dev`。

也可以构建前端后由后端直接托管：`cd frontend && npm install && npm run build`，然后重启后端，访问 <http://127.0.0.1:8000/>。

## 环境变量

- `TICKETS_DB_PATH`：SQLite 文件路径，默认 `backend/data/tickets.db`（不存在时自动建表并写入种子数据）。
- `TICKETS_SEED_PATH`：种子 JSON 路径，默认 `backend/data/seed_tickets.json`。
- `FRONTEND_DIST`：构建后的前端目录，默认 `frontend/dist`。

## 已有测试

```bash
cd backend
python -m pytest tests -q
```
