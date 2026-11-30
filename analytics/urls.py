from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("analysis/", views.analysis, name="analysis"),
    path("analysis/export.csv", views.analysis_export, name="analysis_export"),
    path("ingest/", views.ingest_data, name="ingest_data"),
]
