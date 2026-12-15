"""Rules the database enforces on its own: each test tries to break one with plain SQL.

``alembic check`` does not compare check constraints or partial-index conditions, so these are
what notices if one is lost.
"""

import pytest
from sqlalchemy.exc import IntegrityError

from conftest import run_sql


def _id(number: int) -> str:
    return f"'00000000-0000-0000-0000-{number:012d}'"


USER, OTHER_USER = _id(1), _id(2)
SOURCE, OTHER_SOURCE = _id(11), _id(12)
RUN, OTHER_RUN = _id(21), _id(22)
JOB = _id(31)
FILE, OTHER_FILE = _id(41), _id(42)
RESERVATION, REFUND = _id(51), _id(61)
UNREFUNDED = _id(53)
UNREFUNDED_RUN, SPARE_RUN = _id(28), _id(29)  # the ledger has no foreign key to runs
INTENT = _id(71)
DIGEST = "'" + "a" * 64 + "'"


def _source(identifier: str, owner: str, name: str = "widgets", **values: str) -> str:
    columns = {
        "id": identifier,
        "owner_id": owner,
        "owner_name": "'Octo'",
        "repo_name": f"'{name}'",
        "full_name_key": f"'octo/{name.lower()}'",
    } | values
    return _insert("repository_sources", columns)


def _run(identifier: str, owner: str, source: str, **values: str) -> str:
    columns = {
        "id": identifier,
        "owner_id": owner,
        "source_id": source,
        "revision_type": "'default_branch'",
        "engine_version": "'test'",
        "config_version": "1",
        "request_key": "'same-request'",
    } | values
    return _insert("analysis_runs", columns)


def _job(identifier: str, run: str = RUN, **values: str) -> str:
    return _insert("jobs", {"id": identifier, "run_id": run, "kind": "'analysis'"} | values)


def _event(identifier: str, user: str = USER, **values: str) -> str:
    columns = {
        "id": identifier,
        "user_id": user,
        "kind": "'reservation'",
        "reason": "'new_analysis'",
        "run_id": RUN,
        "tier": "'free'",
        "limit_applied": "2",
        "window_seconds": "86400",
    } | values
    return _insert("usage_events", columns)


def _refund(identifier: str, user: str = USER, **values: str) -> str:
    refund = {"kind": "'refund'", "reason": "'platform_failure'", "refunds_id": RESERVATION}
    return _event(identifier, user, **(refund | values))


def _attempt(number: int, **values: str) -> str:
    columns = {
        "job_id": JOB,
        "attempt_number": str(number),
        "worker_id": "'worker'",
        "lease_expires_at": "now()",
    } | values
    return _insert("job_attempts", columns)


def _projection(**values: str) -> str:
    return _insert("graph_projections", {"run_id": RUN, "projection_version": "2"} | values)


def _file(identifier: str, run: str, path: str) -> str:
    return _insert("analysis_files", {"id": identifier, "run_id": run, "path": f"'{path}'"})


def _snippet(**values: str) -> str:
    columns = {
        "run_id": RUN,
        "file_id": FILE,
        "kind": "'file_excerpt'",
        "start_line": "1",
        "end_line": "2",
        "content": "'ab'",
        "content_sha256": DIGEST,
        "byte_size": "2",
    } | values
    return _insert("source_snippets", columns)


def _intent(identifier: str, **values: str) -> str:
    columns = {
        "id": identifier,
        "target_type": "'run'",
        "target_id": RUN,
        "requested_by": USER,
    } | values
    return _insert("cleanup_intents", columns)


def _step(**values: str) -> str:
    columns = {"intent_id": INTENT, "store": "'neo4j'", "namespace_id": RUN} | values
    return _insert("cleanup_steps", columns)


def _insert(table: str, columns: dict[str, str]) -> str:
    names, values = ", ".join(columns), ", ".join(columns.values())
    return f"insert into app.{table} ({names}) values ({values})"


