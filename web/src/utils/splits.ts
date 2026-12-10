import type { Split } from '../types/index.ts'
import { equalSplits, parseAmountToCents, sumShares } from './format.ts'

type SplitDraft = {
  splits: Split[]
  error: string | null
}

export function collectSplits(
  mode: 'equal' | 'custom',
  amountCents: number | null,
  selectedIds: number[],
  members: { user_id: number }[],
  customAmounts: Record<number, string>,
): SplitDraft {
  if (amountCents === null) {
    return { splits: [], error: null }
  }

  if (mode === 'equal') {
    if (amountCents < selectedIds.length) {
      return { splits: [], error: 'Le montant en centimes doit couvrir chaque participant. Réduisez le nombre de participants ou utilisez des montants libres.' }
    }
    const splits = equalSplits(amountCents, selectedIds)
    if (splits.length === 0) {
      return { splits, error: 'Choisissez au moins un participant.' }
    }
    return { splits, error: null }
  }

  const splits: Split[] = []
  for (const member of members) {
    const raw = (customAmounts[member.user_id] ?? '').trim()
    if (!raw) continue
    const share = parseAmountToCents(raw)
    if (share === null) {
      return {
        splits,
        error: 'Chaque part saisie doit être un montant positif, avec au maximum deux décimales.',
      }
    }
    splits.push({ user_id: member.user_id, share_cents: share })
  }

  if (splits.length === 0) {
    return { splits, error: 'Indiquez au moins une part positive.' }
  }
  if (sumShares(splits) !== amountCents) {
    return { splits, error: 'La somme des parts doit être exactement égale au montant.' }
  }
  return { splits, error: null }
}
