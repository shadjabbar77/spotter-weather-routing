import type {
  FeatureCollection,
  Point,
} from 'geojson'

import type {
  HeatmapForecast,
} from '../types/routing'

export function buildHeatmapData(
  forecast: HeatmapForecast | undefined,
  hour: number,
): FeatureCollection<Point> {
  return {
    type: 'FeatureCollection',
    features: (forecast?.locations ?? []).flatMap(
      location => {
        const frame = location.frames.find(
          item => item.hour === hour,
        )

        if (!frame || frame.risk_score === null) {
          return []
        }

        return [{
          type: 'Feature' as const,
          geometry: {
            type: 'Point' as const,
            coordinates: [
              location.lon,
              location.lat,
            ],
          },
          properties: {
            risk: frame.risk,
            risk_score: frame.risk_score,
            wind_mph: frame.wind_mph,
            rain_in_hr: frame.rain_in_hr,
            snow_in_hr: frame.snow_in_hr,
          },
        }]
      },
    ),
  }
}
