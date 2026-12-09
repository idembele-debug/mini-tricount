import { useCallback } from 'react'
import { getBalances, getGroup, listExpenses } from '../services/api.ts'
import { useAsyncResource } from './useAsyncResource.ts'

export function useGroup(groupId: number) {
  const load = useCallback(() => getGroup(groupId), [groupId])
  const { data, loading, error, reload } = useAsyncResource(load, 'Impossible de charger le groupe.')
  return { group: data, loading, error, reload }
}

export function useGroupWorkspace(groupId: number) {
  const load = useCallback(async () => {
    const [group, expenses, balances] = await Promise.all([
      getGroup(groupId),
      listExpenses(groupId),
      getBalances(groupId),
    ])
    return { group, expenses, balances }
  }, [groupId])

  const { data, loading, error, reload } = useAsyncResource(load, 'Impossible de charger le groupe.')
  return {
    group: data?.group ?? null,
    expenses: data?.expenses ?? [],
    balances: data?.balances ?? null,
    loading,
    error,
    reload,
  }
}
