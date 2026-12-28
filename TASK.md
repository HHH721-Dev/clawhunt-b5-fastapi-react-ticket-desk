# 任务：客服工单工作台接口联调（FastAPI + React）

> 难度：中等 ｜ 方向：全栈接口联调 ｜ 技术栈：FastAPI + SQLite + React + Vite
>
> 初始项目：`workspace/`（一个已经能启动、但前后端联调存在多处缺陷的客服工单工作台）
>
> 你的任务：在 `workspace/` 内完成修改，使下面的最终契约全部成立，并保持既有功能不回归。

---

## 1. 背景

「客服工单工作台」是内部 IT 服务台的小工具：后端 FastAPI + SQLite，前端 React + Vite，前端构建后由后端在同一个端口托管。

后端和前端由两个人分别开发。后端中途调整过列表接口的响应结构与参数，前端还停留在旧版约定；详情保存、评论、新建等流程也各自按旧约定写了一半。测试人员已经提了三轮反馈（见第 4 节），现在需要你作为联调负责人，把前后端契约对齐，并补齐后端确实缺失的能力，让三轮反馈里的现象全部消失。

项目可直接运行：

```bash
cd workspace/backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# 另开终端
cd workspace/frontend
npm install
npm run build
# 后端会自动托管 frontend/dist，浏览器访问 http://127.0.0.1:8000/
```

种子数据在 `backend/data/seed_tickets.json`（15 条工单、2 条评论）；SQLite 文件不存在时会自动建表并写入种子数据。

## 2. 必须保留的既有行为

这些行为在初始项目中已经是正确的，修改后不能回归：

1. `GET /api/health` → `200`，`{"status": "ok"}`。
2. `POST /api/tickets` 可创建工单：成功返回 `201` 与完整工单对象。
3. `GET /api/tickets/{id}` 可读取单个工单；不存在时 `404`，`{"detail": "ticket not found"}`。
4. `GET /api/stats` 返回 `by_status` 与 `by_priority` 两组计数。
5. 评论接口：`GET /api/tickets/{id}/comments` 返回 `{"items": [...]}`，`POST /api/tickets/{id}/comments` 接收 `{author, body}` 创建评论。
6. 环境变量语义：`TICKETS_DB_PATH`（SQLite 文件路径）、`TICKETS_SEED_PATH`（种子 JSON 路径）、`FRONTEND_DIST`（构建后的前端目录）。验收时会用临时数据库和**验收方自带的同内容种子副本**启动服务。
7. 前端仍由 `npm run build` 构建到 `frontend/dist`，后端在同一个端口托管 `/`（含 SPA 回退）；未知的 `/api` 与 `/api/*` 路径返回 `404` JSON，不能被 SPA 回退吞掉；SPA 只能从 `frontend/dist` 读取静态文件，不能借路径穿越读取该目录之外的文件。
8. 不修改 `backend/data/seed_tickets.json` 的内容；不改变技术栈（FastAPI + SQLite + React + Vite，SQLite 文件持久化）。

## 3. 最终契约

### 3.1 工单对象

```json
{
  "id": 1,
  "title": "打印机无法双面打印",
  "description": "三楼打印机卡纸后无法双面打印，单面打印正常。",
  "status": "open",
  "priority": "high",
  "assignee": "张三",
  "version": 1,
  "created_at": "2026-11-20T08:15:00.000000Z",
  "updated_at": "2026-11-20T08:15:00.000000Z"
}
```

- `status` 只能是 `open` / `in_progress` / `resolved`；`priority` 只能是 `low` / `medium` / `high`。
- `assignee` 是字符串；未分配时为 `"未分配"`。
- `version` 是乐观并发版本号，从 `1` 开始；`created_at` / `updated_at` 是 UTC ISO 8601 字符串。
- 不要求内部实现使用某个 SQL 写法或某个模块结构；只要求外部行为一致。

### 3.2 列表：`GET /api/tickets`

查询参数（全部可选，除分页外均可省略）：

