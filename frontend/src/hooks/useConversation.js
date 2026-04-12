import { useEffect, useRef, useState } from 'react'
import { createConversation, fetchState, openEventStream, sendMessage } from '../api/client'

function buildTurnsFromState(state) {
  return (state.turns || []).map((turn) => ({
    ...turn,
    collapsed: turn.status === 'completed',
  }))
}

export function useConversation() {
  const [conversationId, setConversationId] = useState('')
  const [turns, setTurns] = useState([])
  const [summary, setSummary] = useState({})
  const [processing, setProcessing] = useState(false)
  const [error, setError] = useState('')
  const eventSourceRef = useRef(null)

  const reconnect = async (id) => {
    if (eventSourceRef.current) eventSourceRef.current.close()
    eventSourceRef.current = openEventStream(id, async (event) => {
      if (!event.turn_id) return
      setTurns((prev) => {
        const next = [...prev]
        const index = next.findIndex((turn) => turn.turn_id === event.turn_id)
        if (index === -1) {
          next.push({ turn_id: event.turn_id, user_message: '', assistant_message: '', status: 'streaming', events: [event], collapsed: false })
        } else {
          const current = next[index]
          const updated = { ...current, events: [...current.events, event] }
          if (event.agent === 'System' && event.phase === 'complete') {
            updated.status = 'completed'
            updated.collapsed = true
          }
          if (event.phase === 'error') {
            updated.status = 'error'
            updated.collapsed = false
          }
          next[index] = updated
        }
        return next
      })

      if (event.agent === 'System' && event.phase === 'complete') {
        setProcessing(false)
        const latest = await fetchState(id)
        setSummary(latest.last_state || {})
        setTurns(buildTurnsFromState(latest))
      }
      if (event.phase === 'error') {
        setProcessing(false)
      }
    })
  }

  const newConversation = async () => {
    setError('')
    const data = await createConversation()
    setConversationId(data.conversation_id)
    setTurns([])
    setSummary({})
    setProcessing(false)
    await reconnect(data.conversation_id)
  }

  useEffect(() => {
    // Create one fresh session on first load so the UI can start streaming immediately.
    newConversation().catch((err) => setError(err.message))
    return () => {
      if (eventSourceRef.current) eventSourceRef.current.close()
    }
  }, [])

  const submit = async (message) => {
    if (!conversationId || processing) return
    setProcessing(true)
    setTurns((prev) => [
      ...prev,
      { turn_id: `pending-${Date.now()}`, user_message: message, assistant_message: '', status: 'streaming', events: [], collapsed: false },
    ])
    try {
      await sendMessage(conversationId, message)
      const latest = await fetchState(conversationId)
      setSummary(latest.last_state || {})
      setTurns(buildTurnsFromState(latest))
    } catch (err) {
      setProcessing(false)
      setError(err.message)
    }
  }

  const toggleTurn = (turnId) => {
    setTurns((prev) => prev.map((turn) => turn.turn_id === turnId ? { ...turn, collapsed: !turn.collapsed } : turn))
  }

  return {
    conversationId,
    turns,
    summary,
    processing,
    error,
    newConversation,
    submit,
    toggleTurn,
  }
}
