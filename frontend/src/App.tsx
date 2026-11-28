import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { getComparison, getMeta, getReport, type DatasetMeta } from './api'
import { comparisonSummary } from './compareSummary'
import Compare from './components/Compare'
import type { MapPoint } from './components/PlaceMap'
import Report from './components/Report'
import SearchBox from './components/SearchBox'
import { useResource } from './hooks/useResource'

// MapLibre is large; load it only once a business is opened so the search page
// stays fast.
const PlaceMap = lazy(() => import('./components/PlaceMap'))

type View = 'report' | 'compare'
interface Route {
  placeId: string | null
  view: View
}

// The route lives in the URL (?place=<id>&view=compare) so pages can be
// bookmarked and shared, and the back button works.
function readUrl(): Route {
  const params = new URLSearchParams(window.location.search)
  return {
    placeId: params.get('place'),
    view: params.get('view') === 'compare' ? 'compare' : 'report',
  }
}

export default function App() {
  const [route, setRoute] = useState<Route>(readUrl)
  const [meta, setMeta] = useState<DatasetMeta | null>(null)
  const [highlightId, setHighlightId] = useState<string | null>(null)
  // Bumped when going home, to remount (and so clear) the search box.
  const [searchKey, setSearchKey] = useState(0)
  const { placeId, view } = route

  useEffect(() => {
    getMeta().then(setMeta).catch(() => setMeta(null))
    const onPop = () => setRoute(readUrl())
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  const report = useResource(placeId, getReport)
  const comparison = useResource(view === 'compare' ? placeId : null, getComparison)

  function go(next: Route) {
    if (next.placeId === placeId && next.view === view) return
    const url = new URL(window.location.href)
    url.search = ''
    if (next.placeId) url.searchParams.set('place', next.placeId)
    if (next.view === 'compare') url.searchParams.set('view', 'compare')
    window.history.pushState(null, '', url)
    setRoute(next)
    setHighlightId(null)
    window.scrollTo({ top: 0 })
  }

  const openReport = (id: string) => go({ placeId: id, view: 'report' })

  function goHome(e: React.MouseEvent<HTMLAnchorElement>) {
    // Let modified clicks (new tab, etc.) behave like a normal link.
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return
    e.preventDefault()
    go({ placeId: null, view: 'report' })
    setSearchKey((k) => k + 1)
  }

  const focus = useMemo<MapPoint | null>(() => {
    const p = report.data?.place
    return p ? { id: p.id, name: p.name, lat: p.lat, lon: p.lon, closed: p.status === 'permanently_closed' } : null
  }, [report.data])

  const comparePoints = useMemo(() => {
    const d = comparison.data
    if (!d) return null
    const toPoint = (c: typeof d.target, label?: string): MapPoint => ({
      id: c.id, name: c.name, lat: c.lat, lon: c.lon, closed: c.checks.status === 'closed', label,
    })
    return {
      focus: toPoint(d.target),
      others: d.competitors.map((c, i) => toPoint(c, String(i + 1))),
    }
  }, [comparison.data])

  const hero = (
    <header className="hero">
      <p className="eyebrow">
        <a href="/" onClick={goHome}>San Francisco businesses</a>
      </p>
      <h1>How do AI assistants see my business?</h1>
      <p className="lede">
        AI assistants increasingly answer “where should I go?” from open place data.
        Find your business to see what they know about you, and what to fix.
      </p>
    </header>
  )
  const footer = (
    <footer>
      Places data © <a href="https://overturemaps.org" target="_blank" rel="noreferrer">Overture Maps Foundation</a>
      {meta?.overture_release && (
        <> · release {meta.overture_release} · {meta.place_count.toLocaleString()} SF places</>
      )}
    </footer>
  )
  const search = <SearchBox key={searchKey} onSelect={(place) => openReport(place.id)} />

  if (placeId && view === 'compare') {
    const d = comparison.data
    return (
      <div className="layout layout-compare">
        <main>
          {hero}
          {search}
          <section className="compare" aria-live="polite" aria-busy={comparison.loading}>
            <div className="compare-head">
              <button type="button" className="back-link" onClick={() => openReport(placeId)}>
                ← Back to report
              </button>
              <h2>{d ? `How ${d.target.name} compares nearby` : 'Comparing with nearby businesses…'}</h2>
              {d && <p className="compare-summary">{comparisonSummary(d)}</p>}
            </div>
            {comparison.error && (
              <p className="report-error">We couldn't load the comparison. {comparison.error}</p>
            )}
            {comparison.loading && <div className="skeleton compare-skeleton" />}
            {d && d.competitors.length > 0 && comparePoints && (
              <>
                <div className="compare-map">
                  <Suspense fallback={<div className="place-map map-loading" />}>
                    <PlaceMap
                      focus={comparePoints.focus}
                      others={comparePoints.others}
                      highlightId={highlightId}
                      cooperativeGestures
                    />
                  </Suspense>
                </div>
                <Compare data={d} onOpen={openReport} onHover={setHighlightId} />
              </>
            )}
          </section>
        </main>
        {footer}
      </div>
    )
  }

  return (
    <div className={placeId ? 'layout layout-split' : 'layout'}>
      <div className="panel">
        <main>
          {hero}
          {search}
          <div aria-live="polite" aria-busy={report.loading}>
            {report.loading && <ReportSkeleton />}
            {report.error && <p className="report-error">We couldn't load this report. {report.error}</p>}
            {report.data && (
              <Report
                report={report.data}
                onCompare={() => go({ placeId: report.data!.place.id, view: 'compare' })}
              />
            )}
          </div>
        </main>
        {footer}
      </div>

      {placeId && (
        <aside className="map-pane">
          <Suspense fallback={<div className="place-map map-loading" />}>
            <PlaceMap focus={focus} />
          </Suspense>
        </aside>
      )}
    </div>
  )
}

function ReportSkeleton() {
  return (
    <div className="report report-skeleton" aria-label="Loading report">
      <div className="skeleton skeleton-title" />
      <div className="skeleton skeleton-line" />
      <div className="skeleton skeleton-block" />
      <div className="skeleton skeleton-block" />
    </div>
  )
}