| 参数 | 含义与约束 |
| --- | --- |
| `status` | 精确匹配，取值 `open` / `in_progress` / `resolved`；非法值返回 `422` |
| `priority` | 精确匹配，取值 `low` / `medium` / `high`；非法值返回 `422` |
| `assignee` | 精确匹配（包括 `"未分配"`） |
| `q` | 在 `title` 或 `description` 中做**大小写不敏感的包含匹配**；两端空白先去掉，去掉后为空等于不筛选；不做模糊拼写匹配 |
| `page` | 从 `1` 开始，默认 `1`；`< 1` 返回 `422` |
| `page_size` | 默认 `10`，范围 `1..50`；越界返回 `422` |
| `sort` | `created_desc`（默认）/ `priority_desc` / `updated_desc`；非法值返回 `422` |

排序规则：

- `created_desc`：`created_at` 降序，相同则 `id` 降序。
- `priority_desc`：优先级 `high` > `medium` > `low`，同优先级内 `created_at` 降序、再 `id` 降序。
- `updated_desc`：`updated_at` 降序，相同则 `id` 降序。

响应（`200`）：

```json
{"items": [/* 工单对象 */], "total": 15, "page": 1, "page_size": 10, "pages": 2}
```

- `total` 是**满足筛选条件的总数**，不是当前页条数。
- `pages = 0`（`total == 0`）或 `ceil(total / page_size)`。
- `page` 超出 `pages` 时返回 `200` 和空的 `items`，`total`、`pages`、`page`、`page_size` 仍如实返回。
- 前端展示的 `items` / `total` / `pages` 必须是服务端按这些参数算出来的，不能由前端自己拉全量再过滤分页。

### 3.3 创建：`POST /api/tickets`

请求体：

```json
{"title": "标题", "description": "描述", "priority": "high", "assignee": "张三"}
```

- `title` 必填，去除两端空白后不能为空，最长 120 字符；`description` 默认 `""`，去除两端空白后最长 2000 字符；`priority` 默认 `medium`；`assignee` 去除两端空白，空串回退为 `"未分配"`，最长 40 字符。长度均按裁剪后的值计算。
- 校验失败（空标题、类型错误、超长等）返回 `422`。
- 成功返回 `201`，新工单 `status` 固定为 `open`、`version` 为 `1`，`created_at == updated_at`。

### 3.4 详情：`GET /api/tickets/{id}`

- 存在返回 `200` + 完整工单；不存在返回 `404`，`{"detail": "ticket not found"}`。

### 3.5 更新与乐观并发：`PATCH /api/tickets/{id}`

请求体可包含 `title`、`description`、`status`、`priority`、`assignee` 中任意子集，并且**必须**包含 `version`（整数，`>= 1`）：

```json
{"status": "resolved", "version": 3}
```

- 服务端以请求里的 `version` 与当前工单版本比较，**原子地完成比较和更新**（同一个写事务，或等价的进程内串行化；不能先普通读取再无条件覆盖）：
  - 一致：应用本次提供的字段（未提供的字段保持不变），`version` 加 `1`，刷新 `updated_at`（`created_at` 不变），返回 `200` + 更新后的完整工单。
  - 不一致：不写入任何字段，返回 `409`，响应体为
    ```json
    {"detail": "version conflict", "current": { /* 数据库里最新的完整工单对象 */ }}
    ```
- 请求缺少 `version`、`version` 不是正整数、字段值非法：`422`。
- 提供字段的裁剪与长度校验同创建（例如首尾空白不计入 `title` 120、`description` 2000、`assignee` 40 的上限）。
  - 工单不存在：`404`，`{"detail": "ticket not found"}`。
- 同一个 `version` 的并发更新（例如两个客服同时点保存）必须**恰好一个成功、其余返回 409**。
- 不要求对 `title` 为 `null` 之类的边缘输入做特殊语义；验收只发送合法字段或非法边界值。

### 3.6 评论

