"""Analyses: submit, read, retry, delete (Doc 04 s7). Cancelling and status are under ``/jobs``.

Symbols and imports are read-only results of a completed run.

Submitting is off unless ``CAE_ANALYSIS_SUBMISSION_ENABLED`` is set, and production refuses that
setting until a worker is hosted (D-060): a submitted run would wait for one that never comes.
"""

import base64
import binascii
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from typing import Any
from uuid import UUID

from flask import Blueprint, Response, jsonify, request
from pydantic import Field, model_validator

from app.api.auth import current_account, require_account
from app.api.context import get_settings
from app.api.errors import ApiError
from app.api.v1.common import job_url, json_response, require_services, run_json
from app.api.validation import RequestModel, idempotency_key, read_body
from app.application.analyses import (
    RepositoryRef,
    Revision,
    RunSummary,
    SubmissionOutcome,
)
from app.application.errors import SubmissionUnavailableError
from app.application.github import GitHubRepository
from app.application.repository_input import MAX_INPUT_LENGTH, parse_repository

bp = Blueprint("analyses", __name__)


class RepositoryBody(RequestModel):
    """Either an address anyone could type, or one picked from the caller's GitHub connection."""

    url: str | None = Field(default=None, max_length=MAX_INPUT_LENGTH)
    github_repository_id: int | None = Field(default=None, gt=0, strict=True)

    @model_validator(mode="after")
    def _exactly_one(self) -> "RepositoryBody":
        if (self.url is None) == (self.github_repository_id is None):
            raise ValueError("give a url or a github_repository_id")
        return self


class RevisionBody(RequestModel):
    type: str = "default_branch"
    name: str | None = None


class SubmitBody(RequestModel):
    repository: RepositoryBody
    revision: RevisionBody = RevisionBody()
    reanalyze: bool = False


def _accepted(outcome: SubmissionOutcome, run_id: UUID, job_id: UUID | None) -> Response:
    body = {
        "outcome": outcome.value,
        "analysis_id": str(run_id),
        "job_id": None if job_id is None else str(job_id),
        "status_url": None if job_id is None else job_url(job_id),
        "analysis_url": f"/api/v1/analyses/{run_id}",
    }
    # An analysis that already exists is opened, not started again: 200, not 202.
    status = 200 if outcome is SubmissionOutcome.ALREADY_COMPLETED else 202
    return json_response(body, status)


@bp.post("/analyses")
@require_account
def submit() -> Response:
    if not get_settings().analysis_submission_enabled:
        raise SubmissionUnavailableError
    body = read_body(SubmitBody)
    repository, preflight = _chosen(body.repository)
    result = require_services().analyses.submit(
        current_account(),
        repository,
        Revision(body.revision.type, body.revision.name),
        idempotency_key=idempotency_key(),
        reanalyze=body.reanalyze,
        preflight=preflight,
    )
    return _accepted(result.outcome, result.run_id, result.job_id)


def _chosen(
    body: RepositoryBody,
) -> tuple[RepositoryRef, Callable[[], GitHubRepository | None]]:
    connections = require_services().connections
    account = current_account()
    if body.url is None:
        # Looked up in the caller's own installation, so the id cannot reach anyone else's.
        found = connections.repository(account, body.github_repository_id or 0)
        return RepositoryRef(found.owner, found.name), lambda: found
    owner, name = parse_repository(body.url)
    return RepositoryRef(owner, name), lambda: connections.preflight(account, owner, name)


@bp.get("/analyses")
@require_account
def list_analyses() -> Response:
    raw = request.args.get("limit", "50")
    if not raw.isdigit():
        raise ApiError(
            "INVALID_REQUEST", "limit must be a whole number.", 400, {"fields": ["limit"]}
        )
    page = require_services().analyses.page_runs(
        current_account(), after=_run_cursor(request.args.get("cursor")), limit=int(raw)
    )
    return jsonify(
        {
            "items": [_run_body(run) for run in page.items],
            "next_cursor": None
            if page.next_after is None
            else _encode(f"{page.next_after[0].isoformat()}|{page.next_after[1]}"),
        }
    )


@bp.get("/analyses/<uuid:analysis_id>")
@require_account
def get_analysis(analysis_id: UUID) -> Response:
    return jsonify(_run_body(require_services().analyses.get_run(current_account(), analysis_id)))


def _run_body(run: RunSummary) -> dict[str, object]:
    return run_json(run, submission_enabled=get_settings().analysis_submission_enabled)


@bp.get("/analyses/<uuid:analysis_id>/files")
@require_account
def list_files(analysis_id: UUID) -> Response:
    """The inventory: paths, sizes and why a file was left out. Never content."""
    raw_limit = request.args.get("limit", "100")
    if not raw_limit.isdigit():
        raise _bad_parameter("limit")
    excluded = {None: None, "true": True, "false": False}.get(request.args.get("excluded"), "?")
    if not isinstance(excluded, bool | None):
        raise _bad_parameter("excluded")
    page = require_services().analyses.list_files(
        current_account(),
        analysis_id,
        after=_read_cursor(request.args.get("cursor")),
        excluded=excluded,
        limit=int(raw_limit),
    )
    return jsonify(
        {
            "items": [_plain(item) for item in page.items],
            "next_cursor": None if page.next_after is None else _encode(page.next_after),
        }
    )


@bp.get("/analyses/<uuid:analysis_id>/files/<uuid:file_id>")
@require_account
def get_file(analysis_id: UUID, file_id: UUID) -> Response:
    """One inventory entry, so a link to a file survives a refresh. Never content."""
    entry = require_services().analyses.get_file(current_account(), analysis_id, file_id)
    return jsonify(_plain(entry))


