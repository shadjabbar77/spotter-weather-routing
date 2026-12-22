from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import include, path


def frontend(request):
    index = (
        settings.BASE_DIR.parent
        / "frontend"
        / "dist"
        / "index.html"
    )

    if not index.is_file():
        return HttpResponse(
            "Frontend build unavailable.",
            status=503,
        )

    return FileResponse(
        index.open("rb"),
        content_type="text/html",
    )


urlpatterns = [
    path("", frontend, name="frontend"),
    path("api/", include("routing.urls")),
]

if settings.DEBUG:
    urlpatterns.append(
        path("admin/", admin.site.urls)
    )
