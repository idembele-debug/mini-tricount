import { useState } from 'react'

export type AppRoute =
  | { name: 'groups' }
  | { name: 'group'; groupId: number }
  | { name: 'expense'; groupId: number }
  | { name: 'profile' }

export function useAppRoute() {
  const [route, setRoute] = useState<AppRoute>({ name: 'groups' })

  return {
    route,
    openGroups: () => setRoute({ name: 'groups' }),
    openGroup: (groupId: number) => setRoute({ name: 'group', groupId }),
    openExpense: (groupId: number) => setRoute({ name: 'expense', groupId }),
    openProfile: () => setRoute({ name: 'profile' }),
    reset: () => setRoute({ name: 'groups' }),
  }
}
