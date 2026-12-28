# 客服工单工作台接口联调 · 评测任务包

一道面向 AI 编程评测的全栈「接口联调」题：给一个能启动、但前后端契约多处对不上的 FastAPI + React 项目，要求在不回归既有功能的前提下完成联调，并补齐乐观并发（`409` + 最新工单）、搜索防抖、请求竞态保护、错误重试等真实工程能力。

交付给 ClawHunt 订单 **#20675**（平台任务 `#11662`，`FastAPI + React·接口联调·中等`）。

## 包里有什么

| 路径 | 内容 |
| --- | --- |
| [`TASK.md`](TASK.md) | 任务说明：背景、三轮客户反馈、完整 API/UI 契约、必须保留的既有行为、验收方式、非目标 |
| [`workspace/`](workspace/) | 初始工作区（starter）：可启动、可构建、已有 6 个通过的既有测试，联调缺陷保留 |
| [`solution/solution.patch`](solution/solution.patch) | 参考解补丁（对 starter 的标准 `git apply` 补丁，只改 `workspace/` 下 5 个文件） |
| [`solution/README.md`](solution/README.md) | 参考解说明与复现命令 |
| [`verifier/`](verifier/) | 与参考解分开实现的黑盒 verifier：pytest + httpx + Playwright（真实无头 Chromium）；评审为作者自查，无第二个真人工程师评审 |
| [`verifier/DESIGN.md`](verifier/DESIGN.md) | verifier 设计、覆盖矩阵、抗作弊分析与已知局限（作者自查记录） |
| [`variants/`](variants/) | 区分能力验证用例：5 个应失败的残缺/作弊实现 + 1 个不同但正确的实现 |
| [`VERIFICATION.md`](VERIFICATION.md) | 真机运行记录：环境版本、命令、实际输出、结果汇总 |
| [`verification/logs/`](verification/logs/) | 各候选实现的完整原始 pytest 日志 |
| [`verify.sh`](verify.sh) | 一键构建候选前端并对其运行 verifier |
| [`SOURCES.md`](SOURCES.md) | 来源、授权、数据说明 |
| [`LICENSE`](LICENSE) | 本仓库原创代码/文档/数据的 MIT 许可 |

## 快速运行

候选项目（starter）可以直接起：

```bash
cd workspace/backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd workspace/frontend
npm install && npm run build     # 产物 frontend/dist 由后端同端口托管
```

运行 verifier（Python 3.12 + 系统 Chromium，已在 `verification/env.txt` 记录实测版本）：

```bash
python -m pip install -r verifier/requirements.txt -r workspace/backend/requirements.txt
./verify.sh                      # 默认对 ./workspace 运行；starter 预期 FAIL
```

对参考解运行：

```bash
rm -rf /tmp/ticket-desk-solution && mkdir -p /tmp/ticket-desk-solution
git archive main workspace | tar -x -C /tmp/ticket-desk-solution
cd /tmp/ticket-desk-solution && git apply <repo>/solution/solution.patch
cd <repo>
./verify.sh /tmp/ticket-desk-solution/workspace    # 预期 PASS
```

`verify.sh` 会在候选目录内执行 `npm ci`（缺 `node_modules` 时）与 `npm run build`，然后由 `verifier/run.sh` 启动临时 SQLite + 自带种子副本，运行全部 27 个测试。verifier 不会读取候选源码，只通过 HTTP 与无头 Chromium 操作页面。

## 验证结果（实测）

| 候选 | 说明 | 结果 |
| --- | --- | --- |
| starter | 初始工作区 | **22 failed, 5 passed** |
| `solution/solution.patch` | 参考解 | **27 passed** |
| `variants/alt_correct.patch` | 不同内部实现（Python 侧筛选/排序、进程锁、请求序号竞态保护） | **27 passed** |
| `variants/neg_no_conflict.patch` | 不做版本校验 | 3 failed, 24 passed |
| `variants/neg_no_debounce_race.patch` | 搜索不防抖、不防旧响应覆盖 | 2 failed, 25 passed |
| `variants/neg_error_swallowed.patch` | 吞掉列表错误、误显示空态 | 1 failed, 26 passed |
| `variants/neg_hardcoded_search.patch` | 搜索硬编码种子关键词（规避测试） | 2 failed, 25 passed |
| `variants/neg_ignored_fields.patch` | PATCH 忽略 title/description/assignee | 1 failed, 26 passed |

完整命令、原始输出和逐条失败名见 [`VERIFICATION.md`](VERIFICATION.md)；原始日志在 [`verification/logs/`](verification/logs/)。

## 设计要点

- **真实项目形态**：不是从零写 demo。starter 是一个已经能跑的内部工具，后端、前端分别按不同版本的接口约定写，三轮反馈都对应真实联调中常见的字段名/响应结构/分页/错误处理不一致。
- **行为契约而非实现契约**：`TASK.md` 只规定 HTTP 行为、文案、`data-testid` 和可观察交互，不规定 SQL 写法、模块名或状态管理方式；alt 变体全部通过验证了这一点。
- **可独立复现**：无外网服务、无 Docker、无 Postgres 依赖；只需要 Python + Node + Chromium，临时 SQLite 文件与验收方自带的种子副本，每个测试独占端口与数据库。
- **抗投机**：动态创建后再筛选/搜索、重启持久化、并发同版本更新、前端请求参数断言、错误注入与旧响应延迟注入，使硬编码种子数据或前端假筛选无法蒙混过关。

## 来源与授权

见 [`SOURCES.md`](SOURCES.md)。所有任务文本、初始代码、参考解、种子数据与 verifier 均为本任务原创；无生产数据、真实凭据或个人隐私；原创内容采用 MIT 许可。运行时依赖（FastAPI、React、Vite、pytest、httpx、Playwright、Chromium 等）保持各自的开源许可，未在仓库内分发其源码。
