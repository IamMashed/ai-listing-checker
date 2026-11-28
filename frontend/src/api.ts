export type PlaceStatus = 'open' | 'permanently_closed' | 'temporarily_closed' | null

export interface SearchResult {
  id: string
  name: string
  address: string | null
  category: string | null
  status: PlaceStatus
}

export interface DatasetMeta {
  overture_release: string | null
  place_count: number
  built_at: string | null
}

export class ApiError extends Error {}

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal })
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new ApiError(body?.message ?? `Request failed (${res.status})`)
  }
  return res.json() as Promise<T>
}

export async function searchPlaces(query: string, signal?: AbortSignal): Promise<SearchResult[]> {
  const data = await getJson<{ results: SearchResult[] }>(
    `/api/search?q=${encodeURIComponent(query)}`,
    signal,
  )
  return data.results
}

export function getMeta(): Promise<DatasetMeta> {
  return getJson<DatasetMeta>('/api/meta')
}

export type Severity = 'critical' | 'important' | 'minor'

export interface ReportIssue {
  code: string
  severity: Severity
  title: string
  detail: string
  fix: string
}

export interface Report {
  place: {
    id: string
    name: string
    address: string | null
    category: string | null
    status: PlaceStatus
    lat: number
    lon: number
  }
  score: number
  score_label: string
  summary: Record<Severity, number>
  issues: ReportIssue[]
  looks_good: string[]
  record: {
    name: string
    category: string | null
    address: string | null
    website: string | null
    phone: string | null
    socials: string[]
    status: string
    confidence: number | null
  }
  source: { label: string; where: string; url: string | null; cta: string | null }
}

export function getReport(placeId: string, signal?: AbortSignal): Promise<Report> {
  return getJson<Report>(`/api/places/${encodeURIComponent(placeId)}/report`, signal)
}

export interface CompareColumn {
  id: string
  name: string
  address: string | null
  category: string | null
  lat: number
  lon: number
  score: number
  score_label: string
  issues: Record<Severity, number>
  checks: {
    status: 'open' | 'closed' | 'temporarily_closed' | 'unknown'
    category: string | null
    website: { domain: string; platform: string | null } | null
    phone: boolean
    socials: number
    confidence: number | null
    single_listing: boolean
  }
  distance_m?: number
  match?: 'same' | 'similar'
}

export interface Comparison {
  target: CompareColumn
  competitors: CompareColumn[]
  average_score: number | null
  score_if_critical_fixed: number | null
  reason: 'no_category' | 'none_nearby' | null
}

export function getComparison(placeId: string, signal?: AbortSignal): Promise<Comparison> {
  return getJson<Comparison>(`/api/places/${encodeURIComponent(placeId)}/compare`, signal)
}
