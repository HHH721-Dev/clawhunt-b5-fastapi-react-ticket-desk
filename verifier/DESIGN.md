# Verifier 设计说明与作者自查记录

## 定位

`verifier/` 与参考解**分开设计**：它只依据 `TASK.md` 的公开契约（HTTP 行为、页面文案、`data-testid`、可观察交互）编写，不 import 候选代码、不读取候选源码、不检查数据库文件、不依赖 React 内部状态或 CSS 类名。验证方式是黑盒的：

- API：真实启动候选后端（`uvicorn app.main:app`），用 `httpx` 发请求。
- UI：Playwright 启动真实无头 Chromium，访问候选后端托管的 `frontend/dist`，按 `data-testid` 与可见文字操作。
- 数据：启动时通过环境变量把 verifier 自带的 `seed_expected.json` 作为 `TICKETS_SEED_PATH` 注入，避免候选改动种子影响断言；数据库是每个测试独占的临时文件（`TICKETS_DB_PATH`）。
- 不依赖候选的测试环境或额外开关；错误与旧响应场景分别用 Playwright 请求拦截和 verifier 自带的延迟反向代理（`proxy.py`）模拟。

## 测试清单（27 项）

### `tests/test_api_contract.py`（14 项）

| 测试 | 覆盖 |
| --- | --- |
| `test_default_list_envelope_and_default_order` | 默认第 1 页、`page_size=10`、`created_desc` 顺序、信封字段与 `pages` |
| `test_pagination_and_bounds` | 翻页、越界页、`page`/`page_size` 边界与 `422` |
| `test_filters_and_search` | `status`/`priority` 精确、`q` 去空白/大小写/中文/标题或描述包含、组合筛选、空 `q` 不加过滤、无匹配 |
| `test_filters_apply_to_dynamically_created_data` | 新建后再按标题/描述/负责人/状态查询，防止硬编码种子 |
| `test_sorting_priority_and_updated` | `priority_desc`（高→低，同级 `created_at`/`id` 倒序）、`updated_desc`（更新后置顶） |
| `test_create_defaults_and_validation` | 创建 201、默认值、空白裁剪、空标题/非法优先级 422、负责人空白→未分配、统计变化 |
| `test_trim_before_length_limits` | 创建时 `title`/`description`/`assignee` 在裁剪后再判上限；首尾空白不妨碍 120/2000/40 边界通过 |
| `test_detail_and_not_found` | 详情 200/404、`422` 非整数 id |
| `test_health_spa_fallback_and_api_404` | `/api/health` 响应体；深链回退 index；`/api/*` 与 `/api` 返回 JSON 404；编码路径穿越不读出仓库外文件 |
| `test_patch_title_description_assignee_subset` | PATCH 分别更新 `title`、`description`、`assignee` 及组合；裁剪后 120/2000/40 边界也能更新；`version+1`、`updated_at` 刷新、未提供字段保持；空/超长 422 且不写入 |
| `test_patch_success_version_bump_and_conflict` | 状态/优先级部分更新、`version+1`、过期 `version` 409 且 `current` 为最新完整工单、必填 `version`、404/422 |
| `test_concurrent_updates_same_version` | 8 线程同版本并发 PATCH：恰好 1×200、7×409，最终 `version=2` |
| `test_comments_contract` | 已有评论读取、创建 201 与 id 递增、按时间/id 顺序、校验、404、空评论列表；作者 80/正文 2000 在裁剪后边界通过 |
| `test_stats_always_have_all_keys_and_reflect_changes` | 统计三状态三优先级键始终存在，创建/流转后数值变化 |

### `tests/test_api_extra.py`（2 项）

| 测试 | 覆盖 |
| --- | --- |
| `test_data_survives_server_restart` | 同一 SQLite 文件重启服务后，创建/更新/评论仍在，版本与统计正确，种子不重复 |
| `test_list_and_filter_stay_fast_with_many_tickets` | 创建 200 条后，10 次 `q` 查询与 `page=2&page_size=50&sort=priority_desc` 每次 < 0.8s，结果正确 |