- `GET /api/tickets/{id}/comments` → `200`，`{"items": [{"id","ticket_id","author","body","created_at"}, ...]}`，按 `id` 升序；工单不存在 → `404`，`{"detail": "ticket not found"}`。
- `POST /api/tickets/{id}/comments` 请求体 `{"author": "...", "body": "..."}`，两者必填、去空白后不能为空，长度按去空白后的值计算，`author` 最长 80、`body` 最长 2000；成功返回 `201` + 新评论对象；工单不存在 → `404`；校验失败 → `422`。

### 3.7 统计：`GET /api/stats`

```json
{"by_status": {"open": 6, "in_progress": 5, "resolved": 4},
 "by_priority": {"low": 3, "medium": 6, "high": 6}}
```

两组里三个键**始终都存在**（计数为 0 也要有键），计数随创建/更新实时变化。

### 3.8 前端行为

前端是单页 React 应用，构建后由后端同源托管。以下是验收会操作/观察的行为；文案、样式细节不要求，但 `data-testid` 与列出的文案必须保留或补齐。

#### 3.8.1 页面结构与 `data-testid`

| 元素 | `data-testid` | 要求 |
| --- | --- | --- |
| 统计数字 | `stats`、`stat-open`、`stat-in_progress`、`stat-resolved` | 三个数字分别显示对应状态的总数（服务端 `/api/stats`），文本就是数字 |
| 搜索框 | `search-input` | 文本框，值为当前搜索词 |
| 状态筛选 | `status-filter` | `<select>`，选项值 `""`、`open`、`in_progress`、`resolved` |
| 优先级筛选 | `priority-filter` | `<select>`，选项值 `""`、`high`、`medium`、`low` |
| 总数 | `total-count` | 文本为 `共 {total} 条` |
| 列表容器 | `ticket-list` | 内部是工单行 |
| 工单行 | `ticket-row` | 每行一个，带 `data-ticket-id="<id>"`；点击打开详情 |
| 行内状态/优先级标签 | `ticket-status`、`ticket-priority` | 状态显示 `待处理`/`处理中`/`已解决`；优先级显示 `低`/`中`/`高` |
| 空态 | `empty-state` | 列表请求**成功**且 `total == 0` 时显示，文本含 `没有匹配的工单` |
| 分页 | `prev-page`、`next-page`、`page-info` | `page-info` 文本为 `第 {page} / {max(pages,1)} 页`；首/末页对应按钮 `disabled` |
| 新建按钮 | `new-ticket-button` | 打开新建弹窗 |
| 新建弹窗 | `title-input`、`description-input`、`priority-select`、`submit-ticket` | 提交后创建并关闭弹窗 |
| 详情抽屉 | `ticket-detail`、`detail-title`、`detail-description`、`detail-status`、`detail-priority`、`save-ticket` | 点击行后打开；`detail-status`/`detail-priority` 是值为枚举原值（如 `in_progress`）的 `<select>` |
| 冲突提示 | `conflict-banner` | 保存收到 `409` 时出现，文本含 `冲突` |
| 评论 | `comment-list`、`comment-item`、`comment-author`、`comment-body`、`submit-comment` | 评论展示作者与正文；提交后列表立即出现新评论 |
| 加载错误 | `error-banner`、`retry-button` | 列表请求失败时显示 `error-banner`，文本含 `加载失败`；`retry-button` 点击后重新请求 |

#### 3.8.2 交互要求

1. **首屏**：加载 `/api/tickets?page=1&page_size=10&sort=created_desc`（不带筛选参数）与 `/api/stats`；渲染工单行、总数、页码、统计数字。
2. **筛选与搜索**：
   - 状态/优先级/搜索词变化后，向后端发送对应的 `status` / `priority` / `q` 参数，并把页码重置为 `1`。
   - 搜索输入停止 **300ms 左右（不少于 250ms）后才发请求**；快速连续输入不能每个按键都发一次列表请求。
   - **竞态安全**：筛选/搜索/翻页会连续发多个请求时，只允许最后一次请求的结果更新页面；先发但后到的旧响应不能覆盖新结果（可以用 `AbortController` 或请求序号，验收不关心用哪种）。
   - 列表必须显示服务端返回的 `items` / `total` / `pages`；筛选后总数和页码以服务端为准。
