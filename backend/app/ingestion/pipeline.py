from datetime import datetime, timezone
from typing import Any, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.base import (
    BaseSourceAdapter,
    IngestionReport,
    NormalizedObservation,
    ObservationTarget,
)
from app.ingestion.validators import validate_observation
from app.models.economic import (
    EconomicObservation,
    ExternalSource,
    GDPObservation,
    InflationObservation,
    IngestionRun,
    InterestRateObservation,
    RawSourceRecord,
)


class EconomicIngestionPipeline:
    """
    Orchestrates: Fetch -> Raw preservation -> Parse -> Normalize -> Validate
    -> Deduplicate -> Revision detection -> Persist -> Ingestion audit log.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_or_create_source(self, adapter: BaseSourceAdapter) -> ExternalSource:
        stmt = select(ExternalSource).where(ExternalSource.name == adapter.source_name)
        res = await self.db.execute(stmt)
        source = res.scalar_one_or_none()
        if source is None:
            source = ExternalSource(
                name=adapter.source_name,
                organization=adapter.organization,
                source_type=adapter.source_type,
                url=adapter.base_url,
                country=adapter.country,
                reliability_tier=adapter.reliability_tier,
            )
            self.db.add(source)
            await self.db.flush()
        return source

    async def run(
        self,
        adapter: BaseSourceAdapter,
        trigger_type: str = "MANUAL",
        **fetch_kwargs: Any,
    ) -> IngestionReport:
        report = IngestionReport(
            adapter_name=adapter.adapter_name,
            trigger_type=trigger_type,
            status="RUNNING",
        )
        source = await self._get_or_create_source(adapter)
        run_row = IngestionRun(
            source_id=source.id,
            adapter_name=adapter.adapter_name,
            trigger_type=trigger_type,
            status="RUNNING",
        )
        self.db.add(run_row)
        await self.db.flush()

        try:
            raw_results = await adapter.fetch(**fetch_kwargs)
            report.records_fetched = len(raw_results)

            for raw in raw_results:
                raw_row = RawSourceRecord(
                    ingestion_run_id=run_row.id,
                    source_id=source.id,
                    original_url=raw.original_url,
                    source_document_id=raw.source_document_id,
                    content_hash=raw.content_hash,
                    content_type=raw.content_type,
                    raw_payload=raw.raw_payload,
                    published_at=raw.published_at,
                    retrieved_at=raw.retrieved_at,
                    parsing_status="PENDING",
                    ingestion_status="PENDING",
                )
                self.db.add(raw_row)
                await self.db.flush()

                try:
                    normalized_list = adapter.parse_and_normalize(raw)
                    raw_row.parsing_status = "PARSED"
                except Exception as parse_exc:
                    raw_row.parsing_status = "FAILED"
                    raw_row.ingestion_status = "QUARANTINED"
                    raw_row.validation_errors = [f"Parse error: {str(parse_exc)}"]
                    report.records_quarantined += 1
                    report.errors.append(str(parse_exc))
                    continue

                for obs in normalized_list:
                    validation = validate_observation(obs)
                    if not validation.is_valid:
                        report.records_quarantined += 1
                        report.errors.extend(validation.errors)
                        raw_row.ingestion_status = "QUARANTINED"
                        raw_row.validation_errors = validation.errors
                        continue

                    outcome = await self._persist_observation(source, obs)
                    if outcome == "INSERTED":
                        report.records_inserted += 1
                    elif outcome == "UPDATED":
                        report.records_updated += 1
                    elif outcome == "DUPLICATE":
                        report.records_skipped_duplicate += 1

                if raw_row.ingestion_status == "PENDING":
                    raw_row.ingestion_status = "PERSISTED"

            report.status = "PARTIAL" if report.records_quarantined > 0 else "COMPLETED"
        except Exception as exc:
            report.status = "FAILED"
            report.errors.append(str(exc))

        report.completed_at = datetime.now(timezone.utc)
        run_row.status = report.status
        run_row.records_fetched = report.records_fetched
        run_row.records_inserted = report.records_inserted
        run_row.records_updated = report.records_updated
        run_row.records_skipped_duplicate = report.records_skipped_duplicate
        run_row.records_quarantined = report.records_quarantined
        run_row.error_summary = "; ".join(report.errors) if report.errors else None
        run_row.completed_at = report.completed_at
        await self.db.commit()
        return report

    async def _persist_observation(self, source: ExternalSource, obs: NormalizedObservation) -> str:
        d = obs.data
        if obs.target == ObservationTarget.INFLATION:
            stmt = select(InflationObservation).where(
                InflationObservation.source_id == source.id,
                InflationObservation.category == d["category"],
                InflationObservation.geography == d["geography"],
                InflationObservation.sector == d["sector"],
                InflationObservation.period == d["period"],
            )
            existing = (await self.db.execute(stmt)).scalar_one_or_none()
            if existing:
                if existing.inflation_rate == d.get("inflation_rate") and existing.index_value == d.get("index_value"):
                    return "DUPLICATE"
                existing.inflation_rate = d.get("inflation_rate")
                existing.index_value = d.get("index_value")
                existing.is_provisional = d.get("is_provisional", False)
                return "UPDATED"
            self.db.add(InflationObservation(source_id=source.id, source_reference=obs.source_reference, **d))
            return "INSERTED"

        if obs.target == ObservationTarget.GDP:
            stmt = select(GDPObservation).where(
                GDPObservation.source_id == source.id,
                GDPObservation.metric == d["metric"],
                GDPObservation.geography == d["geography"],
                GDPObservation.period == d["period"],
                GDPObservation.revision_number == d.get("revision_number", 0),
            )
            existing = (await self.db.execute(stmt)).scalar_one_or_none()
            if existing:
                return "DUPLICATE"
            self.db.add(GDPObservation(source_id=source.id, source_reference=obs.source_reference, **d))
            return "INSERTED"

        if obs.target == ObservationTarget.INTEREST_RATE:
            stmt = select(InterestRateObservation).where(
                InterestRateObservation.source_id == source.id,
                InterestRateObservation.rate_type == d["rate_type"],
                InterestRateObservation.effective_from == d["effective_from"],
            )
            existing = (await self.db.execute(stmt)).scalar_one_or_none()
            if existing:
                if existing.rate == d["rate"]:
                    return "DUPLICATE"
                existing.rate = d["rate"]
                return "UPDATED"
            self.db.add(InterestRateObservation(source_id=source.id, source_reference=obs.source_reference, **d))
            return "INSERTED"

        # Default: EconomicObservation
        stmt = select(EconomicObservation).where(
            EconomicObservation.source_id == source.id,
            EconomicObservation.indicator == d["indicator"],
            EconomicObservation.geography == d["geography"],
            EconomicObservation.observation_period == d["observation_period"],
        )
        existing = (await self.db.execute(stmt)).scalar_one_or_none()
        if existing:
            if existing.value == d["value"]:
                return "DUPLICATE"
            existing.value = d["value"]
            existing.revision_number = existing.revision_number + 1
            return "UPDATED"
        self.db.add(EconomicObservation(source_id=source.id, source_reference=obs.source_reference, **d))
        return "INSERTED"
