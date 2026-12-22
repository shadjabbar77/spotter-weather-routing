import { CloudSun, Layers } from 'lucide-react'

import type {
  HeatmapForecast,
} from '../types/routing'

import {
  formatDateTime,
} from '../utils/formatting'

interface Props {
  forecast: HeatmapForecast
  hour: number
  visible: boolean
  onHourChange: (hour: number) => void
  onVisibilityChange: (visible: boolean) => void
}

export default function ForecastSlider({
  forecast,
  hour,
  visible,
  onHourChange,
  onVisibilityChange,
}: Props) {
  const timestamp = new Date(
    new Date(forecast.start_time).getTime() +
    hour * 3600000,
  )

  const available = forecast.locations.filter(
    location =>
      location.frames[hour]?.risk_score != null,
  ).length

  return (
    <section className="forecast-panel">
      <div className="forecast-heading">
        <div className="section-heading">
          <CloudSun size={20} />
          <h2>Weather forecast</h2>
        </div>

        <button
          type="button"
          className="heatmap-toggle"
          aria-pressed={visible}
          onClick={() => onVisibilityChange(!visible)}
        >
          <Layers size={16} />
          {visible ? 'Hide heatmap' : 'Show heatmap'}
        </button>
      </div>

      <div className="forecast-time">
        <strong>+{hour} hours</strong>
        <span>{formatDateTime(timestamp.toISOString())}</span>
      </div>

      <input
        className="forecast-range"
        type="range"
        aria-label="Forecast hour"
        min={forecast.min_hour}
        max={forecast.max_hour}
        step={1}
        value={hour}
        onChange={event =>
          onHourChange(Number(event.target.value))
        }
      />

      <div className="forecast-ticks">
        <span>0h</span>
        <span>12h</span>
        <span>24h</span>
        <span>36h</span>
        <span>48h</span>
      </div>

      <p className="muted">
        Forecast coverage: {available}/
        {forecast.locations.length} locations.
        Route recommendations remain based on
        checkpoint arrival times.
      </p>
    </section>
  )
}
