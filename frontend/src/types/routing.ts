export type RiskLevel =
  | 'LOW'
  | 'MODERATE'
  | 'HIGH'
  | 'SEVERE'
  | 'NO_TRAVEL'

export type SamplingInterval = 10 | 25 | 50

export type Position = [number, number]

export interface Coordinate {
  lat: number
  lon: number
}

export interface GeocodedLocation {
  query: string
  display_name: string
  coordinate: Coordinate
}

export interface TripRequest {
  origin: string
  destination: string
  departure_time: string
  load_lb: number
  interval_miles: SamplingInterval
}

export interface WeatherMeasurement {
  wind_mph: number
  rain_in_hr: number
  snow_in_hr: number
}

export interface CheckpointRisk {
  wind: RiskLevel
  rain: RiskLevel
  snow: RiskLevel
  overall: RiskLevel
  score: number
}

export interface Checkpoint extends Coordinate {
  index: number
  distance_miles: number
  elapsed_seconds: number
  arrival_time: string
  weather: WeatherMeasurement
  risk: CheckpointRisk
}

export interface RiskSegment {
  start_checkpoint: number
  end_checkpoint: number
  start_mile: number
  end_mile: number
  distance_miles: number
  risk: RiskLevel
  risk_score: number
}

export interface RouteSummary {
  route_id: string
  distance_miles: number
  duration_seconds: number
  low_miles: number
  moderate_miles: number
  high_miles: number
  severe_miles: number
  no_travel_miles: number
  average_risk: number
  is_travel_allowed: boolean
}

export interface TruckRoute {
  route_id: string
  rank: number
  recommended: boolean
  distance_miles: number
  duration_seconds: number
  arrival_time: string
  geometry: Position[]
  checkpoints: Checkpoint[]
  segments: RiskSegment[]
  summary: RouteSummary
}

export type ForecastFrame =
  | (WeatherMeasurement & {
      hour: number
      risk: RiskLevel
      risk_score: number
    })
  | {
      hour: number
      risk: 'UNAVAILABLE'
      risk_score: null
    }

export interface HeatmapLocation extends Coordinate {
  frames: ForecastFrame[]
}

export interface HeatmapForecast {
  start_time: string
  min_hour: number
  max_hour: number
  locations: HeatmapLocation[]
}

export interface TripResponse {
  origin: GeocodedLocation
  destination: GeocodedLocation
  departure_time: string
  load_lb: number
  interval_miles: SamplingInterval
  route_count: number
  recommended_route_id: string | null
  routes: TruckRoute[]
  warnings: string[]
  heatmap: HeatmapForecast
}
