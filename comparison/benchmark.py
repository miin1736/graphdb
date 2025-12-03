"""
벤치마크 및 비교 분석 도구
"""
import time
import statistics
from typing import List, Dict, Any
from milvus_only.milvus_client import MilvusClient
from graph_vector.hybrid_search import HybridSearchEngine
from milvus_only.models import Paper
from graph_vector.models import GraphPaper


class SearchBenchmark:
    """검색 성능 벤치마크"""
    
    def __init__(self):
        self.milvus_client = MilvusClient()
        self.hybrid_engine = HybridSearchEngine()
    
    def run_milvus_search(self, query: str, top_k: int = 10) -> Dict[str, Any]:
        """Milvus 전용 검색 벤치마크"""
        start_time = time.time()
        results = self.milvus_client.search_similar(query, top_k)
        search_time = (time.time() - start_time) * 1000  # ms
        
        return {
            'method': 'milvus_only',
            'query': query,
            'top_k': top_k,
            'search_time_ms': round(search_time, 2),
            'results': results,
            'total_results': len(results)
        }
    
    def run_hybrid_search(self, query: str, top_k: int = 10, 
                         vector_weight: float = 0.6, 
                         graph_weight: float = 0.4) -> Dict[str, Any]:
        """하이브리드 검색 벤치마크"""
        start_time = time.time()
        results = self.hybrid_engine.search_hybrid(
            query, top_k, vector_weight, graph_weight
        )
        search_time = (time.time() - start_time) * 1000  # ms
        
        return {
            'method': 'hybrid',
            'query': query,
            'top_k': top_k,
            'vector_weight': vector_weight,
            'graph_weight': graph_weight,
            'search_time_ms': round(search_time, 2),
            'results': results,
            'total_results': len(results)
        }
    
    def compare_searches(self, queries: List[str], top_k: int = 10,
                        vector_weight: float = 0.6,
                        graph_weight: float = 0.4) -> Dict[str, Any]:
        """여러 쿼리에 대해 두 방법 비교"""
        milvus_results = []
        hybrid_results = []
        
        for query in queries:
            # Milvus 검색
            milvus_res = self.run_milvus_search(query, top_k)
            milvus_results.append(milvus_res)
            
            # Hybrid 검색
            hybrid_res = self.run_hybrid_search(
                query, top_k, vector_weight, graph_weight
            )
            hybrid_results.append(hybrid_res)
        
        # 통계 계산
        milvus_times = [r['search_time_ms'] for r in milvus_results]
        hybrid_times = [r['search_time_ms'] for r in hybrid_results]
        
        comparison = {
            'total_queries': len(queries),
            'milvus_only': {
                'avg_time_ms': round(statistics.mean(milvus_times), 2),
                'min_time_ms': round(min(milvus_times), 2),
                'max_time_ms': round(max(milvus_times), 2),
                'median_time_ms': round(statistics.median(milvus_times), 2),
                'results': milvus_results
            },
            'hybrid': {
                'avg_time_ms': round(statistics.mean(hybrid_times), 2),
                'min_time_ms': round(min(hybrid_times), 2),
                'max_time_ms': round(max(hybrid_times), 2),
                'median_time_ms': round(statistics.median(hybrid_times), 2),
                'results': hybrid_results
            },
            'speed_difference': {
                'avg_diff_ms': round(
                    statistics.mean(hybrid_times) - statistics.mean(milvus_times), 
                    2
                ),
                'hybrid_slower_by_percent': round(
                    ((statistics.mean(hybrid_times) / statistics.mean(milvus_times)) - 1) * 100,
                    2
                ) if statistics.mean(milvus_times) > 0 else 0
            }
        }
        
        return comparison
    
    def analyze_result_overlap(self, query: str, top_k: int = 10) -> Dict[str, Any]:
        """두 방법의 결과 중복도 분석"""
        milvus_res = self.run_milvus_search(query, top_k)
        hybrid_res = self.run_hybrid_search(query, top_k)
        
        milvus_ids = set(r['paper_id'] for r in milvus_res['results'])
        hybrid_ids = set(r['paper_id'] for r in hybrid_res['results'])
        
        overlap = milvus_ids & hybrid_ids
        only_milvus = milvus_ids - hybrid_ids
        only_hybrid = hybrid_ids - milvus_ids
        
        return {
            'query': query,
            'top_k': top_k,
            'overlap_count': len(overlap),
            'overlap_percentage': round((len(overlap) / top_k) * 100, 2) if top_k > 0 else 0,
            'only_in_milvus': len(only_milvus),
            'only_in_hybrid': len(only_hybrid),
            'overlapping_papers': list(overlap),
            'milvus_exclusive': list(only_milvus),
            'hybrid_exclusive': list(only_hybrid),
            'milvus_time_ms': milvus_res['search_time_ms'],
            'hybrid_time_ms': hybrid_res['search_time_ms']
        }


