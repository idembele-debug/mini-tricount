import { useState } from 'react'
import type { FormEvent } from 'react'
import { useGroup } from '../hooks/useGroupWorkspace.ts'

type ChatPageProps = { groupId: number; onBack: () => void }
type ChatMessage = { id: number; text: string; time: string }

export default function ChatPage({ groupId, onBack }: ChatPageProps) {
  const { group, loading, error } = useGroup(groupId)
  const [draft, setDraft] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])

  function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = draft.trim()
    if (!text) return
    setMessages((current) => [...current, {
      id: Date.now(), text,
      time: new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' }).format(new Date()),
    }])
    setDraft('')
  }

  return (
    <div className="page chat-page">
      <button type="button" className="btn ghost back" onClick={onBack}>Retour au groupe</button>
      <header className="page-head">
        <div>
          <p className="eyebrow">Conversation du groupe</p>
          <h1>{group?.name ?? (loading ? 'Chargement…' : 'Chat')}</h1>
        </div>
        <span className="badge chat-status">Chat de démonstration</span>
      </header>
      {error && <p className="banner error" role="alert">{error}</p>}
      <section className="chat-panel" aria-label="Messages du groupe">
        <div className="chat-messages" aria-live="polite">
          {messages.length === 0 ? (
            <div className="chat-empty">
              <span className="chat-empty-icon" aria-hidden="true">✳</span>
              <h2>La conversation commence ici</h2>
              <p>Échangez avec les membres au sujet de la prochaine sortie ou des dépenses du groupe.</p>
            </div>
          ) : messages.map((message) => (
            <div className="chat-message-row mine" key={message.id}>
              <div className="chat-bubble">
                <p>{message.text}</p>
                <time>{message.time}</time>
              </div>
            </div>
          ))}
        </div>
        <form className="chat-compose" onSubmit={sendMessage}>
          <input aria-label="Votre message" placeholder="Écrire un message…" value={draft}
            onChange={(event) => setDraft(event.target.value)} maxLength={1000} />
          <button type="submit" className="chat-send" aria-label="Envoyer le message" disabled={!draft.trim()}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12 20 4l-5 16-3-7-8-1Zm8 1 8-9" /></svg>
          </button>
        </form>
        <p className="chat-note">Les messages restent dans cette page et ne sont pas encore enregistrés.</p>
      </section>
    </div>
  )
}
