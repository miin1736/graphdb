from django.contrib import admin
from .models import Paper


@admin.register(Paper)
class PaperAdmin(admin.ModelAdmin):
    list_display = ['paper_id', 'title', 'year', 'citations_count', 'created_at']
    list_filter = ['year']
    search_fields = ['paper_id', 'title', 'abstract']
    ordering = ['-year', '-citations_count']
