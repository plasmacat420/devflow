import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { ArrowLeft, Github, Globe, Server, RefreshCw } from 'lucide-react'
import StageTracker from '../components/StageTracker.jsx'
import LiveLogs from '../components/LiveLogs.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import { useRunStream } from '../hooks/useRunStream.js'
import { api } from '../api/client.js'

export default function RunDetail() {
  const { runId } = useParams()
  const { stageStatuses, logs, status, liveUrls, complete } = useRunStream(runId)
  const [run, setRun] = useState(null)
  const [retrying, setRetrying] = useState(false)

  useEffect(() => {
    api.getRun(runId).then(setRun).catch(() => {})
  }, [runId])

  async function handleRetry() {
    setRetrying(true)
    try {
      await api.retryRun(runId)
    } finally {
      setRetrying(false)
    }
  }

  const spec = run?.project_spec || {}
  const effectiveStatuses = Object.keys(stageStatuses).length > 0 ? stageStatuses : (run?.stage_statuses || {})
  const effectiveUrls = Object.keys(liveUrls).length > 0 ? liveUrls : (run?.live_urls || {})
  const effectiveStatus = status !== 'pending' ? status : (run?.status || 'unknown')

  return (
    <div className="space-y-6">
      {/* Back + header */}
      <div className="flex items-center gap-4">
        <Link to="/" className="text-slate-400 hover:text-slate-200 transition-colors">
          <ArrowLeft size={20} />
        </Link>
        <div className="flex-1">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-100">
              {run?.project_name || spec.title || 'Pipeline Run'}
            </h1>
            <StatusBadge status={effectiveStatus} />
          </div>
          <p className="text-slate-500 text-sm mt-0.5 font-mono">{runId}</p>
        </div>
        {(effectiveStatus === 'failed' || effectiveStatus === 'needs_review') && (
          <button onClick={handleRetry} disabled={retrying} className="btn-secondary flex items-center gap-2">
            <RefreshCw size={14} className={retrying ? 'animate-spin' : ''} />
            Retry
          </button>
        )}
      </div>

      {/* Project spec */}
      {spec.description && (
        <div className="card p-4">
          <p className="text-slate-300">{spec.description}</p>
          {spec.why && <p className="text-slate-500 text-sm mt-2">{spec.why}</p>}
          {spec.stack && (
            <div className="flex flex-wrap gap-1.5 mt-3">
              {spec.stack.map((s) => (
                <span key={s} className="badge bg-slate-800 text-slate-400">{s}</span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Stage tracker */}
      <div className="card p-5 space-y-4">
        <h2 className="font-semibold text-slate-200">Stage Progress</h2>
        <StageTracker stageStatuses={effectiveStatuses} />
      </div>

      {/* Logs */}
      <div>
        <h2 className="font-semibold text-slate-200 mb-3">Output</h2>
        <LiveLogs logs={logs} />
      </div>

      {/* Live URLs */}
      {Object.keys(effectiveUrls).length > 0 && (
        <div className="card p-5 space-y-3">
          <h2 className="font-semibold text-slate-200">Deployment</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {effectiveUrls.github_url && (
              <a href={effectiveUrls.github_url} target="_blank" rel="noreferrer"
                 className="flex items-center gap-2 card p-3 text-sm text-slate-300 hover:text-violet-400 hover:border-violet-500/30 transition-all">
                <Github size={16} /> GitHub
              </a>
            )}
            {effectiveUrls.pages_url && (
              <a href={effectiveUrls.pages_url} target="_blank" rel="noreferrer"
                 className="flex items-center gap-2 card p-3 text-sm text-slate-300 hover:text-violet-400 hover:border-violet-500/30 transition-all">
                <Globe size={16} /> Live Demo
              </a>
            )}
            {effectiveUrls.render_url && (
              <a href={effectiveUrls.render_url} target="_blank" rel="noreferrer"
                 className="flex items-center gap-2 card p-3 text-sm text-slate-300 hover:text-violet-400 hover:border-violet-500/30 transition-all">
                <Server size={16} /> API
              </a>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