@pytest.fixture
def seeded(migrated_database: str) -> str:
    for statement in (
        f"insert into app.users (id, auth_subject, provider) values ({USER}, {USER}, 'google')",
        "insert into app.users (id, auth_subject, provider) "
        f"values ({OTHER_USER}, {OTHER_USER}, 'google')",
        _source(SOURCE, USER),
        _source(OTHER_SOURCE, OTHER_USER),
        _event(RESERVATION, idempotency_key="'key-00000001'", request_fingerprint=DIGEST),
        _run(RUN, USER, SOURCE, reservation_id=RESERVATION),
        _run(OTHER_RUN, OTHER_USER, OTHER_SOURCE),
        _job(JOB),
        _attempt(1),
        _projection(projection_version="1"),
        _file(FILE, RUN, "src/a.py"),
        _file(OTHER_FILE, OTHER_RUN, "src/a.py"),
        _refund(REFUND),
        _event(UNREFUNDED, run_id=UNREFUNDED_RUN),
        _intent(INTENT),
        _step(),
    ):
        run_sql(migrated_database, statement)
    return migrated_database


VIOLATIONS = {
    # accounts and sources
    "account status": ("update app.users set status = 'owner'", "ck_users_status"),
    "other host": (
        _source(_id(13), USER, "x", host="'example.com'"),
        "ck_repository_sources_host",
    ),
    "dot-dot name": (
        _source(_id(13), USER, "x", repo_name="'..'", full_name_key="'octo/..'"),
        "ck_repository_sources_names",
    ),
    "key mismatch": (
        _source(_id(13), USER, "x", full_name_key="'octo/y'"),
        "ck_repository_sources_key",
    ),
    "same repository twice": (_source(_id(13), USER), "ux_repository_sources_live_name"),
    # runs
    "run on another user's source": (
        _run(_id(23), USER, OTHER_SOURCE, request_key="'other'"),
        "fk_analysis_runs_source_id_repository_sources",
    ),
    "named default branch": (
        _run(_id(23), USER, SOURCE, request_key="'b'", revision_name="'main'"),
        "ck_analysis_runs_revision_name",
    ),
    "branch without a name": (
        _run(_id(23), USER, SOURCE, request_key="'b'", revision_type="'branch'"),
        "ck_analysis_runs_revision_name",
    ),
    "not a commit": (
        "update app.analysis_runs set resolved_commit = 'main'",
        "ck_analysis_runs_commit",
    ),
    "completed without a commit": (
        "update app.analysis_runs set core_status = 'core_completed', completed_at = now()",
        "ck_analysis_runs_completed_has_commit",
    ),
    "config is not an object": (
        "update app.analysis_runs set config = '[]'::jsonb",
        "ck_analysis_runs_config_object",
    ),
    "second identical active run": (
        _run(_id(23), USER, SOURCE),
        "ux_analysis_runs_active_request",
    ),
    "one reservation for two runs": (
        _run(_id(23), USER, SOURCE, request_key="'b'", reservation_id=RESERVATION),
        "uq_analysis_runs_reservation_id",
    ),
    # jobs, attempts, projections
    "unknown job state": ("update app.jobs set state = 'done'", "ck_jobs_state"),
    "unknown stage": ("update app.jobs set stage = 'thinking'", "ck_jobs_stage"),
    "finished without a time": ("update app.jobs set state = 'completed'", "ck_jobs_finished"),
    "cancel without a time": (
        "update app.jobs set state = 'cancel_requested'",
        "ck_jobs_cancel_requested",
    ),
    "second active job": (_job(_id(32)), "ux_jobs_one_active_per_run"),
    "second unfinished attempt": (_attempt(2), "ux_job_attempts_one_unfinished"),
    "attempt number reused": (
        _attempt(1, finished_at="now()", outcome="'failed'"),
        "uq_job_attempts_job_id_number",
    ),
    "finished without an outcome": (
        "update app.job_attempts set finished_at = now()",
        "ck_job_attempts_finished",
    ),
    "projection version twice": (
        _projection(projection_version="1"),
        "uq_graph_projections_run_version",
    ),
    "validated without counts": (
        _projection(status="'validated'"),
        "ck_graph_projections_validated_has_counts",
    ),
    "failed without a code": (
        _projection(status="'failed'"),
        "ck_graph_projections_failed_has_code",
    ),
    # files and snippets
    "parent path": (_file(_id(43), RUN, "a/../b"), "ck_analysis_files_path"),
    "leading parent path": (_file(_id(43), RUN, "../b"), "ck_analysis_files_path"),
    "absolute path": (_file(_id(43), RUN, "/etc/passwd"), "ck_analysis_files_path"),
    "backslash path": (_file(_id(43), RUN, r"a\b"), "ck_analysis_files_path"),
    "empty path": (_file(_id(43), RUN, ""), "ck_analysis_files_path"),
    "path twice": (_file(_id(43), RUN, "src/a.py"), "uq_analysis_files_run_id_path"),
    "snippet of another run's file": (
        _snippet(file_id=OTHER_FILE),
        "fk_source_snippets_run_id_analysis_files",
    ),
    "snippet lines reversed": (_snippet(end_line="0"), "ck_source_snippets_lines"),
    "snippet size mismatch": (_snippet(byte_size="3"), "ck_source_snippets_size"),
    # ledger
    "second refund": (_refund(_id(62)), "uq_usage_events_refunds_id"),
    "refund of another user's unit": (
        _refund(_id(62), OTHER_USER, refunds_id=UNREFUNDED, run_id=UNREFUNDED_RUN),
        "fk_usage_events_refunds_id_usage_events",
    ),
    "refund of nothing": (_refund(_id(62), refunds_id="null"), "ck_usage_events_refund_target"),
    "refund reason on a reservation": (
        _event(_id(52), run_id=SPARE_RUN, reason="'platform_failure'"),
        "ck_usage_events_reason",
    ),
    "idempotency key twice": (
        _event(
            _id(52),
            run_id=SPARE_RUN,
            idempotency_key="'key-00000001'",
            request_fingerprint=DIGEST,
        ),
        "ux_usage_events_idempotency_key",
    ),
    "key without a fingerprint": (
        _event(_id(52), run_id=SPARE_RUN, idempotency_key="'key-00000002'"),
        "ck_usage_events_key_fingerprint",
    ),
    "two reservations for a run": (_event(_id(52)), "ux_usage_events_reservation_per_run"),
    # cleanup
    "same intent twice": (_intent(_id(72)), "uq_cleanup_intents_target"),
    "account intent without a subject": (
        _intent(_id(72), target_type="'account'", target_id=OTHER_USER),
        "ck_cleanup_intents_subject",
    ),
    "done without a time": (
        "update app.cleanup_steps set status = 'done'",
        "ck_cleanup_steps_completed",
    ),
    "unknown store": (_step(store="'s3'"), "ck_cleanup_steps_store"),
}


@pytest.mark.parametrize(("statement", "rule"), VIOLATIONS.values(), ids=VIOLATIONS.keys())
def test_the_database_refuses(seeded: str, statement: str, rule: str) -> None:
    with pytest.raises(IntegrityError, match=rule):
        run_sql(seeded, statement)


def test_a_path_with_dots_inside_a_name_is_accepted(seeded: str) -> None:
    run_sql(seeded, _file(_id(43), RUN, "src/a..b/..hidden/c..py"))


def test_the_same_repository_name_is_allowed_again_once_deleted(seeded: str) -> None:
    run_sql(seeded, f"update app.repository_sources set deleted_at = now() where id = {SOURCE}")
    run_sql(seeded, _source(_id(13), USER))


def test_an_identical_run_is_allowed_once_the_first_has_ended(seeded: str) -> None:
    run_sql(seeded, f"update app.analysis_runs set core_status = 'core_failed' where id = {RUN}")
    run_sql(seeded, _run(_id(23), USER, SOURCE))
