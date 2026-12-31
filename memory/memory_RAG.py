import os
import time
import chromadb
from google.genai import Client

# We store the vector database files locally in a directory named 'chroma_db'
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
os.makedirs(DB_PATH, exist_ok=True)

# Initialize the persistent ChromaDB client
chroma_client = chromadb.PersistentClient(path=DB_PATH)

# --------------------------------------------------------------------
# IMPORTANT — Jan 14, 2026: Google shut down text-embedding-004 and
# embedding-001 entirely (not just deprecated — the endpoint 404s now).
# Replacement: gemini-embedding-001.
#
# Dimension change: text-embedding-004 = 768-dim, gemini-embedding-001
# defaults to 3072-dim. If you had ANY vectors already stored under the
# old model, they are INCOMPATIBLE with new 3072-dim vectors in the same
# ChromaDB collection (query() will error or behave inconsistently).
#
# We use a NEW collection name so old/incompatible data (if any) is
# left untouched rather than silently corrupting queries.
# --------------------------------------------------------------------
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIM = 768  # reduced via output_dimensionality below, for smaller/faster storage

memory_collection = chroma_client.get_or_create_collection(
    name="jarvis_personal_memory_v2",
    metadata={"hnsw:space": "cosine"}
)

_genai_client = None


def _get_client() -> Client:
    """Lazily create a single shared genai Client instead of one per call."""
    global _genai_client
    if _genai_client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is not set.")
        _genai_client = Client(api_key=api_key)
    return _genai_client


def _get_gemini_embedding(text: str, task_type: str = "RETRIEVAL_DOCUMENT") -> list[float]:
    """
    Generates an embedding using gemini-embedding-001.

    task_type differentiates how stored facts ("RETRIEVAL_DOCUMENT") vs.
    incoming queries ("RETRIEVAL_QUERY") are embedded — improves retrieval
    relevance for short-query / longer-document asymmetric search.

    output_dimensionality=768 keeps vectors smaller/faster than the 3072
    default. NOTE: per Google's docs, embeddings with output_dimensionality
    < 3072 are NOT pre-normalized to unit length — we normalize manually
    below so cosine similarity in ChromaDB behaves correctly.
    """
    client = _get_client()
    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text,
        config={
            "task_type": task_type,
            "output_dimensionality": EMBEDDING_DIM,
        },
    )
    vector = response.embeddings[0].values

    # Manual L2 normalization (required for non-3072 output dims)
    norm = sum(v * v for v in vector) ** 0.5
    if norm > 0:
        vector = [v / norm for v in vector]
    return vector


def store_personal_fact(fact_text: str) -> str:
    """
    Embeds a personal fact and inserts it into ChromaDB.
    Example: store_personal_fact("My manager's name is Suresh")
    """
    try:
        vector = _get_gemini_embedding(fact_text, task_type="RETRIEVAL_DOCUMENT")

        timestamp = time.time()
        fact_id = f"fact_{int(timestamp * 1000)}"  # ms precision avoids collisions

        memory_collection.add(
            ids=[fact_id],
            embeddings=[vector],
            documents=[fact_text],
            metadatas=[{"timestamp": timestamp}]
        )
        return f"Fact successfully remembered: '{fact_text}'"
    except Exception as e:
        print(f"[ERROR] RAG Ingestion failed: {e}")
        return f"Failed to save memory: {str(e)}"


def retrieve_personal_context(query: str, limit: int = 3) -> str:
    """
    Queries ChromaDB for semantically similar personal facts.
    Returns a unified context block to feed directly into the LLM prompt.
    """
    try:
        if memory_collection.count() == 0:
            return "No previous memories found relating to this."

        query_vector = _get_gemini_embedding(query, task_type="RETRIEVAL_QUERY")

        results = memory_collection.query(
            query_embeddings=[query_vector],
            n_results=min(limit, memory_collection.count())
        )

        documents = results.get("documents", [[]])[0]
        if not documents:
            return "No previous memories found relating to this."

        context_block = "\n".join([f"- {doc}" for doc in documents])
        return context_block
    except Exception as e:
        print(f"[ERROR] RAG Retrieval failed: {e}")
        return ""