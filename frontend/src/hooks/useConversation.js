import { useEffect, useRef, useState } from 'react'
import { createConversation, deleteConversation, deleteImage, exportConversation, fetchState, listConversations, openEventStream, sendMessage, updateConversationSubject, uploadConversationImage } from '../api/client'

function buildTurnsFromState(state) {
  return (state.turns || []).map((turn) => ({
    ...turn,
    collapsed: turn.status === 'completed',
  }))
}

function isDraftConversation(item) {
  return item && (item.title || '新对话') === '新对话' && !(item.last_preview || '').trim()
}

export function useConversation(token, enabled) {
  const [conversationId, setConversationId] = useState('')
  const [conversationTitle, setConversationTitle] = useState('')
  const [conversationList, setConversationList] = useState([])
  const [turns, setTurns] = useState([])
  const [pendingImages, setPendingImages] = useState([])
  const [summary, setSummary] = useState({})
  const [subject, setSubject] = useState({ subject_id: '', subject_label: '临时咨询对象', subject_confidence: 'low', subjects: [] })
  const [processing, setProcessing] = useState(false)
  const [error, setError] = useState('')
  const [scrollTargetTurnId, setScrollTargetTurnId] = useState('')
  const eventSourceRef = useRef(null)

  const closeStream = () => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close()
      eventSourceRef.current = null
    }
  }

  const loadConversationList = async () => {
    const payload = await listConversations(token)
    setConversationList(payload.items || [])
    return payload.items || []
  }

  const pruneDraftConversations = async (items) => {
    const drafts = items.filter(isDraftConversation)
    if (drafts.length <= 1) return items
    const [, ...staleDrafts] = drafts
    await Promise.all(staleDrafts.map((draft) => deleteConversation(token, draft.id).catch(() => {})))
    return loadConversationList()
  }

  const reconnect = async (id) => {
    closeStream()
    eventSourceRef.current = openEventStream(token, id, async (event) => {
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
            setScrollTargetTurnId(event.turn_id)
          }
          if (event.phase === 'error') {
            updated.status = 'error'
            updated.collapsed = false
            setScrollTargetTurnId(event.turn_id)
          }
          next[index] = updated
        }
        return next
      })

      if (event.agent === 'System' && event.phase === 'complete') {
        setProcessing(false)
        const latest = await fetchState(token, id)
        setSummary(latest.last_state || {})
        setSubject({
          subject_id: latest.subject_id || '',
          subject_label: latest.subject_label || '临时咨询对象',
          subject_confidence: latest.subject_confidence || 'low',
          subjects: latest.subjects || [],
        })
        setConversationTitle(latest.title || '新对话')
        setTurns(buildTurnsFromState(latest))
        setPendingImages(latest.pending_images || [])
        setScrollTargetTurnId(event.turn_id)
        await loadConversationList()
      }
      if (event.phase === 'error') {
        setProcessing(false)
        setError(event.message)
      }
    })
  }

  const openConversation = async (id) => {
    setError('')
    if (conversationId && conversationId !== id && conversationTitle === '新对话' && turns.length === 0) {
      await deleteConversation(token, conversationId).catch(() => {})
      await loadConversationList()
    }
    setConversationId(id)
    const latest = await fetchState(token, id)
    setConversationTitle(latest.title || '新对话')
    setSummary(latest.last_state || {})
    setSubject({
      subject_id: latest.subject_id || '',
      subject_label: latest.subject_label || '临时咨询对象',
      subject_confidence: latest.subject_confidence || 'low',
      subjects: latest.subjects || [],
    })
    setTurns(buildTurnsFromState(latest))
    setPendingImages(latest.pending_images || [])
    setProcessing(Boolean(latest.processing))
    await reconnect(id)
    setScrollTargetTurnId((latest.turns || []).at(-1)?.turn_id || '')
  }

  const newConversation = async () => {
    setError('')
    const items = await pruneDraftConversations(await loadConversationList())
    const draft = items.find(isDraftConversation)
    if (draft) {
      await openConversation(draft.id)
      return
    }
    const data = await createConversation(token)
    await loadConversationList()
    await openConversation(data.conversation_id)
  }

  useEffect(() => {
    if (!enabled || !token) {
      closeStream()
      setConversationId('')
      setConversationList([])
      setTurns([])
      setPendingImages([])
      setSummary({})
      setProcessing(false)
      return
    }

    ;(async () => {
      try {
        const items = await pruneDraftConversations(await loadConversationList())
        if (items.length > 0) {
          await openConversation(items[0].id)
        } else {
          setConversationId('')
          setConversationTitle('')
          setTurns([])
          setPendingImages([])
          setSummary({})
          setSubject({ subject_id: '', subject_label: '临时咨询对象', subject_confidence: 'low', subjects: [] })
        }
      } catch (err) {
        setError(err.message)
      }
    })()

    return () => closeStream()
  }, [enabled, token])

  const submit = async (message, imageIds = []) => {
    if (!conversationId || processing) return
    setProcessing(true)
    setError('')
    try {
      await sendMessage(token, conversationId, { message, image_ids: imageIds })
      const latest = await fetchState(token, conversationId)
      setConversationTitle(latest.title || conversationTitle)
      setSummary(latest.last_state || {})
      setSubject({
        subject_id: latest.subject_id || '',
        subject_label: latest.subject_label || '临时咨询对象',
        subject_confidence: latest.subject_confidence || 'low',
        subjects: latest.subjects || [],
      })
      setTurns(buildTurnsFromState(latest))
      setPendingImages(latest.pending_images || [])
      setScrollTargetTurnId((latest.turns || []).at(-1)?.turn_id || '')
      await loadConversationList()
    } catch (err) {
      setProcessing(false)
      setError(err.message)
    }
  }

  const removeConversation = async (id) => {
    await deleteConversation(token, id)
    const items = await loadConversationList()
    if (conversationId === id) {
      if (items.length > 0) {
        await openConversation(items[0].id)
      } else {
        setConversationId('')
        setConversationTitle('')
        setTurns([])
        setPendingImages([])
        setSummary({})
        setSubject({ subject_id: '', subject_label: '临时咨询对象', subject_confidence: 'low', subjects: [] })
        setProcessing(false)
      }
    }
  }

  const changeSubject = async (nextSubjectId) => {
    if (!conversationId || !nextSubjectId) return
    await updateConversationSubject(token, conversationId, { subject_id: nextSubjectId })
    const latest = await fetchState(token, conversationId)
    setSummary(latest.last_state || {})
    setSubject({
      subject_id: latest.subject_id || '',
      subject_label: latest.subject_label || '临时咨询对象',
      subject_confidence: latest.subject_confidence || 'low',
      subjects: latest.subjects || [],
    })
  }

  const createSubject = async () => {
    if (!conversationId) return
    const label = window.prompt('请输入当前咨询对象标签，例如：本人、父亲、孩子、朋友')?.trim()
    if (!label) return
    await updateConversationSubject(token, conversationId, { label })
    const latest = await fetchState(token, conversationId)
    setSummary(latest.last_state || {})
    setSubject({
      subject_id: latest.subject_id || '',
      subject_label: latest.subject_label || '临时咨询对象',
      subject_confidence: latest.subject_confidence || 'low',
      subjects: latest.subjects || [],
    })
  }

  const uploadImages = async (files) => {
    if (!conversationId || !files?.length) return []
    const uploaded = []
    for (const file of files) {
      const payload = await uploadConversationImage(token, conversationId, file)
      uploaded.push(payload.image)
    }
    const latest = await fetchState(token, conversationId)
    setPendingImages(latest.pending_images || uploaded)
    return uploaded
  }

  const removePendingImage = async (imageId) => {
    await deleteImage(token, imageId)
    setPendingImages((prev) => prev.filter((image) => image.image_id !== imageId))
  }

  const toggleTurn = (turnId) => {
    setTurns((prev) => prev.map((turn) => turn.turn_id === turnId ? { ...turn, collapsed: !turn.collapsed } : turn))
  }

  const exportCurrentConversation = async () => {
    if (!conversationId) return
    const { blob, fileName } = await exportConversation(token, conversationId)
    const url = window.URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = fileName
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    window.URL.revokeObjectURL(url)
  }

  return {
    conversationId,
    conversationTitle,
    conversationList,
    turns,
    pendingImages,
    summary,
    subject,
    processing,
    error,
    scrollTargetTurnId,
    newConversation,
    openConversation,
    removeConversation,
    submit,
    uploadImages,
    removePendingImage,
    changeSubject,
    createSubject,
    toggleTurn,
    exportCurrentConversation,
  }
}
