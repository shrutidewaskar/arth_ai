from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
import httpx

from app.config import settings


class EmbeddingUnavailableError(Exception):
    """Raised when no real embedding provider is configured or reachable."""


@dataclass
class DocumentChunkRecord:
    chunk_id: str
    document_id: str
    corpus_type: str  # EXTERNAL_KNOWLEDGE | PERSONAL_DOCUMENT
    content: str
    content_hash: str
    document_title: str
    publisher: str
    original_url: Optional[str] = None
    publication_date: Optional[str] = None
    financial_year: Optional[str] = None
    section: Optional[str] = None
    page_number: Optional[int] = None
    status: str = "ACTIVE"
    user_id: Optional[str] = None  # Required when corpus_type == PERSONAL_DOCUMENT
    embedding: Optional[List[float]] = None
    embedding_model: Optional[str] = None
    embedding_version: Optional[str] = None


@dataclass
class RetrievedCitation:
    chunk_id: str
    document_title: str
    publisher: str
    original_url: Optional[str]
    publication_date: Optional[str]
    section: Optional[str]
    page_number: Optional[int]
    passage: str
    score: float
    financial_year: Optional[str] = None


def chunk_document(
    document_id: str,
    text: str,
    document_title: str,
    publisher: str,
    corpus_type: str = "EXTERNAL_KNOWLEDGE",
    original_url: Optional[str] = None,
    publication_date: Optional[str] = None,
    financial_year: Optional[str] = None,
    user_id: Optional[str] = None,
    max_chars: int = 800,
) -> List[DocumentChunkRecord]:
    """
    Document-aware chunker preserving paragraph boundaries and section headings.
    """
    if corpus_type == "PERSONAL_DOCUMENT" and not user_id:
        raise ValueError("PERSONAL_DOCUMENT chunks must be tenant-scoped with user_id.")

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: List[DocumentChunkRecord] = []
    current_section: Optional[str] = None
    buffer = ""
    idx = 0

    for para in paragraphs:
        if para.startswith("#") or re.match(r"^(Section|Rule|Article)\s+\d+", para, re.IGNORECASE):
            current_section = para[:120]

        if len(buffer) + len(para) + 2 > max_chars and buffer:
            c_hash = hashlib.sha256(buffer.encode("utf-8")).hexdigest()
            chunks.append(
                DocumentChunkRecord(
                    chunk_id=f"{document_id}::chunk_{idx}",
                    document_id=document_id,
                    corpus_type=corpus_type,
                    content=buffer,
                    content_hash=c_hash,
                    document_title=document_title,
                    publisher=publisher,
                    original_url=original_url,
                    publication_date=publication_date,
                    financial_year=financial_year,
                    section=current_section,
                    user_id=user_id,
                )
            )
            idx += 1
            buffer = para
        else:
            buffer = f"{buffer}\n\n{para}".strip() if buffer else para

    if buffer:
        c_hash = hashlib.sha256(buffer.encode("utf-8")).hexdigest()
        chunks.append(
            DocumentChunkRecord(
                chunk_id=f"{document_id}::chunk_{idx}",
                document_id=document_id,
                corpus_type=corpus_type,
                content=buffer,
                content_hash=c_hash,
                document_title=document_title,
                publisher=publisher,
                original_url=original_url,
                publication_date=publication_date,
                financial_year=financial_year,
                section=current_section,
                user_id=user_id,
            )
        )
    return chunks


async def generate_embedding(text: str) -> List[float]:
    """
    Generates an embedding using configured Gemini or OpenAI embedding API.
    Never falls back to random vectors.
    """
    if settings.GEMINI_API_KEY and not settings.GEMINI_API_KEY.startswith("sk-dummy"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent?key={settings.GEMINI_API_KEY}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json={"content": {"parts": [{"text": text}]}})
            resp.raise_for_status()
            return resp.json()["embedding"]["values"]

    if settings.OPENAI_API_KEY and not settings.OPENAI_API_KEY.startswith("sk-dummy"):
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={"model": "text-embedding-3-small", "input": text},
            )
            resp.raise_for_status()
            return resp.json()["data"][0]["embedding"]

    raise EmbeddingUnavailableError("No valid GEMINI_API_KEY or OPENAI_API_KEY configured for embeddings.")


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _lexical_score(query: str, content: str) -> float:
    q_tokens = set(re.findall(r"[a-zA-Z0-9]+", query.lower()))
    if not q_tokens:
        return 0.0
    c_tokens = set(re.findall(r"[a-zA-Z0-9]+", content.lower()))
    matches = len(q_tokens & c_tokens)
    return matches / len(q_tokens)


class HybridRAGRetriever:
    """
    Hybrid (Semantic + Lexical) + Temporal + Tenant-Isolated RAG Retriever.
    """

    def __init__(self, chunks: Optional[List[DocumentChunkRecord]] = None):
        self.chunks: List[DocumentChunkRecord] = chunks or []

    def add_chunks(self, chunks: List[DocumentChunkRecord]) -> None:
        self.chunks.extend(chunks)

    def retrieve(
        self,
        query: str,
        query_embedding: Optional[List[float]] = None,
        financial_year: Optional[str] = None,
        corpus_type: str = "EXTERNAL_KNOWLEDGE",
        user_id: Optional[str] = None,
        top_k: int = 5,
        min_score: float = 0.15,
    ) -> List[RetrievedCitation]:
        if corpus_type == "PERSONAL_DOCUMENT" and not user_id:
            raise ValueError("user_id is required when retrieving PERSONAL_DOCUMENT chunks.")

        scored: List[RetrievedCitation] = []
        for chunk in self.chunks:
            if chunk.corpus_type != corpus_type:
                continue
            if corpus_type == "PERSONAL_DOCUMENT" and chunk.user_id != user_id:
                continue
            if chunk.status != "ACTIVE":
                continue
            if financial_year and chunk.financial_year and chunk.financial_year != financial_year:
                continue

            lex = _lexical_score(query, chunk.content)
            sem = _cosine_similarity(query_embedding, chunk.embedding) if (query_embedding and chunk.embedding) else 0.0
            combined = (0.65 * sem + 0.35 * lex) if (query_embedding and chunk.embedding) else lex

            if combined >= min_score:
                scored.append(
                    RetrievedCitation(
                        chunk_id=chunk.chunk_id,
                        document_title=chunk.document_title,
                        publisher=chunk.publisher,
                        original_url=chunk.original_url,
                        publication_date=chunk.publication_date,
                        section=chunk.section,
                        page_number=chunk.page_number,
                        passage=chunk.content,
                        score=round(combined, 4),
                        financial_year=chunk.financial_year,
                    )
                )

        scored.sort(key=lambda x: x.score, reverse=True)
        return scored[:top_k]
