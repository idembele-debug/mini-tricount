import type { Split } from '../types/index.ts'
import type { Currency } from '../types/index.ts'

export function formatMoney(cents: number, currency: Currency): string {
  try {
    return new Intl.NumberFormat('fr-FR', {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(cents / 100)
  } catch {
    return `${(cents / 100).toFixed(2)} ${currency}`
  }
}

export function formatDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('fr-FR', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function parseAmountToCents(input: string): number | null {
  const normalized = input.trim().replace(/\s/g, '').replace(',', '.')
  if (!/^\d+(\.\d{1,2})?$/.test(normalized)) return null
  const [whole, fraction = ''] = normalized.split('.')
  const cents = Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
  if (!Number.isSafeInteger(cents) || cents <= 0 || cents > 100_000_000) return null
  return cents
}

export function equalSplits(amountCents: number, userIds: number[]): Split[] {
  if (userIds.length === 0 || amountCents <= 0 || amountCents < userIds.length) return []
  const base = Math.floor(amountCents / userIds.length)
  let remainder = amountCents % userIds.length
  return userIds
    .map((userId) => {
      const shareCents = base + (remainder > 0 ? 1 : 0)
      if (remainder > 0) remainder -= 1
      return { user_id: userId, share_cents: shareCents }
    })
    .filter((split) => split.share_cents > 0)
}

export function sumShares(splits: Split[]): number {
  return splits.reduce((total, split) => total + split.share_cents, 0)
}

export function roleLabel(role: string): string {
  return role === 'admin' ? 'Admin' : 'Membre'
}

export function memberName(members: { user_id: number; name: string }[], userId: number): string {
  return members.find((member) => member.user_id === userId)?.name ?? 'Membre'
}

export async function copyText(value: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(value)
      return true
    }
  } catch {
    // Le presse-papiers peut être refusé hors contexte sécurisé : repli ci-dessous.
  }
  try {
    const area = document.createElement('textarea')
    area.value = value
    area.setAttribute('readonly', '')
    area.style.position = 'fixed'
    area.style.left = '-9999px'
    document.body.appendChild(area)
    area.select()
    const copied = document.execCommand('copy')
    area.remove()
    return copied
  } catch {
    return false
  }
}
