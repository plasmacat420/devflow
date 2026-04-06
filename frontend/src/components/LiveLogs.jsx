import { useEffect, useRef, useState } from 'react'
import { clsx } from 'clsx'
import { Copy, Check } from 'lucide-react'

const LEVEL_STYLE = {
  info:    'text-slate-400',
  warning: 'text-amber-400',
  error:   'text-red-400',
  debug:   'text-slate-600',
}

export default function LiveLogs({ logs = [] }) {
  const bottomRef = useRef(null)
  const [copied, setCopied] = useState(false)
  const [autoScroll, setAutoScroll] = useState(true)

  useEffect(() => {
    if (autoScroll && bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [logs, autoScroll])

  function handleCopy() {
    const text = logs.map((l) => `[${l.level}] ${l.timestamp} ${l.message}`).join('\n')
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  return (
    <div className="card flex flex-col h-80">
      <div className="flex items-center justify-between px-4 py-2 border-b border-slate-800">
        <span className="text-xs font-mono text-slate-500">LIVE OUTPUT</span>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-xs text-slate-500 cursor-pointer">
            <input
              type="checkbox"
              checked={autoScroll}
              onChange={(e) => setAutoScroll(e.target.checked)}
              className="accent-violet-500"
            />
            Auto-scroll
          </label>
          <button
            onClick={handleCopy}
            className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200 transition-colors"
          >
            {copied ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
            {copied ? 'Copied' : 'Copy'}
          </button>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto p-3 font-mono text-xs space-y-0.5">
        {logs.length === 0 && (
          <p className="text-slate-600 italic">Waiting for output...</p>
        )}
        {logs.map((log, i) => (
          <div key={i} className="flex gap-2 leading-5">
            <span className="text-slate-700 flex-shrink-0 tabular-nums">
              {new Date(log.timestamp).toLocaleTimeString()}
            </span>
            <span className={clsx(LEVEL_STYLE[log.level] || 'text-slate-400', 'break-all')}>
              {log.message}
            </span>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
