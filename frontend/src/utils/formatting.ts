import type { RiskLevel } from '../types/routing'

export const RISK_COLORS: Record<RiskLevel, string> = {
  LOW: '#22c55e',
  MODERATE: '#eab308',
  HIGH: '#f97316',
  SEVERE: '#ef4444',
  NO_TRAVEL: '#7f1d1d',
}

export const RISK_LABELS: Record<RiskLevel, string> = {
  LOW: 'Low',
  MODERATE: 'Moderate',
  HIGH: 'High',
  SEVERE: 'Severe',
  NO_TRAVEL: 'No Travel',
}

export function formatDistance(miles: number): string {
  return `${miles.toFixed(2)} mi`
}

export function formatDuration(seconds: number): string {
  const minutes = Math.round(seconds / 60)
  const hours = Math.floor(minutes / 60)
  const remainder = minutes % 60

  return `${hours}h ${remainder}m`
}

export function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
  }).format(new Date(value))
}

export function formatLocalInput(date: Date): string {
  const local = new Date(
    date.getTime() -
      date.getTimezoneOffset() * 60_000,
  )

  return local.toISOString().slice(0, 16)
}

export function riskFromScore(score: number): RiskLevel {
  if (score >= 4) return 'NO_TRAVEL'
  if (score >= 3) return 'SEVERE'
  if (score >= 2) return 'HIGH'
  if (score >= 1) return 'MODERATE'
  return 'LOW'
}
