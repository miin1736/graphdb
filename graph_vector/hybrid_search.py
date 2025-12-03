"""
Hybrid Search: Graph + Vector 결합
"""
from .neo4j_client import Neo4jClient
from milvus_only.milvus_client import MilvusClient
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


class HybridSearchEngine:
    """그래프 관계와 벡터 유사도를 결합한 하이브리드 검색"""
    
    def __init__(self):
        self.neo4j = Neo4jClient()
        self.milvus = MilvusClient()
    
    def search_hybrid(self, query_text, top_k=10, vector_weight=0.6, graph_weight=0.4):
        """하이브리드 검색: 벡터 유사도 + 그래프 관계
        
        Args:
            query_text: 검색 쿼리
            top_k: 반환할 결과 수
            vector_weight: 벡터 유사도 가중치 (0~1)
            graph_weight: 그래프 관계 가중치 (0~1)
            
        Returns:
            검색 결과 리스트 (paper_id, title, hybrid_score 등)
        """
        # 1단계: 벡터 유사도 검색 (더 많이 가져옴)
        vector_results = self.milvus.search_similar(query_text, top_k=top_k * 3)
        
        if not vector_results:
            return []
        
        # 2단계: 각 결과에 대해 그래프 관계 분석
        scores = defaultdict(lambda: {
            'vector_score': 0.0,
            'graph_score': 0.0,
            'hybrid_score': 0.0,
            'paper_id': None,
            'title': None,
            'relations': []
        })
        
        # 벡터 점수 저장
        for idx, result in enumerate(vector_results):
            paper_id = result['paper_id']
            # 순위 기반 정규화 (0~1)
            normalized_vector_score = 1.0 - (idx / len(vector_results))
            
            scores[paper_id]['paper_id'] = paper_id
            scores[paper_id]['title'] = result['title']
            scores[paper_id]['vector_score'] = normalized_vector_score
            scores[paper_id]['raw_distance'] = result['distance']
        
        # 3단계: 상위 결과들 간의 그래프 관계 분석
        top_paper_ids = [r['paper_id'] for r in vector_results[:top_k * 2]]
        
        for paper_id in top_paper_ids:
            # 인용 관계 기반 연관성
            related_by_citation = self.neo4j.find_related_papers_by_citations(
                paper_id, limit=20
            )
            
            # 저자 기반 연관성
            related_by_author = self.neo4j.find_related_papers_by_author(
                paper_id, limit=10
            )
            
            # 그래프 점수 계산
            graph_boost = 0.0
            relations = []
            
            # 인용 관계가 있는 다른 상위 논문과의 연결
            for related in related_by_citation:
                related_id = related['paper_id']
                if related_id in top_paper_ids:
                    boost = related.get('graph_score', 1.0) * 0.1
                    graph_boost += boost
                    relations.append({
                        'type': related['relation_type'],
                        'related_paper_id': related_id
                    })
            
            # 같은 저자의 논문
            for related in related_by_author:
                related_id = related['paper_id']
                if related_id in top_paper_ids:
                    graph_boost += 0.05
                    relations.append({
                        'type': 'same_author',
                        'related_paper_id': related_id,
                        'author': related.get('common_author')
                    })
            
            scores[paper_id]['graph_score'] = min(graph_boost, 1.0)  # 최대 1.0
            scores[paper_id]['relations'] = relations
        
        # 4단계: 하이브리드 점수 계산
        for paper_id in scores:
            vector_score = scores[paper_id]['vector_score']
            graph_score = scores[paper_id]['graph_score']
            
            hybrid_score = (vector_score * vector_weight + 
                          graph_score * graph_weight)
            scores[paper_id]['hybrid_score'] = hybrid_score
        
        # 5단계: 정렬 및 상위 k개 반환
        sorted_results = sorted(
            scores.values(),
            key=lambda x: x['hybrid_score'],
            reverse=True
        )[:top_k]
        
        return sorted_results
    
    def search_by_paper(self, paper_id, top_k=10, vector_weight=0.5, graph_weight=0.5):
        """특정 논문과 유사한 논문 찾기 (논문 ID 기반)
        
        이 논문의 제목+초록으로 벡터 검색 + 그래프 관계 활용
        """
        # 논문 정보 가져오기
        paper_info = self.neo4j.get_paper_with_relations(paper_id)
        
        if not paper_info:
            return []
        
        # 제목 + 초록으로 검색
        query_text = f"{paper_info['title']}. {paper_info['abstract']}"
        
        # 하이브리드 검색
        results = self.search_hybrid(
            query_text, 
            top_k=top_k + 1,  # 자기 자신 제외하기 위해 +1
            vector_weight=vector_weight,
            graph_weight=graph_weight
        )
        
        # 자기 자신 제외
        filtered_results = [r for r in results if r['paper_id'] != paper_id]
        
        return filtered_results[:top_k]
    
    def search_by_author_and_topic(self, author_name, topic_text, top_k=10):
        """특정 저자 + 주제 결합 검색
        
        1. 해당 저자의 논문들 찾기
        2. 주제와 유사한 논문들 찾기
        3. 결합하여 랭킹
        """
        # 저자의 논문들
        author_papers = self.neo4j.find_papers_by_author(author_name, limit=50)
        author_paper_ids = set(p['paper_id'] for p in author_papers)
        
        # 주제 기반 벡터 검색
        vector_results = self.milvus.search_similar(topic_text, top_k=top_k * 2)
        
        # 결합 스코어링
        combined_scores = []
        
        for result in vector_results:
            paper_id = result['paper_id']
            vector_score = result['score']
            
            # 저자의 논문이면 보너스
            author_boost = 2.0 if paper_id in author_paper_ids else 0.0
            
            combined_score = vector_score + author_boost
            
            combined_scores.append({
                'paper_id': paper_id,
                'title': result['title'],
                'vector_score': vector_score,
                'author_boost': author_boost,
                'combined_score': combined_score,
                'is_author_paper': paper_id in author_paper_ids
            })
        
        # 정렬
        combined_scores.sort(key=lambda x: x['combined_score'], reverse=True)
        
        return combined_scores[:top_k]
    
    def close(self):
        """연결 종료"""
        self.neo4j.close()
