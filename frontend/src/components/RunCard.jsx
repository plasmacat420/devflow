import { Link } from 'react-router-dom'
import { Github, Globe, Server, Clock } from 'lucide-react'
import StatusBadge from './StatusBadge.jsx'

const STAGE_KEYS = ['idea', 'build', 'validate', 'deploy', 'capture', 'post']

const DOT_COLOR = {
  pending:  'bg-slate-700',
  running:  'bg-amber-400 animate-pulse',
  success:  'bg-emerald-500',
  failed:   'bg-red-500',
  skipped:  'bg-slate-700',
}

function formatDuration(started, completed) {
  if (!started) return null
  const end = completed ? new Date(completed) : new Date()
  const diffMs = end - new Date(started)
  const mins = Math.floor(diffMs / 60000)
  const secs = Math.floor((diffMs % 60000) / 1000)
  return mins > 0 ? `${mins}m ${secs}s` : `${secs}s`
}

export default function RunCard({ run }) {
  const { id, project_name, status, stage_statuses = {}, live_urls = {}, started_at, completed_at } = run
  const duration = formatDuration(started_at, completed_at)

  return (
    <div className="card p-4 hover:border-slate-700 transition-colors">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <h3 className="font-semibold text-slate-100 truncate">
              {project_name || 'Unnamed project'}
            </h3>
            <StatusBadge status={status} />
          </div>

          {/* Stage dots */}
          <div className="flex items-center gap-1 my-2">
            {STAGE_KEYS.map((key) => (
              <div
                key={key}
                title={key}
                className={`w-2.5 h-2.5 rounded-full ${DOT_COLOR[stage_statuses[key]] || DOT_COLOR.pending}`}
              />
            ))}
          </div>

          {/* Meta */}
          <div className="flex items-center gap-4 text-xs text-slate-500">
            {started_at && (
              <span className="flex items-center gap-1">
                <Clock size={11} />
                {new Date(started_at).toLocaleString()}
              </span>
            )}
            {duration && <span>{duration}</span>}
          </div>

          {/* URLs */}
          {Object.keys(live_urls).length > 0 && (
            <div className="flex items-center gap-3 mt-2">
              {live_urls.github_url && (
                <a
                  href={live_urls.github_url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1 text-xs text-slate-400 hover:text-violet-400 transition-colors"
                >
                  <Github size={12} /> GitHub
                </a>
              )}
              {live_urls.pages_url && (
                <a
                  href={live_urls.pages_url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1 text-xs text-slate-400 hover:text-violet-400 transition-colors"
                >
                  <Globe size={12} /> Pages
                </a>
              )}
              {live_urls.render_url && (
                <a
                  href={live_urls.render_url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1 text-xs text-slate-400 hover:text-violet-400 transition-colors"
                >
                  <Server size={12} /> API
                </a>
              )}
            </div>
          )}
        </div>

        <Link
          to={`/runs/${id}`}
          className="btn-secondary text-xs whitespace-nowrap flex-shrink-0"
        >
          View Details
        </Link>
      </div>
    </div>
  )
}
