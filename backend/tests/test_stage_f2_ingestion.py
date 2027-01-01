import json
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles


@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"

from app.database import Base
from app.models import economic  # noqa: F401
from app.ingestion.base import RawFetchResult
from app.ingestion.adapters.mospi import MoSPIAdapter
from app.ingestion.adapters.rbi import RBIAdapter
from app.ingestion.adapters.worldbank import WorldBankAdapter
from app.ingestion.pipeline import EconomicIngestionPipeline


@pytest_asyncio.fixture
async def async_db():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_mospi_ingestion_and_deduplication(async_db: AsyncSession):
    sample_payload = json.dumps({
        "data": [
            {
                "type": "inflation",
                "category": "GENERAL",
                "inflation_rate": 4.85,
                "index_value": 189.2,
                "period": "2026-08",
                "sector": "COMBINED",
                "geography": "IN",
                "published_at": "2026-09-12T12:00:00Z",
            },
            {
                "type": "gdp",
                "metric": "GDP_GROWTH_YOY",
                "value": 6.8,
                "unit": "PERCENTAGE_YOY",
                "period": "2026-Q2",
                "geography": "IN",
                "published_at": "2026-08-31T12:00:00Z",
            },
        ]
    })

    class MockMoSPIAdapter(MoSPIAdapter):
        async def fetch(self, **kwargs):
            return [RawFetchResult(
                source_name=self.source_name,
                original_url="https://www.mospi.gov.in/api/cpi/latest",
                content_type="application/json",
                raw_payload=sample_payload,
            )]

    pipeline = EconomicIngestionPipeline(async_db)
    adapter = MockMoSPIAdapter()

    report1 = await pipeline.run(adapter, trigger_type="MANUAL")
    assert report1.status == "COMPLETED"
    assert report1.records_fetched == 1
    assert report1.records_inserted == 2
    assert report1.records_quarantined == 0

    # Re-run same payload -> should deduplicate
    report2 = await pipeline.run(adapter, trigger_type="SCHEDULED")
    assert report2.status == "COMPLETED"
    assert report2.records_inserted == 0
    assert report2.records_skipped_duplicate == 2


@pytest.mark.asyncio
async def test_validation_quarantines_bad_data(async_db: AsyncSession):
    bad_payload = json.dumps({
        "rates": [
            {
                "rate_type": "REPO",
                "rate": "NOT_A_NUMBER",
                "effective_from": "2026-08-01T00:00:00Z",
            }
        ]
    })

    class MockBadRBIAdapter(RBIAdapter):
        async def fetch(self, **kwargs):
            return [RawFetchResult(
                source_name=self.source_name,
                original_url="https://www.rbi.org.in/api/policy-rates",
                content_type="application/json",
                raw_payload=bad_payload,
            )]

    pipeline = EconomicIngestionPipeline(async_db)
    report = await pipeline.run(MockBadRBIAdapter())
    assert report.status == "PARTIAL"
    assert report.records_quarantined == 1
    assert report.records_inserted == 0


@pytest.mark.asyncio
async def test_worldbank_adapter_normalization(async_db: AsyncSession):
    wb_payload = json.dumps([
        {"page": 1, "pages": 1},
        [
            {
                "indicator": {"id": "FP.CPI.TOTL.ZG"},
                "countryiso3code": "IND",
                "date": "2025",
                "value": 4.95,
            }
        ],
    ])

    class MockWBAdapter(WorldBankAdapter):
        async def fetch(self, **kwargs):
            return [RawFetchResult(
                source_name=self.source_name,
                original_url="https://api.worldbank.org/v2/country/IND/indicator/FP.CPI.TOTL.ZG?format=json",
                content_type="application/json",
                raw_payload=wb_payload,
            )]

    pipeline = EconomicIngestionPipeline(async_db)
    report = await pipeline.run(MockWBAdapter())
    assert report.status == "COMPLETED"
    assert report.records_inserted == 1
