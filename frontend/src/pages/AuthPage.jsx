import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import BrandMark from '../components/BrandMark'
import { useAuth } from '../context/AuthContext'

const USERNAME_PATTERN = /^[A-Za-z0-9_\u4e00-\u9fff]{2,20}$/

export default function AuthPage({ mode = 'login' }) {
  const isRegister = mode === 'register'
  const { login, register } = useAuth()
  const navigate = useNavigate()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  function validate() {
    const errors = {}
    if (!USERNAME_PATTERN.test(username.trim())) {
      errors.username = '用户名需为 2–20 位中英文、数字或下划线'
    }
    if (password.length < 6) errors.password = '密码长度至少为 6 位'
    if (isRegister && confirm !== password) errors.confirm = '两次输入的密码不一致'
    setFieldErrors(errors)
    return Object.keys(errors).length === 0
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setFormError('')
    if (!validate()) return
    setSubmitting(true)
    try {
      if (isRegister) await register(username.trim(), password)
      else await login(username.trim(), password)
      navigate('/chat', { replace: true })
    } catch (error) {
      setFormError(error.message || '操作失败，请稍后重试')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <BrandMark />
        </div>
        <h1 className="auth-title">{isRegister ? '创建账号' : '欢迎回来'}</h1>
        <p className="auth-subtitle">
          {isRegister ? '注册后即可开始与 DeepSeek 对话' : '登录后继续你的对话'}
        </p>

        <form onSubmit={handleSubmit} noValidate>
          {formError ? (
            <p className="form-error" role="alert">
              {formError}
            </p>
          ) : null}

          <div className="field">
            <label htmlFor="username">用户名</label>
            <input
              id="username"
              autoComplete="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              placeholder="2–20 位中英文、数字或下划线"
            />
            {fieldErrors.username ? <p className="field-error">{fieldErrors.username}</p> : null}
          </div>

          <div className="field">
            <label htmlFor="password">密码</label>
            <input
              id="password"
              type="password"
              autoComplete={isRegister ? 'new-password' : 'current-password'}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="至少 6 位"
            />
            {fieldErrors.password ? <p className="field-error">{fieldErrors.password}</p> : null}
          </div>

          {isRegister ? (
            <div className="field">
              <label htmlFor="confirm">确认密码</label>
              <input
                id="confirm"
                type="password"
                autoComplete="new-password"
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
                placeholder="再次输入密码"
              />
              {fieldErrors.confirm ? <p className="field-error">{fieldErrors.confirm}</p> : null}
            </div>
          ) : null}

          <button className="auth-submit" type="submit" disabled={submitting}>
            {submitting ? '请稍候…' : isRegister ? '注册并登录' : '登录'}
          </button>
        </form>

        <p className="auth-switch">
          {isRegister ? '已有账号？' : '还没有账号？'}
          <Link to={isRegister ? '/login' : '/register'}>{isRegister ? '去登录' : '去注册'}</Link>
        </p>
      </div>
    </div>
  )
}
