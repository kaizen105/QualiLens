import os

from dagster import (
    AssetSelection,
    Definitions,
    RunConfig,
    ScheduleDefinition,
    define_asset_job,
)

from dagster_pipeline.assets import (
    DatabaseResource,
    EmbedderResource,
    SyntheticBatchConfig,
    complaint_embeddings_index,
    loaded_complaints_ledger,
    retrieval_quality_evaluation,
    synthetic_raw_batch,
    validated_and_quarantined_complaints,
)

all_pipeline_assets = [
    synthetic_raw_batch,
    validated_and_quarantined_complaints,
    loaded_complaints_ledger,
    complaint_embeddings_index,
    retrieval_quality_evaluation,
]

initial_50k_seed_job = define_asset_job(
    name="initial_50k_seed_job",
    selection=AssetSelection.all(),
    config=RunConfig(
        ops={
            "synthetic_raw_batch": SyntheticBatchConfig(
                mode="initial_seed",
                seed=int(os.getenv("SYNTHETIC_SEED", "42")),
                count=50000,
            )
        }
    ),
    description="Deterministic 50,000-record synthetic seed, validation, dedup load, pgvector embedding, and retrieval eval.",
)

nightly_incremental_job = define_asset_job(
    name="nightly_incremental_job",
    selection=AssetSelection.all(),
    config=RunConfig(
        ops={
            "synthetic_raw_batch": SyntheticBatchConfig(
                mode="incremental",
                seed=int(os.getenv("SYNTHETIC_SEED", "42")),
                count=int(os.getenv("INCREMENTAL_BATCH_SIZE", "500")),
            )
        }
    ),
    description="Nightly incremental synthetic complaint generation, loading, and incremental embedding.",
)

embedding_backfill_job = define_asset_job(
    name="embedding_backfill_job",
    selection=AssetSelection.assets(complaint_embeddings_index, retrieval_quality_evaluation),
    description="Incrementally embeds any un-embedded or stale complaint rows and evaluates retrieval.",
)

nightly_incremental_schedule = ScheduleDefinition(
    job=nightly_incremental_job,
    cron_schedule="0 2 * * *",
    name="nightly_incremental_schedule",
)

defs = Definitions(
    assets=all_pipeline_assets,
    jobs=[initial_50k_seed_job, nightly_incremental_job, embedding_backfill_job],
    schedules=[nightly_incremental_schedule],
    resources={
        "db_resource": DatabaseResource(),
        "embedder_resource": EmbedderResource(),
    },
)
