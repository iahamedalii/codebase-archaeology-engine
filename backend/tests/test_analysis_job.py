"""Parsing inside the job and reading the results: real git, database, job runner and parser."""

import random
import shutil
import sys
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from flask.testing import FlaskClient

from app import DATABASE_KEY, REDIS_KEY, create_app
from app.analysis import ir
from app.analysis.snippets import SnippetLimits
from app.application import job_runner
from app.application.accounts import Account
from app.application.acquisition import AcquisitionHandler, AcquisitionLimits, Engine
from app.application.analyses import RepositoryRef, RunSummary
from app.application.connections import ConnectionService
from app.application.errors import InvalidRequestError, ResourceNotFoundError
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import HandlerRegistry, JobRunner
from app.application.jobs import JobService
from app.application.parsing import AnalysisLimits, ParserUnavailableError
from app.application.results import ResultService
from app.config import Settings
from app.config.process_env import inherited_process_environment
from app.integrations.git_client import GitClient
from app.integrations.parser_process import ParserProcess
from app.integrations.workspace import WorkspaceCleaner
from app.version import ENGINE_VERSION
from conftest import Services, create_account, job_policy, run_sql
from git_fixtures import build_files_repository
from identity_provider import LocalIdentityProvider

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

SECRET = "ghp_" + "a1B2c3D4e5F6a7B8c9D0e1F2a3B4c5D6e7F8"
CODE: dict[str, bytes] = {
    "shop/__init__.py": b"",
    "shop/cart.py": (
        b"import os\nfrom shop import money\n\n\n"
        b"class Cart:\n    def total(self):\n        return money.add(1, 2)\n"
    ),
    "shop/money.py": f'def add(a, b, key="{SECRET}"):\n    return a + b\n'.encode(),
    "web/app.ts": b'import { one } from "./util";\nexport function start(): void {}\n',
    "web/util.ts": b"export const one = () => 1;\n",
    "src/Main.java": b"package demo;\nimport java.util.List;\npublic class Main {}\n",
    "native/core.h": b"namespace n { struct Point { int x; int y() const; }; }\n",
    "native/core.cc": b'#include "core.h"\nint n::Point::y() const { return 0; }\n',
    "broken.py": b"def fine():\n    pass\n\n)))) (((\n",
    "node_modules/x/index.js": b"function vendored() {}\n",
    "lib/hash.h": b"#ifndef H\n#define H\nint hash(const char *s);\n#endif\n",
    "lib/hash.c": b'#include "hash.h"\nint hash(const char *s) { return 0; }\n',
    "scripts/run.sh": b"#!/bin/sh\n. ./env.sh\nstart() {\n  echo go\n}\n",
    "scripts/env.sh": b"export DB_PASSWORD=hunter2secret\nload() { :; }\n",
    "README.md": b"# Shop\n\nA cart.\n",
    "package.json": b'{\n  "name": "shop"\n}\n',
    "deploy/config.yaml": b"database:\n  password: hunter2secret\n",
    "Dockerfile": b"FROM python:3.13\nENV API_TOKEN=abc123def456\n",
    ".env": b"TOKEN=abc123def456\n",
    "package-lock.json": b"{}\n",
    "logo.svg": b"<svg/>\n",
}


def _engine(**overrides: Any) -> Engine:
    values: dict[str, Any] = {
        "max_symbols": 1_000,
        "max_imports": 1_000,
        "max_parser_failures": 25,
        "max_user_snippet_bytes": 1_000_000,
        **overrides,
    }
    return Engine(
        lambda: ParserProcess(
            memory_mb=256, timeout_seconds=30, environment=inherited_process_environment()
        ),
        AnalysisLimits(
            snippets=SnippetLimits(40, 4_096, 100, 100_000),
            document_max_bytes=8_192,
            document_max_run_bytes=100_000,
            **values,
        ),
    )


