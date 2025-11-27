"""
URL Configuration for veeam_api app
veeam_api/urls.py
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Router for ViewSets
router = DefaultRouter()
router.register(r'jobs', views.VeeamJobViewSet, basename='veeamjob')
router.register(r'sessions', views.VeeamJobSessionViewSet, basename='veeamjobsession')
router.register(r'repositories', views.VeeamRepositoryViewSet, basename='veeamrepository')
router.register(r'logs', views.APILogViewSet, basename='apilog')

# URL patterns
urlpatterns = [
    # Router URLs
    path('', include(router.urls)),
    
    # Custom endpoints
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('health/', views.health_check, name='health-check'),
]