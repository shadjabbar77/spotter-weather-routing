import type {
  TripRequest,
  TripResponse,
} from '../types/routing'

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || '/api'
).replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(
    message: string,
    status: number,
    code: string,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export async function planTrip(
  request: TripRequest,
  signal?: AbortSignal,
): Promise<TripResponse> {
  const response = await fetch(
    `${API_BASE}/trips/plan/`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify(request),
      signal,
    },
  )

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    const validationErrors = data?.errors
      ? Object.entries(data.errors)
          .map(([field, messages]) =>
            `${field.replaceAll('_', ' ')}: ${
              Array.isArray(messages)
                ? messages.join(', ')
                : String(messages)
            }`,
          )
          .join('; ')
      : ''

    throw new ApiError(
      data?.message ||
        validationErrors ||
        'Unable to plan the requested trip.',
      response.status,
      data?.code || 'REQUEST_FAILED',
    )
  }

  if (
    !data ||
    !Array.isArray(data.routes) ||
    !data.heatmap
  ) {
    throw new ApiError(
      'The server returned an invalid trip response.',
      response.status,
      'INVALID_RESPONSE',
    )
  }

  return data as TripResponse
}

export async function checkHealth(): Promise<boolean> {
  try {
    const response = await fetch(
      `${API_BASE}/health/`,
      {
        headers: {
          Accept: 'application/json',
        },
      },
    )

    if (!response.ok) return false

    const data = await response.json()

    return data.status === 'ok'
  } catch {
    return false
  }
}
