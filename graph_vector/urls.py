from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import GraphPaperViewSet

router = DefaultRouter()
router.register(r'papers', GraphPaperViewSet, basename='graph-paper')

urlpatterns = [
    path('', include(router.urls)),
]
