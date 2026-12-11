import { useState } from 'react'

export type AppRoute =
  | { name: 'groups' }
  | { name: 'group'; groupId: number }
  | { name: 'chat'; groupId: number }
  | { name: 'expense'; groupId: number }
  | { name: 'profile' }

export function useAppRoute() {
  const [route, setRoute] = useState<AppRoute>({ name: 'groups' })

  return {
    route,
    openGroups: () => setRoute({ name: 'groups' }),
    openGroup: (groupId: number) => setRoute({ name: 'group', groupId }),
    openChat: (groupId: number) => setRoute({ name: 'chat', groupId }),
    openExpense: (groupId: number) => setRoute({ name: 'expense', groupId }),
    openProfile: () => setRoute({ name: 'profile' }),
    reset: () => setRoute({ name: 'groups' }),
  }
}
