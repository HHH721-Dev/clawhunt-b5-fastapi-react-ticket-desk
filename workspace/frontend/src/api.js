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
  const qs = new URLSearchParams()
  if (params.status) qs.set('status', params.status)
  if (params.priority) qs.set('priority', params.priority)
  if (params.assignee) qs.set('assignee', params.assignee)
  if (params.q) qs.set('q', params.q)
  qs.set('page', String(params.page || 1))
  qs.set('page_size', String(params.pageSize))
  if (params.sort) qs.set('sort', params.sort)
  return request(`/tickets?${qs.toString()}`, { signal: params.signal })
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
  return request(`/tickets/${id}`, { method: 'PATCH', body: JSON.stringify(payload) })
}

export function fetchComments(id) {
  return request(`/tickets/${id}/comments`)
}

export function addComment(id, payload) {
  return request(`/tickets/${id}/comments`, { method: 'POST', body: JSON.stringify(payload) })
}
