"""
URL configuration for GraphDB Comparison project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/milvus/', include('milvus_only.urls')),
    path('api/graph/', include('graph_vector.urls')),
    path('api/comparison/', include('comparison.urls')),
]
