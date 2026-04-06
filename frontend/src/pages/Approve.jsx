import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { CheckCircle } from 'lucide-react'
import PostPreview from '../components/PostPreview.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import { api } from '../api/client.js'

export default function Approve() {
  const { postId } = useParams()
  const navigate = useNavigate()
  const [posts, setPosts] = useState([])
  const [selectedPost, setSelectedPost] = useState(null)
  const [posted, setPosted] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    api.listPendingPosts()
      .then((data) => {
        setPosts(data)
        if (postId) {
          setSelectedPost(data.find((p) => p.id === postId) || null)
        } else if (data.length > 0) {
          setSelectedPost(data[0])
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [postId])

  function handleApproved(result) {
    setPosted(true)
    setTimeout(() => {
      navigate('/')
    }, 3000)
  }

  function handleDiscarded() {
    setPosts((prev) => prev.filter((p) => p.id !== selectedPost?.id))
    setSelectedPost(null)
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-600">
        Loading...
      </div>
    )
  }

  if (posted) {
    return (
      <div className="flex flex-col items-center justify-center h-64 space-y-4">
        <CheckCircle size={48} className="text-emerald-400" />
        <p className="text-xl font-semibold text-slate-200">Posted to LinkedIn!</p>
        <p className="text-slate-500">Redirecting to dashboard...</p>
      </div>
    )
  }

  if (posts.length === 0) {
    return (
      <div className="card p-12 text-center space-y-3">
        <p className="text-slate-500 text-lg">No posts awaiting approval</p>
        <p className="text-slate-600 text-sm">Posts appear here after a successful pipeline run</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">LinkedIn Approval</h1>
        <p className="text-slate-500 mt-1">Review and approve before publishing</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Post list */}
        <div className="space-y-2">
          <h2 className="text-sm font-medium text-slate-400 uppercase tracking-wide">
            Pending ({posts.length})
          </h2>
          {posts.map((post) => (
            <button
              key={post.id}
              onClick={() => setSelectedPost(post)}
              className={`w-full text-left card p-3 transition-all hover:border-slate-700 ${
                selectedPost?.id === post.id ? 'border-violet-500/50' : ''
              }`}
            >
              <p className="font-medium text-slate-200 text-sm truncate">
                {post.project_name || 'Unnamed'}
              </p>
              <p className="text-xs text-slate-500 mt-1 line-clamp-2">{post.post_text}</p>
              <div className="mt-2">
                <StatusBadge status={post.status} />
              </div>
            </button>
          ))}
        </div>

        {/* Post preview */}
        <div className="lg:col-span-2">
          {selectedPost ? (
            <div>
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-slate-200">
                  {selectedPost.project_name}
                </h2>
                <StatusBadge status={selectedPost.status} />
              </div>
              <PostPreview
                post={selectedPost}
                onApproved={handleApproved}
                onDiscarded={handleDiscarded}
              />
            </div>
          ) : (
            <div className="card p-12 text-center text-slate-600">
              Select a post to review
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
