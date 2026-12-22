import { MapPin } from 'lucide-react'

import type { TruckRoute } from '../types/routing'

import {
  formatDateTime,
  RISK_COLORS,
  RISK_LABELS,
} from '../utils/formatting'

interface Props {
  route: TruckRoute
  selectedIndex: number | null
  onSelect: (index: number) => void
}

export default function CheckpointDetails({
  route,
  selectedIndex,
  onSelect,
}: Props) {
  return (
    <section className="panel checkpoint-panel">
      <div className="section-heading">
        <MapPin size={20} />
        <h2>Checkpoint weather</h2>
      </div>

      <p className="muted">
        Forecast conditions at each estimated arrival time.
      </p>

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Checkpoint</th>
              <th>Mile</th>
              <th>ETA</th>
              <th>Wind (mph)</th>
              <th>Rain (in/hr)</th>
              <th>Snow (in/hr)</th>
              <th>Risk</th>
            </tr>
          </thead>

          <tbody>
            {route.checkpoints.map(point => (
              <tr
                key={point.index}
                className={
                  selectedIndex === point.index
                    ? 'active-row'
                    : ''
                }
              >
                <td>
                  <button
                    type="button"
                    className="checkpoint-button"
                    onClick={() => onSelect(point.index)}
                  >
                    {point.index === 0
                      ? 'Origin'
                      : point.index === route.checkpoints.length - 1
                        ? 'Destination'
                        : `Point ${point.index}`}
                  </button>
                </td>

                <td>{point.distance_miles.toFixed(2)}</td>
                <td>{formatDateTime(point.arrival_time)}</td>
                <td>{point.weather.wind_mph.toFixed(1)}</td>
                <td>{point.weather.rain_in_hr.toFixed(3)}</td>
                <td>{point.weather.snow_in_hr.toFixed(3)}</td>

                <td>
                  <span className="legend-label">
                    <i style={{
                      background: RISK_COLORS[point.risk.overall],
                    }} />
                    {RISK_LABELS[point.risk.overall]}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
