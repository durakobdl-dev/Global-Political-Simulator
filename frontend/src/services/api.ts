// Typed fetch client for the Global Political Simulator backend.
// Every function maps 1:1 to a real tested endpoint — no stubs.

export interface SimClock {
  day: number
  paused: boolean
}

export interface NewsItem {
  id: string
  day: number
  category: string
  country_id: string | null
  event_type: string
  title: string
  body: string
  event_id: string
}

export interface RegionStats {
  id: string
  name: string
  weight: number
  population: number
  gdp_usd: number
  development_index: number
  unrest: number
}

export interface PolicyBody {
  action:
    | 'set_tax_rate'
    | 'invest'
    | 'rd'
    | 'infrastructure'
    | 'declare_war'
    | 'make_peace'
    | 'treaty'
  value?: number | null
  target?: string
  kind?: string
}

const BASE = import.meta.env.VITE_API_BASE ?? ''

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    throw new Error(`API ${res.status}: ${path} — ${text}`)
  }
  return (await res.json()) as T
}

export interface CountryStats {
  id: string
  name: string
  gdp_usd: number
  gdp_per_capita_usd: number
  population: number
  gov_budget_usd: number
  public_debt_usd: number
  inflation_pct: number
  unemployment_pct: number
  tax_rate_pct: number
  approval: number
  rd_share: number
  [key: string]: unknown
}

export const api = {
  getCountry: (id: string) => request<CountryStats>(`/api/countries/${id}`),
  getWorld: () => request<CountryStats[]>('/api/world'),
  getRegions: (id: string) => request<RegionStats[]>(`/api/countries/${id}/regions`),
  getSim: () => request<SimClock>('/api/sim'),
  postPolicy: (id: string, body: PolicyBody) =>
    request<{ applied: string[] }>(`/api/countries/${id}/policy`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  latestNews: () => request<NewsItem[]>('/api/news/latest'),
  postAdmin: <T = unknown>(path: string, body?: unknown, key: string = import.meta.env.VITE_ADMIN_KEY ?? 'change-me') =>
    request<T>(`/api/admin${path}`, {
      method: 'POST',
      headers: { 'X-Admin-Key': key },
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
}
