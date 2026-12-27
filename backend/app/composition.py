"""Wiring: configuration in, collaborators out. The one place settings become policies and services.

Both processes build from here, so the API and the worker can never disagree about a limit. This
module may import every layer; nothing below it may import this one.
"""

from datetime import timedelta

from app.analysis.snippets import SnippetLimits
from app.application.acquisition import AcquisitionHandler, AcquisitionLimits, Engine
from app.application.admission import Admission, AdmissionPolicy, RateLimiter
from app.application.analyses import AnalysisService
from app.application.connections import ConnectionService
from app.application.deletion import DeletionService
from app.application.graph_maintenance import SweepPolicy
from app.application.graph_projection import GraphProjectionHandler
from app.application.graph_queries import GraphService
from app.application.graph_store import GraphStore
from app.application.job_lifecycle import JobPolicy
from app.application.jobs import JobService
from app.application.parsing import AnalysisLimits
from app.application.quota import QuotaPolicy, QuotaService
from app.application.results import ResultService
from app.application.services import ApiServices
from app.application.usage import UsageService
from app.config import Settings
from app.config.process_env import inherited_process_environment
from app.integrations.git_client import GitClient
from app.integrations.github_client import GitHubClient
from app.integrations.neo4j_graph import Neo4jGraphStore
from app.integrations.parser_process import ParserProcess
from app.integrations.workspace import WorkspaceCleaner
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


def build_admission(
    settings: Settings, limiter: RateLimiter | None, *, cooldown: bool = True
) -> Admission:
    return Admission(
        AdmissionPolicy(
            max_active_runs_per_user=settings.max_active_runs_per_user,
            max_backlog=settings.max_backlog,
            submit_rate_limit=settings.submit_rate_limit_per_minute,
            failure_limit=settings.failure_cooldown_limit if cooldown else None,
            failure_window=timedelta(seconds=settings.failure_cooldown_seconds),
        ),
        limiter,
    )


def build_github(settings: Settings) -> GitHubClient | None:
    client_id, key = settings.github_app_client_id, settings.github_private_key
    if client_id is None or key is None:
        return None
    secret = settings.github_app_client_secret
    return GitHubClient(
        client_id,
        key,
        client_secret=None if secret is None else secret.get_secret_value(),
        slug=settings.github_app_slug,
        callback_url=settings.github_app_callback_url,
    )


def build_connections(settings: Settings, database: Database) -> ConnectionService:
    return ConnectionService(
        database,
        build_github(settings),
        max_repository_bytes=settings.acquire_max_repository_mb * 1024 * 1024,
        can_connect=settings.github_connect_configured,
    )


def build_engine(settings: Settings) -> Engine:
    def parser() -> ParserProcess:
        return ParserProcess(
            memory_mb=settings.parse_memory_mb,
            timeout_seconds=settings.parse_timeout_seconds,
            # The same bare environment git gets: the parser never sees a secret.
            environment=inherited_process_environment(),
        )

    return Engine(
        parser,
        AnalysisLimits(
            max_symbols=settings.analysis_max_symbols,
            max_imports=settings.analysis_max_imports,
            max_parser_failures=settings.parse_max_failures,
            snippets=SnippetLimits(
                max_lines=settings.snippet_max_lines,
                max_bytes=settings.snippet_max_bytes,
                max_per_run=settings.snippet_max_per_run,
                max_run_bytes=settings.snippet_max_run_mb * 1024 * 1024,
            ),
            max_user_snippet_bytes=settings.snippet_max_user_mb * 1024 * 1024,
            document_max_bytes=settings.document_max_bytes,
            document_max_run_bytes=settings.document_max_run_mb * 1024 * 1024,
        ),
    )


def build_acquisition(settings: Settings, database: Database) -> AcquisitionHandler:
    git = GitClient(
        settings.git_executable,
        environment=inherited_process_environment(),
        timeout_seconds=settings.acquire_timeout_seconds,
    )
    return AcquisitionHandler(
        database,
        git,
        WorkspaceCleaner(settings.workspace_directory),
        build_connections(settings, database),
        AcquisitionLimits(
            max_repository_bytes=settings.acquire_max_repository_mb * 1024 * 1024,
            max_disk_bytes=settings.acquire_max_disk_mb * 1024 * 1024,
            max_files=settings.acquire_max_files,
            max_file_bytes=settings.acquire_max_file_bytes,
            history_depth=settings.acquire_history_depth,
        ),
        build_engine(settings),
    )


def build_graph_store(settings: Settings) -> Neo4jGraphStore | None:
    """None when no graph database is configured. Connects on first use, not here."""
    if settings.neo4j_uri is None or settings.neo4j_password is None:
        return None
    return Neo4jGraphStore(
        settings.neo4j_uri,
        settings.neo4j_user,
        settings.neo4j_password.get_secret_value(),
        query_timeout_seconds=settings.graph_query_timeout_seconds,
    )


def build_projection(
    settings: Settings, database: Database, store: GraphStore
) -> GraphProjectionHandler:
    return GraphProjectionHandler(
        database,
        store,
        max_nodes=settings.graph_max_nodes,
        max_edges=settings.graph_max_edges,
    )


def build_sweep_policy(settings: Settings) -> SweepPolicy:
    return SweepPolicy(
        max_repairs=settings.graph_max_auto_repairs,
        job_max_attempts=settings.job_max_attempts,
    )


def build_api_services(
    settings: Settings,
    database: Database,
    limiter: RateLimiter | None,
    graph_store: GraphStore | None = None,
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
        ),
        jobs=JobService(database),
        usage=UsageService(database, quota),
        deletion=DeletionService(database),
        connections=build_connections(settings, database),
        results=ResultService(database),
        graph=GraphService(
            database,
            graph_store,
            admission=build_admission(settings, limiter),
            job_max_attempts=settings.job_max_attempts,
        ),
    )
