import { useState } from 'react'
import { Copy, Check, X, Edit3, ExternalLink } from 'lucide-react'
import { api } from '../api/client.js'

export default function PostPreview({ post, onDiscarded }) {
  const [text, setText] = useState(post.post_text || '')
  const [hashtags, setHashtags] = useState(post.hashtags || [])
  const [editing, setEditing] = useState(false)
  const [copied, setCopied] = useState(false)

  const fullText = hashtags.length
    ? `${text}\n\n${hashtags.map((h) => `#${h.lstrip?.('#') ?? h}`).join(' ')}`
    : text

  const charCount = fullText.length

  async function handleSave() {
    await api.updatePost(post.id, { post_text: text, hashtags })
    setEditing(false)
  }

  async function handleCopyAndOpen() {
    await navigator.clipboard.writeText(fullText)
    setCopied(true)
    setTimeout(() => setCopied(false), 3000)
    // Mark as approved in DB
    await api.approvePost(post.id).catch(() => {})
    // Open LinkedIn in new tab
    window.open('https://www.linkedin.com/feed/', '_blank')
  }

  async function handleDiscard() {
    await api.discardPost(post.id)
    onDiscarded?.()
  }

  function removeHashtag(tag) {
    setHashtags(hashtags.filter((h) => h !== tag))
  }

  function addHashtag(e) {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault()
      const val = e.target.value.trim().replace(/^#/, '')
      if (val && !hashtags.includes(val)) {
        setHashtags([...hashtags, val])
      }
      e.target.value = ''
    }
  }

  return (
    <div className="card p-6 space-y-5">
      {/* Screenshot */}
      {post.screenshot_path && (
        <div className="rounded-lg overflow-hidden border border-slate-800 bg-slate-950">
          <img
            src={`/api/captures/${encodeURIComponent(post.screenshot_path.split('/').pop())}`}
            alt="Project screenshot"
            className="w-full object-cover max-h-64"
            onError={(e) => { e.target.style.display = 'none' }}
          />
        </div>
      )}

      {/* Post text */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <label className="text-xs font-medium text-slate-400 uppercase tracking-wide">
            Post Copy
          </label>
          <button
            onClick={() => setEditing(!editing)}
            className="text-xs text-slate-500 hover:text-violet-400 flex items-center gap-1 transition-colors"
          >
            <Edit3 size={12} />
            {editing ? 'Preview' : 'Edit'}
          </button>
        </div>
        {editing ? (
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={8}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-sm text-slate-200
                       font-mono resize-none focus:outline-none focus:border-violet-500 transition-colors"
          />
        ) : (
          <div className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-sm text-slate-300 whitespace-pre-wrap leading-relaxed">
            {text || <span className="text-slate-600 italic">No post text</span>}
          </div>
        )}
        <p className={`text-xs mt-1 text-right ${charCount > 3000 ? 'text-red-400' : 'text-slate-600'}`}>
          {charCount} / 3000 chars
        </p>
      </div>

      {/* Hashtags */}
      <div>
        <label className="text-xs font-medium text-slate-400 uppercase tracking-wide mb-2 block">
          Hashtags ({hashtags.length}/15)
        </label>
        <div className="flex flex-wrap gap-1.5 mb-2">
          {hashtags.map((tag) => (
            <span
              key={tag}
              className="flex items-center gap-1 bg-violet-500/10 text-violet-400 text-xs px-2 py-0.5 rounded-full"
            >
              #{tag.replace(/^#/, '')}
              <button onClick={() => removeHashtag(tag)} className="hover:text-red-400 transition-colors">
                <X size={10} />
              </button>
            </span>
          ))}
        </div>
        {editing && hashtags.length < 15 && (
          <input
            type="text"
            placeholder="Type tag and press Enter"
            onKeyDown={addHashtag}
            className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-slate-300
                       focus:outline-none focus:border-violet-500 transition-colors"
          />
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center gap-3 pt-2">
        <button
          onClick={handleCopyAndOpen}
          className="btn-primary flex items-center gap-2 bg-violet-600 hover:bg-violet-500"
        >
          {copied
            ? <><Check size={16} className="text-emerald-300" /> Copied! Opening LinkedIn...</>
            : <><Copy size={16} /> Copy & Open LinkedIn</>
          }
        </button>
        {editing && (
          <button onClick={handleSave} className="btn-secondary text-sm">
            Save Draft
          </button>
        )}
        <button
          onClick={handleDiscard}
          className="btn-secondary text-sm text-red-400 hover:text-red-300 ml-auto"
        >
          <X size={14} className="inline mr-1" />
          Discard
        </button>
      </div>

      {copied && (
        <p className="text-xs text-emerald-400 text-center">
          Post copied to clipboard — paste it into LinkedIn and hit Post!
        </p>
      )}
    </div>
  )
}
