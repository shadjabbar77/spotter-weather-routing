import { useState } from 'react'
import type { FormEvent } from 'react'
import { Route, LoaderCircle } from 'lucide-react'

import type {
  TripRequest,
  SamplingInterval,
} from '../types/routing'

import { formatLocalInput } from '../utils/formatting'

interface Props {
  loading: boolean
  onSubmit: (request: TripRequest) => void
}

export default function TripForm({
  loading,
  onSubmit,
}: Props) {
  const [origin, setOrigin] = useState(
    'Chicago, Illinois, USA',
  )

  const [destination, setDestination] = useState(
    'Indianapolis, Indiana, USA',
  )

  const [departure, setDeparture] = useState(
    () => formatLocalInput(
      new Date(Date.now() + 3600000),
    ),
  )

  const [load, setLoad] = useState('35000')

  const [interval, setInterval] =
    useState<SamplingInterval>(25)

  const [error, setError] = useState('')

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError('')

    const date = new Date(departure)
    const weight = Number(load)

    if (!origin.trim() || !destination.trim()) {
      setError('Enter an origin and destination.')
      return
    }

    if (
      origin.trim().toLowerCase() ===
      destination.trim().toLowerCase()
    ) {
      setError('Origin and destination must differ.')
      return
    }

    if (
      !load.trim() ||
      !Number.isFinite(weight) ||
      weight < 0
    ) {
      setError('Enter a valid load weight.')
      return
    }

    if (
      Number.isNaN(date.getTime()) ||
      date.getTime() < Date.now() - 60000
    ) {
      setError('Select a valid future departure.')
      return
    }

    if (
      date.getTime() >
      Date.now() + 48 * 3600000
    ) {
      setError('Departure must be within 48 hours.')
      return
    }

    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      departure_time: date.toISOString(),
      load_lb: weight,
      interval_miles: interval,
    })
  }

  return (
    <form
      className="panel trip-form"
      onSubmit={handleSubmit}
    >
      <div className="section-heading">
        <Route size={20} />
        <h2>Trip planner</h2>
      </div>

      <p className="muted">
        Compare truck routes using forecast weather
        and load-specific risk rules.
      </p>

      <fieldset disabled={loading}>
        <label>
          Origin
          <input
            required
            maxLength={250}
            value={origin}
            onChange={e => setOrigin(e.target.value)}
            placeholder="City or address"
          />
        </label>

        <label>
          Destination
          <input
            required
            maxLength={250}
            value={destination}
            onChange={e => setDestination(e.target.value)}
            placeholder="City or address"
          />
        </label>

        <label>
          Departure date and time
          <input
            required
            type="datetime-local"
            value={departure}
            onChange={e => setDeparture(e.target.value)}
          />
        </label>

        <small className="muted">
          Times use your device's local timezone.
        </small>

        <label>
          Load weight (lb)
          <input
            required
            type="number"
            min="0"
            step="any"
            value={load}
            onChange={e => setLoad(e.target.value)}
          />
        </label>

        <div className="field-label">
          Weather sampling interval
        </div>

        <div className="interval-buttons">
          {([10, 25, 50] as const).map(value => (
            <button
              key={value}
              type="button"
              aria-pressed={interval === value}
              className={
                interval === value
                  ? 'interval active'
                  : 'interval'
              }
              onClick={() => setInterval(value)}
            >
              {value} mi
            </button>
          ))}
        </div>

        {error && (
          <div className="error-message" role="alert">
            {error}
          </div>
        )}

        <button
          type="submit"
          className="primary-button"
        >
          {loading
            ? <LoaderCircle className="spin" size={18} />
            : <Route size={18} />
          }

          {loading ? 'Analyzing routes...' : 'Analyze routes'}
        </button>
      </fieldset>
    </form>
  )
}
