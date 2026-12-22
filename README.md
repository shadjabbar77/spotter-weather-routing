# Spotter — Weather-Aware Truck Routing

A full-stack weather-aware truck routing application
developed for the Spotter Full Stack Developer Assessment.

**Developer:** Shad Jabbar

## Live Application

[Open the deployed application](https://web-production-470fdf9f.up.railway.app)

## Overview

The application helps truck drivers compare alternative
routes based on forecast weather conditions, estimated
arrival times, truck load weight, and travel duration.

Rather than recommending a route solely based on travel
time, the application evaluates weather-related risks
along each route and recommends the safest eligible
option according to the assessment's ranking rules.

## Features

- Origin and destination search
- Departure date and time selection
- Truck load weight input
- Up to three distinct truck routing alternatives with bounded alternative generation
- Configurable 10, 25, or 50-mile weather sampling
- Estimated arrival time at each checkpoint
- Wind, rain, and snowfall risk classification
- Load-dependent wind restrictions
- Distance-weighted route risk summaries
- Automatic route ranking and recommendation
- Interactive geographic route visualization
- Clickable weather checkpoints
- Interactive on-map route selection and route summaries
- Weather corridor heatmap
- Interactive 0–48-hour forecast slider
- Forecast coverage indicators
- Production API throttling
- Responsive dashboard
- Containerized production deployment

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, Django, Django REST Framework |
| Interactive map | MapLibre GL JS |
| Basemap | OpenFreeMap |
| Routing | Valhalla |
| Geocoding | Nominatim / OpenStreetMap |
| Weather | Open-Meteo |
| HTTP client | HTTPX |
| Testing | Pytest, pytest-django, ESLint |
| Production server | Gunicorn |
| Static assets | WhiteNoise |
| Containerization | Docker |

## Architecture

The React frontend communicates with a Django REST API.

The backend coordinates geocoding, truck routing,
checkpoint generation, forecast retrieval, risk
classification, and route recommendation.

```mermaid
flowchart TD
    A[React dashboard] --> B[Django REST API]
    B --> C[Nominatim geocoding]
    C --> D[Valhalla truck routing]
    D --> E[Distance-based checkpoints]
    E --> F[Estimated arrival times]
    F --> G[Open-Meteo forecasts]
    G --> H[Weather and load risk engine]
    H --> I[Route summaries and ranking]
    I --> J[Forecast heatmap frames]
    J --> A
    A --> K[MapLibre and OpenFreeMap]
```

## Weather Risk Classification

### Wind

| Wind speed | Risk |
|---|---|
| Below 25 mph | Low |
| 25 to below 35 mph | Moderate |
| 35 to below 45 mph | High |
| 45 to below 55 mph | Severe |
| 55 mph or above | No travel |

### Rain

| Rainfall | Risk |
|---|---|
| Below 0.10 in/hr | Low |
| 0.10 to below 0.25 in/hr | Moderate |
| 0.25 to below 0.50 in/hr | High |
| 0.50 to 1.00 in/hr | Severe |
| Above 1.00 in/hr | No travel |

### Snow

| Snowfall | Risk |
|---|---|
| Below 0.5 in/hr | Low |
| 0.5 to below 1.0 in/hr | Moderate |
| 1.0 to below 2.0 in/hr | High |
| 2.0 to 3.0 in/hr | Severe |
| Above 3.0 in/hr | No travel |

Shared precipitation boundaries are assigned to the
higher risk category.

### Load-dependent restrictions

- Wind of at least 55 mph: no travel for any load.
- Wind of 45 to below 55 mph with a load exceeding
  30,000 lb: no travel.
- Wind of 35 to below 45 mph with a load exceeding
  40,000 lb: severe risk.

The overall checkpoint risk is the maximum applicable
wind, rain, and snow risk.

## Route Recommendation

Routes containing no-travel segments are excluded from
the recommendation.

Eligible routes are ranked by:

1. Fewest severe-risk miles.
2. Fewest high-risk miles.
3. Lowest distance-weighted average risk.
4. Shortest travel duration.

If no route is eligible, the application does not
recommend an unsafe route.

## Weather Sampling

The application generates checkpoints along the actual
route geometry at the selected mileage interval.

Each checkpoint includes:

- Geographic coordinates
- Distance from origin
- Estimated elapsed travel time
- Estimated arrival timestamp
- Forecast wind speed
- Forecast rain and snowfall
- Individual and overall risk classifications

Weather measurements are retrieved in batches.

Route risk summaries conservatively assign each segment
the higher risk of its adjacent checkpoints.

## Weather Heatmap

The backend prepares 49 hourly forecast frames covering
hours 0 through 48.

The frontend updates the map using these existing frames
without issuing additional weather API requests when the
slider changes.

Separate heatmap layers represent individual risk
categories, preventing checkpoint density alone from
being interpreted as a higher risk classification.

The heatmap represents sampled corridor forecasts,
not continuous regional weather radar.

Route recommendations remain based on checkpoint ETAs
rather than the currently selected heatmap hour.

## Local Development

### Prerequisites

- Python 3.13
- Node.js 24
- npm
- Git
- Docker (optional for local development)

### Backend setup

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate

pip install -r backend/requirements.txt

cp .env.example .env
```

Replace DJANGO_SECRET_KEY in .env with a generated secret.

Generate a secret using:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Start the backend:

```bash
cd backend
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

### Frontend setup

In a separate terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open:

http://127.0.0.1:5173

The Vite development server proxies API requests to Django.

## Production Docker Setup

Build the image:

```bash
docker build -t spotter-weather-routing .
```

Run a local production container:

```bash
docker run --rm \
  -p 127.0.0.1:8088:8000 \
  -e DJANGO_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')" \
  -e DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 \
  -e DJANGO_SECURE_SSL_REDIRECT=false \
  -e LIVE_TRIP_PLANNING_ENABLED=true \
  spotter-weather-routing
```

Open:

http://127.0.0.1:8088

Gunicorn serves Django, while WhiteNoise serves the
compiled React application and MapLibre worker assets.

HTTPS redirection should remain enabled for the hosted
deployment.

## API Endpoints

### GET /api/health/

Returns application health status.

### POST /api/trips/plan/

Generates alternative routes, weather checkpoints,
risk summaries, recommendations, and forecast frames.

Example request body:

```json
{
  "origin": "Chicago, Illinois, USA",
  "destination": "Indianapolis, Indiana, USA",
  "departure_time": "REPLACE_WITH_FUTURE_ISO_TIMESTAMP",
  "load_lb": 35000,
  "interval_miles": 25
}
```

Use a timezone-aware departure timestamp within the
supported forecast window.

Supported sampling intervals: 10, 25, and 50 miles.

## Testing

Run backend tests:

```bash
cd backend
python -m pytest -q
python manage.py check
```

Run frontend checks:

```bash
cd frontend
npm run build
npm run lint
npm audit
```

### Verified Results

- 249 automated backend tests passed.
- Zero backend test failures.
- Django system checks passed.
- TypeScript production compilation passed.
- ESLint passed.
- npm audit reported zero vulnerabilities during QA.
- Production JavaScript, CSS, and worker assets verified.
- Local production browser acceptance checks passed.
- Minute, daily, and concurrent throttling tests passed.

## Production Safeguards

- Environment-based secret management
- Production debug mode disabled
- Restricted allowed hosts
- HTTPS redirection configuration
- Secure cookie settings
- Non-root Docker runtime
- Provider identification and attribution
- Application-wide request throttling
- Geocoding request spacing and caching
- Forecast request batching
- Input validation and provider error handling

Production request limits default to two trip-planning
requests per minute and 20 per day.

These limits are intended for a small assessment demo.
They are process-local and reset on application restart.

## Known Limitations

- Routing providers may return fewer than three distinct
  routes for some origin and destination combinations.
- Forecasts depend on external provider availability.
- The application uses sampled hourly forecasts rather
  than real-time road-condition sensors.
- Estimated travel times do not guarantee actual arrival
  times or account for every operational delay.
- The current deployment is designed for a single
  Gunicorn worker.
- Provider quotas and usage policies apply.
- This is an assessment demonstration, not a certified
  commercial truck navigation or safety system.

## Provider Attribution

- Weather forecasts: https://open-meteo.com/
- Routing: https://valhalla.github.io/valhalla/
- Geocoding: https://nominatim.org/
- Geographic data: https://www.openstreetmap.org/copyright
- Basemap: https://openfreemap.org/
- Map rendering: https://maplibre.org/

## Additional Documentation

See the docs directory for detailed implementation
decisions, risk rules, checkpoint generation, and
route recommendation methodology.

## Disclaimer

This application is intended for software assessment
and demonstration purposes.

It does not replace official weather warnings, road
closure information, regulatory requirements, or
professional driving judgment.

## Final Release Verification

- 249 automated backend tests passed.
- Django development and production checks passed.
- TypeScript production build and ESLint passed.
- Production Docker preview verified.
- All 10 manual map acceptance checks passed.
- Route summaries displayed directly on the interactive map.
- Bounded alternative generation preserves truck restrictions.
- Weather request quota protection is enabled in production.

See [Final Release Verification](docs/FINAL_RELEASE_VERIFICATION.md)
for the complete verification record.
