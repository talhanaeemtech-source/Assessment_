from django.urls import path

from apps.trips.api import views

app_name = "trips"

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("trips/analyze/", views.AnalyzeTripView.as_view(), name="analyze-trip"),
    path("geocoding/search/", views.GeocodingSearchView.as_view(), name="geocoding-search"),
]
