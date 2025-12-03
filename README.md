# GraphDB vs Vector DB 비교 프로젝트

논문 리뷰를 위한 **Milvus (Vector DB) vs Neo4j + Milvus (Graph + Vector Hybrid)** 비교 프로젝트입니다.

## 🎯 프로젝트 목적

GraphDB 논문 리뷰를 위해 실제로 두 가지 접근법을 구현하고 비교:
1. **순수 벡터 검색** (Milvus): 임베딩 기반 유사도만 사용
2. **하이브리드 검색** (Neo4j + Milvus): 그래프 관계 + 벡터 유사도 결합

## 📁 프로젝트 구조

```
graphdb_comparison/
├── config/                 # Django 설정
├── milvus_only/           # 순수 벡터 검색 앱
│   ├── models.py          # 논문 모델
│   ├── milvus_client.py   # Milvus 클라이언트
│   ├── views.py           # REST API
│   └── urls.py
├── graph_vector/          # Graph + Vector 하이브리드 앱
│   ├── models.py          # 논문, 저자, 인용 모델
│   ├── neo4j_client.py    # Neo4j 클라이언트
│   ├── hybrid_search.py   # 하이브리드 검색 엔진
│   ├── views.py           # REST API
│   └── urls.py
├── comparison/            # 비교 분석 도구
│   ├── benchmark.py       # 벤치마크 도구
│   ├── views.py           # 비교 API
│   └── urls.py
├── data/                  # 샘플 데이터
│   ├── sample_papers.json # 논문 데이터
│   └── load_sample_data.py # 데이터 로더
├── docker-compose.yml     # Milvus + Neo4j
├── requirements.txt
└── README.md
```

## 🚀 시작하기

### 1. 사전 요구사항

- Python 3.9+
- Docker & Docker Compose
- 최소 8GB RAM

### 2. 환경 설정

```bash
# 저장소 클론 (또는 다운로드)
cd /tmp/graphdb_comparison

# 가상환경 생성 및 활성화
python -m venv venv
source venv/bin/activate  # macOS/Linux
# venv\Scripts\activate  # Windows

# 의존성 설치
pip install -r requirements.txt

# 환경 변수 설정
cp .env.example .env
```

### 3. 데이터베이스 실행

```bash
# Docker Compose로 Milvus + Neo4j 실행
docker-compose up -d

# 서비스 확인
docker-compose ps

# 로그 확인
docker-compose logs -f
```

**접속 정보:**
- Milvus: `localhost:19530`
- Neo4j Browser: `http://localhost:7474` (ID: neo4j, PW: password)
- MinIO Console: `http://localhost:9001`

### 4. Django 설정

```bash
# 데이터베이스 마이그레이션
python manage.py makemigrations
python manage.py migrate

# 관리자 계정 생성 (선택사항)
python manage.py createsuperuser

# 개발 서버 실행
python manage.py runserver
```

서버 실행 후: `http://localhost:8000`

### 5. 샘플 데이터 로드

```bash
# 샘플 논문 데이터 로드
python data/load_sample_data.py

# 옵션 선택:
# 1 = Milvus only
# 2 = Graph + Vector
# 3 = Both
```

## 📡 API 엔드포인트

### Milvus 전용 API (`/api/milvus/`)

```bash
# 논문 생성
POST /api/milvus/papers/
{
  "paper_id": "paper_001",
  "title": "Attention Is All You Need",
  "abstract": "...",
  "authors": ["Ashish Vaswani"],
  "year": 2017,
  "venue": "NeurIPS",
  "citations_count": 85000
}

# 벡터 검색
POST /api/milvus/papers/search/
{
  "query": "transformer architecture for NLP",
  "top_k": 10
}

# 통계
GET /api/milvus/papers/stats/
```

### Graph + Vector API (`/api/graph/`)

```bash
# 논문 생성 (그래프 관계 포함)
POST /api/graph/papers/
{
  "paper_id": "paper_002",
  "title": "BERT",
  "abstract": "...",
  "authors": ["Jacob Devlin"],
  "year": 2019,
  "citations": ["paper_001"]  # 인용 관계
}

# 하이브리드 검색
POST /api/graph/papers/hybrid_search/
{
  "query": "graph neural networks",
  "top_k": 10,
  "vector_weight": 0.6,
  "graph_weight": 0.4
}

# 논문 기반 유사 논문 찾기
POST /api/graph/papers/search_by_paper/
{
  "paper_id": "paper_001",
  "top_k": 10,
  "vector_weight": 0.5,
  "graph_weight": 0.5
}

# 저자 + 주제 검색
POST /api/graph/papers/search_by_author_topic/
{
  "author_name": "Yoshua Bengio",
  "topic": "attention mechanism",
  "top_k": 10
}
```

### 비교 분석 API (`/api/comparison/`)

```bash
# 두 방법 비교
POST /api/comparison/compare_searches/
{
  "queries": [
    "graph neural networks",
    "transformer models",
    "knowledge graphs"
  ],
  "top_k": 10,
  "vector_weight": 0.6,
  "graph_weight": 0.4
}

# 결과 중복도 분석
POST /api/comparison/analyze_overlap/
{
  "query": "attention mechanism",
  "top_k": 10
}

# 검색 품질 테스트
POST /api/comparison/quality_test/
{
  "query": "transformer architecture",
  "ground_truth_ids": ["paper_001", "paper_002", "paper_009"],
  "top_k": 10
}

# 비교 요약
GET /api/comparison/summary/
```