### `tests/test_ui.py`（11 项）

| 测试 | 覆盖 |
| --- | --- |
| `test_initial_render` | 首屏：15 条/2 页/10 行、顺序、首行标题与状态/优先级文案、统计 6/5/4、上一页禁用 |
| `test_filters_use_server_params_and_reset_page` | 先翻页再筛选/搜索，发出请求带 `status/priority/q` 与 `page=1`，结果、总数、页信息同步；清空恢复 |
| `test_search_is_debounced` | 连续输入 `vpn` 只产生 1–2 次列表请求；按请求时间戳断言停止输入后至少 240ms 才发出，并得到结果 |
| `test_stale_response_does_not_overwrite_newer_query` | 先断言延迟的 `q=打印` 请求确实已发出，再输入 `vpn`；代理延迟 0.9s，旧响应到达后仍是 `vpn` 结果 |
| `test_pagination_uses_one_based_page_param` | 下一页请求 `page=2`、5 行、按钮状态；上一页回 `page=1` |
| `test_detail_save_updates_row_and_stats_and_persists` | 打开详情、展示既有评论、保存 PATCH 携带 `version`、行/统计/刷新后持久化 |
| `test_conflict_shows_banner_refreshes_and_retry_succeeds` | 外部先更新制造 409，显示冲突条、用 `current` 刷新详情与行、再重试用新版本成功 |
| `test_comment_posts_and_persists` | 评论 POST 体 `{author,body}`、列表追加、刷新与 API 侧持久化 |
| `test_create_resets_to_page_one_and_refreshes_totals` | 在第 2 页创建后回到第 1 页、弹窗关闭、总数 16、新行置顶、未解决统计 7、刷新后一致 |
| `test_list_error_shows_banner_and_retry_recovers` | 屏蔽列表请求时显示“加载失败”错误条而非空态；恢复后点重试成功、错误条消失 |
| `test_empty_state_only_for_successful_empty_result` | 成功的空结果显示“没有匹配的工单”、共 0 条、第 1/1 页、翻页禁用；清空后恢复 |

## 覆盖矩阵（需求 → 测试）

| 任务要求 | API 测试 | UI/交互测试 | 变体反证 |
| --- | --- | --- | --- |
| 既有行为不回归（默认列表、详情、创建、评论、统计） | 默认列表、详情、创建、评论、统计 | `test_initial_render`、`test_detail_save...`、`test_comment...` | starter 中默认列表、详情、创建、统计通过；评论新增的裁剪边界检查失败 |
| 筛选/搜索/排序 | filters、dynamic filters、sorting | filters+page reset、debounce、stale response | 硬编码搜索负例失败 |
| 字段裁剪后再校验上限 | trim-before-length | — | 不会把首尾空白算进 120/2000/40 上限 |
| PATCH 可更新 title/description/assignee | patch title/description/assignee subset | detail save | 忽略字段负例失败 |
| SPA 深链、`/api` 不被吞、静态文件越界 | health/SPA/API 404 与路径穿越检查 | 初始加载、详情深链相关断言 | 参考解与 alt 不提供仓库外文件 |
| 分页 1 起、页信息与按钮 | pagination/bounds | pagination、initial | starter 失败 |
| 乐观并发 409 + `current` | patch/conflict、并发 | conflict banner + retry | 无版本校验负例失败 3 项 |
| 评论 | comments | comment posts/persists | — |
| 统计实时刷新 | stats changes | create/detail/conflict 中的 stat 断言 | — |
| 防抖与旧响应竞态 | — | debounce、stale response | 无防抖/无守卫负例失败 2 项 |
| 错误与空态区分、重试 | — | error/retry、empty state | 吞错误负例失败 |
| 持久化 | restart | 多个刷新断言 | — |
| 轻量性能 | many tickets | — | 硬编码搜索负例在性能测试也失败 |
| 交互与文案契约 | — | 所有 UI 测试的 `data-testid`/中文文案 | alt 变体证明不绑定实现 |

