import { useState } from 'react'
import { useGroupWorkspace } from '../hooks/useGroupWorkspace.ts'
import { deleteExpense, errorMessage, leaveGroup, removeGroupMember } from '../services/api.ts'
import { copyText, formatDate, formatMoney, memberName, roleLabel } from '../utils/format.ts'

type GroupDetailPageProps = {
  groupId: number
  currentUserId: number
  onBack: () => void
  onAddExpense: () => void
  onOpenChat: () => void
  onMembershipChanged: () => void
  onMembershipNotice: (message: string) => void
}

export default function GroupDetailPage({
  groupId,
  currentUserId,
  onBack,
  onAddExpense,
  onOpenChat,
  onMembershipChanged,
  onMembershipNotice,
}: GroupDetailPageProps) {
  const { group, expenses, balances, loading, error, reload } = useGroupWorkspace(groupId)
  const [actionError, setActionError] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [copied, setCopied] = useState(false)
  const [membershipActionId, setMembershipActionId] = useState<number | null>(null)

  async function handleCopy() {
    if (!group) return
    const ok = await copyText(group.invite_code)
    if (!ok) {
      setActionError('Impossible de copier le code.')
      return
    }
    setCopied(true)
    window.setTimeout(() => setCopied(false), 2000)
  }

  async function handleDelete(expenseId: number) {
    if (!window.confirm('Supprimer cette dépense ?')) return
    setDeletingId(expenseId)
    setActionError(null)
    try {
      await deleteExpense(groupId, expenseId)
      await reload()
    } catch (caught) {
      setActionError(errorMessage(caught, 'Suppression impossible.'))
    } finally {
      setDeletingId(null)
    }
  }

  async function handleMembershipChange(userId: number) {
    const isSelf = userId === currentUserId
    const member = group?.members.find((item) => item.user_id === userId)
    const question = isSelf
      ? `Quitter le groupe « ${group?.name} » ?`
      : `Retirer ${member?.name ?? 'ce membre'} du groupe ?`
    if (!window.confirm(question)) return
    setMembershipActionId(userId)
    setActionError(null)
    try {
      if (isSelf) {
        await leaveGroup(groupId, userId)
        onMembershipNotice(`Vous avez quitté « ${group?.name ?? 'le groupe'} ».`)
        onMembershipChanged()
      } else {
        await removeGroupMember(groupId, userId)
        await reload()
      }
    } catch (caught) {
      setActionError(errorMessage(caught, 'Impossible de modifier les membres du groupe.'))
    } finally {
      setMembershipActionId(null)
    }
  }

  if (loading && !group) {
    return <p className="muted page">Chargement du groupe…</p>
  }

  if (!group || !balances) {
    return (
      <div className="page stack">
        <button type="button" className="btn ghost back" onClick={onBack}>
          Retour aux groupes
        </button>
        <p className="banner error" role="alert">
          {error ?? 'Groupe introuvable.'}
        </p>
      </div>
    )
  }

  const currency = group.currency
  const balanceCurrency = balances.currency || currency
  const isAdmin = group.members.some((member) => member.user_id === currentUserId && member.role === 'admin')
  const orderedBalances = [...balances.balances].sort((a, b) => b.net_cents - a.net_cents)

  return (
    <div className="page">
      <button type="button" className="btn ghost back" onClick={onBack}>
        Retour aux groupes
      </button>
      <header className="page-head">
        <div>
          <p className="eyebrow">{currency}</p>
          <h1>{group.name}</h1>
        </div>
        <button type="button" className="btn" onClick={onAddExpense}>
          Ajouter une dépense
        </button>
        <button type="button" className="btn secondary" onClick={onOpenChat}>
          Ouvrir le chat
        </button>
        <button type="button" className="btn ghost" onClick={() => void handleMembershipChange(currentUserId)}>
          Quitter le groupe
        </button>
      </header>
      {(error ?? actionError) && (
        <p className="banner error" role="alert">
          {actionError ?? error}
        </p>
      )}
      <section className="card invite">
        <div>
          <p className="label">Code d’invitation</p>
          <p className="mono code-lg">{group.invite_code}</p>
        </div>
        <button type="button" className="btn secondary" onClick={() => void handleCopy()}>
          {copied ? 'Copié' : 'Copier'}
        </button>
      </section>
      <div className="detail-grid">
        <section className="stack">
          <h2>Dépenses</h2>
          {expenses.length === 0 && <p className="empty">Aucune dépense pour l’instant.</p>}
          <ul className="expense-list">
            {expenses.map((expense) => {
              const canDelete = expense.created_by === currentUserId || isAdmin
              return (
                <li key={expense.id} className="card expense">
                  <div className="expense-top">
                    <div>
                      <h3>{expense.title}</h3>
                      <p className="muted">
                        {formatDate(expense.created_at)}
                      </p>
                    </div>
                    <strong>{formatMoney(expense.amount_cents, currency)}</strong>
                  </div>
                  <p className="label expense-subheading">Parts dues</p>
                  <ul className="splits">
                    {expense.splits.map((split) => (
                      <li key={split.user_id}>
                        <span>{memberName(group.members, split.user_id)}</span>
                        <span>{formatMoney(split.share_cents, currency)}</span>
                      </li>
                    ))}
                  </ul>
                  {expense.contributions.length > 0 && (
                    <div>
                      <p className="label expense-subheading">Montants mis</p>
                      <ul className="splits">
                        {expense.contributions.map((contribution) => (
                          <li key={contribution.user_id}>
                            <span>{memberName(group.members, contribution.user_id)} a mis</span>
                            <span>{formatMoney(contribution.amount_cents, currency)}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {expense.aids.length > 0 && (
                    <p className="muted aid-summary">{expense.aids.length} aide{expense.aids.length > 1 ? 's' : ''} enregistrée{expense.aids.length > 1 ? 's' : ''} · détail dans Remboursements</p>
                  )}
                  {canDelete && (
                    <button
                      type="button"
                      className="btn danger"
                      disabled={deletingId === expense.id}
                      onClick={() => void handleDelete(expense.id)}
                    >
                      {deletingId === expense.id ? 'Suppression…' : 'Supprimer'}
                    </button>
                  )}
                </li>
              )
            })}
          </ul>
        </section>
        <aside className="stack">
          <section className="card stack">
            <h2>Membres</h2>
            <ul className="people">
              {group.members.map((member) => (
                <li key={member.user_id} className="member-row">
                  <span className="member-identity">
                    <span className="member-avatar" aria-hidden="true">{member.avatar_data ? <img src={member.avatar_data} alt="" /> : member.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()}</span>
                    <span>{member.name}</span>
                  </span>
                  <div className="member-actions">
                    <span className="badge">{roleLabel(member.role)}</span>
                    {isAdmin && member.user_id !== currentUserId && (
                      <button type="button" className="btn ghost member-remove"
                        disabled={membershipActionId === member.user_id}
                        onClick={() => void handleMembershipChange(member.user_id)}>
                        {membershipActionId === member.user_id ? 'Retrait…' : 'Retirer'}
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </section>
          <section className="card stack">
            <h2>Soldes</h2>
            <ul className="people">
              {orderedBalances.map((balance) => (
                <li key={balance.user_id}>
                  <span>{balance.name}</span>
                  <span className={balance.net_cents > 0 ? 'positive' : balance.net_cents < 0 ? 'negative' : 'muted'}>
                    {balance.net_cents === 0
                      ? 'Équilibré'
                      : `${balance.net_cents > 0 ? 'Reçoit' : 'Doit'} ${formatMoney(Math.abs(balance.net_cents), balanceCurrency)}`}
                  </span>
                </li>
              ))}
            </ul>
          </section>
          <section className="card stack">
            <h2>Remboursements</h2>
            {balances.transfers.length === 0 ? (
              <p className="empty">Tout est équilibré.</p>
            ) : (
              <ul className="transfers">
                {balances.transfers.map((transfer) => (
                  <li key={`${transfer.from_user_id}-${transfer.to_user_id}-${transfer.amount_cents}`}>
                    {transfer.is_aid_repayment && <span className="badge">Remboursement d’aide · </span>}
                    <strong>{transfer.from_name}</strong> doit {formatMoney(transfer.amount_cents, balanceCurrency)} à{' '}
                    <strong>{transfer.to_name}</strong>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      </div>
    </div>
  )
}
