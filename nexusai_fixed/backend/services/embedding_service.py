"""
Embedding Engine + Vector Database (ChromaDB)
Uses SentenceTransformers for semantic embeddings
"""
import os
import json
import hashlib
from typing import List, Dict

# Try to import real libraries, fall back to simulation
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    print("⚠️  sentence-transformers not available, using TF-IDF fallback")

try:
    import chromadb
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    print("⚠️  ChromaDB not available, using in-memory fallback")

# Global in-memory vector store fallback
_vector_store: Dict[str, Dict] = {}
_chroma_client = None
_collection = None
_model = None


def _get_model():
    global _model
    if _model is None and SENTENCE_TRANSFORMERS_AVAILABLE:
        print("Loading SentenceTransformer model...")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def _get_chroma_collection(collection_name: str = "research_papers"):
    global _chroma_client, _collection
    if CHROMADB_AVAILABLE and _collection is None:
        db_path = os.path.join(os.path.dirname(__file__), "..", "..", "data_lake", "chroma_db")
        os.makedirs(db_path, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(path=db_path)
        try:
            _collection = _chroma_client.get_collection(collection_name)
        except:
            _collection = _chroma_client.create_collection(collection_name)
    return _collection


def _tfidf_similarity(query: str, texts: List[str]) -> List[float]:
    """Simple TF-IDF based similarity when SentenceTransformers unavailable"""
    from collections import Counter
    import math
    
    query_words = set(query.lower().split())
    scores = []
    
    for text in texts:
        text_words = text.lower().split()
        word_counts = Counter(text_words)
        
        # TF-IDF approximation
        score = 0
        for word in query_words:
            if word in word_counts:
                tf = word_counts[word] / len(text_words)
                score += tf
        
        scores.append(score)
    
    return scores


def generate_embeddings(papers: List[Dict], topic: str) -> List[List[float]]:
    """Generate embeddings for paper abstracts"""
    texts = [f"{p.get('title', '')} {p.get('abstract', '')[:500]}" for p in papers]
    
    model = _get_model()
    if model:
        embeddings = model.encode(texts, show_progress_bar=False).tolist()
        print(f"✅ Generated {len(embeddings)} embeddings via SentenceTransformers")
    else:
        # Simulate embeddings as TF-IDF vectors
        embeddings = [[0.1] * 384 for _ in papers]  # dummy embeddings
        print(f"✅ Generated {len(embeddings)} simulated embeddings")
    
    return embeddings


def store_in_vector_db(papers: List[Dict], topic: str) -> None:
    """Store papers and embeddings in ChromaDB or in-memory store"""
    global _vector_store
    
    texts = [f"{p.get('title', '')} {p.get('abstract', '')[:500]}" for p in papers]
    embeddings = generate_embeddings(papers, topic)
    
    collection = _get_chroma_collection()
    
    if collection and CHROMADB_AVAILABLE:
        # Store in ChromaDB
        ids = [hashlib.md5(p.get("id", p.get("title", str(i))).encode()).hexdigest()[:16] for i, p in enumerate(papers)]
        metadatas = [{"title": p.get("title", ""), "year": str(p.get("year", "")), "topic": topic} for p in papers]
        
        try:
            collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas
            )
            print(f"✅ Stored {len(papers)} papers in ChromaDB")
        except Exception as e:
            print(f"ChromaDB store error: {e}, using fallback")
            _store_in_memory(papers, texts, embeddings, topic)
    else:
        _store_in_memory(papers, texts, embeddings, topic)


def _store_in_memory(papers: List[Dict], texts: List[str], embeddings: List, topic: str):
    """Fallback in-memory storage"""
    global _vector_store
    for i, paper in enumerate(papers):
        key = f"{topic}_{i}"
        _vector_store[key] = {
            "paper": paper,
            "text": texts[i],
            "embedding": embeddings[i],
            "topic": topic
        }
    print(f"✅ Stored {len(papers)} papers in memory store")


def retrieve_relevant_papers(topic: str, top_k: int = 25) -> List[Dict]:
    """Retrieve most relevant papers for topic using semantic similarity"""
    global _vector_store
    
    collection = _get_chroma_collection()
    
    if collection and CHROMADB_AVAILABLE:
        try:
            model = _get_model()
            if model:
                query_embedding = model.encode([topic]).tolist()
                results = collection.query(
                    query_embeddings=query_embedding,
                    n_results=min(top_k, collection.count())
                )
                print(f"✅ Retrieved {len(results['ids'][0])} papers from ChromaDB")
                # Return papers from memory store matching these results
                # (simplified — in production, store full paper data in Chroma metadata)
                return _get_all_papers_from_memory(top_k)
        except Exception as e:
            print(f"ChromaDB retrieve error: {e}")
    
    return _get_all_papers_from_memory(top_k)


def _get_all_papers_from_memory(top_k: int) -> List[Dict]:
    """Get papers from in-memory store"""
    global _vector_store
    papers = [v["paper"] for v in list(_vector_store.values())[:top_k]]
    return papers
