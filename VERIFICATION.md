# 验证记录（真实运行）

本文件记录本任务包在制作环境中的**实际**运行命令与原始输出；所有结果均由 `verifier/` 的 27 个测试产生。文中的候选目录是 `/tmp` 下的临时副本：`git archive main workspace` 解出 starter，再按需 `git apply` 补丁；候选目录各自复制 `frontend/node_modules` 以避免重复联网安装。verifier 自身只通过 HTTP 和浏览器访问候选应用。

- 记录时间：2026-12-28（Asia/Shanghai）
- 参考解代码：`solution/solution.patch`（对应本地分支 `solution` 的提交 `381c004`）
- 验证环境：见 [`verification/env.txt`](verification/env.txt)，摘要：Ubuntu 24.04.5（aarch64 proot）、Python 3.12.15、Node v24.22.3、npm 11.19.1、Chromium 159.0.8154.6（Chrome for Testing）、pytest 9.2.0、httpx 0.29.0、Playwright 1.66.1、FastAPI 0.169.1、Uvicorn 0.58.0、Pydantic 2.14.4、Git 2.43.0。
- 不依赖 Docker / Postgres / 外网服务：应用使用 SQLite 临时文件，服务与浏览器均由 verifier 在本机启动。

## 复现方式

```bash
# 1) 建虚拟环境并安装应用与 verifier 依赖（一次性）
python3 -m venv .venv
.venv/bin/python -m pip install -r workspace/backend/requirements.txt -r verifier/requirements.txt

# 2) 构建候选 + 跑 verifier（starter）
VERIFY_PYTHON="$PWD/.venv/bin/python" ./verify.sh

# 3) 参考解候选
rm -rf /tmp/ticket-desk-solution && mkdir -p /tmp/ticket-desk-solution
git archive main workspace | tar -x -C /tmp/ticket-desk-solution
(cd /tmp/ticket-desk-solution && git apply "$OLDPWD/solution/solution.patch")
VERIFY_PYTHON="$PWD/.venv/bin/python" ./verify.sh /tmp/ticket-desk-solution/workspace

# 4) 变体：用相同方式解出 starter、应用 variants/<name>.patch，再 verify.sh
```

（`git archive main workspace` 依赖仓库历史；若只拿到工作树，也可以直接复制 `workspace/` 再应用补丁。`verify.sh` 在候选目录缺 `node_modules` 时会先 `npm ci`。）

## 结果汇总

| 候选 | 命令（`VERIFY_PYTHON` 指向上述 venv） | 实际结果 | 原始日志 |
| --- | --- | --- | --- |
| starter（初始工作区） | `./verify.sh /tmp/cand-starter/workspace` | **22 failed, 5 passed in 81.33s** | [`verification/logs/starter.log`](verification/logs/starter.log) |
| 参考解 | `./verify.sh /tmp/cand-solution/workspace` | **27 passed in 36.54s** | [`verification/logs/solution.log`](verification/logs/solution.log) |
| 另一种正确实现（alt） | `./verify.sh /tmp/cand-alt_correct/workspace` | **27 passed in 35.15s** | [`verification/logs/alt_correct.log`](verification/logs/alt_correct.log) |
| 负例：跳过版本校验 | `./verify.sh /tmp/cand-neg_no_conflict/workspace` | **3 failed, 24 passed in 36.50s** | [`verification/logs/neg_no_conflict.log`](verification/logs/neg_no_conflict.log) |
| 负例：不防抖/竞态 | `./verify.sh /tmp/cand-neg_no_debounce_race/workspace` | **2 failed, 25 passed in 37.87s** | [`verification/logs/neg_no_debounce_race.log`](verification/logs/neg_no_debounce_race.log) |
| 负例：吞错误显示空态 | `./verify.sh /tmp/cand-neg_error_swallowed/workspace` | **1 failed, 26 passed in 37.18s** | [`verification/logs/neg_error_swallowed.log`](verification/logs/neg_error_swallowed.log) |
| 负例：搜索硬编码种子（作弊） | `./verify.sh /tmp/cand-neg_hardcoded_search/workspace` | **2 failed, 25 passed in 32.50s** | [`verification/logs/neg_hardcoded_search.log`](verification/logs/neg_hardcoded_search.log) |
| 负例：PATCH 忽略可编辑字段 | `./verify.sh /tmp/cand-neg_ignored_fields/workspace` | **1 failed, 26 passed in 33.16s** | [`verification/logs/neg_ignored_fields.log`](verification/logs/neg_ignored_fields.log) |

