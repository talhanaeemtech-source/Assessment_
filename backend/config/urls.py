"""Root URL configuration. All endpoints are versioned under /api/v1/."""

from django.urls import include, path

from apps.trips.api.views import json_not_found, json_server_error

urlpatterns = [
    path("api/v1/", include("apps.trips.api.urls")),
]

handler404 = json_not_found
handler500 = json_server_error
