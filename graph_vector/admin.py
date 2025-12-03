from django.contrib import admin
from .models import GraphPaper, Citation, Author


@admin.register(GraphPaper)
class GraphPaperAdmin(admin.ModelAdmin):
    list_display = ['paper_id', 'title', 'year', 'synced_to_graph', 'synced_to_vector']
    list_filter = ['year', 'synced_to_graph', 'synced_to_vector']
    search_fields = ['paper_id', 'title', 'abstract']


@admin.register(Citation)
class CitationAdmin(admin.ModelAdmin):
    list_display = ['citing_paper_id', 'cited_paper_id', 'created_at']
    search_fields = ['citing_paper_id', 'cited_paper_id']


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name']