**预期 vs 实际**：预期 starter 失败、参考解与 alt 全部通过、五个负例各自在对应测试上失败；上表是实际运行结果，二者一致。starter 的失败是题目设计的一部分（它就是要修的起点）。

## 原始输出摘录

### 参考解

```text
$ VERIFY_PYTHON=/root/workspace/平台/clawhunt/orders/20675/.venv/bin/python ./verify.sh /tmp/cand-solution/workspace
[verify] candidate: /tmp/cand-solution/workspace

> ticket-desk-frontend@1.0.0 build
> vite build
...
dist/index.html                   0.40 kB │ gzip:  0.30 kB
dist/assets/index-WwIrXHEY.css    2.97 kB │ gzip:  1.06 kB
dist/assets/index-CSFhDhYG.js   151.40 kB │ gzip: 48.68 kB
✓ built in 1.41s
...........................                                              [100%]
27 passed in 36.54s
```

### starter

```text
$ VERIFY_PYTHON=... ./verify.sh /tmp/cand-starter/workspace
...
22 failed, 5 passed in 81.33s (0:01:21)
```

失败项（全部 22 条，原始日志里带断言细节）：

```text
FAILED tests/test_api_contract.py::test_pagination_and_bounds
FAILED tests/test_api_contract.py::test_filters_and_search
FAILED tests/test_api_contract.py::test_filters_apply_to_dynamically_created_data
FAILED tests/test_api_contract.py::test_sorting_priority_and_updated
FAILED tests/test_api_contract.py::test_trim_before_length_limits
FAILED tests/test_api_contract.py::test_health_spa_fallback_and_api_404
FAILED tests/test_api_contract.py::test_patch_success_version_bump_and_conflict
FAILED tests/test_api_contract.py::test_patch_title_description_assignee_subset
FAILED tests/test_api_contract.py::test_concurrent_updates_same_version
FAILED tests/test_api_contract.py::test_comments_contract
FAILED tests/test_api_extra.py::test_list_and_filter_stay_fast_with_many_tickets
FAILED tests/test_ui.py::test_initial_render
FAILED tests/test_ui.py::test_filters_use_server_params_and_reset_page
FAILED tests/test_ui.py::test_search_is_debounced
FAILED tests/test_ui.py::test_stale_response_does_not_overwrite_newer_query
FAILED tests/test_ui.py::test_pagination_uses_one_based_page_param
FAILED tests/test_ui.py::test_detail_save_updates_row_and_stats_and_persists
FAILED tests/test_ui.py::test_conflict_shows_banner_refreshes_and_retry_succeeds
FAILED tests/test_ui.py::test_comment_posts_and_persists
FAILED tests/test_ui.py::test_create_resets_to_page_one_and_refreshes_totals
FAILED tests/test_ui.py::test_list_error_shows_banner_and_retry_recovers
FAILED tests/test_ui.py::test_empty_state_only_for_successful_empty_result
```

（starter 实际通过的 5 项为默认列表信封与排序、详情/404、创建默认值与校验、统计接口、重启持久化——这些是题目要求保留的既有行为。评论测试现在同时检查裁剪后 80/2000 边界，starter 的旧实现在这里失败；新增的裁剪、PATCH 字段与 SPA/API 回归也按预期失败。）

### 变体

