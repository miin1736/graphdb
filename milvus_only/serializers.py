from rest_framework import serializers
from .models import Paper


class PaperSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paper
        fields = ['id', 'paper_id', 'title', 'abstract', 'authors', 
                  'year', 'venue', 'citations_count', 'created_at']
        read_only_fields = ['id', 'created_at']


class PaperCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paper
        fields = ['paper_id', 'title', 'abstract', 'authors', 'year', 'venue', 'citations_count']


class SearchQuerySerializer(serializers.Serializer):
    query = serializers.CharField(required=True, help_text="검색 쿼리")
    top_k = serializers.IntegerField(default=10, min_value=1, max_value=100, 
                                     help_text="반환할 결과 수")


class SearchResultSerializer(serializers.Serializer):
    paper_id = serializers.CharField()
    title = serializers.CharField()
    abstract = serializers.CharField(required=False)
    authors = serializers.ListField(child=serializers.CharField(), required=False)
    year = serializers.IntegerField(required=False)
    score = serializers.FloatField(help_text="유사도 점수 (높을수록 유사)")
    distance = serializers.FloatField(help_text="벡터 거리")
