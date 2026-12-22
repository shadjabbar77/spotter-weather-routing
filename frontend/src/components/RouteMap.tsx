import { useEffect, useRef, useState } from 'react'

import * as maplibregl from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import type { GeoJSONSource } from 'maplibre-gl'

import type {
  FeatureCollection,
  LineString,
  Point,
} from 'geojson'

import type { TripResponse } from '../types/routing'

import {
  RISK_COLORS,
  RISK_LABELS,
  formatDateTime,
} from '../utils/formatting'

import 'maplibre-gl/dist/maplibre-gl.css'

import { buildHeatmapData } from '../utils/heatmap'

const HEATMAP_LEVELS = [
  'LOW',
  'MODERATE',
  'HIGH',
  'SEVERE',
  'NO_TRAVEL',
] as const

interface Props {
  forecastHour: number
  heatmapVisible: boolean
  result: TripResponse | null
  selectedRoute: string | null
  selectedCheckpoint: number | null
  onRouteSelect: (routeId: string) => void
  onCheckpointSelect: (index: number) => void
}

maplibregl.setWorkerUrl(workerUrl)

const MAP_STYLE =
  import.meta.env.VITE_MAP_STYLE_URL ||
  'https://tiles.openfreemap.org/styles/liberty'

const ROUTE_COLORS = [
  '#2563eb',
  '#9333ea',
  '#0891b2',
]

function emptyCollection(): FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: [],
  }
}

