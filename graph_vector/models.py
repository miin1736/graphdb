from django.db import models


class GraphPaper(models.Model):
    """Graph + Vector용 논문 모델"""
    paper_id = models.CharField(max_length=50, unique=True, db_index=True)
    title = models.CharField(max_length=500)
    abstract = models.TextField()
    year = models.IntegerField()
    venue = models.CharField(max_length=200, blank=True)
    citations_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # 메타데이터 (그래프 DB와 동기화용)
    synced_to_graph = models.BooleanField(default=False)
    synced_to_vector = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['-year', '-citations_count']
        db_table = 'graph_vector_papers'
    
    def __str__(self):
        return f"{self.paper_id}: {self.title}"


class Citation(models.Model):
    """인용 관계 (Django ORM에도 저장)"""
    citing_paper_id = models.CharField(max_length=50, db_index=True)
    cited_paper_id = models.CharField(max_length=50, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('citing_paper_id', 'cited_paper_id')
        db_table = 'citations'
    
    def __str__(self):
        return f"{self.citing_paper_id} -> {self.cited_paper_id}"


class Author(models.Model):
    """저자 모델"""
    name = models.CharField(max_length=200, unique=True, db_index=True)
    paper_ids = models.JSONField(default=list)  # 저자가 쓴 논문 ID 리스트
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'authors'
    
    def __str__(self):
        return self.name
