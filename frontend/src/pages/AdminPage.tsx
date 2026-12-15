import { useState } from 'react'
import { api } from '../services/api'

const KEY_STORAGE = 'gps-admin-key'

const EDITABLE_FIELDS = [
  'population',
  'gdp_usd',
  'gdp_per_capita_usd',
  'gov_budget_usd',
  'public_debt_usd',
  'inflation_pct',
  'unemployment_pct',
  'tax_rate_pct',
  'approval',
  'rd_share',
] as const

export default function AdminPage() {
  const [key, setKey] = useState(
    () => localStorage.getItem(KEY_STORAGE) ?? '',
  )
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const [date, setDate] = useState('1991-01-01')

  const [eventCategory, setEventCategory] = useState('economy')
  const [eventCountry, setEventCountry] = useState('')
  const [eventPayload, setEventPayload] = useState('{}')

  const [countryId, setCountryId] = useState('US')
  const [field, setField] = useState<string>('gdp_usd')
  const [value, setValue] = useState('')

  function saveKey(k: string) {
    setKey(k)
    if (k) localStorage.setItem(KEY_STORAGE, k)
    else localStorage.removeItem(KEY_STORAGE)
  }

  async function run(action: () => Promise<unknown>, okMsg: string) {
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const res = await action()
      setNotice(`${okMsg} — ${JSON.stringify(res)}`)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Request failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="p-6 max-w-2xl space-y-8">
      <h1 className="text-2xl font-semibold">Admin Panel</h1>

      <label className="flex items-center gap-3 text-sm">
        <span className="text-gray-400">Admin key</span>
        <input
          type="password"
          value={key}
          onChange={(e) => saveKey(e.target.value)}
          placeholder="X-Admin-Key"
          className="flex-1 rounded border border-gray-700 bg-gray-900 px-2 py-1"
        />
      </label>

      {error && (
        <div role="alert" className="text-red-400 text-sm">
          {error}
        </div>
      )}
      {notice && <div className="text-green-400 text-sm">{notice}</div>}

      <section className="space-y-3">
        <h2 className="text-lg font-medium">Simulation</h2>
        <div className="flex gap-2">
          <button
            onClick={() => run(() => api.postAdmin('/simulation/pause', undefined, key), 'Paused')}
            disabled={busy}
            className="px-4 py-2 rounded bg-red-700 hover:bg-red-600 disabled:opacity-50"
          >
            Pause
          </button>
          <button
            onClick={() => run(() => api.postAdmin('/simulation/resume', undefined, key), 'Resumed')}
            disabled={busy}
            className="px-4 py-2 rounded bg-green-700 hover:bg-green-600 disabled:opacity-50"
          >
            Resume
          </button>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
            className="rounded border border-gray-700 bg-gray-900 px-2 py-1"
          />
          <button
            onClick={() => run(() => api.postAdmin('/time/set', { date }, key), 'Time set')}
            disabled={busy}
            className="px-4 py-2 rounded border border-gray-700 hover:bg-gray-800 disabled:opacity-50"
          >
            Set date
          </button>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium">Trigger event</h2>
        <label className="flex items-center gap-3 text-sm">
          <span className="w-24 text-gray-400">Category</span>
          <input
            value={eventCategory}
            onChange={(e) => setEventCategory(e.target.value)}
            className="flex-1 rounded border border-gray-700 bg-gray-900 px-2 py-1"
          />
        </label>
        <label className="flex items-center gap-3 text-sm">
          <span className="w-24 text-gray-400">Country</span>
          <input
            value={eventCountry}
            onChange={(e) => setEventCountry(e.target.value)}
            placeholder="US"
            className="w-24 rounded border border-gray-700 bg-gray-900 px-2 py-1"
          />
        </label>
        <label className="flex items-start gap-3 text-sm">
          <span className="w-24 text-gray-400 pt-2">Payload JSON</span>
          <textarea
            value={eventPayload}
            onChange={(e) => setEventPayload(e.target.value)}
            rows={3}
            className="flex-1 rounded border border-gray-700 bg-gray-900 px-2 py-1 font-mono text-xs"
          />
        </label>
        <button
          onClick={() => {
            let payload: unknown = {}
            try {
              payload = JSON.parse(eventPayload)
            } catch {
              setError('Payload is not valid JSON')
              return
            }
            run(
              () =>
                api.postAdmin(
                  '/trigger-event',
                  {
                    category: eventCategory,
                    country_id: eventCountry || null,
                    payload,
                  },
                  key,
                ),
              'Event triggered',
            )
          }}
          disabled={busy}
          className="px-4 py-2 rounded border border-gray-700 hover:bg-gray-800 disabled:opacity-50"
        >
          Trigger event
        </button>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium">Edit country</h2>
        <label className="flex items-center gap-3 text-sm">
          <span className="w-24 text-gray-400">Country</span>
          <input
            value={countryId}
            onChange={(e) => setCountryId(e.target.value.toUpperCase())}
            className="w-24 rounded border border-gray-700 bg-gray-900 px-2 py-1"
          />
        </label>
        <label className="flex items-center gap-3 text-sm">
          <span className="w-24 text-gray-400">Field</span>
          <select
            value={field}
            onChange={(e) => setField(e.target.value)}
            className="rounded border border-gray-700 bg-gray-900 px-2 py-1"
          >
            {EDITABLE_FIELDS.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-3 text-sm">
          <span className="w-24 text-gray-400">Value</span>
          <input
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder="1000000000000"
            className="flex-1 rounded border border-gray-700 bg-gray-900 px-2 py-1"
          />
        </label>
        <button
          onClick={() => {
            const num = Number(value)
            if (value === '' || Number.isNaN(num)) {
              setError('Value must be a number')
              return
            }
            run(
              () =>
                api.postAdmin(
                  `/countries/${countryId}/edit`,
                  { [field]: num },
                  key,
                ),
              'Country edited',
            )
          }}
          disabled={busy}
          className="px-4 py-2 rounded border border-gray-700 hover:bg-gray-800 disabled:opacity-50"
        >
          Edit country
        </button>
      </section>
    </main>
  )
}
