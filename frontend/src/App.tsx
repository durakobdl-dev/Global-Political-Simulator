import { useEffect } from 'react'
import {
  useParams,
  useNavigate,
  useLocation,
  NavLink,
  Route,
  Routes,
} from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import MapPage from './pages/MapPage'
import NewsPage from './pages/NewsPage'
import AdminPage from './pages/AdminPage'

export default function App() {
  const location = useLocation()
  const hidePicker = ['/map', '/news', '/admin'].includes(location.pathname)
  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      <nav className="flex items-center gap-4 border-b border-gray-800 px-6 py-3">
        <span className="font-semibold">Global Political Simulator</span>
        <NavLink
          to="/country/US"
          className={({ isActive }) =>
            isActive ? 'text-blue-400' : 'text-gray-400 hover:text-white'
          }
        >
          Dashboard
        </NavLink>
        <NavLink
          to="/map"
          className={({ isActive }) =>
            isActive ? 'text-blue-400' : 'text-gray-400 hover:text-white'
          }
        >
          Map
        </NavLink>
        <NavLink
          to="/news"
          className={({ isActive }) =>
            isActive ? 'text-blue-400' : 'text-gray-400 hover:text-white'
          }
        >
          News
        </NavLink>
        <NavLink
          to="/admin"
          className={({ isActive }) =>
            isActive ? 'text-blue-400' : 'text-gray-400 hover:text-white'
          }
        >
          Admin
        </NavLink>
        {hidePicker ? null : <CountryPicker />}
      </nav>
      <Routes>
        <Route path="/" element={<IndexRedirect />} />
        <Route path="/country/:id" element={<CountryRoute />} />
        <Route path="/map" element={<MapPage />} />
        <Route path="/news" element={<NewsPage />} />
        <Route path="/admin" element={<AdminPage />} />
      </Routes>
    </div>
  )
}

function IndexRedirect() {
  const nav = useNavigate()
  useEffect(() => {
    nav('/country/US', { replace: true })
  }, [nav])
  return null
}

function CountryRoute() {
  const { id } = useParams<{ id: string }>()
  if (!id) return null
  return <Dashboard id={id} />
}

function CountryPicker() {
  const nav = useNavigate()
  return (
    <label className="ml-auto flex items-center gap-2 text-sm">
      <span className="text-gray-400">Country</span>
      <input
        placeholder="US"
        onKeyDown={(e) => {
          const value = (e.target as HTMLInputElement).value
          if (e.key === 'Enter' && value) {
            nav(`/country/${encodeURIComponent(value.toUpperCase())}`)
          }
        }}
        className="w-20 rounded border border-gray-700 bg-gray-900 px-2 py-1"
      />
    </label>
  )
}
