import { useState } from 'react'
import type { User } from '../types/index.ts'
import { useGroups } from '../hooks/useGroups.ts'
import { errorMessage, leaveGroup } from '../services/api.ts'
import { formatDate } from '../utils/format.ts'

type ProfilePageProps = {
  user: User
  onLogout: () => void
}

export default function ProfilePage({ user, onLogout }: ProfilePageProps) {
  const { groups, loading, error, reload } = useGroups()
  const [leavingId, setLeavingId] = useState<number | null>(null)
  const [membershipError, setMembershipError] = useState<string | null>(null)
  const initials = user.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()

  async function handleLeave(groupId: number, groupName: string) {
    if (!window.confirm(`Quitter le groupe « ${groupName} » ?`)) return
    setLeavingId(groupId)
    setMembershipError(null)
    try {
      await leaveGroup(groupId, user.id)
      await reload()
    } catch (caught) {
      setMembershipError(errorMessage(caught, 'Impossible de quitter ce groupe.'))
    } finally {
      setLeavingId(null)
    }
  }

  return (
    <div className="page profile-page">
      <header className="profile-hero">
        <div className="profile-avatar" aria-hidden="true">{initials || 'M'}</div>
        <div className="profile-identity">
          <p className="eyebrow">Votre espace</p>
          <h1>{user.name}</h1>
          <p className="muted">Profil Mini-Tricount</p>
        </div>
        <span className="badge profile-badge">Compte actif</span>
      </header>

      <section className="profile-info-grid" aria-label="Informations du compte">
        <article className="card profile-info-card">
          <span className="profile-info-icon" aria-hidden="true">@</span>
          <div><p className="label">Adresse email</p><p className="profile-value">{user.email}</p></div>
        </article>
        <article className="card profile-info-card">
          <span className="profile-info-icon" aria-hidden="true">◷</span>
          <div><p className="label">Membre depuis</p><p className="profile-value">{formatDate(user.created_at)}</p></div>
        </article>
      </section>

      <section className="card profile-groups stack">
        <div className="section-title">
          <div><p className="eyebrow">Appartenance</p><h2>Vos groupes</h2></div>
          <span className="badge">{groups.length}</span>
        </div>
        {membershipError && <p className="banner error" role="alert">{membershipError}</p>}
        {error && <p className="banner error" role="alert">{error}</p>}
        {loading && groups.length === 0 && <p className="muted">Chargement des groupes…</p>}
        {!loading && groups.length === 0 && <p className="empty">Vous n’appartenez à aucun groupe pour le moment.</p>}
        <ul className="profile-group-list">
          {groups.map((group) => (
            <li className="profile-group-row" key={group.id}>
              <div className="profile-group-mark" aria-hidden="true">{group.name.slice(0, 1).toUpperCase()}</div>
              <div className="profile-group-info"><strong>{group.name}</strong><span className="muted">{group.currency} · créé le {formatDate(group.created_at)}</span></div>
              <button type="button" className="btn ghost profile-leave"
                disabled={leavingId === group.id}
                onClick={() => void handleLeave(group.id, group.name)}>
                {leavingId === group.id ? 'Sortie…' : 'Quitter'}
              </button>
            </li>
          ))}
        </ul>
      </section>

      <footer className="profile-footer">
        <p className="muted">Session conservée en mémoire sur cet appareil.</p>
        <button type="button" className="btn danger" onClick={onLogout}>Se déconnecter</button>
      </footer>
    </div>
  )
}
