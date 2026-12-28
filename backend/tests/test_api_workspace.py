# ruff: noqa: F811 -- pytest fixtures imported from the analyses API tests are used as parameters.
"""Phase 9 reads: the directory tree, one file, saved-run paging, visibility and can_retry."""

import base64
import uuid
from typing import Any
from uuid import UUID

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import DATABASE_KEY
from app.application.analyses import RepositoryRef
from app.persistence.files import insert_files
from conftest import Services, create_account, run_sql
from test_api_analyses import Headers, MakeApp, _submit, app, client, headers, make_app  # noqa: F401
from test_submission import _fail


def _files(app: Flask, run_id: str, rows: list[dict[str, Any]]) -> None:
    with app.extensions[DATABASE_KEY].transaction() as session:
        insert_files(session, UUID(run_id), [{"size_bytes": 1, **row} for row in rows])


def _run(client: FlaskClient, app: Flask, caller: dict[str, str], *paths: str) -> str:
    url = str(_submit(client, caller).get_json()["analysis_url"])
    _files(app, url.rsplit("/", 1)[1], [{"path": path} for path in paths])
    return url


def _names(body: dict[str, Any]) -> list[str]:
    return [f"{f['name']}/" for f in body["folders"]] + [f["path"] for f in body["files"]]


def test_the_root_lists_folders_with_what_they_hold_then_files(
    client: FlaskClient, app: Flask, headers: Any
) -> None:
    caller = headers()
    url = str(_submit(client, caller).get_json()["analysis_url"])
    _files(
        app,
        url.rsplit("/", 1)[1],
        [
            {"path": "src/a.py", "parse_status": "failed"},
            {"path": "src/deep/er/b.py", "parse_status": "parsed"},
            {"path": "src/deep/c.min.js", "exclusion_reason": "minified"},
            {"path": "docs/readme.md"},
            {"path": "setup.py"},
        ],
    )

    body = client.get(f"{url}/tree", headers=caller).get_json()

    assert _names(body) == ["docs/", "src/", "setup.py"]
    source = body["folders"][1]
    assert (source["path"], source["files"], source["excluded"], source["failed"]) == (
        "src",
        3,
        1,
        1,
    )
    assert body["next_cursor"] is None


def test_a_directory_name_is_data_not_a_pattern(
    client: FlaskClient, app: Flask, headers: Any
) -> None:
    caller = headers()
    url = _run(
        client,
        app,
        caller,
        "a_b/own.py",
        "axb/other.py",
        "a%/percent.py",
        "ab/plain.py",
        "src/one.py",
        "src-old/two.py",
        "données/é/x.py",
    )

    def inside(path: str) -> list[str]:
        response = client.get(f"{url}/tree", query_string={"path": path}, headers=caller)
        return _names(response.get_json())

    assert inside("a_b") == ["a_b/own.py"]
    assert inside("a%") == ["a%/percent.py"]
    assert inside("src") == ["src/one.py"]
    assert inside("données") == ["é/"]
    assert inside("données/é") == ["données/é/x.py"]
    assert inside("nowhere") == []


@pytest.mark.parametrize("limit", [1, 2, 3, 4, 100])
def test_pages_cover_every_entry_exactly_once(
    client: FlaskClient, app: Flask, headers: Any, limit: int
) -> None:
    # Two folders and three files: limit 2 ends a page exactly where the folders do.
    caller = headers()
    url = _run(client, app, caller, "x/1", "y/1", "a", "b", "c")
    seen: list[str] = []
    cursor: str | None = None
    for _ in range(10):
        query: dict[str, Any] = {"limit": limit} | ({"cursor": cursor} if cursor else {})
        body = client.get(f"{url}/tree", query_string=query, headers=caller).get_json()
        assert len(body["folders"]) + len(body["files"]) <= limit
        seen += _names(body)
        cursor = body["next_cursor"]
        if cursor is None:
            break

    assert seen == ["x/", "y/", "a", "b", "c"]