## 🔬 실험 시나리오

### 시나리오 1: 단순 유사도 검색
**쿼리:** "attention mechanism in neural networks"

**Milvus (Vector Only):**
- 제목/초록의 임베딩 유사도만 사용
- 빠른 검색 속도
- 의미적으로 유사한 논문 반환

**Hybrid (Graph + Vector):**
- 벡터 유사도 + 인용 관계 고려
- Co-citation 분석 (같은 논문을 인용한 논문)
- 약간 느리지만 더 관련성 높은 결과

### 시나리오 2: 저자 기반 추천
**쿼리:** "Yoshua Bengio의 연구와 관련된 최신 논문"

**Milvus Only:**
- 저자 정보를 텍스트로만 처리
- 저자 관계 파악 불가

**Hybrid:**
- 저자 노드를 통해 협업 관계 파악
- 같은 저자의 다른 논문 쉽게 찾기
- 인용 네트워크를 통한 영향력 분석

### 시나리오 3: 논문 추천
**입력:** 특정 논문 ID

**Milvus Only:**
- 해당 논문의 내용 기반 유사 논문

**Hybrid:**
- 내용 유사도 + 인용 관계
- "이 논문을 읽은 사람은 이것도 읽었습니다" 스타일
- 연구 흐름 파악 가능

## 📊 분석 포인트

### 1. 성능 비교
- **검색 속도**: Milvus가 더 빠름 (단순 벡터 검색)
- **메모리 사용**: Hybrid가 더 많음 (그래프 + 벡터)
- **확장성**: 데이터 증가 시 성능 변화

### 2. 검색 품질
- **Precision/Recall**: Ground truth 데이터로 측정
- **결과 다양성**: 같은 클러스터 vs 다양한 주제
- **상황별 정확도**: 단순 검색 vs 복잡한 쿼리

### 3. 사용 사례
| 사용 사례 | Milvus Only | Hybrid | 승자 |
|---------|-------------|--------|------|
| 단순 키워드 검색 | ⭐⭐⭐ | ⭐⭐ | Milvus |
| 연관 논문 추천 | ⭐⭐ | ⭐⭐⭐ | Hybrid |
| 저자 네트워크 분석 | ⭐ | ⭐⭐⭐ | Hybrid |
| 대용량 실시간 검색 | ⭐⭐⭐ | ⭐⭐ | Milvus |
| 복잡한 관계 쿼리 | ⭐ | ⭐⭐⭐ | Hybrid |

## 🧪 테스트 예제

```python
# Python에서 API 호출 예제
import requests

# 1. Milvus 검색
response = requests.post('http://localhost:8000/api/milvus/papers/search/', json={
    'query': 'graph neural networks',
    'top_k': 5
})
print(f"Milvus: {response.json()['search_time_ms']}ms")

# 2. Hybrid 검색
response = requests.post('http://localhost:8000/api/graph/papers/hybrid_search/', json={
    'query': 'graph neural networks',
    'top_k': 5,
    'vector_weight': 0.6,
    'graph_weight': 0.4
})
print(f"Hybrid: {response.json()['search_time_ms']}ms")

# 3. 비교
response = requests.post('http://localhost:8000/api/comparison/compare_searches/', json={
    'queries': ['graph neural networks', 'transformer models'],
    'top_k': 5
})
print(response.json()['speed_difference'])
```

## 📝 논문 리뷰에 포함할 내용

### GraphDB의 장점
1. **관계 탐색**: 인용 네트워크, 저자 협업 관계
2. **컨텍스트 인식**: 단순 유사도를 넘어선 연결성
3. **복잡한 쿼리**: Cypher로 다단계 관계 쿼리 가능

### GraphDB의 단점
1. **성능 오버헤드**: 순수 벡터 검색보다 느림
2. **복잡성**: 관계 모델링, 데이터 동기화 필요
3. **메모리 사용**: 그래프 구조 + 벡터 저장

### 결론
- **단순 유사도 검색**: Vector DB만으로 충분
- **관계 기반 추천**: GraphDB + Vector 결합 필수
- **최적 접근**: 하이브리드 아키텍처 (용도에 따라 선택)

## 🛠️ 트러블슈팅

### Milvus 연결 실패
```bash
# Milvus 상태 확인
docker-compose ps milvus

# 재시작
docker-compose restart milvus
```

### Neo4j 연결 실패
```bash
# Neo4j 로그 확인
docker-compose logs neo4j

# 브라우저에서 확인
open http://localhost:7474
```

### 벡터 삽입 오류
- 임베딩 모델 다운로드 확인
- Milvus 컬렉션 재생성: `DELETE /api/milvus/papers/clear_all/`

## 📚 참고 자료

- [Milvus Documentation](https://milvus.io/docs)
- [Neo4j Documentation](https://neo4j.com/docs/)
- [Sentence Transformers](https://www.sbert.net/)
- [Django REST Framework](https://www.django-rest-framework.org/)

## 📧 문의

프로젝트 관련 문의: GitHub Issues

---

**License:** MIT
