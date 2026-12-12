import { useState } from 'react'
import type { FormEvent } from 'react'
import type { User } from '../types/index.ts'
import { useGroups } from '../hooks/useGroups.ts'
import { changePassword, errorMessage, leaveGroup, updateProfile } from '../services/api.ts'
import { formatDate } from '../utils/format.ts'

type ProfilePageProps = { user: User; onLogout: () => void; onUserUpdated: (user: User) => void }

export default function ProfilePage({ user, onLogout, onUserUpdated }: ProfilePageProps) {
  const { groups, loading, error, reload } = useGroups()
  const [leavingId, setLeavingId] = useState<number | null>(null)
  const [membershipError, setMembershipError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [avatarData, setAvatarData] = useState(user.avatar_data ?? null)
  const [avatarChanged, setAvatarChanged] = useState(false)
  const [avatarFileName, setAvatarFileName] = useState('')
  const [avatarError, setAvatarError] = useState<string | null>(null)
  const [profileColor, setProfileColor] = useState(user.profile_color ?? '#0f6e6b')
  const [hasCustomColor, setHasCustomColor] = useState(Boolean(user.profile_color))
  const [colorChanged, setColorChanged] = useState(false)
  const [profileError, setProfileError] = useState<string | null>(null)
  const [profileSaving, setProfileSaving] = useState(false)
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordError, setPasswordError] = useState<string | null>(null)
  const initials = user.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
  const rgb = profileColor.match(/[0-9a-f]{2}/gi)?.map((part) => parseInt(part, 16)) ?? [15, 110, 107]
  const luminance = rgb.map((value) => { const c = value / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4 }).reduce((sum, value, i) => sum + value * [0.2126, 0.7152, 0.0722][i], 0)
  const bannerText = luminance > 0.179 ? '#17211f' : '#ffffff'

  async function handleLeave(groupId: number, groupName: string) {
    if (!window.confirm(`Quitter le groupe « ${groupName} » ?`)) return
    setLeavingId(groupId); setMembershipError(null); setNotice(null)
    try { await leaveGroup(groupId, user.id); await reload(); setNotice(`Vous avez quitté « ${groupName} ».`) }
    catch (caught) { setMembershipError(errorMessage(caught, 'Impossible de quitter ce groupe.')) }
    finally { setLeavingId(null) }
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setProfileError(null); setNotice(null)
    setProfileSaving(true)
    try {
      const profileChanges: { avatar_data?: string | null; profile_color?: string | null } = {}
      if (avatarChanged) profileChanges.avatar_data = avatarData
      if (colorChanged) profileChanges.profile_color = hasCustomColor ? profileColor : null
      if (Object.keys(profileChanges).length === 0) {
        setNotice('Aucune modification à enregistrer.')
        return
      }
      const updated = await updateProfile(profileChanges)
      setAvatarChanged(false)
      setColorChanged(false)
      onUserUpdated(updated); setNotice('Profil mis à jour.')
    } catch (caught) { setProfileError(errorMessage(caught, 'Impossible de mettre à jour le profil.')) }
    finally { setProfileSaving(false) }
  }

  function selectAvatar(file: File | undefined) {
    setAvatarError(null)
    if (!file) return
    const allowedTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
    if (!allowedTypes.includes(file.type)) { setAvatarError('Choisissez une image JPEG, PNG, GIF ou WebP.'); return }
    if (file.size > 10 * 1024 * 1024) { setAvatarError('La photo ne doit pas dépasser 10 Mio.'); return }
    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setAvatarData(reader.result)
        setAvatarChanged(true)
        setAvatarFileName(file.name)
      } else setAvatarError('Impossible de lire ce fichier image.')
    }
    reader.onerror = () => setAvatarError('Impossible de lire ce fichier image.')
    reader.readAsDataURL(file)
  }

  async function savePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setPasswordError(null); setNotice(null)
    if (newPassword.length < 8) { setPasswordError('Le nouveau mot de passe doit contenir au moins 8 caractères.'); return }
    if (newPassword !== confirmPassword) { setPasswordError('La confirmation ne correspond pas au nouveau mot de passe.'); return }
    try { await changePassword(currentPassword, newPassword); setCurrentPassword(''); setNewPassword(''); setConfirmPassword(''); setNotice('Mot de passe modifié.') }
    catch (caught) { setPasswordError(errorMessage(caught, 'Impossible de modifier le mot de passe.')) }
  }

  return (
    <div className="page profile-page">
      <header className="profile-hero" style={{ background: hasCustomColor ? profileColor : undefined, color: hasCustomColor ? bannerText : undefined }}>
        <div className="profile-avatar" aria-hidden="true">{avatarData ? <img src={avatarData} alt="" /> : initials || 'M'}</div>
        <div className="profile-identity"><p className="eyebrow">Votre espace</p><h1>{user.name}</h1><p className="muted">Profil Mini-Tricount</p></div>
        <span className="badge profile-badge">Compte actif</span>
      </header>
      <section className="profile-info-grid" aria-label="Informations du compte">
        <article className="card profile-info-card"><span className="profile-info-icon" aria-hidden="true">@</span><div><p className="label">Adresse email</p><p className="profile-value">{user.email}</p></div></article>
        <article className="card profile-info-card"><span className="profile-info-icon" aria-hidden="true">◷</span><div><p className="label">Compte créé le</p><p className="profile-value">{formatDate(user.created_at)}</p></div></article>
      </section>
      <form className="card stack" onSubmit={(event) => void saveProfile(event)}>
        <h2>Personnaliser le profil</h2>
        <label className="field"><span>Photo de profil (JPEG, PNG, GIF ou WebP, 10 Mio max.)</span><input type="file" accept="image/*" onChange={(event) => selectAvatar(event.target.files?.[0])} /></label>
        {avatarFileName && <p className="muted">Photo choisie : {avatarFileName}</p>}
        {avatarData && <button className="btn ghost" type="button" onClick={() => { setAvatarData(null); setAvatarFileName(''); setAvatarError(null); setAvatarChanged(true) }}>Supprimer la photo</button>}
        {avatarError && <p className="banner error" role="alert">{avatarError}</p>}
        <label className="field"><span>Couleur de la bannière (aperçu en direct)</span><input type="color" value={profileColor} onChange={(event) => { setProfileColor(event.target.value); setHasCustomColor(true); setColorChanged(true) }} /></label>
        {hasCustomColor && <button className="btn ghost" type="button" onClick={() => { setProfileColor('#0f6e6b'); setHasCustomColor(false); setColorChanged(true) }}>Rétablir la couleur par défaut</button>}
        {profileError && <p className="banner error" role="alert">{profileError}</p>}
        <button className="btn" type="submit" disabled={profileSaving}>{profileSaving ? 'Enregistrement…' : 'Enregistrer le profil'}</button>
      </form>
      <form className="card stack" onSubmit={(event) => void savePassword(event)}>
        <h2>Modifier le mot de passe</h2>
        <label className="field"><span>Mot de passe actuel</span><input type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} required /></label>
        <label className="field"><span>Nouveau mot de passe</span><input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={newPassword} onChange={(event) => setNewPassword(event.target.value)} required /></label>
        <label className="field"><span>Confirmer le nouveau mot de passe</span><input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} required /></label>
        {passwordError && <p className="banner error" role="alert">{passwordError}</p>}
        <button className="btn" type="submit">Modifier le mot de passe</button>
      </form>
      {notice && <p className="banner success" role="status">{notice}</p>}
      <section className="card profile-groups stack">
        <div className="section-title"><div><p className="eyebrow">Appartenance</p><h2>Vos groupes</h2></div><span className="badge">{groups.length}</span></div>
        {membershipError && <p className="banner error" role="alert">{membershipError}</p>}{error && <p className="banner error" role="alert">{error}</p>}
        {loading && groups.length === 0 && <p className="muted">Chargement des groupes…</p>}
        {!loading && groups.length === 0 && <p className="empty">Vous n'appartenez à aucun groupe pour le moment.</p>}
        <ul className="profile-group-list">{groups.map((group) => <li className="profile-group-row" key={group.id}><div className="profile-group-mark" aria-hidden="true">{group.name.slice(0, 1).toUpperCase()}</div><div className="profile-group-info"><strong>{group.name}</strong><span className="muted">{group.currency} · membre depuis {formatDate(group.joined_at ?? group.created_at)}</span></div><button type="button" className="btn ghost profile-leave" disabled={leavingId === group.id} onClick={() => void handleLeave(group.id, group.name)}>{leavingId === group.id ? 'Sortie…' : 'Quitter'}</button></li>)}</ul>
      </section>
      <footer className="profile-footer"><p className="muted">Session active sur cet onglet.</p><button type="button" className="btn danger" onClick={onLogout}>Se déconnecter</button></footer>
    </div>
  )
}
