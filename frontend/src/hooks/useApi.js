import { useCallback, useEffect, useRef, useState } from 'react'
import { parseApiError } from '../services/api'

/** Load data on mount / when deps change. Returns {data, loading, error, reload}. Ignores stale responses. */
export function useApi(fn, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: null })
  const run = useRef(0)
  const load = useCallback(async () => {
    const id = ++run.current
    setState((s) => ({ ...s, loading: true, error: null }))
    try {
      const data = await fn()
      if (id === run.current) setState({ data, loading: false, error: null })
    } catch (err) {
      if (id === run.current) setState({ data: null, loading: false, error: parseApiError(err) })
    }
  }, deps) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { load() }, [load])
  return { ...state, reload: load }
}

export function useDebounced(value, ms = 300) {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}