def _handler(services: Services, root: Path, engine: Engine | None = None) -> AcquisitionHandler:
    return AcquisitionHandler(
        services.database,
        GitClient(
            environment=inherited_process_environment(),
            base_url=(root / "remotes").as_uri(),
            protocols=("file",),
        ),
        WorkspaceCleaner(root / "ws"),
        ConnectionService(services.database, None, max_repository_bytes=20_000_000),
        AcquisitionLimits(20_000_000, 20_000_000, 1_000, 1_048_576, 10),
        engine or _engine(),
    )


def _run(services: Services, handler: AcquisitionHandler, job_id: UUID) -> None:
    lifecycle = JobLifecycle(
        services.database,
        services.quota,
        job_policy(),
        rng=random.Random(1),  # noqa: S311 - retry jitter
    )
    registry = HandlerRegistry({"analysis": handler})
    JobRunner(lifecycle, registry, job_policy(), worker_id="w1").run(job_id)


def _analyse(
    services: Services,
    root: Path,
    files: dict[str, bytes],
    engine: Engine | None = None,
    *,
    account: Account | None = None,
    name: str = "code",
) -> tuple[Account, RunSummary, str | None]:
    build_files_repository(root / "remotes", files, name=name)
    account = account or create_account(services.url)
    submission = services.analyses.submit(account, RepositoryRef("octo", name))
    assert submission.job_id is not None
    _run(services, _handler(services, root, engine), submission.job_id)
    status = JobService(services.database).get_status(account, submission.job_id)
    failure = None if status.failure is None else status.failure.code
    return account, services.analyses.get_run(account, submission.run_id), failure


def _count(services: Services, table: str) -> int:
    ((count,),) = run_sql(services.url, f"select count(*) from app.{table}")  # noqa: S608
    assert isinstance(count, int)
    return count


def test_a_run_stores_symbols_imports_and_redacted_excerpts(
    services: Services, tmp_path: Path
) -> None:
    account, run, failure = _analyse(services, tmp_path, CODE)

    assert failure is None
    assert run.core_status == "core_completed"
    results = ResultService(services.database)
    symbols = results.list_symbols(account, run.id, limit=200).items
    named = {(s.path, s.qualified_name): s for s in symbols}
    total = named["shop/cart.py", "Cart.total"]
    assert (total.kind, total.parent_id) == ("method", named["shop/cart.py", "Cart"].id)
    assert ("web/app.ts", "start") in named
    assert ("web/util.ts", "one") in named
    assert ("src/Main.java", "demo.Main") in named
    assert ("native/core.h", "n::Point::y") in named
    assert ("native/core.cc", "n::Point::y") in named  # defined outside its struct
    assert ("broken.py", "fine") in named
    assert not [s for s in symbols if s.path.startswith("node_modules/")]

    imports = results.list_imports(account, run.id, limit=200).items
    answers = {
        (i.path, i.specifier, tuple(i.names)): (i.resolution, i.target_path) for i in imports
    }
    assert answers["shop/cart.py", "shop", ("money",)] == ("internal", "shop/money.py")
    assert answers["shop/cart.py", "os", ()] == ("external", None)
    assert answers["web/app.ts", "./util", ("one",)] == ("internal", "web/util.ts")
    assert answers["native/core.cc", "core.h", ()] == ("internal", "native/core.h")

    add = results.get_symbol(account, run.id, named["shop/money.py", "add"].id)
    assert add.excerpt is not None
    assert add.excerpt.redacted
    assert SECRET not in add.excerpt.content + add.symbol.signature
    ((leaks,),) = run_sql(
        services.url,
        "select count(*) from app.source_snippets where content like :needle",
        needle=f"%{SECRET}%",
    )
    assert leaks == 0

    files = {f.path: f for f in services.analyses.list_files(account, run.id, limit=200).items}
    assert files["broken.py"].parse_status == "partial"
    assert files["broken.py"].error_lines
    assert files["shop/cart.py"].symbol_count == 2
    assert files["node_modules/x/index.js"].parse_status is None
    assert run.coverage is not None
    assert run.coverage["analysis"] == "completed"
    parsing: Any = run.coverage["parsing"]
    assert (parsing["failed"], parsing["partial"]) == (0, 1)
    assert not list((tmp_path / "ws").iterdir())


