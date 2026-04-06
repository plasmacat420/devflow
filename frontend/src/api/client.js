const BASE = import.meta.env.VITE_API_URL || ''

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const err = await res.text()
    throw new Error(err || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  // Pipeline
  startPipeline: (customProject = null) =>
    request('/api/pipeline/run', {
      method: 'POST',
      body: JSON.stringify({ custom_project: customProject }),
    }),

  listRuns: () => request('/api/pipeline/runs'),

  getRun: (runId) => request(`/api/pipeline/runs/${runId}`),

  retryRun: (runId) =>
    request(`/api/pipeline/runs/${runId}/retry`, { method: 'POST' }),

  // LinkedIn
  listPosts: () => request('/api/linkedin/posts'),

  listPendingPosts: () => request('/api/linkedin/posts/pending'),

  getPost: (postId) => request(`/api/linkedin/posts/${postId}`),

  updatePost: (postId, updates) =>
    request(`/api/linkedin/posts/${postId}`, {
      method: 'PUT',
      body: JSON.stringify(updates),
    }),

  approvePost: (postId) =>
    request(`/api/linkedin/posts/${postId}/approve`, { method: 'POST' }),

  discardPost: (postId) =>
    request(`/api/linkedin/posts/${postId}/discard`, { method: 'POST' }),
}

export function createSSEConnection(runId, onEvent) {
  const url = `${BASE}/api/pipeline/status/${runId}`
  const es = new EventSource(url)
  es.onmessage = (e) => {
    try {
      onEvent(JSON.parse(e.data))
    } catch {
      // ignore parse errors
    }
  }
  es.onerror = () => es.close()
  return es
}
