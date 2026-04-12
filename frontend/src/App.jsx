import { ChatPage } from './pages/ChatPage'
import { useConversation } from './hooks/useConversation'
import { useDeveloperMode } from './hooks/useDeveloperMode'

export default function App() {
  const conversation = useConversation()
  const { enabled, setEnabled } = useDeveloperMode()

  return <ChatPage conversation={conversation} developerMode={enabled} setDeveloperMode={setEnabled} />
}
