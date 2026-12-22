"""Production settings for the hosted assessment application."""

from .settings import *

DEBUG = False

SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)

SECURE_SSL_REDIRECT = (
    os.getenv("DJANGO_SECURE_SSL_REDIRECT", "true").lower()
    == "true"
)

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

SECURE_CONTENT_TYPE_NOSNIFF = True

X_FRAME_OPTIONS = "DENY"

SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

MIDDLEWARE = list(MIDDLEWARE)

MIDDLEWARE.insert(
    MIDDLEWARE.index(
        "django.middleware.security.SecurityMiddleware"
    ) + 1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)

STATIC_ROOT = BASE_DIR / "staticfiles"

WHITENOISE_ROOT = BASE_DIR.parent / "frontend" / "dist"

WHITENOISE_MAX_AGE = 3600

DATA_UPLOAD_MAX_MEMORY_SIZE = 65536

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "DJANGO_CSRF_TRUSTED_ORIGINS", ""
    ).split(",")
    if origin.strip()
]

# Conservative limits for a small assessment demo.
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "trip_minute": os.getenv(
        "TRIP_MINUTE_RATE", "2/min"
    ),
    "trip_daily": os.getenv(
        "TRIP_DAILY_RATE", "20/day"
    ),
}

CACHES = {
    "default": {
        "BACKEND": (
            "django.core.cache.backends.locmem.LocMemCache"
        ),
        "LOCATION": "spotter-production-cache",
    }
}


TRIP_THROTTLING_ENABLED = True

LIVE_TRIP_PLANNING_ENABLED = (
    os.getenv("LIVE_TRIP_PLANNING_ENABLED", "false").lower()
    == "true"
)

# Allow internal HTTP health checks.
# Public application traffic still redirects to HTTPS.
SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]

# Limit live forecast consumption.
WEATHER_QUOTA_ENABLED = True