export default function RouteMap({
  forecastHour,
  heatmapVisible,
  result,
  selectedRoute,
  selectedCheckpoint,
  onRouteSelect,
  onCheckpointSelect,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null)

  const mapRef = useRef<maplibregl.Map | null>(null)
  const popupRef = useRef<maplibregl.Popup | null>(null)

  const [ready, setReady] = useState(false)
  const [mapError, setMapError] = useState('')

  const callbacks = useRef({
    onRouteSelect,
    onCheckpointSelect,
  })

  useEffect(() => {
    callbacks.current = {
      onRouteSelect,
      onCheckpointSelect,
    }
  }, [onRouteSelect, onCheckpointSelect])

  useEffect(() => {
    if (!containerRef.current) return

    let map: maplibregl.Map

    try {
      map = new maplibregl.Map({
        container: containerRef.current,
        style: MAP_STYLE,
        center: [-96, 39],
        zoom: 3.5,
        maxZoom: 18,
      })
    } catch (error) {
      console.error('Map initialization failed:', error)

      const timer = window.setTimeout(() => {
        setMapError(
          'Unable to initialize the map. Check WebGL support.',
        )
      }, 0)

      return () => window.clearTimeout(timer)
    }

    mapRef.current = map

    map.addControl(
      new maplibregl.NavigationControl(),
      'top-right',
    )

    map.addControl(
      new maplibregl.ScaleControl({
        unit: 'imperial',
      }),
      'bottom-left',
    )

    map.on('error', event => {
      console.error('MapLibre error:', event.error)

      if (!map.isStyleLoaded()) {
        setMapError(
          event.error?.message ||
          String(event.error) ||
          'Unknown map resource error.'
        )
      }
    })

    map.on('load', () => {
      map.addSource('truck-routes', {
        type: 'geojson',
        data: emptyCollection(),
      })

      map.addSource('route-checkpoints', {
        type: 'geojson',
        data: emptyCollection(),
      })

      map.addSource('weather-heatmap', {
        type: 'geojson',
        data: emptyCollection(),
      })

      for (const risk of HEATMAP_LEVELS) {
        map.addLayer({
          id: `weather-${risk.toLowerCase()}`,
          type: 'heatmap',
          source: 'weather-heatmap',
          filter: ['==', ['get', 'risk'], risk],
          paint: {
            'heatmap-weight': 1,
            'heatmap-intensity': 0.8,
            'heatmap-radius': [
              'interpolate',
              ['linear'],
              ['zoom'],
              3, 18,
              6, 35,
              9, 55,
              12, 75,
            ],
            'heatmap-opacity': 0.65,
            'heatmap-color': [
              'interpolate',
              ['linear'],
              ['heatmap-density'],
              0, 'rgba(0,0,0,0)',
              0.15, RISK_COLORS[risk],
              1, RISK_COLORS[risk],
            ],
          },
        })
      }

      map.addLayer({
        id: 'route-outline',
        type: 'line',
        source: 'truck-routes',
        layout: {
          'line-join': 'round',
          'line-cap': 'round',
        },
        paint: {
          'line-color': '#ffffff',
          'line-width': 9,
          'line-opacity': 0.75,
        },
      })

      map.addLayer({
        id: 'route-lines',
        type: 'line',
        source: 'truck-routes',
        layout: {
          'line-join': 'round',
          'line-cap': 'round',
          'line-sort-key': ['get', 'priority'],
        },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': [
            'case',
            ['get', 'selected'],
            6,
            3.5,
          ],
          'line-opacity': [
            'case',
            ['get', 'selected'],
            1,
            0.75,
          ],
        },
      })

      map.addLayer({
        id: 'checkpoint-circles',
        type: 'circle',
        source: 'route-checkpoints',
        layout: {
          'circle-sort-key': ['get', 'priority'],
        },
        paint: {
          'circle-color': ['get', 'route_color'],
          'circle-radius': [
            'case',
            ['get', 'selected'],
            7,
            4,
          ],
          'circle-stroke-width': 2,
          'circle-stroke-color': ['get', 'color'],
          'circle-opacity': 0.95,
        },
      })

      map.addLayer({
        id: 'checkpoint-highlight',
        type: 'circle',
        source: 'route-checkpoints',
        filter: ['==', ['get', 'highlighted'], true],
        paint: {
          'circle-radius': 12,
          'circle-color': '#ffffff',
          'circle-opacity': 0.15,
          'circle-stroke-width': 3,
          'circle-stroke-color': '#2563eb',
        },
      })

      map.on('click', 'route-lines', event => {
        const checkpointHits = map.queryRenderedFeatures(
          event.point,
          { layers: ['checkpoint-circles'] },
        )

        if (checkpointHits.length) return

        const routeId =
          event.features?.[0]?.properties?.route_id

        if (typeof routeId === 'string') {
          callbacks.current.onRouteSelect(routeId)
        }
      })

      map.on('click', 'checkpoint-circles', event => {
        const properties =
          event.features?.[0]?.properties

        if (!properties) return

        callbacks.current.onRouteSelect(
          String(properties.route_id),
        )

        callbacks.current.onCheckpointSelect(
          Number(properties.index),
        )
      })

      for (const layer of [
        'route-lines',
        'checkpoint-circles',
      ]) {
        map.on('mouseenter', layer, () => {
          map.getCanvas().style.cursor = 'pointer'
        })

        map.on('mouseleave', layer, () => {
          map.getCanvas().style.cursor = ''
        })
      }

      setMapError('')
      setReady(true)
    })

    const observer = new ResizeObserver(() => {
      map.resize()
    })

    observer.observe(containerRef.current)

    return () => {
      observer.disconnect()
      popupRef.current?.remove()
      popupRef.current = null
      map.remove()
      mapRef.current = null
    }
  }, [])

  // Update route and checkpoint data without
  // recreating the map.
  useEffect(() => {
    const map = mapRef.current

    if (!map || !ready) return

    const routes: FeatureCollection<LineString> = {
      type: 'FeatureCollection',
      features: (result?.routes ?? []).map(
        (route, index) => ({
          type: 'Feature',
          geometry: {
            type: 'LineString',
            coordinates: route.geometry,
          },
          properties: {
            route_id: route.route_id,
            color: ROUTE_COLORS[
              index % ROUTE_COLORS.length
            ],
            selected: route.route_id === selectedRoute,
            priority:
              route.route_id === selectedRoute ? 1 : 0,
          },
        }),
      ),
    }

    const checkpoints: FeatureCollection<Point> = {
      type: 'FeatureCollection',
      features: (result?.routes ?? []).flatMap((route, routeIndex) =>
        route.checkpoints.map(point => ({
          type: 'Feature',
          geometry: {
            type: 'Point',
            coordinates: [point.lon, point.lat],
          },
          properties: {
            route_id: route.route_id,
            index: point.index,
            color: RISK_COLORS[point.risk.overall],
            route_color:
              ROUTE_COLORS[routeIndex % ROUTE_COLORS.length],
            selected: route.route_id === selectedRoute,
            priority:
              route.route_id === selectedRoute ? 1 : 0,
            highlighted:
              route.route_id === selectedRoute &&
              point.index === selectedCheckpoint,
          },
        })),
      ),
    }

    const routeSource = map.getSource(
      'truck-routes',
    ) as GeoJSONSource | undefined

    const checkpointSource = map.getSource(
      'route-checkpoints',
    ) as GeoJSONSource | undefined

    routeSource?.setData(routes)
    checkpointSource?.setData(checkpoints)
  }, [
    ready,
    result,
    selectedRoute,
    selectedCheckpoint,
  ])

  // Update forecast data without recreating the map
  // or requesting additional weather forecasts.
  useEffect(() => {
    const map = mapRef.current

    if (!map || !ready) return

    const weatherSource = map.getSource(
      'weather-heatmap',
    ) as GeoJSONSource | undefined

    weatherSource?.setData(
      buildHeatmapData(result?.heatmap, forecastHour),
    )

    for (const risk of HEATMAP_LEVELS) {
      const layer = `weather-${risk.toLowerCase()}`

      if (map.getLayer(layer)) {
        map.setLayoutProperty(
          layer,
          'visibility',
          heatmapVisible ? 'visible' : 'none',
        )
      }
    }
  }, [ready, result, forecastHour, heatmapVisible])

  // Fit all route geometries when a new trip arrives.
  useEffect(() => {
    const map = mapRef.current

    if (!map || !ready || !result) return

    const bounds = new maplibregl.LngLatBounds()

    for (const route of result.routes) {
      for (const coordinate of route.geometry) {
        bounds.extend(coordinate)
      }
    }

    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, {
        padding: 55,
        duration: 800,
        maxZoom: 13,
      })
    }
  }, [ready, result])

  // Display weather information for the selected
  // checkpoint, including selections from the table.
  useEffect(() => {
    const map = mapRef.current

    popupRef.current?.remove()
    popupRef.current = null

    if (
      !map ||
      !ready ||
      !result ||
      selectedCheckpoint === null
    ) return

    const route = result.routes.find(
      item => item.route_id === selectedRoute,
    )

    const point = route?.checkpoints.find(
      item => item.index === selectedCheckpoint,
    )

    if (!route || !point) return

    const content = document.createElement('div')
    content.className = 'checkpoint-popup'

    const heading = document.createElement('h3')
    heading.textContent =
      `${route.route_id.replace('route-', 'Route ')} · ` +
      `Mile ${point.distance_miles.toFixed(2)}`

    content.appendChild(heading)

    const details = [
      ['ETA', formatDateTime(point.arrival_time)],
      ['Wind', `${point.weather.wind_mph.toFixed(1)} mph`],
      ['Rain', `${point.weather.rain_in_hr.toFixed(3)} in/hr`],
      ['Snow', `${point.weather.snow_in_hr.toFixed(3)} in/hr`],
      ['Risk', RISK_LABELS[point.risk.overall]],
    ]

    for (const [label, value] of details) {
      const row = document.createElement('div')
      row.className = 'popup-detail'

      const name = document.createElement('span')
      name.textContent = label

      const measurement = document.createElement('strong')
      measurement.textContent = value

      if (label === 'Risk') {
        measurement.style.color =
          RISK_COLORS[point.risk.overall]
      }

      row.append(name, measurement)
      content.appendChild(row)
    }

    const mapHeight = map.getContainer().clientHeight
    const mapWidth = map.getContainer().clientWidth

    // Keep popup content accessible on smaller maps.
    content.style.maxHeight =
      `${Math.max(64, Math.floor(mapHeight * 0.55))}px`

    content.style.overflowY = 'auto'

    const popup = new maplibregl.Popup({
      anchor: 'bottom',
      offset: 15,
      closeOnClick: false,
      className: 'checkpoint-map-popup',
      maxWidth:
        `${Math.max(100, Math.min(300, mapWidth - 32))}px`,
    })
      .setLngLat([point.lon, point.lat])
      .setDOMContent(content)
      .addTo(map)

    popupRef.current = popup

    // Leave sufficient space above the selected checkpoint
    // for the measured popup height.
    const popupHeight = popup.getElement().offsetHeight

    const verticalOffset = Math.min(
      Math.max(0, popupHeight + 31 - mapHeight / 2),
      Math.max(0, mapHeight / 2 - 24),
    )

    map.easeTo({
      center: [point.lon, point.lat],
      offset: [0, verticalOffset],
      duration: 400,
    })
  }, [
    ready,
    result,
    selectedRoute,
    selectedCheckpoint,
  ])

  const mapSummaryRoute =
    result?.routes.find(
      route => route.route_id === selectedRoute,
    ) ??
    result?.routes.find(route => route.recommended) ??
    result?.routes[0]

  const mapDurationMinutes = mapSummaryRoute
    ? Math.round(mapSummaryRoute.duration_seconds / 60)
    : 0

  return (
    <div className={
      mapError && result && !ready
        ? 'route-map-wrapper map-unavailable'
        : 'route-map-wrapper'
    }>
      <div
        ref={containerRef}
        className="route-map"
        aria-label="Interactive truck route map"
      />

      {!ready && !mapError && (
        <div className="map-notice">
          Loading geographic map...
        </div>
      )}

      {mapError && (
        <div className="map-notice map-error" role="alert">
          {mapError}
        </div>
      )}

      {result && (
        <div className="map-route-key">
          {result.routes.map((route, index) => (
            <button
              key={route.route_id}
              type="button"
              aria-pressed={selectedRoute === route.route_id}
              onClick={() => onRouteSelect(route.route_id)}
            >
              <i style={{
                background:
                  ROUTE_COLORS[index % ROUTE_COLORS.length],
              }} />

              {route.route_id.replace('route-', 'Route ')}

              {route.recommended ? ' ★' : ''}
            </button>
          ))}
        </div>
      )}

      {mapSummaryRoute && (
        <details
          className="map-route-summary"
          aria-label="Selected route summary"
          open
        >
          <summary>
            <strong>
              {mapSummaryRoute.route_id.replace(
                'route-', 'Route ',
              )}
            </strong>

            {mapSummaryRoute.recommended && (
              <span className="map-summary-recommended">
                Recommended
              </span>
            )}
          </summary>

          <div className="map-summary-content">
            <dl className="map-summary-metrics">
              <div>
                <dt>Distance</dt>
                <dd>
                  {mapSummaryRoute.distance_miles.toFixed(2)} mi
                </dd>
              </div>

              <div>
                <dt>Travel time</dt>
                <dd>
                  {Math.floor(mapDurationMinutes / 60)}h{' '}
                  {mapDurationMinutes % 60}m
                </dd>
              </div>

              <div className="map-summary-wide">
                <dt>Destination ETA</dt>
                <dd>
                  {formatDateTime(mapSummaryRoute.arrival_time)}
                </dd>
              </div>
            </dl>

            <div className="map-summary-risks">
              {([
                ['LOW', mapSummaryRoute.summary.low_miles],
                ['MODERATE', mapSummaryRoute.summary.moderate_miles],
                ['HIGH', mapSummaryRoute.summary.high_miles],
                ['SEVERE', mapSummaryRoute.summary.severe_miles],
                ['NO_TRAVEL', mapSummaryRoute.summary.no_travel_miles],
              ] as const).map(([risk, miles]) => (
                <div className="map-summary-risk" key={risk}>
                  <span>
                    <i
                      aria-hidden="true"
                      style={{ backgroundColor: RISK_COLORS[risk] }}
                    />
                    {RISK_LABELS[risk]}
                  </span>
                  <strong>{miles.toFixed(2)} mi</strong>
                </div>
              ))}
            </div>

            <div className="map-summary-average">
              Average risk
              <strong>
                {mapSummaryRoute.summary.average_risk.toFixed(2)} / 4
              </strong>
            </div>

            <p
              className={
                mapSummaryRoute.summary.is_travel_allowed
                  ? 'map-summary-eligible'
                  : 'map-summary-ineligible'
              }
            >
              {mapSummaryRoute.summary.is_travel_allowed
                ? 'Eligible under assessment rules'
                : 'No Travel conditions detected'}
            </p>
          </div>
        </details>
      )}
    </div>
  )
}
