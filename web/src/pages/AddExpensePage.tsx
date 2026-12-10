import { useState } from 'react'
import type { FormEvent } from 'react'
import { useGroup } from '../hooks/useGroupWorkspace.ts'
import { useSubmit } from '../hooks/useSubmit.ts'
import { createExpense } from '../services/api.ts'
import type { GroupDetail } from '../types/index.ts'
import type { ExpenseAid } from '../types/index.ts'
import { formatMoney, parseAmountToCents } from '../utils/format.ts'
import { collectSplits } from '../utils/splits.ts'
import { validateTitle } from '../utils/validation.ts'

type AddExpensePageProps = {
  groupId: number
  currentUserId: number
  onCancel: () => void
  onCreated: () => void
}

type ExpenseFormProps = AddExpensePageProps & {
  group: GroupDetail
}

function ExpenseForm({ group, currentUserId, onCancel, onCreated }: ExpenseFormProps) {
  const submit = useSubmit()
  const [title, setTitle] = useState('')
  const [amount, setAmount] = useState('')
  const [paidBy, setPaidBy] = useState(() =>
    group.members.some((member) => member.user_id === currentUserId)
      ? currentUserId
      : group.members[0]?.user_id ?? currentUserId,
  )
  const [selected, setSelected] = useState<number[]>(() => group.members.map((member) => member.user_id))
  const [mode, setMode] = useState<'equal' | 'custom'>('equal')
  const [customAmounts, setCustomAmounts] = useState<Record<number, string>>({})
  const [aids, setAids] = useState<ExpenseAid[]>([])
  const [formError, setFormError] = useState<string | null>(null)

  const currency = group.currency
  const amountCents = parseAmountToCents(amount)

  function toggleMember(userId: number) {
    setSelected((current) =>
      current.includes(userId) ? current.filter((id) => id !== userId) : [...current, userId],
    )
  }

  const draft = collectSplits(mode, amountCents, selected, group.members, customAmounts)
  const remaining =
    amountCents === null || draft.error ? null : amountCents - draft.splits.reduce((total, split) => total + split.share_cents, 0)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const titleError = validateTitle(title)
    if (titleError) {
      setFormError(titleError)
      return
    }
    if (amountCents === null) {
      setFormError('Indiquez un montant positif, avec au maximum deux décimales.')
      return
    }
    if (!group.members.some((member) => member.user_id === paidBy)) {
      setFormError('Le payeur doit être membre du groupe.')
      return
    }
    if (draft.error || draft.splits.length === 0) {
      setFormError(draft.error ?? 'Choisissez au moins un participant.')
      return
    }
    const dueByMember = new Map(draft.splits.map((split) => [split.user_id, split.share_cents]))
    const aidedTotals = new Map<number, number>()
    const aidPairs = new Set<string>()
    for (const aid of aids) {
      const pair = `${aid.helper_id}:${aid.beneficiary_id}`
      if (!aid.amount_cents || aid.helper_id === aid.beneficiary_id || aidPairs.has(pair) || !dueByMember.has(aid.beneficiary_id)) {
        setFormError('Chaque aide doit avoir un montant positif, un aidant et un bénéficiaire distincts participant à la dépense.')
        return
      }
      aidPairs.add(pair)
      aidedTotals.set(aid.beneficiary_id, (aidedTotals.get(aid.beneficiary_id) ?? 0) + aid.amount_cents)
    }
    if ([...aidedTotals].some(([userId, total]) => total > (dueByMember.get(userId) ?? 0))) {
      setFormError('Les aides ne peuvent pas dépasser la part due du bénéficiaire.')
      return
    }
    setFormError(null)
    await submit.run(async () => {
      await createExpense(group.id, {
        title: title.trim(),
        amount_cents: amountCents,
        paid_by: paidBy,
        splits: draft.splits,
        aids,
      })
      onCreated()
    })
  }

  return (
    <form className="page stack" onSubmit={handleSubmit}>
      <button type="button" className="btn ghost back" onClick={onCancel}>
        Retour au groupe
      </button>
      <header className="page-head">
        <div>
          <p className="eyebrow">{group.name}</p>
          <h1>Nouvelle dépense</h1>
        </div>
      </header>
      <label className="field">
        <span>Titre</span>
        <input value={title} onChange={(event) => setTitle(event.target.value)} maxLength={150} required />
      </label>
      <label className="field">
        <span>Montant ({currency})</span>
        <input
          inputMode="decimal"
          placeholder="0,00"
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
          required
        />
      </label>
      <label className="field">
        <span>Payé par</span>
        <select value={paidBy} onChange={(event) => setPaidBy(Number(event.target.value))}>
          {group.members.map((member) => (
            <option key={member.user_id} value={member.user_id}>
              {member.name}
            </option>
          ))}
        </select>
      </label>
      <div className="segment" role="tablist" aria-label="Répartition">
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'equal'}
          className={mode === 'equal' ? 'active' : ''}
          onClick={() => setMode('equal')}
        >
          Parts égales
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'custom'}
          className={mode === 'custom' ? 'active' : ''}
          onClick={() => setMode('custom')}
        >
          Montants libres
        </button>
      </div>
      {mode === 'equal' ? (
        <fieldset className="card stack">
          <legend>Participants</legend>
          {group.members.map((member) => (
            <label key={member.user_id} className="check">
              <input
                type="checkbox"
                checked={selected.includes(member.user_id)}
                onChange={() => toggleMember(member.user_id)}
              />
              <span>{member.name}</span>
            </label>
          ))}
        </fieldset>
      ) : (
        <fieldset className="card stack">
          <legend>Part de chacun</legend>
          {group.members.map((member) => (
            <label key={member.user_id} className="field">
              <span>{member.name}</span>
              <input
                inputMode="decimal"
                placeholder="0,00"
                value={customAmounts[member.user_id] ?? ''}
                onChange={(event) =>
                  setCustomAmounts((current) => ({ ...current, [member.user_id]: event.target.value }))
                }
              />
            </label>
          ))}
        </fieldset>
      )}
      {draft.splits.length > 0 && amountCents !== null && (
        <div className="card stack">
          <h2>Aperçu</h2>
          <ul className="splits">
            {draft.splits.map((split) => (
              <li key={split.user_id}>
                <span>{group.members.find((member) => member.user_id === split.user_id)?.name}</span>
                <span>{formatMoney(split.share_cents, currency)}</span>
              </li>
            ))}
          </ul>
          {remaining !== null && remaining !== 0 && (
            <p className="negative">Reste à répartir : {formatMoney(remaining, currency)}</p>
          )}
        </div>
      )}
      <section className="card stack">
        <h2>Aide d’un membre</h2>
        <p className="muted">L’aidant avance ce montant pour le bénéficiaire. Celui-ci le lui remboursera.</p>
        {aids.map((aid, index) => (
          <div className="split-forms" key={index}>
            <label className="field"><span>Aidant</span><select value={aid.helper_id} onChange={(event) => setAids((rows) => rows.map((row, i) => i === index ? { ...row, helper_id: Number(event.target.value) } : row))}>{group.members.map((member) => <option key={member.user_id} value={member.user_id}>{member.name}</option>)}</select></label>
            <label className="field"><span>Bénéficiaire</span><select value={aid.beneficiary_id} onChange={(event) => setAids((rows) => rows.map((row, i) => i === index ? { ...row, beneficiary_id: Number(event.target.value) } : row))}>{group.members.filter((member) => member.user_id !== aid.helper_id).map((member) => <option key={member.user_id} value={member.user_id}>{member.name}</option>)}</select></label>
            <label className="field"><span>Montant ({currency})</span><input inputMode="decimal" value={aid.amount_cents ? (aid.amount_cents / 100).toFixed(2) : ''} onChange={(event) => { const cents = parseAmountToCents(event.target.value); setAids((rows) => rows.map((row, i) => i === index ? { ...row, amount_cents: cents ?? 0 } : row)) }} /></label>
            <button type="button" className="btn ghost" onClick={() => setAids((rows) => rows.filter((_, i) => i !== index))}>Retirer</button>
          </div>
        ))}
        <button type="button" className="btn secondary" disabled={group.members.length < 2} onClick={() => { const helper = group.members.find((member) => member.user_id !== paidBy)?.user_id ?? group.members[0].user_id; const beneficiary = group.members.find((member) => member.user_id !== helper)?.user_id ?? helper; setAids((rows) => [...rows, { helper_id: helper, beneficiary_id: beneficiary, amount_cents: 0 }]) }}>Ajouter une aide</button>
      </section>
      {(formError ?? submit.error ?? draft.error) && (
        <p className="banner error" role="alert">
          {formError ?? submit.error ?? draft.error}
        </p>
      )}
      <button type="submit" className="btn" disabled={submit.pending}>
        {submit.pending ? 'Enregistrement…' : 'Enregistrer la dépense'}
      </button>
    </form>
  )
}

export default function AddExpensePage(props: AddExpensePageProps) {
  const { group, loading, error } = useGroup(props.groupId)

  if (loading && !group) {
    return <p className="muted page">Chargement du groupe…</p>
  }
  if (!group) {
    return (
      <div className="page stack">
        <button type="button" className="btn ghost back" onClick={props.onCancel}>
          Retour au groupe
        </button>
        <p className="banner error" role="alert">
          {error ?? 'Groupe introuvable.'}
        </p>
      </div>
    )
  }

  return <ExpenseForm key={group.id} {...props} group={group} />
}
