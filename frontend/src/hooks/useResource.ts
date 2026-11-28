import { useEffect, useState } from 'react'

interface Settled<T> {
  key: string
  data?: T
  error?: string
}

/**
 * Fetch `load(key)` whenever `key` changes, cancelling stale requests.
 * State is keyed, so a result for an old key is never shown for a new one.
 * `load` must be stable (e.g. a module-level function).
 */
export function useResource<T>(
  key: string | null,
  load: (key: string, signal: AbortSignal) => Promise<T>,
) {
  const [settled, setSettled] = useState<Settled<T> | null>(null)

  useEffect(() => {
    if (!key) return
    const controller = new AbortController()
    load(key, controller.signal)
      .then((data) => setSettled({ key, data }))
      .catch((err: Error) => {
        if (!controller.signal.aborted) setSettled({ key, error: err.message })
      })
    return () => controller.abort()
  }, [key, load])

  const current = key && settled?.key === key ? settled : null
  return {
    loading: key !== null && current === null,
    data: current?.data ?? null,
    error: current?.error ?? null,
  }
}
