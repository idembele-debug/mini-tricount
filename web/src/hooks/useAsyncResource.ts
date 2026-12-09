import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage } from '../services/api.ts'

export function useAsyncResource<T>(load: () => Promise<T>, fallback: string) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const requestId = useRef(0)

  const reload = useCallback(async () => {
    const id = ++requestId.current
    setLoading(true)
    setError(null)
    try {
      const next = await load()
      if (id !== requestId.current) return
      setData(next)
    } catch (caught) {
      if (id !== requestId.current) return
      setError(errorMessage(caught, fallback))
    } finally {
      if (id === requestId.current) setLoading(false)
    }
  }, [load, fallback])

  useEffect(() => {
    setData(null)
    void reload()
  }, [reload])

  return { data, loading, error, reload }
}
