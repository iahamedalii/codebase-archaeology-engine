"""Phase 5 settings, and the guards that keep development scaffolding out of production."""

from types import SimpleNamespace
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.application.job_errors import PermanentJobError
from app.application.job_runner import JobContext
from app.config import Settings
from app.workers.rehearsal import REHEARSAL_COMMIT, rehearsal_handler
from app.workers.runtime import default_registry

PRODUCTION: dict[str, Any] = {
    "env": "production",
    "supabase_url": "https://project.supabase.co",
    "database_url": "postgresql://u:p@db.example.test:5432/app",
}


def test_phase_5_defaults_are_conservative() -> None:
    s = Settings(_env_file=None)
    assert s.analysis_submission_enabled is False
    assert s.redis_url is None
    assert (s.job_max_attempts, s.job_lease_seconds, s.job_heartbeat_seconds) == (3, 60, 15)
    assert (s.max_active_runs_per_user, s.max_backlog) == (1, 20)
    assert s.redis_namespace == "cae:development"


@pytest.mark.parametrize(
    "url",
    ["http://:hunter2@localhost:6379", "localhost:6379", "redis://", "memcached://:hunter2@h"],
)
def test_a_redis_url_must_look_like_one_and_the_error_never_shows_it(url: str) -> None:
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, redis_url=url)

    assert "hunter2" not in str(error.value)  # a password in a bad URL is not echoed back


def test_the_redis_url_is_a_secret() -> None:
    s = Settings(_env_file=None, redis_url="redis://:hunter2@localhost:6379/0")
    assert "hunter2" not in repr(s) and "hunter2" not in str(s.model_dump())


def test_the_heartbeat_must_leave_room_for_a_missed_beat() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, job_lease_seconds=20, job_heartbeat_seconds=15)


def test_the_retry_ceiling_cannot_be_below_its_base() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, job_retry_base_seconds=60, job_retry_max_seconds=30)


def test_a_remote_redis_in_production_must_use_tls() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, redis_url="redis://cache.example.test:6379/0", **PRODUCTION)
    ok = Settings(_env_file=None, redis_url="rediss://cache.example.test:6380/0", **PRODUCTION)
    assert ok.redis_url is not None


def test_a_redis_on_the_same_machine_needs_no_tls_in_production() -> None:
    assert Settings(_env_file=None, redis_url="redis://localhost:6379/0", **PRODUCTION).redis_url


def test_switching_submission_on_requires_a_queue() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, analysis_submission_enabled=True)
    assert Settings(
        _env_file=None, analysis_submission_enabled=True, redis_url="redis://localhost:6379/0"
    ).analysis_submission_enabled


@pytest.mark.parametrize("prefix", ["", "Upper", "has space", "-lead", "x" * 40])
def test_the_redis_key_prefix_is_restricted(prefix: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, redis_key_prefix=prefix)


def _dispatched(settings: Settings, config: dict[str, object]) -> list[str]:
    """Run the registered analysis handler and say whether it reached the real acquisition."""
    used: list[str] = []
    registry = default_registry(settings, lambda _context: used.append("acquisition"))
    registry.handlers["analysis"](cast(JobContext, _Context(config)))
    return used


@pytest.mark.parametrize(("env", "allowed"), [("development", True), ("test", False)])
def test_the_rehearsal_handler_is_allowed_only_in_development(env: str, allowed: bool) -> None:
    s = Settings(_env_file=None, env=env)

    assert s.rehearsal_allowed is allowed
    assert (_dispatched(s, {"rehearsal": True, "stage_seconds": 0}) == []) is allowed


def test_an_ordinary_run_is_acquired_even_in_development() -> None:
    assert _dispatched(Settings(_env_file=None, env="development"), {}) == ["acquisition"]


def test_production_never_runs_the_rehearsal_handler() -> None:
    s = Settings(_env_file=None, **PRODUCTION)

    assert s.rehearsal_allowed is False
    assert _dispatched(s, {"rehearsal": True}) == ["acquisition"]


# --- the rehearsal handler itself ----------------------------------------------------------------


class _Context:
    def __init__(self, config: dict[str, object]) -> None:
        self.claim = SimpleNamespace(config=config)
        self.stages: list[str] = []
        self.commit: str | None = None

    def enter_stage(self, stage: str) -> None:
        self.stages.append(stage)

    def checkpoint(self) -> None:
        return None

    def record_commit(self, commit: str) -> None:
        self.commit = commit


def _handle(config: dict[str, object]) -> _Context:
    context = _Context(config)
    rehearsal_handler(cast(JobContext, context))
    return context


def test_the_rehearsal_handler_refuses_a_run_that_was_not_created_as_a_rehearsal() -> None:
    configs: list[dict[str, object]] = [{}, {"rehearsal": False}, {"rehearsal": "yes"}]
    for config in configs:
        with pytest.raises(PermanentJobError) as refused:
            _handle(config)
        assert refused.value.code == "PIPELINE_NOT_AVAILABLE"
        assert refused.value.user_caused is False


def test_a_rehearsal_walks_the_stages_and_ends_with_a_hash_git_can_never_produce() -> None:
    context = _handle({"rehearsal": True, "stage_seconds": 0})

    assert context.stages == [
        "acquiring",
        "inventory",
        "parsing",
        "analysis",
        "persistence",
        "cleanup",
    ]
    assert context.commit == REHEARSAL_COMMIT == "0" * 40


def test_a_rehearsal_with_an_unknown_outcome_is_refused() -> None:
    with pytest.raises(PermanentJobError):
        _handle({"rehearsal": True, "outcome": "explode", "stage_seconds": 0})


# --- hosting guards (D-029: no paid service without approval) -------------------------------------


def test_render_blueprint_contains_no_worker_and_nothing_that_is_not_free() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parents[2] / "render.yaml").read_text(encoding="utf-8")
    # A list item reads "- type: web": drop the dash before looking at the key.
    lines = [line.split("#")[0].strip().removeprefix("- ").strip() for line in text.splitlines()]

    plans = [line for line in lines if line.startswith("plan:")]
    kinds = [line for line in lines if line.startswith("type:")]
    assert plans and all(line == "plan: free" for line in plans)
    assert kinds == ["type: web"]  # a worker or a Key Value store would be billed: see PHASE 6 gate
