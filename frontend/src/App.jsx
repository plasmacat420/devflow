import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import Dashboard from './pages/Dashboard.jsx'
import RunDetail from './pages/RunDetail.jsx'
import Approve from './pages/Approve.jsx'
import { Zap } from 'lucide-react'

function NavBar() {
  return (
    <nav className="border-b border-slate-800 bg-slate-950/80 backdrop-blur sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-6 h-14 flex items-center gap-8">
        <div className="flex items-center gap-2 font-bold text-lg text-violet-400">
          <Zap size={20} className="fill-violet-400" />
          DevFlow
        </div>
        <div className="flex items-center gap-6 text-sm">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              isActive ? 'text-violet-400' : 'text-slate-400 hover:text-slate-200'
            }
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/approve"
            className={({ isActive }) =>
              isActive ? 'text-violet-400' : 'text-slate-400 hover:text-slate-200'
            }
          >
            Approvals
          </NavLink>
        </div>
      </div>
    </nav>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen">
        <NavBar />
        <main className="max-w-7xl mx-auto px-6 py-8">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/runs/:runId" element={<RunDetail />} />
            <Route path="/approve" element={<Approve />} />
            <Route path="/approve/:postId" element={<Approve />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}
