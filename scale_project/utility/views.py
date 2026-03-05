from django.urls import path
from . import views

app_name = 'api'

urlpatterns = [
    path('search-measurements/', views.search_measurements_api, name='search-measurements'),
    path('worker/<int:worker_id>/measurements/', views.worker_measurements_api, name='worker-measurements'),
    path('recent-measurements/', views.recent_measurements_api, name='recent-measurements'),
]