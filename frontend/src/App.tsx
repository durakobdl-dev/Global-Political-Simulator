import { useEffect } from 'react'
import { useParams, useNavigate, Route, Routes } from 'react-router-dom'
import Dashboard from './pages/Dashboard'

export default function App() {
  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      <nav className="flex items-center gap-4 border-b border-gray-800 px-6 py-3">
        <span className="font-semibold">Global Political Simulator</span>
        <CountryPicker />
      </nav>
      <Routes>
        <Route path="/" element={<IndexRedirect />} />
        <Route path="/country/:id" element={<CountryRoute />} />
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
    <label className="flex items-center gap-2 text-sm">
      <span className="text-gray-400">Country</span>
      <input
        placeholder="US"
        onKeyDown={(e) => {
          if (e.key === 'Enter') {
            nav(`/country/${(e.target as HTMLInputElement).value.toUpperCase()}`)
          }
        }}
        className="w-20 rounded border border-gray-700 bg-gray-900 px-2 py-1"
      />
    </label>
  )
}
