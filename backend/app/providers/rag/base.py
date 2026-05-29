from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class RetrievedChunk:
    """A single chunk returned from the vector store.

    Internal type — never crosses the API boundary, so a dataclass is
    enough. The `source` field carries `<category>/<filename>` to make
    retrieval logs traceable back to the corpus file.
    """

    text: str
    source: str
    score: float
    page: int | None = None


class RAGProvider(ABC):
    """Abstract retrieval-augmented generation provider.

    Ingestion is an offline CLI script (see `ingestion.py`) and is not
    part of this interface. The provider is responsible only for runtime
    retrieval against an already-populated vector store.
    """

    @abstractmethod
    async def retrieve(
        self,
        query: str,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve the top-K most relevant chunks for a free-text query.

        Args:
            query: free-text query, typically built from nutrient gap names
            top_k: number of chunks to return; if None, uses settings.rag_top_k

        Returns:
            List of RetrievedChunk ordered by relevance (highest first).
            May return fewer than top_k if the corpus is sparse on the topic.
        """
        ...
