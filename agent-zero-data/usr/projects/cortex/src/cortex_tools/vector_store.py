from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
import os
import json
import requests

def get_client():
    api_key = os.getenv("QDRANT_API_KEY", "qdrant_cortex_key_2025")
    return QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
        api_key=api_key if api_key else None,
        https=False,
    )

def _embed_text(text):
    """Generate embedding via sentence-transformers local model or fallback API."""
    local_model = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(local_model)
        return model.encode(text).tolist()
    except ImportError:
        pass
    except Exception:
        pass
    # Fallback: use OpenRouter embedding if available
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    if api_key:
        r = requests.post(
            "https://openrouter.ai/api/v1/embeddings",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": local_model, "input": text},
            timeout=30,
        )
        if r.status_code == 200:
            return r.json()["data"][0]["embedding"]
    raise RuntimeError("No embedding model available. Install sentence-transformers or set OPENROUTER_API_KEY.")

def search(query_text, collection="transcriptions", limit=5, filter_dict=None):
    """Semantic search in Qdrant vector store using actual embeddings."""
    client = get_client()
    vector = _embed_text(query_text)
    query_filter = None
    if filter_dict:
        conditions = [FieldCondition(key=k, match=MatchValue(value=v)) for k, v in filter_dict.items()]
        query_filter = Filter(must=conditions)
    results = client.query_points(collection, query=vector, limit=limit, query_filter=query_filter, with_payload=True)
    points = results.points if hasattr(results, 'points') else results
    return json.dumps([{"id": p.id, "score": p.score, "payload": p.payload} for p in points], indent=2, default=str)

def upsert_points(points, collection="transcriptions"):
    """Insert or update points with vectors in Qdrant.
    
    Args:
        points: list of dicts with keys: id, vector, payload
                OR list of raw text strings (will be embedded automatically)
        collection: target collection name
    """
    client = get_client()
    formatted = []
    for i, pt in enumerate(points):
        if isinstance(pt, str):
            vector = _embed_text(pt)
            formatted.append(PointStruct(id=i, vector=vector, payload={"text": pt}))
        elif isinstance(pt, dict):
            payload = pt.get("payload", {}).copy()
            if "vector" not in pt and "text" in pt:
                pt["vector"] = _embed_text(pt["text"])
                payload["text"] = pt["text"]
            formatted.append(PointStruct(id=pt["id"], vector=pt["vector"], payload=payload))
    client.upsert(collection, formatted)
    return json.dumps({"status": "upserted", "count": len(formatted), "collection": collection})

def create_collection(name="transcriptions", size=384):
    """Create a new Qdrant collection."""
    client = get_client()
    client.create_collection(
        collection_name=name,
        vectors_config=VectorParams(size=size, distance=Distance.COSINE),
    )
    return json.dumps({"status": "created", "collection": name})

def list_collections():
    """List all Qdrant collections."""
    client = get_client()
    collections = client.get_collections().collections
    return json.dumps([{"name": c.name, "vectors_count": c.vectors_count} for c in collections], indent=2)

def delete_collection(name):
    """Delete a Qdrant collection."""
    client = get_client()
    client.delete_collection(collection_name=name)
    return json.dumps({"status": "deleted", "collection": name})

def get_collection_info(name):
    """Get detailed info about a collection."""
    client = get_client()
    info = client.get_collection(collection_name=name)
    return json.dumps({
        "name": name,
        "vectors_count": info.vectors_count,
        "indexed_vectors_count": info.indexed_vectors_count,
        "points_count": info.points_count,
        "segments_count": info.segments_count,
        "config": str(info.config) if info.config else None,
    }, indent=2, default=str)

def delete_points(ids, collection="transcriptions"):
    """Delete specific points by ID."""
    client = get_client()
    client.delete(collection, points_selector=ids)
    return json.dumps({"status": "deleted", "ids": ids})

if __name__ == "__main__":
    print(list_collections())
