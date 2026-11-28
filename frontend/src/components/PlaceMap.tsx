import * as maplibregl from 'maplibre-gl'
import type { Map as MapLibreMap, Marker } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
// MapLibre renders tiles in a module Web Worker. Its default relative lookup
// breaks under Vite, so ship the prebuilt worker file as-is (?url, not
// ?worker: re-bundling it produced a worker that never rendered tiles in
// production builds) and hand MapLibre its URL.
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { useEffect, useRef } from 'react'

maplibregl.setWorkerUrl(workerUrl)

export interface MapPoint {
  id: string
  name: string
  lat: number
  lon: number
  closed?: boolean
  /** Short text drawn on the pin, e.g. its column number in a comparison. */
  label?: string
}

interface Props {
  /** The business the report is about. */
  focus: MapPoint | null
  /** Other businesses to show (e.g. nearby competitors). */
  others?: MapPoint[]
  /** Pin to emphasize, e.g. while its table column is hovered. */
  highlightId?: string | null
  /** For maps inside scrolling pages: scroll passes through; ⌘/Ctrl+scroll zooms. */
  cooperativeGestures?: boolean
}

// Free vector tiles, no API key; data © OpenStreetMap contributors.
const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
const SF_CENTER: [number, number] = [-122.4313, 37.7739]
// Close enough to see the block, far enough to see the neighborhood.
const FOCUS_ZOOM = 15.5
const FIT_PADDING = 64
const FIT_MAX_ZOOM = 16.5
// Stable default so the camera effect doesn't re-run on every render.
const NO_POINTS: MapPoint[] = []

function markerElement(point: MapPoint, kind: 'focus' | 'other') {
  const el = document.createElement('div')
  el.className = [
    'map-pin',
    `map-pin-${kind}`,
    point.closed && 'map-pin-closed',
    point.label && 'map-pin-labeled',
  ].filter(Boolean).join(' ')
  el.setAttribute('aria-label', point.name)
  el.title = point.name
  if (point.label) {
    const text = document.createElement('span')
    text.textContent = point.label
    el.appendChild(text)
  }
  return el
}

export default function PlaceMap({
  focus,
  others = NO_POINTS,
  highlightId = null,
  cooperativeGestures = false,
}: Props) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<MapLibreMap | null>(null)
  const markers = useRef(new Map<string, Marker>())

  // Create the map once; keep it across selections so it can fly between places.
  useEffect(() => {
    if (!container.current) return
    const instance = new maplibregl.Map({
      container: container.current,
      style: STYLE_URL,
      center: SF_CENTER,
      zoom: 12,
      attributionControl: { compact: true },
      cooperativeGestures,
    })
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    map.current = instance

    // The pane can change size with the layout; keep the canvas in sync.
    const observer = new ResizeObserver(() => instance.resize())
    observer.observe(container.current)
    return () => {
      observer.disconnect()
      instance.remove()
      map.current = null
    }
    // Gesture mode is fixed for the map's lifetime.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Redraw pins and move the camera whenever the points change.
  useEffect(() => {
    const instance = map.current
    if (!instance) return
    markers.current.forEach((m) => m.remove())
    markers.current.clear()
    if (!focus) return

    const add = (point: MapPoint, kind: 'focus' | 'other') => {
      const marker = new maplibregl.Marker({ element: markerElement(point, kind), anchor: 'bottom' })
        .setLngLat([point.lon, point.lat])
        .setPopup(new maplibregl.Popup({ offset: 28, closeButton: false }).setText(point.name))
        .addTo(instance)
      markers.current.set(point.id, marker)
    }
    // Others first so the focused pin is drawn on top.
    others.forEach((p) => add(p, 'other'))
    add(focus, 'focus')

    if (others.length === 0) {
      instance.flyTo({ center: [focus.lon, focus.lat], zoom: FOCUS_ZOOM, duration: 900 })
    } else {
      const bounds = new maplibregl.LngLatBounds([focus.lon, focus.lat], [focus.lon, focus.lat])
      others.forEach((p) => bounds.extend([p.lon, p.lat]))
      instance.fitBounds(bounds, { padding: FIT_PADDING, maxZoom: FIT_MAX_ZOOM, duration: 900 })
    }
  }, [focus, others])

  useEffect(() => {
    markers.current.forEach((marker, id) => {
      marker.getElement().classList.toggle('map-pin-highlight', id === highlightId)
    })
  }, [highlightId, focus, others])

  return <div ref={container} className="place-map" role="region" aria-label="Map of the business location" />
}
