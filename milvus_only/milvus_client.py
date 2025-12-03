"""
Milvus 클라이언트 - 순수 벡터 검색
"""
from pymilvus import connections, Collection, FieldSchema, CollectionSchema, DataType, utility
from sentence_transformers import SentenceTransformer
from django.conf import settings
import numpy as np


class MilvusClient:
    """Milvus 벡터 DB 클라이언트"""
    
    def __init__(self):
        self.collection_name = "papers_vector"
        self.embedding_dim = settings.EMBEDDING_DIM
        self.model = None
        self._connect()
        self._ensure_collection()
    
    def _connect(self):
        """Milvus 연결"""
        connections.connect(
            alias="default",
            host=settings.MILVUS_HOST,
            port=settings.MILVUS_PORT
        )
    
    def _ensure_collection(self):
        """컬렉션 생성 또는 로드"""
        if utility.has_collection(self.collection_name):
            self.collection = Collection(self.collection_name)
            self.collection.load()
        else:
            self._create_collection()
    
    def _create_collection(self):
        """컬렉션 생성"""
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
            FieldSchema(name="paper_id", dtype=DataType.VARCHAR, max_length=50),
            FieldSchema(name="title", dtype=DataType.VARCHAR, max_length=500),
            FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=self.embedding_dim)
        ]
        schema = CollectionSchema(fields=fields, description="Papers vector collection")
        self.collection = Collection(name=self.collection_name, schema=schema)
        
        # 인덱스 생성
        index_params = {
            "metric_type": "COSINE",
            "index_type": "IVF_FLAT",
            "params": {"nlist": 128}
        }
        self.collection.create_index(field_name="embedding", index_params=index_params)
        self.collection.load()
    
    def get_embedding_model(self):
        """임베딩 모델 로드 (lazy loading)"""
        if self.model is None:
            self.model = SentenceTransformer(settings.EMBEDDING_MODEL)
        return self.model
    
    def embed_text(self, text):
        """텍스트를 벡터로 변환"""
        model = self.get_embedding_model()
        embedding = model.encode(text, normalize_embeddings=True)
        return embedding.tolist()
    
    def insert_paper(self, paper_id, title, abstract):
        """논문 삽입"""
        # 제목 + 초록을 결합하여 임베딩
        combined_text = f"{title}. {abstract}"
        embedding = self.embed_text(combined_text)
        
        data = [
            [paper_id],
            [title],
            [embedding]
        ]
        
        self.collection.insert(data)
        self.collection.flush()
    
    def insert_papers_batch(self, papers):
        """논문 배치 삽입
        
        Args:
            papers: List of dict with keys: paper_id, title, abstract
        """
        if not papers:
            return
        
        paper_ids = []
        titles = []
        embeddings = []
        
        model = self.get_embedding_model()
        
        for paper in papers:
            combined_text = f"{paper['title']}. {paper['abstract']}"
            embedding = model.encode(combined_text, normalize_embeddings=True)
            
            paper_ids.append(paper['paper_id'])
            titles.append(paper['title'])
            embeddings.append(embedding.tolist())
        
        data = [paper_ids, titles, embeddings]
        self.collection.insert(data)
        self.collection.flush()
    
    def search_similar(self, query_text, top_k=10):
        """유사 논문 검색
        
        Args:
            query_text: 검색 쿼리
            top_k: 반환할 결과 수
            
        Returns:
            List of dict with paper_id, title, distance
        """
        query_embedding = self.embed_text(query_text)
        
        search_params = {
            "metric_type": "COSINE",
            "params": {"nprobe": 10}
        }
        
        results = self.collection.search(
            data=[query_embedding],
            anns_field="embedding",
            param=search_params,
            limit=top_k,
            output_fields=["paper_id", "title"]
        )
        
        # 결과 포맷팅
        formatted_results = []
        for hits in results:
            for hit in hits:
                formatted_results.append({
                    "paper_id": hit.entity.get("paper_id"),
                    "title": hit.entity.get("title"),
                    "distance": hit.distance,
                    "score": float(hit.distance)  # COSINE similarity (higher is better)
                })
        
        return formatted_results
    
    def delete_all(self):
        """모든 데이터 삭제 (테스트용)"""
        if utility.has_collection(self.collection_name):
            utility.drop_collection(self.collection_name)
            self._ensure_collection()
    
    def get_collection_stats(self):
        """컬렉션 통계"""
        self.collection.flush()
        stats = self.collection.num_entities
        return {
            "collection_name": self.collection_name,
            "total_papers": stats,
            "embedding_dim": self.embedding_dim
        }
