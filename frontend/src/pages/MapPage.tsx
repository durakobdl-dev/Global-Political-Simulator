import { useEffect, useMemo, useState } from 'react'
import {
  api,
  type CountryStats,
  type RegionStats,
  type SimClock,
} from '../services/api'
import MapView, { type MetricValue } from '../components/Map'

type MetricKey = 'gdp' | 'population' | 'inflation'

interface MapPageProps {
  metric?: MetricKey
}

const COLOR_STOPS = [
  '#1e3a8a', '#1d4ed8', '#2563eb', '#3b82f6', '#60a5fa', '#93c5fd',
]

function colorFor(t: number): string {
  // t in [0,1] → index into the sequential blue scale
  const i = Math.min(COLOR_STOPS.length - 1, Math.floor(t * COLOR_STOPS.length))
  return COLOR_STOPS[i]
}

export default function MapPage({ metric: metricProp = 'gdp' }: MapPageProps) {
  const [metric, setMetric] = useState<MetricKey>(metricProp)
  const [countries, setCountries] = useState<CountryStats[]>([])
  const [sim, setSim] = useState<SimClock | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [regions, setRegions] = useState<RegionStats[]>([])
  const [cardCountry, setCardCountry] = useState<CountryStats | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    void (async () => {
      try {
        const [w, s] = await Promise.all([api.getWorld(), api.getSim()])
        setCountries(w)
        setSim(s)
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e))
      }
    })()
  }, [])

  useEffect(() => {
    if (!selected) return
    void (async () => {
      try {
        const [c, r] = await Promise.all([
          api.getCountry(selected),
          api.getRegions(selected),
        ])
        setCardCountry(c)
        setRegions(r)
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e))
      }
    })()
  }, [selected])

  const byId = useMemo(
    () => new Map(countries.map((c): [string, CountryStats] => [c.id, c])),
    [countries],
  )

  const metricDef: Record<
    MetricKey,
    { label: string; value: (c: CountryStats) => number }
  > = {
    gdp: { label: 'GDP', value: (c) => c.gdp_usd ?? 0 },
    population: { label: 'Population', value: (c) => c.population ?? 0 },
    inflation: { label: 'Inflation', value: (c) => c.inflation_pct ?? 0 },
  }

  const max = Math.max(
    1,
    ...countries.map((c) => metricDef[metric].value(c)),
  )
  const metricValue: MetricValue = useMemo(
    () => ({
      get: (id: string) => {
        const c = byId.get(id)
        return c ? metricDef[metric].value(c) / max : 0
      },
      color: colorFor,
    }),
    [byId, metric, max, metricDef],
  )

  return (
    <div className="flex h-[calc(100vh-3.5rem)]">
      <div className="relative flex-1">
        <MapView metric={metricValue} onCountryClick={setSelected} />
        <div className="absolute left-3 top-3 z-10 rounded bg-gray-900/90 p-3 text-xs">
          <div className="mb-2 flex gap-2">
            {(['gdp', 'population', 'inflation'] as MetricKey[]).map((k) => (
              <button
                key={k}
                onClick={() => setMetric(k)}
                className={
                  k === metric
                    ? 'rounded bg-blue-600 px-2 py-1'
                    : 'rounded bg-gray-800 px-2 py-1 text-gray-400'
                }
              >
                {metricDef[k].label}
              </button>
            ))}
          </div>
          {sim && <div className="text-gray-400">Day {sim.day}</div>}
          {error && <div className="mt-1 text-red-400">{error}</div>}
        </div>
      </div>

      <aside className="w-80 overflow-y-auto bg-gray-900 p-4">
        {cardCountry ? (
          <div
            data-testid="country-card"
            className="rounded-lg bg-gray-800 p-4"
          >
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">{cardCountry.name}</h2>
              <button
                onClick={() => setSelected(null)}
                className="text-gray-400 hover:text-white"
                aria-label="Close card"
              >
                ×
              </button>
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
              <Card label="GDP" value={`${(cardCountry.gdp_usd / 1e12).toFixed(1)}T`} />
              <Card
                label="Population"
                value={`${((cardCountry.population ?? 0) / 1e6).toFixed(1)}M`}
              />
              <Card
                label="Inflation"
                value={`${cardCountry.inflation_pct}%`}
              />
              <Card
                label="Unemployment"
                value={`${cardCountry.unemployment_pct}%`}
              />
            </dl>
            <h3 className="mt-4 text-sm font-semibold text-gray-300">Regions</h3>
            {regions.length === 0 ? (
              <p className="mt-1 text-xs text-gray-500">
                No regions allocated yet
              </p>
            ) : (
              <ul className="mt-2 space-y-2">
                {regions.map((r) => (
                  <li
                    key={r.id}
                    className="rounded bg-gray-700/50 px-3 py-2 text-xs"
                  >
                    <div className="flex justify-between">
                      <span>{r.name}</span>
                      <span className="text-gray-400">
                        {(r.weight * 100).toFixed(0)}%
                      </span>
                    </div>
                    <div className="mt-1 flex justify-between text-gray-400">
                      <span>GDP {(r.gdp_usd / 1e9).toFixed(1)}B</span>
                      <span>unrest {r.unrest.toFixed(0)}</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : (
          <div className="text-sm text-gray-500">
            Click a country on the map or in the list below.
          </div>
        )}

        <h3 className="mt-4 text-sm font-semibold text-gray-300">Countries</h3>
        <ul className="mt-2 flex flex-wrap gap-1">
          {countries.map((c) => (
            <li key={c.id}>
              <button
                onClick={() => setSelected(c.id)}
                className={
                  selected === c.id
                    ? 'rounded bg-blue-600 px-2 py-1 text-xs'
                    : 'rounded bg-gray-800 px-2 py-1 text-xs text-gray-300 hover:bg-gray-700'
                }
              >
                {c.name}
              </button>
            </li>
          ))}
        </ul>
      </aside>
    </div>
  )
}

function Card({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded bg-gray-700/50 p-2">
      <div className="text-xs text-gray-400">{label}</div>
      <div className="text-sm font-semibold">{value}</div>
    </div>
  )
}
