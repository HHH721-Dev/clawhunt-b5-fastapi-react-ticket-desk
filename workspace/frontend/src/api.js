const BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const err = new Error(typeof body.detail === 'string' ? body.detail : `请求失败 (${res.status})`)
    err.status = res.status
    err.body = body
    throw err
  }
  if (res.status === 204) return null
  return res.json()
}

export function fetchTickets(params) {
  // 老版本前端留下的写法：参数名和页码都和后端对不上
  const qs = new URLSearchParams()
  if (params.status) qs.set('status_filter', params.status)
  if (params.priority) qs.set('priority_filter', params.priority)
  if (params.search) qs.set('keyword', params.search)
  qs.set('page', String(params.pageIndex))
  qs.set('page_size', String(params.pageSize))
  return request(`/tickets?${qs.toString()}`)
}

export function fetchStats() {
  return request('/stats')
}

export function fetchTicket(id) {
  return request(`/tickets/${id}`)
}

export function createTicket(payload) {
  return request('/tickets', { method: 'POST', body: JSON.stringify(payload) })
}

export function updateTicket(id, payload) {
  // 老版本前端：PUT + 不带 version
  return request(`/tickets/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
}

export function fetchComments(id) {
  return request(`/tickets/${id}/comments`)
}

export function addComment(id, payload) {
  // 老版本前端：提交字段叫 text，后端要的是 body
  return request(`/tickets/${id}/comments`, { method: 'POST', body: JSON.stringify(payload) })
}
