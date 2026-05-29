from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

from app.config import settings
from app.providers.rag.base import RAGProvider, RetrievedChunk


class ChromaRAGProvider(RAGProvider):
    """Chroma-backed RAG provider for local development.

    Reads from the persist directory written by the offline ingestion CLI.
    Uses MMR (Maximum Marginal Relevance) reranking to diversify results
    and reduce near-duplicate chunks from sibling sources.
    """

    def __init__(self) -> None:
        embeddings = OpenAIEmbeddings(
            model=settings.embedding_model,
            api_key=settings.openai_api_key,
        )
        self._store = Chroma(
            persist_directory=settings.chroma_persist_dir,
            embedding_function=embeddings,
        )

    async def retrieve(
        self,
        query: str,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        k = top_k if top_k is not None else settings.rag_top_k
        docs = await self._store.amax_marginal_relevance_search(
            query=query,
            k=k,
            fetch_k=k * 4,
            lambda_mult=0.5,
        )
        # MMR doesn't expose similarity scores — synthesize from rank
        # position so logs and eval still have a relevance signal.
        return [
            RetrievedChunk(
                text=doc.page_content,
                source=doc.metadata.get("source", "unknown"),
                score=1.0 - (i / k) if k > 0 else 0.0,
                page=doc.metadata.get("page"),
            )
            for i, doc in enumerate(docs)
        ]
