const API_BASE = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:7860'

export async function createConversation() {
  const response = await fetch(`${API_BASE}/api/conversations`, { method: 'POST' })
  if (!response.ok) throw new Error('创建会话失败')
  return response.json()
}

export async function sendMessage(conversationId, message) {
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/messages`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message })
  })
  if (!response.ok) throw new Error('发送消息失败')
  return response.json()
}

export async function fetchState(conversationId) {
  const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/state`)
  if (!response.ok) throw new Error('获取会话状态失败')
  return response.json()
}

export function openEventStream(conversationId, onEvent) {
  const eventSource = new EventSource(`${API_BASE}/api/conversations/${conversationId}/events`)
  eventSource.onmessage = (event) => onEvent(JSON.parse(event.data))
  return eventSource
}