class QualityMetrics:
    """검색 품질 메트릭"""
    
    @staticmethod
    def calculate_relevance_score(results: List[Dict], ground_truth_ids: List[str]) -> Dict[str, float]:
        """관련성 점수 계산 (ground truth와 비교)
        
        Args:
            results: 검색 결과 리스트
            ground_truth_ids: 실제 관련된 논문 ID 리스트
            
        Returns:
            precision, recall, f1_score
        """
        result_ids = set(r['paper_id'] for r in results)
        ground_truth_set = set(ground_truth_ids)
        
        true_positives = len(result_ids & ground_truth_set)
        
        precision = true_positives / len(result_ids) if result_ids else 0
        recall = true_positives / len(ground_truth_set) if ground_truth_set else 0
        f1_score = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        
        return {
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1_score': round(f1_score, 4),
            'true_positives': true_positives,
            'total_results': len(result_ids),
            'total_relevant': len(ground_truth_set)
        }
    
    @staticmethod
    def calculate_ndcg(results: List[Dict], relevance_scores: Dict[str, float], k: int = 10) -> float:
        """NDCG (Normalized Discounted Cumulative Gain) 계산
        
        Args:
            results: 검색 결과 (정렬된 순서)
            relevance_scores: {paper_id: relevance_score} 매핑
            k: 상위 k개 결과만 평가
            
        Returns:
            NDCG 점수 (0~1)
        """
        import math
        
        # DCG 계산
        dcg = 0.0
        for i, result in enumerate(results[:k]):
            paper_id = result['paper_id']
            relevance = relevance_scores.get(paper_id, 0)
            dcg += relevance / math.log2(i + 2)  # i+2 because i starts at 0
        
        # IDCG 계산 (이상적인 순서)
        ideal_relevances = sorted(relevance_scores.values(), reverse=True)[:k]
        idcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(ideal_relevances))
        
        # NDCG
        ndcg = dcg / idcg if idcg > 0 else 0
        
        return round(ndcg, 4)
    
    @staticmethod
    def calculate_mrr(results_list: List[List[Dict]], relevant_ids: List[str]) -> float:
        """MRR (Mean Reciprocal Rank) 계산
        
        Args:
            results_list: 여러 쿼리의 검색 결과 리스트
            relevant_ids: 각 쿼리에 대한 관련 논문 ID 리스트
            
        Returns:
            MRR 점수
        """
        reciprocal_ranks = []
        
        for results, relevant_id in zip(results_list, relevant_ids):
            for i, result in enumerate(results):
                if result['paper_id'] == relevant_id:
                    reciprocal_ranks.append(1.0 / (i + 1))
                    break
            else:
                reciprocal_ranks.append(0.0)
        
        mrr = sum(reciprocal_ranks) / len(reciprocal_ranks) if reciprocal_ranks else 0
        return round(mrr, 4)