3. **分页**：`prev-page`/`next-page` 按 1 起始的 `page` 参数请求；末页 `next-page` 禁用、首页 `prev-page` 禁用；`page-info` 与列表同步。
4. **详情与评论**：点击行后读取 `GET /api/tickets/{id}` 与 `GET /api/tickets/{id}/comments`，显示标题、描述、当前状态/优先级和已有评论（种子评论要能看到）。
5. **保存与冲突**：
   - `save-ticket` 发送 `PATCH /api/tickets/{id}`，请求体带当前 `version`。
   - 成功：更新详情和对应列表行（不需要整页刷新），并刷新统计。
   - 收到 `409`：显示 `conflict-banner`，并用响应里的 `current` 刷新详情与列表行；用户再次保存时使用刷新后的新 `version`。
6. **评论**：发表评论发送 `{author, body}`，成功后新评论立即出现在 `comment-list` 中；刷新页面后仍能看到（已持久化）。
7. **新建**：提交成功后关闭弹窗，回到第 1 页并重新请求列表（默认排序下新工单应在第一行），总数和统计同步更新。
8. **错误与空态**：
   - 列表请求失败（网络错误/非 2xx）时显示 `error-banner`（含 `加载失败`）与 `retry-button`，**不能**显示 `empty-state`；点击 `retry-button` 重新请求，成功后渲染列表并移除错误提示。
   - 请求成功且 `total == 0` 时才显示 `empty-state`（含 `没有匹配的工单`）。

## 4. 三轮反馈记录（必须全部消除）

**第一轮（列表联调）**
- 页面打开后统计数字正常，但工单列表是空的，`共 0 条`、`第 1 / 1 页`；Network 里列表请求带 `page=0`，返回 `422`。
- 手动把 URL 改成 `page=1` 能看到响应，但前端仍显示空；响应里是 `items`，前端按 `tickets` 取值。
- 状态、优先级筛选选了没反应；搜索框输入后请求里是 `keyword`、`status_filter`，后端不认；筛选后页码也没有回到第 1 页。

**第二轮（写操作联调）**
- 点开工单详情能看到内容；改状态后点保存，请求是 `PUT /api/tickets/{id}`，返回 `405`，页面没有任何提示。
- 两个人同时保存同一张工单，后保存的直接覆盖了先保存的，没有任何冲突提示。
- 评论发不出去：前端提交的字段是 `text`，后端要 `body`，返回 `422`，前端没有任何提示。
- 新建工单后弹窗关闭了，但列表、总数、统计还是旧的，得手动刷新整页才能看到新工单。

**第三轮（交互与异常）**
- 搜索框每敲一个字就发一次列表请求；网络慢时，先输入的关键词结果会盖掉后输入的关键词结果。
- 后端挂掉或列表接口报错时，页面显示的是「暂无工单」，看不出是加载失败，也没有重试入口。
- 筛选后仍停在原来的第 2 页，`page=2` 的请求配上了新的筛选条件，结果不对。

## 5. 验收方式

- verifier（任务作者编写，与参考解分开实现）以黑盒方式运行：启动候选 `workspace/` 的后端（临时 SQLite + 自带种子副本），并用无头 Chromium 操作页面；只依赖第 3 节的外部契约与 `data-testid`，不读取候选源码、不要求特定内部结构。
- 覆盖：列表筛选/排序/分页、创建、详情、更新的乐观并发（含并发竞争、重启持久化）、评论、统计、前端首屏/筛选/分页/详情/冲突/评论/新建/错误重试/空态、搜索防抖与竞态、基本性能。
- 会用「初始工作区」「故意残缺的实现」「不同但正确的实现」分别验证 verifier 的区分能力；初始工作区和残缺实现必须失败，不同的正确实现必须通过。
- 验收方会构建前端（`npm run build`）并以同一端口启动；请保证干净环境下 `npm install && npm run build` 成功。

## 6. 非目标

- 不需要登录、权限、删除工单、附件、通知、富文本。
- 不要求移动端专门适配；桌面浏览器（1280×800）为主要验收尺寸。
- 不需要新增除上述之外的页面或路由；不要求修改数据库表结构。
