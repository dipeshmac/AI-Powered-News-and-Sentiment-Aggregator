from django.contrib import admin
from django.urls import path, include
from news_aggregator import views # Import your views

urlpatterns = [
    # 1. Standard Django Admin (Keep this for database management)
    path('django-admin/', admin.site.urls), 

    # 2. Your New Attractive Custom Admin (Step 1 from the previous plan)
    path('dashboard/admin/', views.admin_dashboard, name='admin_panel'),

    # 3. Your existing app URLs
    path('', include('news_aggregator.urls')),
    path('accounts/', include('accounts.urls')),
    path('admin/history/<int:user_id>/', views.user_history, name='user_history'),
    path('admin/reset/<int:user_id>/', views.reset_user_board, name='reset_board'),
]