import pytest
from app.engine.rag_engine import (
    HybridRAGRetriever,
    chunk_document,
    generate_embedding,
    EmbeddingUnavailableError,
)


def test_chunking_and_temporal_tenant_isolation():
    ext_chunks_25 = chunk_document(
        document_id="doc_115bac_25",
        text="Section 115BAC\n\nUnder FY 2025-26 New Regime, rebate u/s 87A is available up to Rs 12 lakh.",
        document_title="Finance Act 2025",
        publisher="Ministry of Finance",
        corpus_type="EXTERNAL_KNOWLEDGE",
        financial_year="FY 2025-26",
    )
    ext_chunks_24 = chunk_document(
        document_id="doc_115bac_24",
        text="Section 115BAC\n\nUnder FY 2024-25 New Regime, rebate u/s 87A is available up to Rs 7 lakh.",
        document_title="Finance Act 2024",
        publisher="Ministry of Finance",
        corpus_type="EXTERNAL_KNOWLEDGE",
        financial_year="FY 2024-25",
    )
    personal_u1 = chunk_document(
        document_id="doc_u1",
        text="Salary slip for User 1: Gross Rs 1,25,000.",
        document_title="User 1 Salary Slip",
        publisher="User Upload",
        corpus_type="PERSONAL_DOCUMENT",
        user_id="user-1",
    )

    retriever = HybridRAGRetriever(ext_chunks_25 + ext_chunks_24 + personal_u1)

    # Temporal filtering: only FY 2025-26
    res = retriever.retrieve("115BAC rebate 87A", financial_year="FY 2025-26", corpus_type="EXTERNAL_KNOWLEDGE")
    assert len(res) == 1
    assert res[0].financial_year == "FY 2025-26"
    assert res[0].publisher == "Ministry of Finance"

    # Tenant isolation: user-2 cannot see user-1 personal doc
    res_u2 = retriever.retrieve("Salary slip", corpus_type="PERSONAL_DOCUMENT", user_id="user-2")
    assert len(res_u2) == 0


@pytest.mark.asyncio
async def test_embedding_raises_when_unconfigured():
    with pytest.raises(EmbeddingUnavailableError):
        await generate_embedding("test query")
