import { useState } from 'react'
import type { FormEvent } from 'react'
import { useGroups } from '../hooks/useGroups.ts'
import { useSubmit } from '../hooks/useSubmit.ts'
import { createGroup, joinGroup } from '../services/api.ts'
import { formatDate } from '../utils/format.ts'
import { CURRENCIES, validateGroupName, validateInviteCode } from '../utils/validation.ts'
import type { Currency } from '../types/index.ts'

type GroupsPageProps = {
  onOpen: (groupId: number) => void
  onMembershipNotice: (message: string) => void
}

export default function GroupsPage({ onOpen, onMembershipNotice }: GroupsPageProps) {
  const { groups, loading, error, reload } = useGroups()
  const createForm = useSubmit()
  const joinForm = useSubmit()
  const [name, setName] = useState('')
  const [currency, setCurrency] = useState<Currency>(CURRENCIES[0].code)
  const [inviteCode, setInviteCode] = useState('')
  const [createError, setCreateError] = useState<string | null>(null)
  const [joinError, setJoinError] = useState<string | null>(null)

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nameError = validateGroupName(name)
    if (nameError) {
      setCreateError(nameError)
      return
    }
    setCreateError(null)
    await createForm.run(async () => {
      const group = await createGroup(name.trim(), currency)
      setName('')
      onOpen(group.id)
    })
  }

  async function handleJoin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const codeError = validateInviteCode(inviteCode)
    if (codeError) {
      setJoinError(codeError)
      return
    }
    setJoinError(null)
    await joinForm.run(async () => {
      const group = await joinGroup(inviteCode.trim())
      setInviteCode('')
      onMembershipNotice(`Vous avez rejoint « ${group.name} ».`)
      onOpen(group.id)
    })
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <p className="eyebrow">Vos groupes</p>
          <h1>Dépenses à plusieurs</h1>
        </div>
      </header>
      <div className="split-forms">
        <form className="card stack" onSubmit={handleCreate}>
          <h2>Nouveau groupe</h2>
          <label className="field">
            <span>Nom</span>
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={100}
              placeholder="Week-end à Essaouira"
              required
            />
          </label>
          <label className="field">
            <span>Devise</span>
            <select value={currency} onChange={(event) => setCurrency(event.target.value as Currency)}>
              {CURRENCIES.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          {(createError ?? createForm.error) && (
            <p className="banner error" role="alert">
              {createError ?? createForm.error}
            </p>
          )}
          <button type="submit" className="btn" disabled={createForm.pending}>
            {createForm.pending ? 'Création…' : 'Créer le groupe'}
          </button>
        </form>
        <form className="card stack" onSubmit={handleJoin}>
          <h2>Rejoindre</h2>
          <label className="field">
            <span>Code d’invitation</span>
            <input
              className="mono"
              value={inviteCode}
              onChange={(event) => setInviteCode(event.target.value)}
              maxLength={32}
              autoCapitalize="off"
              autoCorrect="off"
              spellCheck={false}
              required
            />
          </label>
          {(joinError ?? joinForm.error) && (
            <p className="banner error" role="alert">
              {joinError ?? joinForm.error}
            </p>
          )}
          <button type="submit" className="btn secondary" disabled={joinForm.pending}>
            {joinForm.pending ? 'Vérification…' : 'Rejoindre le groupe'}
          </button>
        </form>
      </div>
      <section className="stack">
        <div className="section-title">
          <h2>Groupes rejoints</h2>
          <button type="button" className="btn ghost" onClick={() => void reload()} disabled={loading}>
            Actualiser
          </button>
        </div>
        {error && (
          <p className="banner error" role="alert">
            {error}
          </p>
        )}
        {loading && groups.length === 0 && <p className="muted">Chargement des groupes…</p>}
        {!loading && !error && groups.length === 0 && (
          <p className="empty">Aucun groupe pour le moment. Créez-en un ou entrez un code.</p>
        )}
        <ul className="group-list">
          {groups.map((group) => (
            <li key={group.id}>
              <button type="button" className="group-card" onClick={() => onOpen(group.id)}>
                <span className="group-card-top">
                  <span className="group-card-title">{group.name}</span>
                  <span className="badge">{group.currency}</span>
                </span>
                <span className="muted">Créé le {formatDate(group.created_at)}</span>
                <span className="mono code">{group.invite_code}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