@pytest.mark.parametrize(
    "query",
    [
        {"path": "/etc"},
        {"path": "src/"},
        {"path": "a" * 2_049},
        {"path": "a\x00b"},
        {"cursor": "not base64!"},
        {"cursor": base64.urlsafe_b64encode(b"z:name").decode()},
        {"limit": "-1"},
    ],
)
def test_a_bad_tree_request_is_a_400(
    client: FlaskClient, app: Flask, headers: Any, query: dict[str, str]
) -> None:
    caller = headers()
    url = _run(client, app, caller, "a")

    response = client.get(f"{url}/tree", query_string=query, headers=caller)

    assert response.status_code == 400


def test_one_file_can_be_read_by_its_owner_and_nobody_else(
    client: FlaskClient, app: Flask, headers: Any
) -> None:
    owner, stranger = headers(), headers(str(uuid.uuid4()))
    url = _run(client, app, owner, "src/a.py")
    entry = client.get(f"{url}/tree", query_string={"path": "src"}, headers=owner).get_json()
    file_url = f"{url}/files/{entry['files'][0]['id']}"

    assert client.get(file_url, headers=owner).get_json()["path"] == "src/a.py"
    for path in (file_url, f"{url}/tree"):
        assert client.get(path, headers=stranger).status_code == 404
        assert client.get(path).status_code == 401
    assert client.get(f"{url}/files/{uuid.uuid4()}", headers=owner).status_code == 404


def test_a_file_id_from_another_run_is_not_found(
    client: FlaskClient, app: Flask, headers: Any
) -> None:
    first_owner, second_owner = headers(), headers(str(uuid.uuid4()))
    first = _run(client, app, first_owner, "a")
    second = _run(client, app, second_owner, "b")
    other = client.get(f"{second}/tree", headers=second_owner).get_json()["files"][0]["id"]

    assert client.get(f"{first}/files/{other}", headers=first_owner).status_code == 404


def test_saved_runs_are_paged_newest_first(
    services: Services, make_app: MakeApp, headers: Any, idp: Any
) -> None:
    caller = headers()
    client = make_app().test_client()
    client.get("/api/v1/users/me", headers=caller)
    ((account_id,),) = run_sql(services.url, "select id from app.users")
    account = create_account(services.url)
    run_sql(services.url, "delete from app.users where id = :id", id=account.id)
    owner = type(account)(**{**account.__dict__, "id": account_id})
    made = []
    for name in ("one", "two", "three"):
        run_id = services.analyses.submit(owner, RepositoryRef("octo", name)).run_id
        _fail(services, run_id)  # refunded, so the allowance does not run out
        made.append(str(run_id))

    first = client.get("/api/v1/analyses?limit=2", headers=caller).get_json()
    second = client.get(
        "/api/v1/analyses",
        query_string={"limit": 2, "cursor": first["next_cursor"]},
        headers=caller,
    ).get_json()

    assert [r["id"] for r in first["items"] + second["items"]] == made[::-1]
    assert second["next_cursor"] is None
    # Submission is off on this app, so no retry is offered although the runs allow one.
    assert {r["can_retry"] for r in first["items"]} == {False}
    assert services.analyses.get_run(owner, UUID(made[0])).can_retry is True
    services.analyses.retry(owner, UUID(made[0]))
    assert services.analyses.get_run(owner, UUID(made[0])).can_retry is False


@pytest.mark.parametrize("cursor", ["bm90aGluZw==", base64.urlsafe_b64encode(b"2026|x").decode()])
def test_a_forged_run_cursor_is_a_400(client: FlaskClient, headers: Any, cursor: str) -> None:
    response = client.get("/api/v1/analyses", query_string={"cursor": cursor}, headers=headers())

    assert response.status_code == 400


def test_a_run_says_its_visibility_and_that_it_cannot_be_retried_yet(
    client: FlaskClient, headers: Headers
) -> None:
    caller = headers()
    url = _submit(client, caller).get_json()["analysis_url"]

    body = client.get(url, headers=caller).get_json()

    assert (body["visibility"], body["can_retry"]) == ("unknown", False)
