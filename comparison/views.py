from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import BenchmarkResult
from .serializers import (
    BenchmarkResultSerializer, CompareSearchSerializer,
    OverlapAnalysisSerializer, QualityTestSerializer
)
from .benchmark import SearchBenchmark, QualityMetrics


class ComparisonViewSet(viewsets.ViewSet):
    """검색 방법 비교 및 벤치마크 API"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.benchmark = SearchBenchmark()
        self.quality_metrics = QualityMetrics()
    
    @action(detail=False, methods=['post'])
    def compare_searches(self, request):
        """여러 쿼리에 대해 Milvus vs Hybrid 비교"""
        serializer = CompareSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        queries = serializer.validated_data['queries']
        top_k = serializer.validated_data['top_k']
        vector_weight = serializer.validated_data['vector_weight']
        graph_weight = serializer.validated_data['graph_weight']
        
        try:
            comparison = self.benchmark.compare_searches(
                queries=queries,
                top_k=top_k,
                vector_weight=vector_weight,
                graph_weight=graph_weight
            )
            
            # 벤치마크 결과 저장
            for result in comparison['milvus_only']['results']:
                BenchmarkResult.objects.create(
                    method='milvus_only',
                    query=result['query'],
                    top_k=result['top_k'],
                    search_time_ms=result['search_time_ms'],
                    total_results=result['total_results']
                )
            
            for result in comparison['hybrid']['results']:
                BenchmarkResult.objects.create(
                    method='hybrid',
                    query=result['query'],
                    top_k=result['top_k'],
                    search_time_ms=result['search_time_ms'],
                    total_results=result['total_results'],
                    vector_weight=result['vector_weight'],
                    graph_weight=result['graph_weight']
                )
            
            return Response(comparison)
            
        except Exception as e:
            return Response(
                {'error': f'Comparison failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['post'])
    def analyze_overlap(self, request):
        """결과 중복도 분석"""
        serializer = OverlapAnalysisSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        query = serializer.validated_data['query']
        top_k = serializer.validated_data['top_k']
        
        try:
            analysis = self.benchmark.analyze_result_overlap(query, top_k)
            return Response(analysis)
        except Exception as e:
            return Response(
                {'error': f'Analysis failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['post'])
    def quality_test(self, request):
        """검색 품질 테스트 (ground truth 기반)"""
        serializer = QualityTestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        query = serializer.validated_data['query']
        ground_truth_ids = serializer.validated_data['ground_truth_ids']
        top_k = serializer.validated_data['top_k']
        
        try:
            # Milvus 검색
            milvus_result = self.benchmark.run_milvus_search(query, top_k)
            milvus_metrics = self.quality_metrics.calculate_relevance_score(
                milvus_result['results'],
                ground_truth_ids
            )
            
            # Hybrid 검색
            hybrid_result = self.benchmark.run_hybrid_search(query, top_k)
            hybrid_metrics = self.quality_metrics.calculate_relevance_score(
                hybrid_result['results'],
                ground_truth_ids
            )
            
            return Response({
                'query': query,
                'ground_truth_count': len(ground_truth_ids),
                'milvus_only': {
                    'search_time_ms': milvus_result['search_time_ms'],
                    'metrics': milvus_metrics,
                    'results': milvus_result['results'][:5]  # 상위 5개만
                },
                'hybrid': {
                    'search_time_ms': hybrid_result['search_time_ms'],
                    'metrics': hybrid_metrics,
                    'results': hybrid_result['results'][:5]
                },
                'winner': 'hybrid' if hybrid_metrics['f1_score'] > milvus_metrics['f1_score'] else 'milvus_only'
            })
            
        except Exception as e:
            return Response(
                {'error': f'Quality test failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def benchmark_history(self, request):
        """벤치마크 이력 조회"""
        results = BenchmarkResult.objects.all()[:100]
        serializer = BenchmarkResultSerializer(results, many=True)
        
        # 통계 계산
        milvus_results = BenchmarkResult.objects.filter(method='milvus_only')
        hybrid_results = BenchmarkResult.objects.filter(method='hybrid')
        
        stats = {
            'total_benchmarks': results.count(),
            'milvus_only': {
                'count': milvus_results.count(),
                'avg_time_ms': round(
                    milvus_results.aggregate(models.Avg('search_time_ms'))['search_time_ms__avg'] or 0,
                    2
                )
            },
            'hybrid': {
                'count': hybrid_results.count(),
                'avg_time_ms': round(
                    hybrid_results.aggregate(models.Avg('search_time_ms'))['search_time_ms__avg'] or 0,
                    2
                )
            }
        }
        
        return Response({
            'stats': stats,
            'recent_results': serializer.data
        })
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """전체 비교 요약"""
        from django.db.models import Avg, Min, Max, Count
        from milvus_only.models import Paper
        from graph_vector.models import GraphPaper, Citation, Author
        
        summary = {
            'data_overview': {
                'milvus_only_papers': Paper.objects.count(),
                'graph_papers': GraphPaper.objects.count(),
                'total_citations': Citation.objects.count(),
                'total_authors': Author.objects.count()
            },
            'performance_stats': {
                'milvus_only': {
                    'total_searches': BenchmarkResult.objects.filter(method='milvus_only').count(),
                    'avg_time_ms': BenchmarkResult.objects.filter(
                        method='milvus_only'
                    ).aggregate(Avg('search_time_ms'))['search_time_ms__avg'] or 0,
                    'min_time_ms': BenchmarkResult.objects.filter(
                        method='milvus_only'
                    ).aggregate(Min('search_time_ms'))['search_time_ms__min'] or 0,
                    'max_time_ms': BenchmarkResult.objects.filter(
                        method='milvus_only'
                    ).aggregate(Max('search_time_ms'))['search_time_ms__max'] or 0
                },
                'hybrid': {
                    'total_searches': BenchmarkResult.objects.filter(method='hybrid').count(),
                    'avg_time_ms': BenchmarkResult.objects.filter(
                        method='hybrid'
                    ).aggregate(Avg('search_time_ms'))['search_time_ms__avg'] or 0,
                    'min_time_ms': BenchmarkResult.objects.filter(
                        method='hybrid'
                    ).aggregate(Min('search_time_ms'))['search_time_ms__min'] or 0,
                    'max_time_ms': BenchmarkResult.objects.filter(
                        method='hybrid'
                    ).aggregate(Max('search_time_ms'))['search_time_ms__max'] or 0
                }
            },
            'key_insights': [
                "Vector-only (Milvus) is faster for simple similarity search",
                "Hybrid (Graph + Vector) provides better context-aware results",
                "Graph relationships enable discovery of related papers through citations",
                "Author-based connections improve recommendation quality"
            ]
        }
        
        return Response(summary)


# Django models import for aggregation
from django.db import models
