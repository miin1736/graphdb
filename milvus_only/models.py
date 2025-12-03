from django.db import models


class Paper(models.Model):
    """논문 모델 (Django ORM)"""
    paper_id = models.CharField(max_length=50, unique=True, db_index=True)
    title = models.CharField(max_length=500)
    abstract = models.TextField()
    authors = models.JSONField(default=list)  # List of author names
    year = models.IntegerField()
    venue = models.CharField(max_length=200, blank=True)
    citations_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-year', '-citations_count']
        indexes = [
            models.Index(fields=['year']),
            models.Index(fields=['citations_count']),
        ]
    
    def __str__(self):
        return f"{self.paper_id}: {self.title}"
