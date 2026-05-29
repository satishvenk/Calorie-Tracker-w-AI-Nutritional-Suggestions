"""RAG provider package — config-selected Chroma impl today, future
home for a Pinecone swap."""
from app.config import settings
from app.providers.rag.base import RAGProvider, RetrievedChunk
from app.providers.rag.chroma import ChromaRAGProvider


def get_rag_provider() -> RAGProvider:
    """Return the configured RAG provider based on VECTOR_DB_PROVIDER."""
    if settings.vector_db_provider == "chroma":
        return ChromaRAGProvider()
    raise ValueError(
        f"Unsupported vector_db_provider={settings.vector_db_provider!r}. "
        "Set VECTOR_DB_PROVIDER=chroma or add a new provider implementation."
    )


__all__ = ["RAGProvider", "RetrievedChunk", "ChromaRAGProvider", "get_rag_provider"]
