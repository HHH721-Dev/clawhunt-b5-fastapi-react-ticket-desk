# 参考解

`solution.patch` 是对 starter（`workspace/`）的标准 `git apply` 补丁，只修改 5 个文件，共 241 insertions / 72 deletions（提交 `381c004`，diff 统计见下）。

## 应用

在仓库根目录（与 `workspace/` 同级）执行：

```bash
git apply solution/solution.patch
```

或在临时副本中：

```bash
rm -rf /tmp/ticket-desk-solution && mkdir -p /tmp/ticket-desk-solution
git archive main workspace | tar -x -C /tmp/ticket-desk-solution
(cd /tmp/ticket-desk-solution && git apply "$OLDPWD/solution/solution.patch")
./verify.sh /tmp/ticket-desk-solution/workspace
```

## 改动摘要

| 文件 | 改动 |
| --- | --- |
| `workspace/backend/app/models.py` | 新增 `Sort = Literal["created_desc","priority_desc","updated_desc"]`（列表排序参数） |
| `workspace/backend/app/repository.py` | 列表支持 `assignee` 精确、`q` 去空白后按标题/描述不区分大小写包含匹配（`LIKE ... ESCAPE '\'`）、`sort` 三种排序；更新改为 `BEGIN IMMEDIATE` 内检查 `version`、带 `WHERE version = ?` 更新，冲突抛出携带最新数据的 `VersionConflict` |
| `workspace/backend/app/main.py` | 列表路由新增 `assignee`/`q`/`sort` 参数；更新路由捕获 `VersionConflict`，返回 `409 {"detail":"version conflict","current": <最新工单>}` |
| `workspace/frontend/src/api.js` | 列表参数名改为 `status/priority/assignee/q/page/page_size/sort`，支持 `signal`；更新改用 `PATCH`；评论体 `{author, body}` |
| `workspace/frontend/src/App.jsx` | 页码 1 起；搜索 300ms 防抖；`AbortController` + alive 防旧响应覆盖；加载/错误/重试/空态分离；筛选或搜索更改重置到第 1 页；创建后回到第 1 页并刷新列表/统计/总页数；详情保存发送 `{status, priority, version}`；`409` 时用 `err.body.current` 刷新详情与列表行、显示冲突条并刷新统计；评论提交后追加并清空输入；补齐 `TASK.md` 要求的全部 `data-testid` 与中文文案 |

未改动种子数据、数据库结构、既有路由语义和 `workspace/backend/tests/test_existing.py` 覆盖的行为。

## 为什么这是正确的

- 后端保证：列表过滤/分页/排序信封、创建、详情、评论、统计、乐观并发（同一 `version` 并发提交只有一个成功，其余 `409` 且带最新 `current`）、重启后数据持久化。
- 前端保证：所有列表请求都带 1 起页码与 `page_size`；筛选/搜索走服务端参数；搜索防抖且旧响应不会覆盖新结果；错误显示错误条并可重试，只有成功的空结果才显示空态；冲突时提示、刷新并允许用新版本重试；更新与创建后列表/统计/页码保持一致。
- 验证结果：`./verify.sh` 对应用补丁后的副本输出 **27 passed**，见 [`../VERIFICATION.md`](../VERIFICATION.md)。`variants/alt_correct.patch` 用完全不同的实现同样 27 项通过，说明测试检查的是行为而非参考解的内部写法。

## 不是唯一解

verifier 只依赖 `TASK.md` 的公开契约（HTTP、文案、`data-testid`、可观察交互），不检查 SQL、模块名或 React 内部状态。`variants/alt_correct.patch` 把后端改为 Python 侧筛选/排序 + 进程锁、前端改为请求序号守卫，同样全部通过。

## 实测 diff 统计

```text
 workspace/backend/app/main.py       |   29 +++++--
 workspace/backend/app/models.py     |   55 ++++++++-----
 workspace/backend/app/repository.py |   57 ++++++++++++-
 workspace/frontend/src/App.jsx      |  155 +++++++++++++++++++++++++++++-------
 workspace/frontend/src/api.js       |   17 ++--
 5 files changed, 241 insertions(+), 72 deletions(-)
```
