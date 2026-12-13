import type {
  AuthToken,
  Currency,
  Expense,
  ExpenseDraft,
  Group,
  GroupBalances,
  GroupDetail,
  User,
} from '../types/index.ts'

const configuredApiUrl = import.meta.env.VITE_API_URL?.trim()
const API_BASE_URL = (configuredApiUrl || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')).replace(/\/$/, '')
if (!API_BASE_URL) {
  throw new Error('VITE_API_URL doit être défini pour les builds de production.')
}

let accessToken: string | null = null
try { accessToken = window.sessionStorage.getItem('mini-tricount-token') } catch { accessToken = null }
let onUnauthorized: (() => void) | null = null

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function clearSession(): void {
  accessToken = null
  try { window.sessionStorage.removeItem('mini-tricount-token') } catch { /* storage may be unavailable */ }
}

export function hasSessionToken(): boolean {
  return Boolean(accessToken)
}

function saveToken(token: string): void {
  accessToken = token
  try { window.sessionStorage.setItem('mini-tricount-token', token) } catch { /* in-memory session remains usable */ }
}

export function restoreSession(): Promise<User> { return request<User>('/auth/me') }

export function updateProfile(data: Partial<{ avatar_data: string | null; profile_color: string | null }>): Promise<User> {
  return request<User>('/auth/me', { method: 'PATCH', body: JSON.stringify(data) })
}

export function changePassword(current_password: string, new_password: string): Promise<void> {
  return request<void>('/auth/change-password', { method: 'POST', body: JSON.stringify({ current_password, new_password }) })
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler
}

export function errorMessage(error: unknown, fallback = 'Une erreur est survenue.'): string {
  if (error instanceof ApiError) return error.message
  return fallback
}

function extractDetail(payload: unknown): string {
  if (!payload || typeof payload !== 'object' || !('detail' in payload)) {
    return 'Une erreur est survenue.'
  }
  const detail = (payload as { detail?: unknown }).detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (item && typeof item === 'object' && 'msg' in item) {
          return String((item as { msg: unknown }).msg).replace(/^Value error,\s*/i, '')
        }
        return ''
      })
      .filter(Boolean)
    if (messages.length > 0) return messages.join(' ')
  }
  return 'Une erreur est survenue.'
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`)
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers })
  } catch {
    throw new ApiError(0, 'Connexion à l’API impossible. Vérifiez son URL, le réseau et les origines CORS autorisées.')
  }

  if (response.status === 401 && accessToken && !path.startsWith('/auth/login') && !path.startsWith('/auth/register')) {
    accessToken = null
    onUnauthorized?.()
  }

  if (response.status === 204) {
    return undefined as T
  }

  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text) as unknown
    } catch {
      payload = null
    }
  }

  if (!response.ok) {
    throw new ApiError(response.status, extractDetail(payload))
  }
  return payload as T
}

export async function loginUser(email: string, password: string): Promise<User> {
  const token = await request<AuthToken>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
  saveToken(token.access_token)
  try {
    return await request<User>('/auth/me')
  } catch (error) {
    accessToken = null
    throw error
  }
}

export async function registerUser(email: string, password: string, name: string): Promise<User> {
  await request<User>('/auth/register', {
    method: 'POST',
    body: JSON.stringify({ email, password, name }),
  })
  try {
    return await loginUser(email, password)
  } catch {
    throw new ApiError(0, 'Compte créé. Connectez-vous avec ces identifiants.')
  }
}

export function listGroups(): Promise<Group[]> {
  return request<Group[]>('/groups')
}

export function createGroup(name: string, currency: Currency): Promise<Group> {
  return request<Group>('/groups', {
    method: 'POST',
    body: JSON.stringify({ name, currency }),
  })
}

export function joinGroup(inviteCode: string): Promise<Group> {
  return request<Group>('/groups/join', {
    method: 'POST',
    body: JSON.stringify({ invite_code: inviteCode }),
  })
}

export function getGroup(groupId: number): Promise<GroupDetail> {
  return request<GroupDetail>(`/groups/${groupId}`)
}

export function leaveGroup(groupId: number, userId: number): Promise<void> {
  return request<void>(`/groups/${groupId}/members/${userId}`, { method: 'DELETE' })
}

export function removeGroupMember(groupId: number, userId: number): Promise<void> {
  return request<void>(`/groups/${groupId}/members/${userId}`, { method: 'DELETE' })
}

export function listExpenses(groupId: number): Promise<Expense[]> {
  return request<Expense[]>(`/groups/${groupId}/expenses`)
}

export function createExpense(groupId: number, draft: ExpenseDraft): Promise<Expense> {
  return request<Expense>(`/groups/${groupId}/expenses`, {
    method: 'POST',
    body: JSON.stringify(draft),
  })
}

export function deleteExpense(groupId: number, expenseId: number): Promise<void> {
  return request<void>(`/groups/${groupId}/expenses/${expenseId}`, { method: 'DELETE' })
}

export function getBalances(groupId: number): Promise<GroupBalances> {
  return request<GroupBalances>(`/groups/${groupId}/balances`)
}
