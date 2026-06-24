import sqlite3
import os
import requests
import chromadb
from chromadb import EmbeddingFunction, Documents, Embeddings
from utils.logger import logger
from config.settings import Config

class LMStudioEmbeddingFunction(EmbeddingFunction):
    def __init__(self, base_url=None, model_name=None):
        base_url = base_url or Config.EMBEDDING_API_URL
        self.api_url = f"{base_url.rstrip('/')}/embeddings"
        self.model_name = model_name or Config.EMBEDDING_MODEL_NAME
        logger.info(f"Initializing LM Studio Embedding: {self.model_name} at {self.api_url}")

    def __call__(self, input: Documents) -> Embeddings:
        # ChromaDB passes a list of strings (Documents)
        embeddings = []
        # LM Studio might handle batching, but let's be safe and do it one by one or in small batches if needed.
        # Usually /v1/embeddings supports a list of strings for "input".
        
        try:
            payload = {
                "input": input,
                "model": self.model_name
            }
            response = requests.post(self.api_url, json=payload, headers={"Content-Type": "application/json"})
            
            if response.status_code == 200:
                data = response.json()
                # Ensure the order is preserved. The API usually returns a list of objects with 'index'.
                # Sort by index just in case.
                sorted_data = sorted(data['data'], key=lambda x: x['index'])
                embeddings = [item['embedding'] for item in sorted_data]
                return embeddings
            else:
                logger.error(f"LM Studio API Error: {response.status_code} - {response.text}")
                raise Exception(f"LM Studio API returned {response.status_code}")

        except Exception as e:
            logger.error(f"Failed to generate embeddings via LM Studio: {e}")
            raise

class Database:
    def __init__(self, db_path=None, vector_db_path=None):
        self.db_path = db_path or Config.DB_PATH
        self.vector_db_path = vector_db_path or Config.VECTOR_DB_PATH
        self._init_db()
        self._init_vector_db()

    def _init_vector_db(self):
        try:
            # Ensure directory exists
            os.makedirs(self.vector_db_path, exist_ok=True)
            
            self.chroma_client = chromadb.PersistentClient(path=self.vector_db_path)
            
            # Use LM Studio Embedding Function
            self.embedding_fn = LMStudioEmbeddingFunction()
            
            self.collection = self.chroma_client.get_or_create_collection(
                name="papers_collection",
                embedding_function=self.embedding_fn
            )
            logger.info("Vector Database initialized successfully with LM Studio Model.")
        except Exception as e:
            logger.error(f"Vector Database initialization failed: {e}")
            # Fallback to default if custom model fails
            try:
                from chromadb.utils import embedding_functions
                logger.warning("Falling back to default all-MiniLM-L6-v2 model...")
                self.embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
                    model_name="all-MiniLM-L6-v2"
                )
                self.collection = self.chroma_client.get_or_create_collection(
                    name="papers_collection",
                    embedding_function=self.embedding_fn
                )
            except Exception as e2:
                logger.error(f"Fallback initialization also failed: {e2}")

    def _init_db(self):
        try:
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create papers table
            # url is unique to prevent duplicates
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS papers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    url TEXT UNIQUE,
                    source TEXT,
                    authors TEXT,
                    publish_date TEXT,
                    topic TEXT,
                    summary TEXT,
                    abstract TEXT,
                    keywords TEXT,
                    report_date TEXT,
                    verification_status TEXT DEFAULT 'verified',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"Database initialization failed: {e}")

    def paper_exists(self, url):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM papers WHERE url = ?", (url,))
            exists = cursor.fetchone() is not None
            conn.close()
            return exists
        except Exception as e:
            logger.error(f"Check paper existence failed: {e}")
            return False

    def add_paper(self, paper, topic, summary=None, report_date=None):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Handle keywords: if list, join with comma; if str, keep as is
            keywords = paper.get('keywords', '')
            if isinstance(keywords, list):
                keywords = ", ".join(keywords)
                
            cursor.execute('''
                INSERT OR IGNORE INTO papers (title, url, source, authors, publish_date, topic, summary, abstract, keywords, report_date, verification_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                paper.get('title'),
                paper.get('url'),
                paper.get('source'),
                paper.get('authors'),
                paper.get('date'),
                topic,
                summary,
                paper.get('abstract'),
                keywords,
                report_date,
                paper.get('verification_status', 'verified')
            ))
            conn.commit()
            conn.close()
            logger.info(f"Added paper to DB: {paper.get('title')[:30]}...")
        except Exception as e:
            logger.error(f"Failed to add paper to DB: {e}")

    def store_embeddings(self, papers, topic=None):
        """
        Store paper embeddings into Vector DB (ChromaDB).
        """
        if not papers:
            return
        
        try:
            ids = []
            documents = []
            metadatas = []

            for p in papers:
                # Use URL as unique ID, ensure it's a string
                paper_id = str(p.get('url', ''))
                if not paper_id:
                    continue
                
                # Combine Title and Abstract for embedding
                text_content = f"{p.get('title', '')}. {p.get('abstract', '')}"
                
                ids.append(paper_id)
                documents.append(text_content)
                metadata = {
                    "title": p.get('title', 'Unknown'),
                    "source": p.get('source', 'Unknown'),
                    "date": p.get('date', 'Unknown'),
                    "url": paper_id
                }
                if topic:
                    metadata["topic"] = topic
                metadatas.append(metadata)

            if ids:
                self.collection.add(
                    ids=ids,
                    documents=documents,
                    metadatas=metadatas
                )
                logger.info(f"Stored {len(ids)} paper embeddings to Vector DB.")
        except Exception as e:
            logger.error(f"Failed to store embeddings: {e}")

    def query_similar_papers(self, query_text, n_results=3, where=None):
        """
        Query similar papers from Vector DB.
        """
        try:
            results = self.collection.query(
                query_texts=[query_text],
                n_results=n_results,
                where=where
            )
            
            similar_papers = []
            if results['ids']:
                # results is a dict of lists of lists (batch query support)
                # We only queried one text, so take the first list
                ids = results['ids'][0]
                docs = results['documents'][0]
                metas = results['metadatas'][0]
                dists = results['distances'][0] if results['distances'] else [0]*len(ids)

                for i in range(len(ids)):
                    similar_papers.append({
                        "id": ids[i],
                        "text": docs[i],
                        "metadata": metas[i],
                        "distance": dists[i]
                    })
            return similar_papers
        except Exception as e:
            logger.error(f"Failed to query similar papers: {e}")
            return []
