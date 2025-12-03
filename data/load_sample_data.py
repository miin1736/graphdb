"""
샘플 데이터 로딩 스크립트
"""
import os
import sys
import django
import json
from pathlib import Path

# Django 설정
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from milvus_only.models import Paper
from milvus_only.milvus_client import MilvusClient
from graph_vector.models import GraphPaper, Citation, Author
from graph_vector.neo4j_client import Neo4jClient


def load_milvus_only_data():
    """Milvus 전용 앱에 데이터 로드"""
    print("=" * 60)
    print("Loading data for Milvus-only app...")
    print("=" * 60)
    
    # 데이터 파일 로드
    data_file = project_root / 'data' / 'sample_papers.json'
    with open(data_file, 'r', encoding='utf-8') as f:
        papers_data = json.load(f)
    
    # Django DB 초기화
    Paper.objects.all().delete()
    print(f"Cleared existing papers from Django DB")
    
    # Milvus 클라이언트
    milvus_client = MilvusClient()
    milvus_client.delete_all()
    print(f"Cleared existing papers from Milvus")
    
    # 논문 삽입
    created_papers = []
    for paper_data in papers_data:
        paper = Paper.objects.create(
            paper_id=paper_data['paper_id'],
            title=paper_data['title'],
            abstract=paper_data['abstract'],
            authors=paper_data['authors'],
            year=paper_data['year'],
            venue=paper_data['venue'],
            citations_count=paper_data['citations_count']
        )
        created_papers.append(paper)
        print(f"✓ Created: {paper.paper_id}")
    
    # Milvus 배치 삽입
    milvus_papers = [
        {
            'paper_id': p.paper_id,
            'title': p.title,
            'abstract': p.abstract
        }
        for p in created_papers
    ]
    milvus_client.insert_papers_batch(milvus_papers)
    
    print(f"\n✅ Loaded {len(created_papers)} papers into Milvus-only app")
    stats = milvus_client.get_collection_stats()
    print(f"Milvus stats: {stats}")


def load_graph_vector_data():
    """Graph + Vector 앱에 데이터 로드"""
    print("\n" + "=" * 60)
    print("Loading data for Graph + Vector app...")
    print("=" * 60)
    
    # 데이터 파일 로드
    data_file = project_root / 'data' / 'sample_papers.json'
    with open(data_file, 'r', encoding='utf-8') as f:
        papers_data = json.load(f)
    
    # Django DB 초기화
    GraphPaper.objects.all().delete()
    Citation.objects.all().delete()
    Author.objects.all().delete()
    print(f"Cleared existing data from Django DB")
    
    # Neo4j 초기화
    neo4j_client = Neo4jClient()
    neo4j_client.delete_all()
    print(f"Cleared existing data from Neo4j")
    
    # Milvus 클라이언트
    milvus_client = MilvusClient()
    
    # 1단계: 논문 노드 생성
    print("\n[1/3] Creating papers...")
    created_papers = []
    for paper_data in papers_data:
        # Django DB
        paper = GraphPaper.objects.create(
            paper_id=paper_data['paper_id'],
            title=paper_data['title'],
            abstract=paper_data['abstract'],
            year=paper_data['year'],
            venue=paper_data['venue'],
            citations_count=paper_data['citations_count']
        )
        
        # Neo4j
        neo4j_client.create_paper(
            paper_id=paper.paper_id,
            title=paper.title,
            abstract=paper.abstract,
            year=paper.year,
            venue=paper.venue,
            citations_count=paper.citations_count
        )
        
        paper.synced_to_graph = True
        created_papers.append(paper)
        print(f"  ✓ {paper.paper_id}")
    
    # 2단계: 저자 정보 및 관계
    print("\n[2/3] Creating authors and relationships...")
    for paper_data in papers_data:
        paper_id = paper_data['paper_id']
        authors = paper_data['authors']
        
        for author_name in authors:
            # Django DB
            author, created = Author.objects.get_or_create(name=author_name)
            if paper_id not in author.paper_ids:
                author.paper_ids.append(paper_id)
                author.save()
            
            # Neo4j
            neo4j_client.create_author(author_name)
            neo4j_client.link_author_to_paper(author_name, paper_id)
        
        print(f"  ✓ {paper_id}: {len(authors)} authors")
    
    # 3단계: 인용 관계
    print("\n[3/3] Creating citation relationships...")
    citation_count = 0
    for paper_data in papers_data:
        citing_id = paper_data['paper_id']
        citations = paper_data.get('citations', [])
        
        for cited_id in citations:
            # Django DB
            Citation.objects.get_or_create(
                citing_paper_id=citing_id,
                cited_paper_id=cited_id
            )
            
            # Neo4j
            neo4j_client.create_citation(citing_id, cited_id)
            citation_count += 1
        
        if citations:
            print(f"  ✓ {citing_id} cites {len(citations)} papers")
    
    # 4단계: Milvus 벡터 삽입
    print("\n[4/4] Inserting vectors into Milvus...")
    milvus_papers = [
        {
            'paper_id': p.paper_id,
            'title': p.title,
            'abstract': p.abstract
        }
        for p in created_papers
    ]
    milvus_client.insert_papers_batch(milvus_papers)
    
    for paper in created_papers:
        paper.synced_to_vector = True
        paper.save()
    
    print(f"\n✅ Loaded {len(created_papers)} papers into Graph + Vector app")
    print(f"   - Authors: {Author.objects.count()}")
    print(f"   - Citations: {citation_count}")
    
    graph_stats = neo4j_client.get_graph_stats()
    print(f"\nNeo4j stats: {graph_stats}")
    
    neo4j_client.close()


def main():
    """메인 함수"""
    print("\n🚀 GraphDB Comparison - Sample Data Loader\n")
    
    choice = input("Which app to load data? (1=Milvus only, 2=Graph+Vector, 3=Both): ")
    
    if choice == '1':
        load_milvus_only_data()
    elif choice == '2':
        load_graph_vector_data()
    elif choice == '3':
        load_milvus_only_data()
        load_graph_vector_data()
    else:
        print("Invalid choice!")
        return
    
    print("\n✨ Data loading completed!\n")


if __name__ == '__main__':
    main()
