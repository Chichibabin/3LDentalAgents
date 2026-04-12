import { useState } from 'react'

export function AuthPage({ auth }) {
  const [mode, setMode] = useState('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [localError, setLocalError] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    setLocalError('')
    if (!username.trim() || !password.trim()) {
      setLocalError('请输入用户名和密码')
      return
    }
    setSubmitting(true)
    try {
      await auth.signIn(username, password, mode)
    } catch (error) {
      setLocalError(error.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-panel">
        <div className="auth-brand">
          <p className="eyebrow">口腔健康助手</p>
          <h1>登录后继续你的问诊记录</h1>
          <p className="muted">注册账号后，你的历史对话会被保存，之后可以随时返回继续问诊。</p>
        </div>
        <div className="auth-tabs">
          <button type="button" className={mode === 'login' ? 'tab active' : 'tab'} onClick={() => setMode('login')}>登录</button>
          <button type="button" className={mode === 'register' ? 'tab active' : 'tab'} onClick={() => setMode('register')}>注册</button>
        </div>
        <form className="auth-form" onSubmit={handleSubmit}>
          <label>
            用户名
            <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="请输入用户名" />
          </label>
          <label>
            密码
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="请输入密码" />
          </label>
          {(localError || auth.error) ? <p className="error-text">{localError || auth.error}</p> : null}
          <button type="submit" disabled={submitting}>{submitting ? '提交中...' : mode === 'login' ? '登录' : '注册并进入'}</button>
        </form>
      </div>
    </div>
  )
}
