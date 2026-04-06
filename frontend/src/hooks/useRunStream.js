import { useState, useEffect, useRef } from 'react'
import { createSSEConnection } from '../api/client.js'

export function useRunStream(runId) {
  const [stageStatuses, setStageStatuses] = useState({})
  const [logs, setLogs] = useState([])
  const [status, setStatus] = useState('pending')
  const [liveUrls, setLiveUrls] = useState({})
  const [complete, setComplete] = useState(false)
  const esRef = useRef(null)

  useEffect(() => {
    if (!runId) return

    // Reset state for new run
    setStageStatuses({})
    setLogs([])
    setStatus('running')
    setLiveUrls({})
    setComplete(false)

    const es = createSSEConnection(runId, (event) => {
      switch (event.type) {
        case 'run_state':
          if (event.run) {
            setStageStatuses(event.run.stage_statuses || {})
            setStatus(event.run.status || 'running')
            setLiveUrls(event.run.live_urls || {})
            if (['completed', 'failed', 'needs_review'].includes(event.run.status)) {
              setComplete(true)
            }
          }
          break

        case 'stage_running':
        case 'stage_success':
        case 'stage_failed':
        case 'stage_skipped':
          if (event.stage_statuses) {
            setStageStatuses(event.stage_statuses)
          }
          if (event.result?.live_urls) {
            setLiveUrls(event.result.live_urls)
          }
          break

        case 'log':
          if (event.entry) {
            setLogs((prev) => [...prev.slice(-500), event.entry])
          }
          break

        case 'pipeline_complete':
          setComplete(true)
          setStatus(event.run?.status || 'completed')
          if (event.run?.live_urls) setLiveUrls(event.run.live_urls)
          if (event.run?.stage_statuses) setStageStatuses(event.run.stage_statuses)
          es.close()
          break

        case 'pipeline_error':
          setComplete(true)
          setStatus('failed')
          es.close()
          break
      }
    })

    esRef.current = es
    return () => {
      es.close()
      esRef.current = null
    }
  }, [runId])

  return { stageStatuses, logs, status, liveUrls, complete }
}
