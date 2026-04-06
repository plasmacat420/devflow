import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Bell } from 'lucide-react'
import PipelineButton from '../components/PipelineButton.jsx'
import StageTracker from '../components/StageTracker.jsx'
import LiveLogs from '../components/LiveLogs.jsx'
import RunCard from '../components/RunCard.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import { usePipeline } from '../hooks/usePipeline.js'
import { useRunStream } from '../hooks/useRunStream.js'
import { api } from '../api/client.js'

export default function Dashboard() {
  const navigate = useNavigate()
  const { runId, loading, error: pipelineError, startPipeline } = usePipeline()
  const { stageStatuses, logs, status, liveUrls, complete } = useRunStream(runId)
  const [runs, setRuns] = useState([])
  const [pendingPosts, setPendingPosts] = useState([])

  useEffect(() => {
    api.listRuns().then(setRuns).catch(() => {})
    api.listPendingPosts().then(setPendingPosts).catch(() => {})
  }, [])

  // Refresh run list when pipeline completes
  useEffect(() => {
    if (complete) {
      api.listRuns().then(setRuns).catch(() => {})
      api.listPendingPosts().then(setPendingPosts).catch(() => {})
    }
  }, [complete])

  async function handleRunPipeline() {
    const newRunId = await startPipeline()
    if (newRunId) {
      // Stay on dashboard to show live progress
    }
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-100">DevFlow</h1>
          <p className="text-slate-500 mt-1">Autonomous AI engineering pipeline</p>
        </div>
        <PipelineButton
          onClick={handleRunPipeline}
          loading={loading || (runId && !complete)}
          disabled={false}
        />
      </div>

      {/* Error */}
      {pipelineError && (
        <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 text-red-400 text-sm">
          {pipelineError}
        </div>
      )}

      {/* Pending approvals banner */}
      {pendingPosts.length > 0 && (
        <Link
          to="/approve"
          className="flex items-center gap-3 bg-violet-500/10 border border-violet-500/30
                     rounded-xl p-4 hover:bg-violet-500/15 transition-colors"
        >
          <Bell size={18} className="text-violet-400" />
          <span className="text-violet-300 font-medium">
            {pendingPosts.length} LinkedIn post{pendingPosts.length > 1 ? 's' : ''} awaiting approval
          </span>
          <span className="ml-auto text-violet-400 text-sm">Review →</span>
        </Link>
      )}

      {/* Active pipeline */}
      {runId && (
        <div className="card p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-200">Active Pipeline</h2>
            <div className="flex items-center gap-3">
              <StatusBadge status={complete ? status : 'running'} />
              <Link to={`/runs/${runId}`} className="text-xs text-slate-400 hover:text-violet-400 transition-colors">
                Full view →
              </Link>
            </div>
          </div>
          <StageTracker
            stageStatuses={stageStatuses}
            onStageClick={(stage) => navigate(`/runs/${runId}#${stage}`)}
          />
          <LiveLogs logs={logs} />

          {/* Live URLs on completion */}
          {complete && Object.keys(liveUrls).length > 0 && (
            <div className="grid grid-cols-2 gap-3 pt-2">
              {liveUrls.github_url && (
                <a href={liveUrls.github_url} target="_blank" rel="noreferrer"
                   className="card p-3 text-center text-sm text-slate-300 hover:text-violet-400 hover:border-violet-500/30 transition-all">
                  GitHub Repository
                </a>
              )}
              {liveUrls.pages_url && (
                <a href={liveUrls.pages_url} target="_blank" rel="noreferrer"
                   className="card p-3 text-center text-sm text-slate-300 hover:text-violet-400 hover:border-violet-500/30 transition-all">
                  Live Demo
                </a>
              )}
            </div>
          )}
        </div>
      )}

      {/* Recent runs */}
      <div>
        <h2 className="font-semibold text-slate-200 mb-4">Recent Runs</h2>
        {runs.length === 0 ? (
          <div className="card p-8 text-center text-slate-600">
            No pipeline runs yet. Click <strong className="text-slate-400">Run Pipeline</strong> to start.
          </div>
        ) : (
          <div className="space-y-3">
            {runs.map((run) => (
              <RunCard key={run.id} run={run} />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