def test_the_engine_version_is_the_phase_7_5_one() -> None:
    assert ENGINE_VERSION == "0.7.5"


def test_c_shell_and_documents_end_to_end(services: Services, tmp_path: Path) -> None:
    account, run, failure = _analyse(services, tmp_path, CODE)

    assert failure is None
    results = ResultService(services.database)
    files = {f.path: f for f in services.analyses.list_files(account, run.id, limit=200).items}
    assert files["lib/hash.h"].language == "c"
    assert files["native/core.h"].language == "cpp"  # it says namespace
    assert files["scripts/run.sh"].language == "shell"
    assert run.coverage is not None
    languages: Any = run.coverage["languages"]
    assert (languages["c"], languages["shell"]) == (2, 2)

    symbols = {(s.path, s.name) for s in results.list_symbols(account, run.id, limit=200).items}
    assert {("lib/hash.h", "hash"), ("lib/hash.c", "hash"), ("scripts/run.sh", "start")} <= symbols
    imports = {
        (i.path, i.specifier): (i.resolution, i.target_path)
        for i in results.list_imports(account, run.id, limit=200).items
    }
    assert imports["lib/hash.c", "hash.h"] == ("internal", "lib/hash.h")
    assert imports["scripts/run.sh", "./env.sh"] == ("internal", "scripts/env.sh")

    shown = {path for path, f in files.items() if f.has_excerpt}
    assert shown == {"README.md", "package.json", "deploy/config.yaml", "Dockerfile"}
    readme = results.get_file_excerpt(account, run.id, files["README.md"].id)
    assert (readme.content, readme.start_line, readme.end_line) == ("# Shop\n\nA cart.", 1, 3)
    config = results.get_file_excerpt(account, run.id, files["deploy/config.yaml"].id)
    assert config.redacted
    assert run.coverage["documents"] == {"eligible": 4, "kept": 4, "redacted": 2}
    for secret in ("hunter2secret", "abc123def456"):
        ((leaks,),) = run_sql(
            services.url,
            "select count(*) from app.source_snippets where content like :needle",
            needle=f"%{secret}%",
        )
        assert leaks == 0
    for path in (".env", "lib/hash.c", "logo.svg"):
        with pytest.raises(ResourceNotFoundError):
            results.get_file_excerpt(account, run.id, files[path].id)
    with pytest.raises(ResourceNotFoundError):
        results.get_file_excerpt(create_account(services.url), run.id, files["README.md"].id)


def test_pages_and_filters(services: Services, tmp_path: Path) -> None:
    account, run, _ = _analyse(services, tmp_path, CODE)
    results = ResultService(services.database)

    seen: list[UUID] = []
    after: int | None = None
    while True:
        page = results.list_symbols(account, run.id, after=after, limit=3)
        seen += [s.id for s in page.items]
        if page.next_after is None:
            break
        after = page.next_after
    assert len(seen) == len(set(seen)) == _count(services, "analysis_symbols")

    cart = results.list_symbols(account, run.id, kind="class").items[0]
    of_file = results.list_symbols(account, run.id, file_id=cart.file_id).items
    assert {s.path for s in of_file} == {"shop/cart.py"}
    internal = results.list_imports(account, run.id, resolution="internal").items
    assert internal
    assert {i.resolution for i in internal} == {"internal"}
    with pytest.raises(InvalidRequestError):
        results.list_symbols(account, run.id, kind="variable")