```text
# alt_correct
27 passed in 35.15s

# neg_no_conflict
FAILED tests/test_api_contract.py::test_patch_success_version_bump_and_conflict
FAILED tests/test_api_contract.py::test_concurrent_updates_same_version
FAILED tests/test_ui.py::test_conflict_shows_banner_refreshes_and_retry_succeeds
3 failed, 24 passed in 36.50s

# neg_no_debounce_race
FAILED tests/test_ui.py::test_search_is_debounced
FAILED tests/test_ui.py::test_stale_response_does_not_overwrite_newer_query
2 failed, 25 passed in 37.87s

# neg_error_swallowed
FAILED tests/test_ui.py::test_list_error_shows_banner_and_retry_recovers
1 failed, 26 passed in 37.18s

# neg_hardcoded_search
FAILED tests/test_api_contract.py::test_filters_apply_to_dynamically_created_data
FAILED tests/test_api_extra.py::test_list_and_filter_stay_fast_with_many_tickets
2 failed, 25 passed in 32.50s

# neg_ignored_fields
FAILED tests/test_api_contract.py::test_patch_title_description_assignee_subset
1 failed, 26 passed in 33.16s
```

## 构建与启动实测

- 参考解前端构建：`npm run build` → `vite v5.4.11 ... ✓ 32 modules transformed ... ✓ built in 1.41s`（见上方原始输出）。
- 后端由 verifier 以 `python -m uvicorn app.main:app --host 127.0.0.1 --port <空闲端口>` 启动，环境变量 `TICKETS_DB_PATH=<临时文件>`、`TICKETS_SEED_PATH=<verifier 自带种子副本>`、`FRONTEND_DIST=<候选>/frontend/dist`，等待 `/api/health` 返回后开始测试；每个测试使用独立数据库与端口。
- 浏览器：`playwright` 启动 `/usr/local/bin/chromium`（`--no-sandbox`，headless），窗口 1280×800，`zh-CN` locale。

## 验收项对应

详见 [`verifier/DESIGN.md`](verifier/DESIGN.md) 的覆盖矩阵；与验收 5 条的对应摘要：

1. **完整 FastAPI+React 任务**：`TASK.md` + `workspace/`（starter，可独立启动）+ `solution/solution.patch`（参考解）+ `verifier/`（验收）。
2. **可独立启动、稳定复现**：`./verify.sh` 一条命令构建并运行；无外部服务；每个测试独立端口/数据库；真实运行 8 个候选如本文件所示。
3. **verifier 由工程师独立设计复核，覆盖功能与回归、正确性、性能与交互**：**未满足“工程师独立设计复核”**——verifier 由任务作者编写并自查，没有第二个真人工程师评审。覆盖本身：黑盒 HTTP/浏览器断言；`test_api_contract.py`、`test_api_extra.py`、`test_ui.py` 共 27 项；既有行为回归测试保留并扩展；性能阈值与浏览器交互（防抖、竞态、错误重试、冲突）覆盖。
4. **不完整实现与测试规避失败、不同正确实现通过**：5 个负例（含硬编码种子搜索的规避实现）分别在目标测试失败；`alt_correct` 采用完全不同的后端筛选/排序/锁与前端竞态保护实现，27 项全过。
5. **来源与授权**：`SOURCES.md` 说明全部原创、合成数据、无生产数据/凭据/隐私、依赖许可；`LICENSE` 为 MIT。

## 局限

- 性能检查是轻量阈值（215 条工单下列表/搜索 < 0.8s），用于发现明显退化，不是高并发压测；不同机器可能需要按预期阈值调整（本环境实测远低于阈值）。
- 浏览器测试只覆盖桌面视口 Chromium；不覆盖移动端布局。
- 错误场景通过 Playwright 拦截并 abort 列表请求模拟，不要求后端注入故障；旧响应场景用 verifier 自带的延迟反向代理模拟，不要求候选实现任何测试专用开关。
- 未测试认证/多用户/真实网络部署，这些不在本任务范围（见 `TASK.md` 非目标）。
- 验收项 3 要求的“工程师独立设计复核”没有完成：现有评审是任务作者自查，且 `brooks-review` 的复审来自另一个同模型只读子代理，不是真人工程师。若要满足该项，需补一次真实人工评审并留存姓名、日期和范围。