@bp.get("/analyses/<uuid:analysis_id>/tree")
@require_account
def get_tree(analysis_id: UUID) -> Response:
    """One directory: its folders with what they hold, then its files."""
    page = require_services().analyses.list_tree(
        current_account(),
        analysis_id,
        path=request.args.get("path", ""),
        after=_tree_cursor(request.args.get("cursor")),
        limit=_limit(),
    )
    return jsonify(
        {
            "path": page.path,
            "folders": [asdict(folder) for folder in page.folders],
            "files": [_plain(entry) for entry in page.files],
            "next_cursor": None if page.next_after is None else _encode(":".join(page.next_after)),
        }
    )


def _encode(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode()


def _read_cursor(cursor: str | None) -> str | None:
    """The text inside an opaque cursor, refused if it could not have come from here."""
    if cursor is None:
        return None
    try:
        text = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
    except (binascii.Error, ValueError) as error:
        raise _bad_parameter("cursor") from error
    if len(text) > 2_100 or "\x00" in text:
        raise _bad_parameter("cursor")
    return text


def _tree_cursor(cursor: str | None) -> tuple[str, str] | None:
    text = _read_cursor(cursor)
    if text is None:
        return None
    kind, separator, value = text.partition(":")
    if kind not in ("d", "f") or not separator:
        raise _bad_parameter("cursor")
    return kind, value


def _run_cursor(cursor: str | None) -> tuple[datetime, UUID] | None:
    text = _read_cursor(cursor)
    if text is None:
        return None
    moment, _, run_id = text.partition("|")
    try:
        after = datetime.fromisoformat(moment), UUID(run_id)
    except ValueError as error:
        raise _bad_parameter("cursor") from error
    if after[0].tzinfo is None:
        raise _bad_parameter("cursor")
    return after


def _bad_parameter(name: str) -> ApiError:
    return ApiError("INVALID_REQUEST", f"{name} is not valid.", 400, {"fields": [name]})


def _limit() -> int:
    raw = request.args.get("limit", "100")
    if not raw.isdigit():
        raise _bad_parameter("limit")
    return int(raw)


def _ordinal_cursor() -> int | None:
    raw = request.args.get("cursor")
    if raw is None:
        return None
    if not raw.isdigit() or len(raw) > 9:
        raise _bad_parameter("cursor")
    return int(raw)


def _file_id() -> UUID | None:
    raw = request.args.get("file_id")
    if raw is None:
        return None
    try:
        return UUID(raw)
    except ValueError as error:
        raise _bad_parameter("file_id") from error


def _plain(entry: Any) -> dict[str, Any]:
    """A result dataclass as JSON: ids become strings."""
    return {k: str(v) if isinstance(v, UUID) else v for k, v in asdict(entry).items()}


def _page(items: list[Any], next_after: int | None) -> Response:
    return jsonify(
        {
            "items": [_plain(item) for item in items],
            "next_cursor": None if next_after is None else str(next_after),
        }
    )


@bp.get("/analyses/<uuid:analysis_id>/symbols")
@require_account
def list_symbols(analysis_id: UUID) -> Response:
    page = require_services().results.list_symbols(
        current_account(),
        analysis_id,
        file_id=_file_id(),
        kind=request.args.get("kind"),
        after=_ordinal_cursor(),
        limit=_limit(),
    )
    return _page(page.items, page.next_after)


@bp.get("/analyses/<uuid:analysis_id>/symbols/<uuid:symbol_id>")
@require_account
def get_symbol(analysis_id: UUID, symbol_id: UUID) -> Response:
    """One declaration with its stored excerpt: untrusted repository text."""
    detail = require_services().results.get_symbol(current_account(), analysis_id, symbol_id)
    excerpt = None if detail.excerpt is None else asdict(detail.excerpt)
    return jsonify({**_plain(detail.symbol), "excerpt": excerpt})


@bp.get("/analyses/<uuid:analysis_id>/files/<uuid:file_id>/excerpt")
@require_account
def get_file_excerpt(analysis_id: UUID, file_id: UUID) -> Response:
    """The stored text of a configuration, build or documentation file: untrusted."""
    excerpt = require_services().results.get_file_excerpt(current_account(), analysis_id, file_id)
    return jsonify(asdict(excerpt))


@bp.get("/analyses/<uuid:analysis_id>/imports")
@require_account
def list_imports(analysis_id: UUID) -> Response:
    page = require_services().results.list_imports(
        current_account(),
        analysis_id,
        file_id=_file_id(),
        resolution=request.args.get("resolution"),
        after=_ordinal_cursor(),
        limit=_limit(),
    )
    return _page(page.items, page.next_after)


@bp.post("/analyses/<uuid:analysis_id>/retry")
@require_account
def retry(analysis_id: UUID) -> Response:
    if not get_settings().analysis_submission_enabled:
        raise SubmissionUnavailableError
    result = require_services().analyses.retry(
        current_account(), analysis_id, idempotency_key=idempotency_key()
    )
    return _accepted(result.outcome, result.run_id, result.job_id)


@bp.delete("/analyses/<uuid:analysis_id>")
@require_account
def delete(analysis_id: UUID) -> Response:
    cleanup_id = require_services().deletion.delete_run(current_account(), analysis_id)
    # Hidden at once; the worker removes the data afterwards, so the request is accepted, not done.
    return json_response({"cleanup_id": str(cleanup_id)}, 202)
