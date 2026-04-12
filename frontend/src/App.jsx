import { ChatPage } from './pages/ChatPage'
import { AuthPage } from './components/AuthPage'
import { useAuth } from './hooks/useAuth'
import { useConversation } from './hooks/useConversation'
import { useDeveloperMode } from './hooks/useDeveloperMode'

export default function App() {
  const auth = useAuth()
  const conversation = useConversation(auth.token, auth.authenticated)
  const { enabled, setEnabled } = useDeveloperMode()

  if (auth.loading) {
    return <div className="loading-screen">正在恢复登录状态...</div>
  }

  if (!auth.authenticated) {
    return <AuthPage auth={auth} />
  }

  return (
    <ChatPage
      conversation={conversation}
      developerMode={enabled}
      setDeveloperMode={setEnabled}
      user={auth.user}
      onLogout={auth.logout}
    />
  )
}
