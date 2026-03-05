from django.urls import path
from .views import *

urlpatterns = [
    # Your existing product URLs
    path('', products, name="products"),
    path('add_product/', add_product, name='add_product'),
    path('edit_product/<int:id>/', edit_product, name='edit_product'),
    path('delete_product/<int:id>/', delete_product, name='delete_product'),
    
    # Worker URLs
    path('add_worker/', add_worker, name='add_worker'),  
    path('workers/', worker, name='workers'),
    path('edit_worker/<int:id>/', edit_worker, name='edit_worker'),
    path('delete_worker/<int:id>/', delete_worker, name='delete_worker'),
    path('workers/scan/<int:id>/', scan_worker, name='scan_worker'),
    path('scan/', scan_barcode, name='scan_barcode'),
    
    # Category URLs (if you have them - I see category views in your views.py)
    path('category/', category, name='category'),
    path('add_category/', add_category, name='add_category'),
    path('update_category/<int:id>/', update_category, name='update_category'),
    path('delete_category/<int:id>/', delete_category, name='delete_category'),
    
    # Product import/export URLs
    path('products/export/excel/', export_products_excel, name='export_products_excel'),
    path('products/import/excel/', import_products_excel, name='import_products_excel'),
    path('products/import/template/', download_template, name='download_template'),
    path('update-categories/', update_categories_view, name='update_categories'),
    
    # ============ NEW SCALE AND READING URLS ============
    
    # Scale URLs
    path('scales/', scales_list, name='scales_list'),
    path('scales/add/', add_scale, name='add_scale'),
    path('scales/<int:id>/edit/', edit_scale, name='edit_scale'),
    path('scales/<int:id>/delete/', delete_scale, name='delete_scale'),
    
    # Reading URLs
    path('readings/', readings_list, name='readings_list'),
    path('readings/add/', add_reading, name='add_reading'),
    path('readings/<int:id>/', reading_detail, name='reading_detail'),
    path('readings/<int:id>/verify/', verify_reading, name='verify_reading'),
    path('readings/<int:id>/reject/', reject_reading, name='reject_reading'),
    path('readings/export/', export_readings_excel, name='export_readings_excel'),
    path('readings/stats/', reading_stats, name='reading_stats'),
    
    # JSON endpoints for AJAX (if you need them for dynamic dropdowns)
    path('api/workers/', get_workers_json, name='get_workers_json'),
    path('api/products/', get_products_json, name='get_products_json'),
    path('api/scales/', get_scales_json, name='get_scales_json'),
    path('api/workers/<int:worker_id>/readings/', get_worker_readings_json, name='get_worker_readings_json'),
]