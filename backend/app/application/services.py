"""The use cases an API process serves, held together so a request can reach them."""

from dataclasses import dataclass

from app.application.analyses import AnalysisService
from app.application.connections import ConnectionService
from app.application.deletion import DeletionService
from app.application.graph_queries import GraphService
from app.application.jobs import JobService
from app.application.quota import QuotaService
from app.application.results import ResultService
from app.application.usage import UsageService


@dataclass(frozen=True)
class ApiServices:
    quota: QuotaService
    analyses: AnalysisService
    jobs: JobService
    usage: UsageService
    deletion: DeletionService
    connections: ConnectionService
    results: ResultService
    graph: GraphService
