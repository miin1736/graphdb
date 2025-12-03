"""
Neo4j Graph Database Client
논문 간 인용 관계, 저자-논문 관계를 그래프로 관리
"""
from neo4j import GraphDatabase
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class Neo4jClient:
    """Neo4j 그래프 DB 클라이언트"""
    
    def __init__(self):
        self.driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
        )
        self._create_constraints()
    
    def close(self):
        """연결 종료"""
        self.driver.close()
    
    def _create_constraints(self):
        """고유 제약 조건 생성"""
        with self.driver.session() as session:
            # Paper의 paper_id는 고유해야 함
            session.run("""
                CREATE CONSTRAINT paper_id_unique IF NOT EXISTS
                FOR (p:Paper) REQUIRE p.paper_id IS UNIQUE
            """)
            
            # Author의 name은 고유해야 함
            session.run("""
                CREATE CONSTRAINT author_name_unique IF NOT EXISTS
                FOR (a:Author) REQUIRE a.name IS UNIQUE
            """)
    
    def create_paper(self, paper_id, title, abstract, year, venue="", citations_count=0):
        """논문 노드 생성"""
        with self.driver.session() as session:
            result = session.run("""
                MERGE (p:Paper {paper_id: $paper_id})
                SET p.title = $title,
                    p.abstract = $abstract,
                    p.year = $year,
                    p.venue = $venue,
                    p.citations_count = $citations_count
                RETURN p
            """, paper_id=paper_id, title=title, abstract=abstract, 
               year=year, venue=venue, citations_count=citations_count)
            return result.single()
    
    def create_author(self, author_name):
        """저자 노드 생성"""
        with self.driver.session() as session:
            result = session.run("""
                MERGE (a:Author {name: $name})
                RETURN a
            """, name=author_name)
            return result.single()
    
    def link_author_to_paper(self, author_name, paper_id):
        """저자-논문 관계 생성"""
        with self.driver.session() as session:
            session.run("""
                MATCH (a:Author {name: $author_name})
                MATCH (p:Paper {paper_id: $paper_id})
                MERGE (a)-[:AUTHORED]->(p)
            """, author_name=author_name, paper_id=paper_id)
    
    def create_citation(self, citing_paper_id, cited_paper_id):
        """인용 관계 생성 (citing_paper -> cited_paper)"""
        with self.driver.session() as session:
            session.run("""
                MATCH (citing:Paper {paper_id: $citing_id})
                MATCH (cited:Paper {paper_id: $cited_id})
                MERGE (citing)-[:CITES]->(cited)
            """, citing_id=citing_paper_id, cited_id=cited_paper_id)
    
    def get_paper_with_relations(self, paper_id):
        """논문과 관련된 정보 조회 (저자, 인용 등)"""
        with self.driver.session() as session:
            result = session.run("""
                MATCH (p:Paper {paper_id: $paper_id})
                OPTIONAL MATCH (a:Author)-[:AUTHORED]->(p)
                OPTIONAL MATCH (p)-[:CITES]->(cited:Paper)
                OPTIONAL MATCH (citing:Paper)-[:CITES]->(p)
                RETURN p,
                       collect(DISTINCT a.name) as authors,
                       collect(DISTINCT cited.paper_id) as citations,
                       collect(DISTINCT citing.paper_id) as cited_by
            """, paper_id=paper_id)
            
            record = result.single()
            if not record:
                return None
            
            paper = record['p']
            return {
                'paper_id': paper['paper_id'],
                'title': paper['title'],
                'abstract': paper['abstract'],
                'year': paper['year'],
                'authors': record['authors'],
                'citations': record['citations'],
                'cited_by': record['cited_by']
            }
    
    def find_papers_by_author(self, author_name, limit=10):
        """특정 저자의 논문 찾기"""
        with self.driver.session() as session:
            result = session.run("""
                MATCH (a:Author {name: $author_name})-[:AUTHORED]->(p:Paper)
                RETURN p.paper_id as paper_id, p.title as title, p.year as year
                ORDER BY p.year DESC
                LIMIT $limit
            """, author_name=author_name, limit=limit)
            
            return [dict(record) for record in result]
    
    def find_related_papers_by_citations(self, paper_id, limit=10):
        """인용 관계 기반 연관 논문 찾기
        
        1. 같은 논문을 인용한 논문들 (co-citation)
        2. 이 논문이 인용한 논문들
        3. 이 논문을 인용한 논문들
        """
        with self.driver.session() as session:
            result = session.run("""
                MATCH (p:Paper {paper_id: $paper_id})
                
                // 같은 논문을 인용한 논문들 (co-citation, 가중치 높음)
                OPTIONAL MATCH (p)-[:CITES]->(cited:Paper)<-[:CITES]-(related1:Paper)
                WHERE related1.paper_id <> $paper_id
                
                // 이 논문이 인용한 논문들
                OPTIONAL MATCH (p)-[:CITES]->(related2:Paper)
                
                // 이 논문을 인용한 논문들
                OPTIONAL MATCH (related3:Paper)-[:CITES]->(p)
                
                WITH collect(DISTINCT {
                    paper_id: related1.paper_id, 
                    title: related1.title,
                    year: related1.year,
                    relation_type: 'co-citation',
                    weight: 3.0
                }) + collect(DISTINCT {
                    paper_id: related2.paper_id,
                    title: related2.title,
                    year: related2.year,
                    relation_type: 'cited',
                    weight: 1.5
                }) + collect(DISTINCT {
                    paper_id: related3.paper_id,
                    title: related3.title,
                    year: related3.year,
                    relation_type: 'citing',
                    weight: 2.0
                }) as all_related
                
                UNWIND all_related as related
                WHERE related.paper_id IS NOT NULL
                RETURN related.paper_id as paper_id,
                       related.title as title,
                       related.year as year,
                       related.relation_type as relation_type,
                       related.weight as graph_score
                ORDER BY related.weight DESC
                LIMIT $limit
            """, paper_id=paper_id, limit=limit)
            
            return [dict(record) for record in result]
    
    def find_related_papers_by_author(self, paper_id, limit=10):
        """같은 저자의 다른 논문 찾기"""
        with self.driver.session() as session:
            result = session.run("""
                MATCH (p:Paper {paper_id: $paper_id})<-[:AUTHORED]-(a:Author)
                MATCH (a)-[:AUTHORED]->(related:Paper)
                WHERE related.paper_id <> $paper_id
                RETURN DISTINCT related.paper_id as paper_id,
                       related.title as title,
                       related.year as year,
                       a.name as common_author
                ORDER BY related.year DESC
                LIMIT $limit
            """, paper_id=paper_id, limit=limit)
            
            return [dict(record) for record in result]
    
    def get_graph_stats(self):
        """그래프 통계"""
        with self.driver.session() as session:
            result = session.run("""
                MATCH (p:Paper)
                OPTIONAL MATCH (a:Author)
                OPTIONAL MATCH ()-[c:CITES]->()
                OPTIONAL MATCH ()-[au:AUTHORED]->()
                RETURN count(DISTINCT p) as papers,
                       count(DISTINCT a) as authors,
                       count(DISTINCT c) as citations,
                       count(DISTINCT au) as authorships
            """)
            
            record = result.single()
            return {
                'total_papers': record['papers'],
                'total_authors': record['authors'],
                'total_citations': record['citations'],
                'total_authorships': record['authorships']
            }
    
    def delete_all(self):
        """모든 노드와 관계 삭제 (테스트용)"""
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
