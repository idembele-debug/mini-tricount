export const CURRENCIES = [
  { code: 'MAD', label: 'Dirham marocain (MAD)' },
  { code: 'EUR', label: 'Euro (EUR)' },
  { code: 'USD', label: 'Dollar US (USD)' },
  { code: 'GBP', label: 'Livre sterling (GBP)' },
  { code: 'CHF', label: 'Franc suisse (CHF)' },
  { code: 'CAD', label: 'Dollar canadien (CAD)' },
] as const

export function validateEmail(value: string): string | null {
  const email = value.trim().toLowerCase()
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return 'Adresse email invalide.'
  }
  return null
}

export function validateLoginPassword(value: string): string | null {
  if (value.length < 1) return 'Indiquez votre mot de passe.'
  if (value.length > 128) return 'Le mot de passe est trop long.'
  return null
}

export function validatePassword(value: string): string | null {
  if (value.length < 8) return 'Le mot de passe doit contenir au moins 8 caractères.'
  if (value.length > 128) return 'Le mot de passe est trop long.'
  return null
}

export function validatePersonName(value: string): string | null {
  const name = value.trim()
  if (name.length < 2) return 'Le nom doit contenir au moins 2 caractères.'
  if (name.length > 100) return 'Le nom est trop long.'
  return null
}

export function validateGroupName(value: string): string | null {
  const name = value.trim()
  if (name.length < 2) return 'Le nom du groupe doit contenir au moins 2 caractères.'
  if (name.length > 100) return 'Le nom du groupe est trop long.'
  return null
}

export function validateInviteCode(value: string): string | null {
  const code = value.trim()
  if (code.length < 4 || code.length > 32) return 'Code d’invitation invalide.'
  return null
}

export function validateTitle(value: string): string | null {
  const title = value.trim()
  if (title.length < 2) return 'Le titre doit contenir au moins 2 caractères.'
  if (title.length > 150) return 'Le titre est trop long.'
  return null
}
