const DEFAULT_API_BASE = (() => {
  if (typeof window === 'undefined') {
    return 'http://127.0.0.1:7860'
  }
  return `${window.location.protocol}//${window.location.hostname}:7860`
})()

const API_BASE = import.meta.env.VITE_API_BASE || DEFAULT_API_BASE

function buildHeaders(token, extra = {}) {
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extra,
  }
}

async function readJson(response, fallbackMessage) {
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}))
    throw new Error(payload.detail || fallbackMessage)
  }
  return response.json()
}

export async function register(username, password) {
  const response = await fetch(`${API_BASE}/api/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  return readJson(response, '注册失败')
}

export async function login(username, password) {
  const response = await fetch(`${API_BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  return readJson(response, '登录失败')
}

export async function fetchMe(token) {
  const response = await fetch(`${API_BASE}/api/auth/me`, {
    headers: buildHeaders(token),
  })
  return readJson(response, '获取用户信息失败')
}

export async function listConversations(token) {
  const response = await fetch(`${API_BASE}/api/conversations`, {
    headers: buildHeaders(token),
  })
  return readJson(response, '获取会话列表失败')
}

export async function createConversation(token) {
  const response = await fetch(`${API_BASE}/api/conversations`, {
    method: 'POST',
    headers: buildHeaders(token),
  })
  return readJson(response, '创建会话失败')
}

export async function deleteConversation(token, conversationId) {
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}`, {
    method: 'DELETE',
    headers: buildHeaders(token),
  })
  return readJson(response, '删除会话失败')
}

export async function sendMessage(token, conversationId, message) {
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/messages`, {
    method: 'POST',
    headers: buildHeaders(token, { 'Content-Type': 'application/json' }),
    body: JSON.stringify(message),
  })
  return readJson(response, '发送消息失败')
}

export async function uploadConversationImage(token, conversationId, file) {
  const formData = new FormData()
  formData.append('file', file)
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/images`, {
    method: 'POST',
    headers: buildHeaders(token),
    body: formData,
  })
  return readJson(response, '上传图片失败')
}

export async function deleteImage(token, imageId) {
  const response = await fetch(`${API_BASE}/api/images/${imageId}`, {
    method: 'DELETE',
    headers: buildHeaders(token),
  })
  return readJson(response, '删除图片失败')
}

export async function fetchState(token, conversationId) {
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/state`, {
    headers: buildHeaders(token),
  })
  return readJson(response, '获取会话状态失败')
}

export async function exportConversation(token, conversationId) {
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/export`, {
    headers: buildHeaders(token),
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}))
    throw new Error(payload.detail || '导出对话失败')
  }
  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const matched = disposition.match(/filename\*=UTF-8''([^;]+)/)
  const fileName = matched ? decodeURIComponent(matched[1]) : `对话记录-${conversationId}.md`
  return { blob, fileName }
}

export async function updateConversationSubject(token, conversationId, payload) {
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/subject`, {
    method: 'PATCH',
    headers: buildHeaders(token, { 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
  })
  return readJson(response, '更新咨询对象失败')
}

export function openEventStream(token, conversationId, onEvent) {
  const eventSource = new EventSource(`${API_BASE}/api/conversations/${conversationId}/events?token=${encodeURIComponent(token)}`)
  eventSource.onmessage = (event) => onEvent(JSON.parse(event.data))
  return eventSource
}
