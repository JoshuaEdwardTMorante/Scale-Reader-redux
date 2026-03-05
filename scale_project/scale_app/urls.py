from django.urls import path
from .views import *

urlpatterns = [
    # Main page
    path('scale_reader/', scale_reader, name='scale_reader'),
    
    # Scale operations
    path('get-weight/', get_weight, name='get_weight'),
    path('save-weight/', save_weight, name='save_weight'),
    path('reconnect-scale/', reconnect_scale, name='reconnect_scale'),
    path('scale-status/', scale_status, name='scale_status'),
    path('realtime-weight/', realtime_weight, name='realtime_weight'),
    
    # Worker QR code
    path('get-worker/', get_worker_by_qr, name='get_worker_by_qr'),
    
    # ===== UNIFIED MEASUREMENTS ENDPOINT =====
    # This one endpoint handles BOTH regular listing AND search with pagination
    # Use ?search=query for searching
    # Use ?page=1&page_size=20 for pagination
    # Use ?worker_id=123, ?weight_min=1.5, ?timestamp_after=2024-01-01, etc. for filtering
    path('measurements/', MeasurementListView.as_view(), name='measurements'),
    
    # Alternative: Keep the old name but point to the new view
    # path('get-measurements/', MeasurementListView.as_view(), name='get_measurements'),
    
    # ===== SPECIFIC API ENDPOINTS (if needed) =====
    # These are optional - you can also use the main measurements endpoint with parameters
    path('api/search-measurements/', search_measurements_api, name='api-search-measurements'),
    path('api/worker/<int:worker_id>/measurements/', worker_measurements_api, name='api-worker-measurements'),
    path('api/recent-measurements/', recent_measurements_api, name='api-recent-measurements'),
    path('get-products-by-category/<int:category_id>/', get_products_by_category, name='get_products_by_category'),
    # urls.py - Add only these two lines
    path('scale/measurements/export/excel/', export_measurements_excel, name='export_measurements_excel'),
    path('scale/measurements/import/excel/', import_measurements_excel, name='import_measurements_excel'),
    path('scale/measurements/import/template/', download_measurement_template, name='download_measurement_template'),
    path('api/measurement/<int:id>/', get_measurement_api, name='get_measurement'),
    path('api/measurement/<int:id>/update/', update_measurement_api, name='update_measurement'),
    path('api/measurement/<int:id>/delete/', delete_measurement_api, name='delete_measurement'),
    path('api/most-scaled-products/', get_most_scaled_products, name='most_scaled_products'),
]