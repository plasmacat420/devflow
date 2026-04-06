import { useState, useCallback } from 'react'
import { api } from '../api/client.js'

export function usePipeline() {
  const [runId, setRunId] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const startPipeline = useCallback(async (customProject = null) => {
    setLoading(true)
    setError(null)
    try {
      const { run_id } = await api.startPipeline(customProject)
      setRunId(run_id)
      return run_id
    } catch (err) {
      setError(err.message)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  return { runId, loading, error, startPipeline }
}
