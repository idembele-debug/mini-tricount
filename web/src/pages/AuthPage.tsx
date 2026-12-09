import { useState } from 'react'
import type { FormEvent } from 'react'
import { validateEmail, validateLoginPassword, validatePassword, validatePersonName } from '../utils/validation.ts'

type AuthMode = 'login' | 'register'

type AuthPageProps = {
  pending: boolean
  error: string | null
  onLogin: (email: string, password: string) => Promise<void>
  onRegister: (email: string, password: string, name: string) => Promise<void>
  onClearError: () => void
}

export default function AuthPage({ pending, error, onLogin, onRegister, onClearError }: AuthPageProps) {
  const [mode, setMode] = useState<AuthMode>('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  function switchMode(next: AuthMode) {
    setMode(next)
    setFormError(null)
    onClearError()
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const emailError = validateEmail(email)
    const passwordError = mode === 'login' ? validateLoginPassword(password) : validatePassword(password)
    if (emailError || passwordError) {
      setFormError(emailError ?? passwordError)
      return
    }
    if (mode === 'register') {
      const nameError = validatePersonName(name)
      if (nameError) {
        setFormError(nameError)
        return
      }
      if (password !== confirmPassword) {
        setFormError('Les mots de passe ne correspondent pas.')
        return
      }
      setFormError(null)
      await onRegister(email.trim(), password, name.trim())
      return
    }
    setFormError(null)
    await onLogin(email.trim(), password)
  }

  const message = formError ?? error

  return (
    <div className="auth-screen">
      <section className="auth-card">
        <p className="eyebrow">Comptes partagés</p>
        <h1>Mini-Tricount</h1>
        <p className="lede">Créez un groupe, ajoutez les dépenses, et voyez qui doit quoi.</p>
        <div className="segment" role="tablist" aria-label="Authentification">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'login'}
            className={mode === 'login' ? 'active' : ''}
            onClick={() => switchMode('login')}
          >
            Connexion
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'register'}
            className={mode === 'register' ? 'active' : ''}
            onClick={() => switchMode('register')}
          >
            Inscription
          </button>
        </div>
        <form className="stack" onSubmit={handleSubmit} noValidate>
          {mode === 'register' && (
            <label className="field">
              <span>Nom</span>
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                autoComplete="name"
                maxLength={100}
                required
              />
            </label>
          )}
          <label className="field">
            <span>Email</span>
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="email"
              maxLength={255}
              required
            />
          </label>
          <label className="field">
            <span>Mot de passe</span>
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              minLength={8}
              maxLength={128}
              required
            />
          </label>
          {mode === 'register' && (
            <label className="field">
              <span>Confirmer le mot de passe</span>
              <input
                type="password"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                required
              />
            </label>
          )}
          {message && (
            <p className="banner error" role="alert">
              {message}
            </p>
          )}
          <button type="submit" className="btn" disabled={pending}>
            {pending ? 'Patientez…' : mode === 'login' ? 'Se connecter' : 'Créer le compte'}
          </button>
        </form>
      </section>
    </div>
  )
}
