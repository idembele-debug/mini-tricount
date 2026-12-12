export type Currency = 'MAD' | 'EUR' | 'USD' | 'XOF'

export interface User {
  id: number
  email: string
  name: string
  created_at: string
  avatar_data: string | null
  profile_color: string | null
}

export interface AuthToken {
  access_token: string
  token_type: string
}

export interface Group {
  id: number
  name: string
  invite_code: string
  currency: Currency
  created_by: number
  created_at: string
  joined_at?: string | null
}

export interface GroupMember {
  user_id: number
  name: string
  avatar_data: string | null
  role: string
}

export interface GroupDetail extends Group {
  members: GroupMember[]
}

export interface Split {
  user_id: number
  share_cents: number
}

export interface ExpenseAid {
  helper_id: number
  beneficiary_id: number
  amount_cents: number
}

export interface ExpenseContribution {
  user_id: number
  amount_cents: number
}

export interface Expense {
  id: number
  group_id: number
  created_by: number
  title: string
  amount_cents: number
  created_at: string
  splits: Split[]
  aids: ExpenseAid[]
  contributions: ExpenseContribution[]
}

export interface MemberBalance {
  user_id: number
  name: string
  net_cents: number
}

export interface Transfer {
  from_user_id: number
  from_name: string
  to_user_id: number
  to_name: string
  amount_cents: number
  is_aid_repayment?: boolean
}

export interface GroupBalances {
  group_id: number
  currency: Currency
  balances: MemberBalance[]
  transfers: Transfer[]
}

export interface ExpenseDraft {
  title: string
  amount_cents: number
  splits: Split[]
  aids: ExpenseAid[]
  contributions: ExpenseContribution[]
}
