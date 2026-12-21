"""Wiring: configuration in, collaborators out. The one place settings become policies and services.

Both processes build from here, so the API and the worker can never disagree about a limit. This
module may import every layer; nothing below it may import this one.
"""

from datetime import timedelta

from app.application.admission import Admission, AdmissionPolicy, RateLimiter
from app.application.analyses import AnalysisService
from app.application.deletion import DeletionService
from app.application.job_lifecycle import JobPolicy
from app.application.jobs import JobService
from app.application.quota import QuotaPolicy, QuotaService
from app.application.services import ApiServices
from app.application.usage import UsageService
from app.config import Settings
from app.persistence.database import Database
from app.version import ENGINE_VERSION


def build_quota_policies(settings: Settings) -> dict[str, QuotaPolicy]:
    """Configuration to the quota policy the use cases take."""
    return {
        name: QuotaPolicy(
            analyses=tier.analyses,
            window=timedelta(hours=tier.window_hours),
            user_refunds=tier.user_refunds,
        )
        for name, tier in settings.quota_tiers.items()
    }


def build_job_policy(settings: Settings) -> JobPolicy:
    return JobPolicy(
        lease=timedelta(seconds=settings.job_lease_seconds),
        heartbeat=timedelta(seconds=settings.job_heartbeat_seconds),
        max_runtime=timedelta(seconds=settings.job_max_runtime_seconds),
        retry_base=timedelta(seconds=settings.job_retry_base_seconds),
        retry_max=timedelta(seconds=settings.job_retry_max_seconds),
        redelivery_after=timedelta(seconds=settings.redelivery_after_seconds),
    )


def build_admission(settings: Settings, limiter: RateLimiter | None) -> Admission:
    return Admission(
        AdmissionPolicy(
            max_active_runs_per_user=settings.max_active_runs_per_user,
            max_backlog=settings.max_backlog,
            submit_rate_limit=settings.submit_rate_limit_per_minute,
        ),
        limiter,
    )


def run_config(settings: Settings) -> dict[str, object]:
    """Stored on each new run. Development marks runs as rehearsals; production never does."""
    return {"rehearsal": True} if settings.rehearsal_allowed else {}


def build_api_services(
    settings: Settings, database: Database, limiter: RateLimiter | None
) -> ApiServices:
    quota = QuotaService(database, build_quota_policies(settings))
    return ApiServices(
        quota=quota,
        analyses=AnalysisService(
            database,
            quota,
            engine_version=ENGINE_VERSION,
            admission=build_admission(settings, limiter),
            job_max_attempts=settings.job_max_attempts,
            run_config=run_config(settings),
        ),
        jobs=JobService(database),
        usage=UsageService(database, quota),
        deletion=DeletionService(database),
    )
