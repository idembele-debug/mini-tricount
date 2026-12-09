import { useCallback } from 'react'
import { listGroups } from '../services/api.ts'
import { useAsyncResource } from './useAsyncResource.ts'

export function useGroups() {
  const load = useCallback(() => listGroups(), [])
  const { data, loading, error, reload } = useAsyncResource(load, 'Impossible de charger les groupes.')
  return { groups: data ?? [], loading, error, reload }
}
