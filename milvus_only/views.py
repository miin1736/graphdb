from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from .models import Paper
from .serializers import (
    PaperSerializer, PaperCreateSerializer, 
    SearchQuerySerializer, SearchResultSerializer
)
from .milvus_client import MilvusClient
import time


class PaperViewSet(viewsets.ModelViewSet):
    """논문 CRUD 및 벡터 검색 API"""
    queryset = Paper.objects.all()
    serializer_class = PaperSerializer
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.milvus_client = MilvusClient()
    
    def get_serializer_class(self):
        if self.action == 'create':
            return PaperCreateSerializer
        elif self.action == 'search':
            return SearchQuerySerializer
        return PaperSerializer
    
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """논문 생성 및 벡터 DB에 삽입"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        # Django DB에 저장
        paper = serializer.save()
        
        # Milvus에 벡터 삽입
        try:
            self.milvus_client.insert_paper(
                paper_id=paper.paper_id,
                title=paper.title,
                abstract=paper.abstract
            )
        except Exception as e:
            # 벡터 삽입 실패 시 롤백
            paper.delete()
            return Response(
                {"error": f"Failed to insert into Milvus: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        return Response(
            PaperSerializer(paper).data,
            status=status.HTTP_201_CREATED
        )
    
    @action(detail=False, methods=['post'])
    def batch_create(self, request):
        """논문 배치 생성"""
        papers_data = request.data.get('papers', [])
        
        if not papers_data:
            return Response(
                {"error": "No papers provided"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        created_papers = []
        errors = []
        
        with transaction.atomic():
            for paper_data in papers_data:
                serializer = PaperCreateSerializer(data=paper_data)
                if serializer.is_valid():
                    paper = serializer.save()
                    created_papers.append(paper)
                else:
                    errors.append({
                        "paper_id": paper_data.get('paper_id', 'unknown'),
                        "errors": serializer.errors
                    })
            
            # Milvus 배치 삽입
            if created_papers:
                try:
                    milvus_papers = [
                        {
                            "paper_id": p.paper_id,
                            "title": p.title,
                            "abstract": p.abstract
                        }
                        for p in created_papers
                    ]
                    self.milvus_client.insert_papers_batch(milvus_papers)
                except Exception as e:
                    return Response(
                        {"error": f"Failed to batch insert into Milvus: {str(e)}"},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR
                    )
        
        return Response({
            "created": len(created_papers),
            "errors": errors,
            "papers": PaperSerializer(created_papers, many=True).data
        }, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['post'])
    def search(self, request):
        """벡터 유사도 기반 논문 검색"""
        serializer = SearchQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        query = serializer.validated_data['query']
        top_k = serializer.validated_data['top_k']
        
        # 검색 시간 측정
        start_time = time.time()
        
        # Milvus 검색
        try:
            milvus_results = self.milvus_client.search_similar(query, top_k)
        except Exception as e:
            return Response(
                {"error": f"Search failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        search_time = time.time() - start_time
        
        # Django DB에서 상세 정보 가져오기
        paper_ids = [r['paper_id'] for r in milvus_results]
        papers = Paper.objects.filter(paper_id__in=paper_ids)
        papers_dict = {p.paper_id: p for p in papers}
        
        # 결과 결합
        results = []
        for milvus_result in milvus_results:
            paper_id = milvus_result['paper_id']
            if paper_id in papers_dict:
                paper = papers_dict[paper_id]
                result = {
                    "paper_id": paper.paper_id,
                    "title": paper.title,
                    "abstract": paper.abstract,
                    "authors": paper.authors,
                    "year": paper.year,
                    "score": milvus_result['score'],
                    "distance": milvus_result['distance']
                }
                results.append(result)
        
        return Response({
            "query": query,
            "results": SearchResultSerializer(results, many=True).data,
            "total_results": len(results),
            "search_time_ms": round(search_time * 1000, 2),
            "method": "milvus_vector_only"
        })
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """통계 정보"""
        django_count = Paper.objects.count()
        milvus_stats = self.milvus_client.get_collection_stats()
        
        return Response({
            "django_db_papers": django_count,
            "milvus_stats": milvus_stats
        })
    
    @action(detail=False, methods=['delete'])
    def clear_all(self, request):
        """모든 데이터 삭제 (개발/테스트용)"""
        Paper.objects.all().delete()
        self.milvus_client.delete_all()
        
        return Response({
            "message": "All data cleared successfully"
        })
