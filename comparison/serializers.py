from rest_framework import serializers
from .models import BenchmarkResult


class BenchmarkResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = BenchmarkResult
        fields = '__all__'


class CompareSearchSerializer(serializers.Serializer):
    queries = serializers.ListField(
        child=serializers.CharField(),
        help_text="검색 쿼리 리스트"
    )
    top_k = serializers.IntegerField(default=10, min_value=1, max_value=100)
    vector_weight = serializers.FloatField(default=0.6, min_value=0.0, max_value=1.0)
    graph_weight = serializers.FloatField(default=0.4, min_value=0.0, max_value=1.0)


class OverlapAnalysisSerializer(serializers.Serializer):
    query = serializers.CharField()
    top_k = serializers.IntegerField(default=10, min_value=1, max_value=100)


class QualityTestSerializer(serializers.Serializer):
    query = serializers.CharField()
    ground_truth_ids = serializers.ListField(
        child=serializers.CharField(),
        help_text="실제 관련된 논문 ID 리스트 (정답)"
    )
    top_k = serializers.IntegerField(default=10)
