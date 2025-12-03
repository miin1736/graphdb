from django.contrib import admin
from .models import BenchmarkResult


@admin.register(BenchmarkResult)
class BenchmarkResultAdmin(admin.ModelAdmin):
    list_display = ['method', 'query', 'search_time_ms', 'total_results', 'created_at']
    list_filter = ['method', 'created_at']
    search_fields = ['query']
    ordering = ['-created_at']
