import type { User } from '../types/index.ts'
import { formatDate } from '../utils/format.ts'

type ProfilePageProps = {
  user: User
  onLogout: () => void
}

export default function ProfilePage({ user, onLogout }: ProfilePageProps) {
  return (
    <div className="page narrow">
      <header className="page-head">
        <div>
          <p className="eyebrow">Compte</p>
          <h1>{user.name}</h1>
        </div>
      </header>
      <section className="card stack">
        <div>
          <p className="label">Email</p>
          <p>{user.email}</p>
        </div>
        <div>
          <p className="label">Membre depuis</p>
          <p>{formatDate(user.created_at)}</p>
        </div>
        <p className="muted">
          La session est conservée en mémoire uniquement. Un rechargement de la page vous déconnecte.
        </p>
        <button type="button" className="btn danger" onClick={onLogout}>
          Se déconnecter
        </button>
      </section>
    </div>
  )
}
