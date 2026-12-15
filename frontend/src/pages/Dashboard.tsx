import { useCallback, useEffect, useState } from 'react'
import { api, type CountryStats, type SimClock } from '../services/api'

function fmtT(usd: number): string {
  // 6.4e12 -> "6.4T", 800e9 -> "0.8T" (trillions with one decimal)
  return `${(usd / 1e12).toFixed(1)}T`
}

interface DashboardProps {
  id: string
}

export default function Dashboard({ id }: DashboardProps) {
  const [country, setCountry] = useState<CountryStats | null>(null)
  const [sim, setSim] = useState<SimClock | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const [c, s] = await Promise.all([api.getCountry(id), api.getSim()])
      setCountry(c)
      setSim(s)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [id])

  useEffect(() => {
    void load()
  }, [load])

  const act = async (body: Parameters<typeof api.postPolicy>[1]) => {
    setBusy(true)
    setError(null)
    try {
      await api.postPolicy(id, body)
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  if (error && !country) {
    return <div role="alert">{error}</div>
  }
  if (!country) {
    return <div>Loading {id}…</div>
  }

  return (
    <div className="space-y-6 p-6">
      <header className="flex items-baseline justify-between">
        <h1 className="text-2xl font-bold">{country.name}</h1>
        {sim && (
          <span className="text-sm text-gray-400">
            Day {sim.day} {sim.paused ? '· paused' : ''}
          </span>
        )}
      </header>

      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="GDP" value={fmtT(country.gdp_usd)} />
        <Stat
          label="GDP / capita"
          value={`$${Math.round(country.gdp_per_capita_usd).toLocaleString()}`}
        />
        <Stat
          label="Population"
          value={(country.population / 1e6).toFixed(1) + 'M'}
        />
        <Stat label="Budget" value={fmtT(country.gov_budget_usd)} />
        <Stat label="Debt" value={fmtT(country.public_debt_usd)} />
        <Stat label="Inflation" value={`${country.inflation_pct}%`} />
        <Stat
          label="Unemployment"
          value={`${country.unemployment_pct}%`}
        />
        <Stat label="Tax rate" value={`${country.tax_rate_pct}%`} />
      </section>

      {error && <p role="alert" className="text-red-500">{error}</p>}

      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <button
          disabled={busy}
          onClick={() => act({ action: 'set_tax_rate' })}
          className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Raise tax
        </button>
        <button
          disabled={busy}
          onClick={() => act({ action: 'invest', value: 1e9 })}
          className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Invest $1B
        </button>
        <button
          disabled={busy}
          onClick={() => act({ action: 'rd', value: 0.05 })}
          className="rounded bg-emerald-600 px-3 py-2 text-white disabled:opacity-50"
        >
          R&D 5%
        </button>
        <button
          disabled={busy}
          onClick={() =>
            act({ action: 'infrastructure', target: 'logistics', value: 1e9 })
          }
          className="rounded bg-emerald-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Infra: logistics $1B
        </button>
        <button
          disabled={busy}
          onClick={() =>
            act({ action: 'declare_war', target: 'RU', kind: 'war' })
          }
          className="rounded bg-red-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Declare war
        </button>
        <button
          disabled={busy}
          onClick={() =>
            act({ action: 'make_peace', target: 'RU', kind: 'peace' })
          }
          className="rounded bg-amber-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Make peace
        </button>
        <button
          disabled={busy}
          onClick={() =>
            act({ action: 'treaty', target: 'FR', kind: 'trade' })
          }
          className="rounded bg-amber-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Treaty
        </button>
      </section>
    </div>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded bg-gray-800 p-3">
      <div className="text-xs text-gray-400">{label}</div>
      <div className="text-lg font-semibold">{value}</div>
    </div>
  )
}