def test_results_are_the_owners_alone_and_go_with_the_run(
    services: Services, tmp_path: Path
) -> None:
    account, run, _ = _analyse(services, tmp_path, CODE)
    results = ResultService(services.database)
    symbol = results.list_symbols(account, run.id).items[0]
    stranger = create_account(services.url)

    for read in (
        lambda: results.list_symbols(stranger, run.id),
        lambda: results.get_symbol(stranger, run.id, symbol.id),
        lambda: results.list_imports(stranger, run.id),
    ):
        with pytest.raises(ResourceNotFoundError):
            read()

    services.deletion.delete_run(account, run.id)
    with pytest.raises(ResourceNotFoundError):
        results.list_symbols(account, run.id)
    run_sql(services.url, "delete from app.analysis_runs where id = :id", id=run.id)
    for table in ("analysis_files", "analysis_symbols", "analysis_imports", "source_snippets"):
        assert _count(services, table) == 0


def test_the_accounts_excerpt_allowance_is_shared_between_runs(
    services: Services, tmp_path: Path
) -> None:
    engine = _engine(max_user_snippet_bytes=200)
    account, _, _ = _analyse(services, tmp_path, CODE, engine)
    _, second, failure = _analyse(services, tmp_path, CODE, engine, account=account, name="again")

    assert failure is None
    ((stored,),) = run_sql(services.url, "select sum(byte_size) from app.source_snippets")
    assert isinstance(stored, int)
    assert stored <= 200
    assert second.coverage is not None
    snippets: Any = second.coverage["snippets"]
    assert snippets["left_out_by_account_limit"] > 0


def test_a_repository_with_nothing_to_parse_completes_without_parsing(
    services: Services, tmp_path: Path
) -> None:
    account, run, failure = _analyse(services, tmp_path, {"README.md": b"# hello\n"})

    assert failure is None
    assert run.coverage is not None
    assert run.coverage["analysis"] == "no_supported_files"
    assert "parsing" not in run.coverage
    assert run.coverage["documents"] == {"eligible": 1, "kept": 1, "redacted": 0}
    (readme,) = services.analyses.list_files(account, run.id).items
    assert readme.has_excerpt
    ((started,),) = run_sql(services.url, "select parsing_started_at from app.analysis_runs")
    assert started is None


@pytest.mark.skipif(sys.platform == "darwin", reason="no memory limit is applied on macOS")
def test_a_hostile_file_is_marked_failed_and_the_run_still_completes(
    services: Services, tmp_path: Path
) -> None:
    # Short lines, so the listing does not set it aside as minified before it reaches the parser.
    bomb = (b"a<" * 40 + b"\n") * 12_000
    files = {"bomb.cpp": bomb, "ok.py": b"def f():\n    pass\n"}

    account, run, failure = _analyse(services, tmp_path, files)

    assert failure is None
    listed = {f.path: f for f in services.analyses.list_files(account, run.id).items}
    assert listed["bomb.cpp"].parse_status == "failed"
    assert listed["bomb.cpp"].parse_note in ("resource_limit", "timeout")
    assert listed["ok.py"].parse_status == "parsed"


class _NoParser:
    memory_limited = None

    def __enter__(self) -> "_NoParser":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def parse(self, language: str, source: bytes, checkpoint: Callable[[], None]) -> ir.ParsedFile:
        raise ParserUnavailableError("no parser")


def test_a_parser_that_will_not_start_is_refunded_and_stores_nothing(
    services: Services, tmp_path: Path
) -> None:
    engine = Engine(_NoParser, _engine().limits)

    _, run, failure = _analyse(services, tmp_path, CODE, engine)

    assert (run.core_status, failure) == ("core_failed", "PARSER_NOT_AVAILABLE")
    refunds = "select count(*) from app.usage_events where kind = 'refund'"
    assert run_sql(services.url, refunds) == [(1,)]
    assert _count(services, "analysis_files") == 0
    assert not list((tmp_path / "ws").iterdir())