## 独立性、稳定性与抗作弊

- **实现无关**：断言只针对 HTTP JSON、状态码、浏览器可见文本、`data-testid` 和实际发出的请求参数/方法/体积。`variants/alt_correct.patch` 用 Python 侧过滤/排序 + 进程锁替换 SQL 事务，用请求序号守卫替换 `AbortController`，27 项全过。
- **动态数据**：创建后再按新标题/描述/负责人/状态检索；并发、更新、评论、重启都对新建数据操作，硬编码种子答案不能通过。
- **种子防篡改**：verifier 用自带的 `seed_expected.json` 启动候选，候选改 `workspace/backend/data/seed_tickets.json` 不影响断言。
- **交互真实性**：筛选测试断言请求 URL 的 `status/priority/q/page`；翻页断言 `page=2`；保存断言 PATCH 与 `version`；评论断言请求体；防抖统计真实请求数；竞态测试通过真实延迟代理验证最终显示的是最后一次查询结果。
- **稳定性**：临时数据库、随机空闲端口、等待 `/api/health`；`expect_response` 与 Playwright 自动等待；防抖允许 1–2 次请求；延迟 0.9s 后再等 1.4s；默认 10s 超时；性能阈值 0.8s，215 条 SQLite 数据下留有余量，具体是否通过见运行日志。
- **负例区分度**：五个负例各自只触发目标断言（见 `VERIFICATION.md`），说明测试能定位到具体缺陷而不是一失败全失败。
- **非目标不限制**：不规定 SQL/ORM、组件拆分、状态库、样式方案、错误文案的其余细节（只要求包含任务规定的关键词与 `data-testid`）。

## 已知局限

- 性能阈值是轻量列表/搜索检查（215 条），不是高并发或大数据量压测。
- 只验证桌面视口 Chromium；不验证移动端布局与跨浏览器差异。
- 错误场景为前端网络失败（请求被 abort），不验证后端 5xx 文案；旧响应场景通过代理延迟，不要求候选提供测试开关。
- 不覆盖鉴权、多用户、部署与真实网络；这些在 `TASK.md` 的非目标里。
- 测试对中文文案与 `data-testid` 有明确要求，这是题型契约的一部分，候选需按 `TASK.md` 实现。

## 评审自查（对照验收 5 条）

1. **完整任务包**：`TASK.md`（要求与三轮反馈）+ `workspace/`（starter）+ `solution/solution.patch`（参考解）+ `verifier/`（验收），文件均可定位。
2. **独立可启动、稳定复现**：`verify.sh` 一条命令构建并跑测试；无 Docker/Postgres/外部服务；8 个候选的真实运行记录见 `VERIFICATION.md`，原始日志在 `verification/logs/`。
3. **verifier 设计/评审**：verifier 由任务作者编写，与参考解分开实现，只按公开契约做黑盒断言；27 项分三层（契约 API、持久化/性能、真实浏览器交互）；回归、边界、并发、错误、竞态、性能均有覆盖。**本项未满足“由工程师独立设计复核”：本文是作者自查记录，没有第二个真人工程师评审。**
4. **不完整实现与测试规避失败、不同正确实现通过**：5 个负例（含硬编码搜索规避、忽略可编辑字段）分别在对应测试失败；1 个结构不同的正确实现全过。
5. **来源与授权**：`SOURCES.md` 记录全部原创、合成数据、依赖许可、无生产数据/凭据/隐私；`LICENSE` 为 MIT。

说明：本评审为任务作者基于独立黑盒断言的自查（没有第二个真人工程师评审，也不是第三方评审）；独立性仅指 verifier 与参考解不共享实现、只依赖公开契约，并由 alt/负例运行结果验证。若平台要求“工程师独立复核”，仍需补一次真实的人工评审并记录姓名、日期与范围。
