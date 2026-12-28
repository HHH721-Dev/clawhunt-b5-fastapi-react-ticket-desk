import { useEffect, useState } from 'react'

import {
  addComment,
  createTicket,
  fetchComments,
  fetchStats,
  fetchTicket,
  fetchTickets,
  updateTicket,
} from './api.js'

const PAGE_SIZE = 10
const SEARCH_DEBOUNCE_MS = 300
const STATUS_LABEL = { open: '待处理', in_progress: '处理中', resolved: '已解决' }
const PRIORITY_LABEL = { low: '低', medium: '中', high: '高' }

export default function App() {
  const [tickets, setTickets] = useState([])
  const [total, setTotal] = useState(0)
  const [pages, setPages] = useState(0)
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('')
  const [priority, setPriority] = useState('')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [reloadTick, setReloadTick] = useState(0)

  const [detail, setDetail] = useState(null)
  const [comments, setComments] = useState([])
  const [commentAuthor, setCommentAuthor] = useState('')
  const [commentBody, setCommentBody] = useState('')
  const [conflict, setConflict] = useState(null)
  const [actionError, setActionError] = useState(null)

  const [showCreate, setShowCreate] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [newDescription, setNewDescription] = useState('')
  const [newPriority, setNewPriority] = useState('medium')
  const [formError, setFormError] = useState(null)

  useEffect(() => {
    fetchStats()
      .then(setStats)
      .catch(() => {})
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(timer)
  }, [search])

  useEffect(() => {
    const controller = new AbortController()
    let alive = true
    setLoading(true)
    fetchTickets({
      status,
      priority,
      q: debouncedSearch,
      page,
      pageSize: PAGE_SIZE,
      sort: 'created_desc',
      signal: controller.signal,
    })
      .then((data) => {
        if (!alive) return
        setTickets(data.items || [])
        setTotal(data.total || 0)
        setPages(data.pages || 0)
        setError(null)
        setLoading(false)
      })
      .catch((err) => {
        if (!alive || err.name === 'AbortError') return
        setError(err.message || '请求失败')
        setLoading(false)
      })
    return () => {
      alive = false
      controller.abort()
    }
  }, [status, priority, debouncedSearch, page, reloadTick])

  function refreshStats() {
    fetchStats()
      .then(setStats)
      .catch(() => {})
  }

  function changeStatusFilter(value) {
    setStatus(value)
    setPage(1)
  }

  function changePriorityFilter(value) {
    setPriority(value)
    setPage(1)
  }

  function changeSearch(value) {
    setSearch(value)
    setPage(1)
  }

  async function openTicket(row) {
    setConflict(null)
    setActionError(null)
    try {
      const [ticket, commentList] = await Promise.all([
        fetchTicket(row.id),
        fetchComments(row.id),
      ])
      setDetail(ticket)
      setComments(commentList.items || [])
    } catch (err) {
      setActionError(err.message || '加载详情失败')
    }
  }

  async function handleSave() {
    if (!detail) return
    setActionError(null)
    try {
      const updated = await updateTicket(detail.id, {
        status: detail.status,
        priority: detail.priority,
        version: detail.version,
      })
      setDetail(updated)
      setConflict(null)
      setTickets((rows) => rows.map((row) => (row.id === updated.id ? updated : row)))
      refreshStats()
    } catch (err) {
      if (err.status === 409 && err.body && err.body.current) {
        const current = err.body.current
        setDetail(current)
        setConflict('版本冲突：工单已被其他人修改，已刷新为最新内容。')
        setTickets((rows) => rows.map((row) => (row.id === current.id ? current : row)))
        refreshStats()
      } else {
        setActionError(err.message || '保存失败')
      }
    }
  }

  async function handleAddComment() {
    if (!detail) return
    setActionError(null)
    try {
      const created = await addComment(detail.id, {
        author: commentAuthor,
        body: commentBody,
      })
      setComments((list) => [...list, created])
      setCommentAuthor('')
      setCommentBody('')
    } catch (err) {
      setActionError(err.message || '评论失败')
    }
  }

  async function handleCreate(event) {
    event.preventDefault()
    setFormError(null)
    try {
      await createTicket({
        title: newTitle,
        description: newDescription,
        priority: newPriority,
      })
      setShowCreate(false)
      setNewTitle('')
      setNewDescription('')
      setNewPriority('medium')
      setPage(1)
      setReloadTick((value) => value + 1)
      refreshStats()
    } catch (err) {
      setFormError(err.message || '创建失败')
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>客服工单工作台</h1>
          <p className="subtitle">内部 IT 服务台 · 接口联调演示项目</p>
        </div>
        <button
          type="button"
          className="primary"
          data-testid="new-ticket-button"
          onClick={() => setShowCreate(true)}
        >
          新建工单
        </button>
      </header>

      <section className="stats" data-testid="stats">
        <div className="stat">
          <span>待处理</span>
          <b data-testid="stat-open">{stats ? stats.by_status.open : '-'}</b>
        </div>
        <div className="stat">
          <span>处理中</span>
          <b data-testid="stat-in_progress">{stats ? stats.by_status.in_progress : '-'}</b>
        </div>
        <div className="stat">
          <span>已解决</span>
          <b data-testid="stat-resolved">{stats ? stats.by_status.resolved : '-'}</b>
        </div>
      </section>

      <section className="toolbar">
        <input
          data-testid="search-input"
          placeholder="搜索标题或描述"
          value={search}
          onChange={(event) => changeSearch(event.target.value)}
        />
        <select
          data-testid="status-filter"
          value={status}
          onChange={(event) => changeStatusFilter(event.target.value)}
        >
          <option value="">全部状态</option>
          <option value="open">待处理</option>
          <option value="in_progress">处理中</option>
          <option value="resolved">已解决</option>
        </select>
        <select
          data-testid="priority-filter"
          value={priority}
          onChange={(event) => changePriorityFilter(event.target.value)}
        >
          <option value="">全部优先级</option>
          <option value="high">高</option>
          <option value="medium">中</option>
          <option value="low">低</option>
        </select>
        <span data-testid="total-count" className="total-count">
          共 {total} 条
        </span>
      </section>

      <main className="list-wrap">
        {error && (
          <div className="error-banner" data-testid="error-banner">
            加载失败：{error}
            <button
              type="button"
              data-testid="retry-button"
              onClick={() => setReloadTick((value) => value + 1)}
            >
              重试
            </button>
          </div>
        )}

        <div data-testid="ticket-list" className="ticket-list">
          {tickets.map((ticket) => (
            <button
              type="button"
              key={ticket.id}
              data-testid="ticket-row"
              data-ticket-id={ticket.id}
              className="ticket-row"
              onClick={() => openTicket(ticket)}
            >
              <div className="row-main">
                <span className="row-title">{ticket.title}</span>
                <div className="row-meta">
                  <span data-testid="ticket-status" className={`badge status-${ticket.status}`}>
                    {STATUS_LABEL[ticket.status]}
                  </span>
                  <span data-testid="ticket-priority" className="badge">
                    {PRIORITY_LABEL[ticket.priority]}
                  </span>
                  <span className="assignee">{ticket.assignee}</span>
                </div>
              </div>
            </button>
          ))}
        </div>

        {!loading && !error && total === 0 && (
          <div data-testid="empty-state" className="empty">
            没有匹配的工单
          </div>
        )}

        <div className="pagination">
          <button
            type="button"
            data-testid="prev-page"
            disabled={page <= 1}
            onClick={() => setPage((value) => Math.max(1, value - 1))}
          >
            上一页
          </button>
          <span data-testid="page-info">
            第 {page} / {Math.max(pages, 1)} 页
          </span>
          <button
            type="button"
            data-testid="next-page"
            disabled={page >= Math.max(pages, 1)}
            onClick={() => setPage((value) => value + 1)}
          >
            下一页
          </button>
        </div>
      </main>

      {detail && (
        <div
          className="drawer-backdrop"
          onClick={() => {
            setDetail(null)
          }}
        >
          <aside
            className="drawer"
            data-testid="ticket-detail"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 data-testid="detail-title">{detail.title}</h2>
            {conflict && (
              <div className="conflict-banner" data-testid="conflict-banner">
                {conflict}
              </div>
            )}
            {actionError && (
              <div className="error-banner" data-testid="detail-error">
                {actionError}
              </div>
            )}
            <p data-testid="detail-description">{detail.description}</p>
            <label>
              状态
              <select
                data-testid="detail-status"
                value={detail.status}
                onChange={(event) => setDetail({ ...detail, status: event.target.value })}
              >
                <option value="open">待处理</option>
                <option value="in_progress">处理中</option>
                <option value="resolved">已解决</option>
              </select>
            </label>
            <label>
              优先级
              <select
                data-testid="detail-priority"
                value={detail.priority}
                onChange={(event) => setDetail({ ...detail, priority: event.target.value })}
              >
                <option value="low">低</option>
                <option value="medium">中</option>
                <option value="high">高</option>
              </select>
            </label>
            <button type="button" className="primary" data-testid="save-ticket" onClick={handleSave}>
              保存
            </button>

            <h3>评论</h3>
            <div data-testid="comment-list" className="comment-list">
              {comments.map((comment) => (
                <div key={comment.id} data-testid="comment-item" className="comment-item">
                  <span className="comment-author">{comment.author}</span>
                  <span>{comment.body}</span>
                </div>
              ))}
            </div>
            <div className="comment-form">
              <input
                data-testid="comment-author"
                placeholder="你的名字"
                value={commentAuthor}
                onChange={(event) => setCommentAuthor(event.target.value)}
              />
              <textarea
                data-testid="comment-body"
                placeholder="写下评论"
                value={commentBody}
                onChange={(event) => setCommentBody(event.target.value)}
              />
              <button type="button" data-testid="submit-comment" onClick={handleAddComment}>
                发表评论
              </button>
            </div>
          </aside>
        </div>
      )}

      {showCreate && (
        <div className="modal-backdrop" onClick={() => setShowCreate(false)}>
          <form className="modal" onClick={(event) => event.stopPropagation()} onSubmit={handleCreate}>
            <h2>新建工单</h2>
            <input
              data-testid="title-input"
              placeholder="标题"
              value={newTitle}
              onChange={(event) => setNewTitle(event.target.value)}
            />
            <textarea
              data-testid="description-input"
              placeholder="描述"
              value={newDescription}
              onChange={(event) => setNewDescription(event.target.value)}
            />
            <select
              data-testid="priority-select"
              value={newPriority}
              onChange={(event) => setNewPriority(event.target.value)}
            >
              <option value="low">低</option>
              <option value="medium">中</option>
              <option value="high">高</option>
            </select>
            {formError && (
              <div className="error-banner" data-testid="form-error">
                {formError}
              </div>
            )}
            <button type="submit" className="primary" data-testid="submit-ticket">
              创建
            </button>
          </form>
        </div>
      )}
    </div>
  )
}
