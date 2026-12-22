import { Clock, Navigation, CheckCircle2 } from 'lucide-react'

import type {
  TruckRoute,
  RiskLevel,
} from '../types/routing'

import {
  RISK_COLORS,
  RISK_LABELS,
  formatDistance,
  formatDuration,
  formatDateTime,
} from '../utils/formatting'

interface Props {
  route: TruckRoute
  selected: boolean
  onSelect: () => void
}

export default function RouteCard({
  route,
  selected,
  onSelect,
}: Props) {
  const summary = route.summary

  const breakdown: [RiskLevel, number][] = [
    ['LOW', summary.low_miles],
    ['MODERATE', summary.moderate_miles],
    ['HIGH', summary.high_miles],
    ['SEVERE', summary.severe_miles],
    ['NO_TRAVEL', summary.no_travel_miles],
  ]

  return (
    <button
      type="button"
      aria-pressed={selected}
      className={`panel route-card ${selected ? 'selected' : ''}`}
      onClick={onSelect}
    >
      <div className="route-card-heading">
        <span className="eyebrow">
          RANK {route.rank}
        </span>

        {route.recommended && (
          <span className="recommended-label">
            <CheckCircle2 size={14} />
            Recommended
          </span>
        )}
      </div>

      <h3>
        Route {route.route_id.replace('route-', '')}
      </h3>

      <div className="route-distance">
        {formatDistance(route.distance_miles)}
      </div>

      <div className="metric-line">
        <Clock size={16} />
        {formatDuration(route.duration_seconds)}
      </div>

      <div className="metric-line">
        <Navigation size={16} />
        ETA {formatDateTime(route.arrival_time)}
      </div>

      <div className="risk-bar">
        {breakdown.map(([risk, miles]) => (
          miles > 0 && (
            <span
              key={risk}
              title={`${RISK_LABELS[risk]}: ${formatDistance(miles)}`}
              style={{
                background: RISK_COLORS[risk],
                width: `${miles / summary.distance_miles * 100}%`,
              }}
            />
          )
        ))}
      </div>

      <div className="risk-breakdown">
        {breakdown.map(([risk, miles]) => (
          <div key={risk}>
            <span className="legend-label">
              <i style={{ background: RISK_COLORS[risk] }} />
              {RISK_LABELS[risk]}
            </span>
            <strong>{miles.toFixed(2)} mi</strong>
          </div>
        ))}
      </div>

      <div className="card-footer">
        <span>Average risk</span>
        <strong>{summary.average_risk.toFixed(2)} / 4</strong>
      </div>

      <div className={
        summary.is_travel_allowed
          ? 'travel-eligible'
          : 'travel-blocked'
      }>
        {summary.is_travel_allowed
          ? 'Eligible under assessment rules'
          : 'No Travel — route not recommended'}
      </div>
    </button>
  )
}
