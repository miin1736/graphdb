from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from .models import GraphPaper, Citation, Author
from .serializers import (
    GraphPaperSerializer, GraphPaperCreateSerializer,
    HybridSearchQuerySerializer, PaperSearchQuerySerializer,
    AuthorTopicSearchSerializer
)
from .neo4j_client import Neo4jClient
from .hybrid_search import HybridSearchEngine
from milvus_only.milvus_client import MilvusClient
import time


class GraphPaperViewSet(viewsets.ModelViewSet):
    """Graph + Vector 하이브리드 논문 관리"""
    queryset = GraphPaper.objects.all()
    serializer_class = GraphPaperSerializer
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.neo4j = Neo4jClient()
        self.milvus = MilvusClient()
        self.hybrid_search = HybridSearchEngine()
    
    def get_serializer_class(self):
        if self.action == 'create' or self.action == 'batch_create':
            return GraphPaperCreateSerializer
        elif self.action == 'hybrid_search':
            return HybridSearchQuerySerializer
        elif self.action == 'search_by_paper':
            return PaperSearchQuerySerializer
        elif self.action == 'search_by_author_topic':
            return AuthorTopicSearchSerializer
        return GraphPaperSerializer
    
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """논문 생성 (Django + Neo4j + Milvus)"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        
        # 1. Django DB에 저장
        paper = GraphPaper.objects.create(
            paper_id=data['paper_id'],
            title=data['title'],
            abstract=data['abstract'],
            year=data['year'],
            venue=data.get('venue', ''),
            citations_count=data.get('citations_count', 0)
        )
        
        try:
            # 2. Neo4j에 논문 노드 생성
            self.neo4j.create_paper(
                paper_id=paper.paper_id,
                title=paper.title,
                abstract=paper.abstract,
                year=paper.year,
                venue=paper.venue,
                citations_count=paper.citations_count
            )
            
            # 3. 저자 정보 추가
            authors = data.get('authors', [])
            for author_name in authors:
                # Django DB에 저자 저장
                author, _ = Author.objects.get_or_create(name=author_name)
                if paper.paper_id not in author.paper_ids:
                    author.paper_ids.append(paper.paper_id)
                    author.save()
                
                # Neo4j에 저자 노드 및 관계 생성
                self.neo4j.create_author(author_name)
                self.neo4j.link_author_to_paper(author_name, paper.paper_id)
            
            # 4. 인용 관계 추가
            citations = data.get('citations', [])
            for cited_paper_id in citations:
                # Django DB에 인용 관계 저장
                Citation.objects.get_or_create(
                    citing_paper_id=paper.paper_id,
                    cited_paper_id=cited_paper_id
                )
                
                # Neo4j에 인용 관계 생성
                self.neo4j.create_citation(paper.paper_id, cited_paper_id)
            
            paper.synced_to_graph = True
            
            # 5. Milvus에 벡터 삽입
            self.milvus.insert_paper(
                paper_id=paper.paper_id,
                title=paper.title,
                abstract=paper.abstract
            )
            
            paper.synced_to_vector = True
            paper.save()
            
        except Exception as e:
            paper.delete()
            return Response(
                {"error": f"Failed to sync: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        return Response(
            GraphPaperSerializer(paper).data,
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
        
        for paper_data in papers_data:
            serializer = GraphPaperCreateSerializer(data=paper_data)
            if serializer.is_valid():
                # create 메서드 재사용
                response = self.create(
                    type('Request', (), {'data': serializer.validated_data})()
                )
                if response.status_code == 201:
                    created_papers.append(response.data)
                else:
                    errors.append({
                        'paper_id': paper_data.get('paper_id'),
                        'error': response.data
                    })
            else:
                errors.append({
                    'paper_id': paper_data.get('paper_id', 'unknown'),
                    'errors': serializer.errors
                })
        
        return Response({
            'created': len(created_papers),
            'errors': errors,
            'papers': created_papers
        }, status=status.HTTP_201_CREATED if created_papers else status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'])
    def hybrid_search(self, request):
        """하이브리드 검색: 벡터 + 그래프"""
        serializer = HybridSearchQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        query = serializer.validated_data['query']
        top_k = serializer.validated_data['top_k']
        vector_weight = serializer.validated_data['vector_weight']
        graph_weight = serializer.validated_data['graph_weight']
        
        start_time = time.time()
        
        try:
            results = self.hybrid_search.search_hybrid(
                query_text=query,
                top_k=top_k,
                vector_weight=vector_weight,
                graph_weight=graph_weight
            )
        except Exception as e:
            return Response(
                {"error": f"Hybrid search failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        search_time = time.time() - start_time
        
        # Django DB에서 상세 정보 가져오기
        paper_ids = [r['paper_id'] for r in results]
        papers = GraphPaper.objects.filter(paper_id__in=paper_ids)
        papers_dict = {p.paper_id: p for p in papers}
        
        # 결과 보강
        enriched_results = []
        for result in results:
            paper_id = result['paper_id']
            if paper_id in papers_dict:
                paper = papers_dict[paper_id]
                enriched_results.append({
                    'paper_id': paper.paper_id,
                    'title': paper.title,
                    'abstract': paper.abstract,
                    'year': paper.year,
                    'vector_score': result['vector_score'],
                    'graph_score': result['graph_score'],
                    'hybrid_score': result['hybrid_score'],
                    'relations': result['relations']
                })
        
        return Response({
            'query': query,
            'results': enriched_results,
            'total_results': len(enriched_results),
            'search_time_ms': round(search_time * 1000, 2),
            'method': 'hybrid_graph_vector',
            'weights': {
                'vector': vector_weight,
                'graph': graph_weight
            }
        })
    
    @action(detail=False, methods=['post'])
    def search_by_paper(self, request):
        """논문 ID 기반 유사 논문 검색"""
        serializer = PaperSearchQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        paper_id = serializer.validated_data['paper_id']
        top_k = serializer.validated_data['top_k']
        vector_weight = serializer.validated_data['vector_weight']
        graph_weight = serializer.validated_data['graph_weight']
        
        start_time = time.time()
        
        try:
            results = self.hybrid_search.search_by_paper(
                paper_id=paper_id,
                top_k=top_k,
                vector_weight=vector_weight,
                graph_weight=graph_weight
            )
        except Exception as e:
            return Response(
                {"error": f"Search failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        search_time = time.time() - start_time
        
        return Response({
            'source_paper_id': paper_id,
            'results': results,
            'total_results': len(results),
            'search_time_ms': round(search_time * 1000, 2),
            'method': 'paper_based_hybrid'
        })
    
    @action(detail=False, methods=['post'])
    def search_by_author_topic(self, request):
        """저자 + 주제 결합 검색"""
        serializer = AuthorTopicSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        author_name = serializer.validated_data['author_name']
        topic = serializer.validated_data['topic']
        top_k = serializer.validated_data['top_k']
        
        start_time = time.time()
        
        try:
            results = self.hybrid_search.search_by_author_and_topic(
                author_name=author_name,
                topic_text=topic,
                top_k=top_k
            )
        except Exception as e:
            return Response(
                {"error": f"Search failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        search_time = time.time() - start_time
        
        return Response({
            'author': author_name,
            'topic': topic,
            'results': results,
            'total_results': len(results),
            'search_time_ms': round(search_time * 1000, 2),
            'method': 'author_topic_search'
        })
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """통계 정보"""
        django_count = GraphPaper.objects.count()
        graph_stats = self.neo4j.get_graph_stats()
        milvus_stats = self.milvus.get_collection_stats()
        
        return Response({
            'django_db_papers': django_count,
            'graph_stats': graph_stats,
            'milvus_stats': milvus_stats,
            'synced': {
                'graph': GraphPaper.objects.filter(synced_to_graph=True).count(),
                'vector': GraphPaper.objects.filter(synced_to_vector=True).count()
            }
        })
    
    @action(detail=False, methods=['delete'])
    def clear_all(self, request):
        """모든 데이터 삭제"""
        GraphPaper.objects.all().delete()
        Citation.objects.all().delete()
        Author.objects.all().delete()
        self.neo4j.delete_all()
        self.milvus.delete_all()
        
        return Response({'message': 'All data cleared successfully'})
