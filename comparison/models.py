from django.db import models


class BenchmarkResult(models.Model):
    """벤치마크 결과 저장"""
    
    METHOD_CHOICES = [
        ('milvus_only', 'Milvus Vector Only'),
        ('hybrid', 'Graph + Vector Hybrid'),
    ]
    
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    query = models.TextField()
    top_k = models.IntegerField()
    
    # 성능 메트릭
    search_time_ms = models.FloatField(help_text="검색 시간 (밀리초)")
    total_results = models.IntegerField()
    
    # 하이브리드 전용
    vector_weight = models.FloatField(null=True, blank=True)
    graph_weight = models.FloatField(null=True, blank=True)
    
    # 메타데이터
    created_at = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        db_table = 'benchmark_results'
    
    def __str__(self):
        return f"{self.method} - {self.query[:50]} ({self.search_time_ms}ms)"
