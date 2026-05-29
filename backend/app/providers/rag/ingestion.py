"""Offline ingestion CLI: load corpus PDFs, chunk, embed, persist to Chroma.

Run from the backend/ directory:
    venv/bin/python -m app.providers.rag.ingestion

Idempotent: wipes the existing Chroma persist directory before rebuilding,
so re-running never produces duplicate chunks.
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings


CORPUS_DIR = Path(__file__).parent / "corpus"
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100


def _collect_pdfs() -> list[Path]:
    return sorted(CORPUS_DIR.rglob("*.pdf"))


def main() -> int:
    if not settings.openai_api_key:
        print("ERROR: OPENAI_API_KEY is not set in backend/.env", file=sys.stderr)
        return 1

    pdf_paths = _collect_pdfs()
    if not pdf_paths:
        print(f"ERROR: no PDFs found under {CORPUS_DIR}", file=sys.stderr)
        return 1

    persist_dir = Path(settings.chroma_persist_dir).resolve()
    if persist_dir.exists():
        print(f"Wiping existing persist directory: {persist_dir}")
        shutil.rmtree(persist_dir)

    print(f"Loading {len(pdf_paths)} PDFs from {CORPUS_DIR}...")
    docs = []
    for path in pdf_paths:
        category = path.parent.name
        loaded = PyPDFLoader(str(path)).load()
        for d in loaded:
            d.metadata["source"] = f"{category}/{path.name}"
            d.metadata["category"] = category
        docs.extend(loaded)
        print(f"  {path.relative_to(CORPUS_DIR)}: {len(loaded)} pages")

    print(f"\nChunking with chunk_size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP}...")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(docs)
    print(f"  -> {len(chunks)} chunks")

    print(f"\nEmbedding with {settings.embedding_model} and persisting to {persist_dir}...")
    embeddings = OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
    )

    started = time.perf_counter()
    Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=str(persist_dir),
    )
    elapsed = time.perf_counter() - started
    print(f"Done in {elapsed:.1f}s. Persisted {len(chunks)} chunks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
