from django.urls import path
from .views import *

urlpatterns = [
    path('', accounts, name='accounts'),
    path('toggle-user-status/', toggle_user_status, name='toggle_user_status'),
    path('add_user/', add_user, name='add_user'),
    path('edit_user/<int:id>/', edit_user, name='edit_user'),
    path('deactivate_user/<int:id>/', deactivate_user, name='deactivate_user'),
    path('reactivate_user/<int:id>/', reactivate_user, name='reactivate_user'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
 
]
