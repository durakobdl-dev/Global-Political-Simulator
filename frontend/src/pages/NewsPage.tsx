import { useEffect, useState } from 'react'
import { api, type NewsItem } from '../services/api'

export default function NewsPage() {
  const [items, setItems] = useState<NewsItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const data = await api.latestNews()
      setItems(data)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    const id = setInterval(load, 10000)
    return () => clearInterval(id)
  }, [])

  const catColor: Record<string, string> = {
    economy: 'text-yellow-400',
    diplomacy: 'text-blue-400',
    military: 'text-red-400',
    domestic: 'text-green-400',
    default: 'text-gray-400',
  }

  return (
    <main className="p-6 space-y-4">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">News Feed</h1>
        <button
          onClick={load}
          disabled={loading}
          className="px-4 py-2 rounded border border-gray-700 hover:bg-gray-800 disabled:opacity-50"
        >
          {loading ? 'Loading…' : 'Refresh'}
        </button>
      </header>

      {error && (
        <div role="alert" className="text-red-400 text-sm">
          {error}
        </div>
      )}

      <ul className="divide-y divide-gray-800" role="list">
        {items.length === 0 ? (
          <li className="py-8 text-center text-gray-500">No news items yet</li>
        ) : (
          items.map((item) => (
            <li key={item.id} className="py-4">
              <div className="flex items-center gap-3 flex-wrap">
                <span
                  className={`text-xs px-2 py-1 rounded bg-gray-800 ${catColor[item.category] ?? catColor.default}`}
                >
                  {item.category}
                </span>
                {item.country_id && (
                  <span className="text-xs text-gray-400">{item.country_id}</span>
                )}
                <span className="text-xs text-gray-500">Day {item.day}</span>
              </div>
              <h2 className="mt-1 font-medium">{item.title}</h2>
              <p className="mt-1 text-sm text-gray-400">{item.body}</p>
            </li>
          ))
        )}
      </ul>
    </main>
  )
}
