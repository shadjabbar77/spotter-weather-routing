import { useEffect, useState } from 'react'

import {
  Truck,
  Map,
  CloudSun,
  AlertTriangle,
  LoaderCircle,
} from 'lucide-react'

import TripForm from './components/TripForm'
import RouteCard from './components/RouteCard'
import RiskLegend from './components/RiskLegend'
import CheckpointDetails from './components/CheckpointDetails'

import { planTrip, checkHealth } from './services/api'

import type {
  TripRequest,
  TripResponse,
} from './types/routing'

import './App.css'

function App() {
  const [result, setResult] =
    useState<TripResponse | null>(null)

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [online, setOnline] =
    useState<boolean | null>(null)

  const [selectedRoute, setSelectedRoute] =
    useState<string | null>(null)

  const [selectedCheckpoint, setSelectedCheckpoint] =
    useState<number | null>(null)

  useEffect(() => {
    let active = true

    checkHealth().then(value => {
      if (active) setOnline(value)
    })

    return () => {
      active = false
    }
  }, [])

  async function handlePlan(request: TripRequest) {
    setLoading(true)
    setError('')
    setResult(null)
    setSelectedRoute(null)
    setSelectedCheckpoint(null)

    try {
      const response = await planTrip(request)

      setResult(response)
      setOnline(true)

      setSelectedRoute(
        response.recommended_route_id ||
        response.routes[0]?.route_id ||
        null,
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to analyze routes.',
      )
    } finally {
      setLoading(false)
    }
  }

  const activeRoute = result?.routes.find(
    route => route.route_id === selectedRoute,
  )

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">
          <div className="brand-icon">
            <Truck size={27} />
          </div>

          <div>
            <h1>SPOTTER</h1>
            <p>Weather-aware route intelligence</p>
          </div>
        </div>

        <div className="connection-status">
          <span className={
            online === null
              ? 'status-dot pending'
              : online
                ? 'status-dot online'
                : 'status-dot offline'
          } />

          {online === null
            ? 'Checking backend'
            : online
              ? 'Backend connected'
              : 'Backend unavailable'}
        </div>
      </header>

      <main className="dashboard">
        <div className="page-heading">
          <div>
            <span className="eyebrow">
              ROUTE INTELLIGENCE
            </span>
            <h2>Weather-aware truck routing</h2>
            <p className="muted">
              Compare routes, forecast conditions,
              and load-specific weather risks.
            </p>
          </div>

          <CloudSun size={38} />
        </div>

        <div className="workspace">
          <TripForm
            loading={loading}
            onSubmit={handlePlan}
          />

          <section className="panel map-panel">
            <div className="section-heading">
              <Map size={20} />
              <h2>Route overview</h2>
            </div>

            <div className="map-placeholder">
              {loading ? (
                <>
                  <LoaderCircle size={40} className="spin" />
                  <h3>Analyzing truck routes</h3>
                  <p>
                    Retrieving routes and weather forecasts.
                  </p>
                </>
              ) : (
                <>
                  <Map size={48} />
                  <h3>
                    {result
                      ? `${result.route_count} routes evaluated`
                      : 'Plan your journey'}
                  </h3>

                  <p>
                    {result
                      ? 'Interactive map integration is pending.'
                      : 'Enter your trip details to compare routes.'}
                  </p>
                </>
              )}
            </div>

            <RiskLegend />
          </section>
        </div>

        {error && (
          <div className="error-message" role="alert">
            <AlertTriangle size={18} />
            {error}
          </div>
        )}

        {result && (
          <>
            <section className="results-heading">
              <h2>Route comparison</h2>
              <p className="muted">
                {result.origin.display_name}
                {' → '}
                {result.destination.display_name}
              </p>
            </section>

            {result.warnings.map((warning, index) => (
              <div
                className="warning-message"
                key={index}
                role="status"
              >
                <AlertTriangle size={18} />
                {warning}
              </div>
            ))}

            <div className="route-grid">
              {result.routes.map(route => (
                <RouteCard
                  key={route.route_id}
                  route={route}
                  selected={selectedRoute === route.route_id}
                  onSelect={() => {
                    setSelectedRoute(route.route_id)
                    setSelectedCheckpoint(null)
                  }}
                />
              ))}
            </div>

            {activeRoute && (
              <CheckpointDetails
                route={activeRoute}
                selectedIndex={selectedCheckpoint}
                onSelect={setSelectedCheckpoint}
              />
            )}
          </>
        )}

        <footer className="app-footer">
          Forecast-based assessment demo.
          Not a substitute for official road closures,
          weather warnings, or professional driving judgment.
        </footer>
      </main>
    </div>
  )
}

export default App