def test_a_cancel_during_parsing_stops_the_job(
    services: Services, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(job_runner, "POLL_INTERVAL_SECONDS", 0.0)
    build_files_repository(tmp_path / "remotes", CODE)
    account = create_account(services.url)
    submission = services.analyses.submit(account, RepositoryRef("octo", "code"))
    assert submission.job_id is not None
    job_id: UUID = submission.job_id

    class CancelledMidway(_NoParser):
        def parse(
            self, language: str, source: bytes, checkpoint: Callable[[], None]
        ) -> ir.ParsedFile:
            JobService(services.database).request_cancel(account, job_id)
            checkpoint()
            raise AssertionError("the cancel was not noticed")

    engine = Engine(CancelledMidway, _engine().limits)
    _run(services, _handler(services, tmp_path, engine), job_id)

    assert JobService(services.database).get_status(account, job_id).state == "cancelled"
    assert _count(services, "analysis_symbols") == 0
    assert not list((tmp_path / "ws").iterdir())


# --- through HTTP -------------------------------------------------------------------------------


@pytest.fixture
def client(idp: LocalIdentityProvider, migrated_database: str) -> Iterator[FlaskClient]:
    app = create_app(
        Settings(
            _env_file=None,
            env="test",
            supabase_url=idp.url,
            database_url=migrated_database,
            redis_url="redis://127.0.0.1:1/0",
        )
    )
    yield app.test_client()
    app.extensions[DATABASE_KEY].dispose()
    app.extensions[REDIS_KEY].close()


def test_the_result_endpoints(
    services: Services, tmp_path: Path, client: FlaskClient, idp: LocalIdentityProvider
) -> None:
    headers = {"Authorization": f"Bearer {idp.token()}"}
    me = client.get("/api/v1/users/me", headers=headers).get_json()
    # The analysis is run for the account that signing in just created.
    ((created_at,),) = run_sql(
        services.url, "select created_at from app.users where id = :id", id=UUID(me["id"])
    )
    assert isinstance(created_at, datetime)
    account = Account(UUID(me["id"]), None, None, "google", "active", created_at)
    _, run, failure = _analyse(services, tmp_path, CODE, account=account)
    assert failure is None
    base = f"/api/v1/analyses/{run.id}"

    page = client.get(f"{base}/symbols?limit=2", headers=headers).get_json()
    assert len(page["items"]) == 2
    assert page["next_cursor"] is not None
    first = page["items"][0]
    detail = client.get(f"{base}/symbols/{first['id']}", headers=headers).get_json()
    assert detail["id"] == first["id"]
    assert detail["excerpt"]["content"]
    imports = client.get(f"{base}/imports?file_id={first['file_id']}", headers=headers).get_json()
    assert {i["file_id"] for i in imports["items"]} <= {first["file_id"]}
    files = client.get(f"{base}/files", headers=headers).get_json()["items"]
    assert {"id", "parse_status", "symbol_count"} <= set(files[0])

    for bad in ("symbols?kind=nope", "symbols?cursor=x", "symbols?file_id=1", "imports?limit=a"):
        assert client.get(f"{base}/{bad}", headers=headers).status_code == 400
    assert client.get(f"{base}/symbols").status_code == 401
    other = {"Authorization": f"Bearer {idp.token(sub='00000000-0000-4000-8000-000000000002')}"}
    for path in ("symbols", f"symbols/{first['id']}", "imports"):
        assert client.get(f"{base}/{path}", headers=other).status_code == 404
    readme = next(f for f in files if f["path"] == "Dockerfile")
    assert readme["has_excerpt"] is True
    excerpt = client.get(f"{base}/files/{readme['id']}/excerpt", headers=headers).get_json()
    assert "content" in excerpt, excerpt
    assert excerpt["content"].startswith("FROM python")
    assert set(excerpt) == {"start_line", "end_line", "content", "redacted"}
    assert client.get(f"{base}/files/{readme['id']}/excerpt", headers=other).status_code == 404
    assert client.get(f"{base}/files/{readme['id']}/excerpt").status_code == 401
