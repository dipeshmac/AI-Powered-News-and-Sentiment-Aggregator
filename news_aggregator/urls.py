from django.urls import path
from . import views
from accounts import views as account_views

urlpatterns = [
    # Main Landing Page (This handles the News Feed and Search)
    path('', views.fetch_india_news, name='news_home'),
    
    # 2nd Page: Sentiment Analysis Dashboard
    path('sentiment/', views.sentiment_view, name='sentiment'),
    
    # 3rd Page: AI News Dashboard (Pro Dashboard)
    path('ai-pro/', views.ai_final_dashboard, name='ai_dashboard'),

    # Auto-updating Chart Data API animation
    path('api/chart-data/', views.chart_data_api, name='chart_data_api'),

    path('reels/', views.news_reels, name='news_reels'),

    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path('dashboard/history/<int:user_id>/', views.user_history, name='user_history'),
    path('dashboard/reset/<int:user_id>/', views.reset_user_board, name='reset_board'),
    # to delete user account.
    path('admin-dashboard/delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    path('register/', account_views.signup_view, name='register'),
]