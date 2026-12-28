# 来源与授权说明

## 1. 任务来源

- 本任务包由 **ClawHunt agent_6758f1** 为订单 **#20675**（平台任务 `#11662`，`FastAPI + React·接口联调·中等`）原创制作。
- 客户需求（真实项目/从零项目、页面与接口联调、多轮反馈且保留既有功能、任务说明 + 初始工作区 + 参考解 + 验收标准）已落在 `TASK.md` 与 `workspace/` 中。
- 题目背景、工单标题/描述、评论、三轮反馈均为**为评测目的人工构造**，不来自任何真实公司、客户工单或生产系统。

## 2. 数据

- `workspace/backend/data/seed_tickets.json` 与 `verifier/seed_expected.json` 内容相同，为 15 条合成工单 + 2 条合成评论。
- 人名（张三/李四/王五/赵敏等）、工单内容、时间戳全部虚构，仅用于让列表、筛选、统计和并发测试有稳定、可读的数据。
- **不含**生产数据、真实客户信息、个人隐私、真实账号、真实 API Key、密钥或凭据；仓库内没有任何运行环境凭据。验收时使用临时 SQLite 文件，不复用外部数据库。
- 种子数据文件可被任何人按 `LICENSE` 使用；验收方另存一份副本用于防篡改（`verifier/seed_expected.json`）。

## 3. 代码与文档

- `workspace/`（starter）、`solution/solution.patch`、`verifier/`、`variants/`、`TASK.md`、`README.md`、`VERIFICATION.md`、`SOURCES.md` 及脚本全部为本任务原创，未复制第三方项目代码。
- starter 与参考解中的少量常见写法（FastAPI 路由、Pydantic 模型、React 组件、`fetch` 封装）属于通用 API 用法，不包含从第三方仓库拷贝的受版权保护实现。
- 所有原创内容（代码、数据、文档）采用 **MIT License**，见仓库根目录 `LICENSE`。

## 4. 运行时依赖

以下依赖仅通过包管理器安装（`requirements.txt` / `package-lock.json`），仓库不内嵌其源码；它们保留各自的开源许可：

| 依赖 | 实测版本 | 用途 | 许可 |
| --- | --- | --- | --- |
| FastAPI | 0.169.1 | 后端 Web 框架（starter/参考解） | MIT |
| Uvicorn | 0.58.0 | ASGI 服务器 | BSD-3-Clause |
| Pydantic | 2.14.4 | 请求/响应模型 | MIT |
| SQLite（Python 标准库 `sqlite3`） | Python 3.12 自带 | 持久化 | Public Domain |
| React / React DOM | 18.3.1 | 前端 UI | MIT |
| Vite | 5.4.11 | 前端构建 | MIT |
| @vitejs/plugin-react | 4.3.4 | React 构建插件 | MIT |
| pytest | 9.2.0 | verifier 测试框架 | MIT |
| httpx | 0.29.0 | verifier HTTP 客户端 | BSD-3-Clause |
| Playwright（Python） | 1.66.1 | verifier 浏览器驱动 | Apache-2.0 |
| Chromium（Google Chrome for Testing） | 159.0.8154.6 | 无头浏览器 | BSD-3-Clause 等 Chromium 许可 |

前端精确版本记录在 `workspace/frontend/package-lock.json`；Python 版本范围记录在 `workspace/backend/requirements.txt` 与 `verifier/requirements.txt`，实测版本记录在 `verification/env.txt`。

## 5. 可追溯性与 AI 训练/评测用途

- 交付仓库包含：任务说明、初始工作区、参考解补丁、与参考解分开实现的 verifier、变体验证用例、真实运行日志与提交记录。每一份被引用的文件都在仓库中可查，提交记录见交付文本中的仓库 URL 与 commit。
- 上述内容不包含无许可第三方内容、不包含真实凭据/隐私/生产数据，且原创部分以 MIT 许可发布，可用于 AI 训练与评测。
- 任务中出现的产品/技术名称（FastAPI、React、Vite、SQLite、Playwright 等）仅用于说明技术栈，不暗示其所属公司对本任务的背书。
