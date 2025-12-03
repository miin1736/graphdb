from rest_framework import serializers
from .models import GraphPaper, Citation, Author


class GraphPaperSerializer(serializers.ModelSerializer):
    class Meta:
        model = GraphPaper
        fields = ['id', 'paper_id', 'title', 'abstract', 'year', 'venue', 
                  'citations_count', 'synced_to_graph', 'synced_to_vector', 'created_at']
        read_only_fields = ['id', 'synced_to_graph', 'synced_to_vector', 'created_at']


class GraphPaperCreateSerializer(serializers.Serializer):
    paper_id = serializers.CharField(max_length=50)
    title = serializers.CharField(max_length=500)
    abstract = serializers.CharField()
    authors = serializers.ListField(child=serializers.CharField(), required=True)
    year = serializers.IntegerField()
    venue = serializers.CharField(max_length=200, required=False, allow_blank=True)
    citations_count = serializers.IntegerField(default=0)
    citations = serializers.ListField(
        child=serializers.CharField(), 
        required=False, 
        help_text="이 논문이 인용하는 논문 ID 리스트"
    )


class CitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Citation
        fields = ['id', 'citing_paper_id', 'cited_paper_id', 'created_at']


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = ['id', 'name', 'paper_ids', 'created_at']


class HybridSearchQuerySerializer(serializers.Serializer):
    query = serializers.CharField(required=True)
    top_k = serializers.IntegerField(default=10, min_value=1, max_value=100)
    vector_weight = serializers.FloatField(default=0.6, min_value=0.0, max_value=1.0)
    graph_weight = serializers.FloatField(default=0.4, min_value=0.0, max_value=1.0)


class PaperSearchQuerySerializer(serializers.Serializer):
    paper_id = serializers.CharField(required=True)
    top_k = serializers.IntegerField(default=10, min_value=1, max_value=100)
    vector_weight = serializers.FloatField(default=0.5, min_value=0.0, max_value=1.0)
    graph_weight = serializers.FloatField(default=0.5, min_value=0.0, max_value=1.0)


class AuthorTopicSearchSerializer(serializers.Serializer):
    author_name = serializers.CharField(required=True)
    topic = serializers.CharField(required=True)
    top_k = serializers.IntegerField(default=10, min_value=1, max_value=100)
