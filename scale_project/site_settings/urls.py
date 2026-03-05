from django.urls import path
from . import views

app_name = 'site_settings'

urlpatterns = [
    path('api/upload-logo/', views.upload_logo, name='upload_logo'),
    path('api/get-logo/', views.get_logo, name='get_logo'), 
]