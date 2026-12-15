"""Guard rails for the deployment configuration (ADR-0010 to ADR-0012, D-029 to D-034).

These parse the real files in the repository, so a later edit that would, for example, add a second
automatic deployment path or leak a secret into a workflow fails here instead of in production.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.config import Settings

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def _yaml(path: Path) -> dict[Any, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _triggers(workflow: dict[Any, Any]) -> set[str]:
    # PyYAML (YAML 1.1) reads the bare key `on` as the boolean True.
    on = workflow.get("on", workflow.get(True))
    return set(on) if isinstance(on, dict) else {str(on)}


def _jsonc(path: Path) -> dict[str, Any]:
    text = re.sub(r"^\s*//.*$", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    data = json.loads(text)
    assert isinstance(data, dict)
    return data


# --- Render ------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def render_service() -> dict[str, Any]:
    blueprint = _yaml(ROOT / "render.yaml")
    assert len(blueprint["services"]) == 1, "the API is the only service Render hosts"
    service: dict[str, Any] = blueprint["services"][0]
    return service


def test_render_deploys_only_when_the_workflow_says_so(render_service: dict[str, Any]) -> None:
    assert render_service["autoDeployTrigger"] == "off"
    assert "pullRequestPreviewsEnabled" not in render_service  # no preview environments (D-034)


def test_render_is_the_free_docker_web_service_for_the_api(render_service: dict[str, Any]) -> None:
    assert render_service["type"] == "web"
    assert render_service["runtime"] == "docker"
    assert render_service["plan"] == "free"  # a paid plan needs the owner's approval first (D-029)
    assert (ROOT / render_service["dockerfilePath"]).is_file()
    assert render_service["healthCheckPath"] == "/api/v1/health"
    assert render_service["branch"] == "main"


def test_render_environment_never_trusts_forwarded_headers_and_commits_no_secrets(
    render_service: dict[str, Any],
) -> None:
    env = {item["key"]: item for item in render_service["envVars"]}
    assert env["CAE_TRUSTED_PROXY_COUNT"]["value"] == "0"
    assert env["CAE_ENV"]["value"] == "production"
    # The CORS origin depends on the owner's Cloudflare account: entered in the dashboard.
    assert env["CAE_CORS_ALLOWED_ORIGINS"] == {"key": "CAE_CORS_ALLOWED_ORIGINS", "sync": False}
    for item in env.values():
        assert "value" in item or item.get("sync") is False


def test_every_render_variable_is_a_real_setting(render_service: dict[str, Any]) -> None:
    fields = set(Settings.model_fields)
    for item in render_service["envVars"]:
        key = item["key"]
        assert key.startswith("CAE_")
        assert key.removeprefix("CAE_").lower() in fields, f"{key} is not a Settings field"


# --- the deploy workflow -----------------------------------------------------------------


@pytest.fixture(scope="module")
def deploy() -> dict[Any, Any]:
    return _yaml(WORKFLOWS / "deploy.yml")


def test_the_deploy_workflow_has_exactly_one_trigger_and_it_is_manual(
    deploy: dict[Any, Any],
) -> None:
    assert _triggers(deploy) == {"workflow_dispatch"}


def test_the_deploy_workflow_is_read_only_and_serialised(deploy: dict[Any, Any]) -> None:
    assert deploy["permissions"] == {"contents": "read"}
    assert deploy["concurrency"]["group"] == "deploy-production"
    assert deploy["concurrency"]["cancel-in-progress"] is False


def test_deploying_waits_for_ci_and_for_the_production_environment(deploy: dict[Any, Any]) -> None:
    jobs = deploy["jobs"]
    assert jobs["ci"]["uses"] == "./.github/workflows/ci.yml"
    assert set(jobs["deploy"]["needs"]) == {"resolve", "ci"}
    assert jobs["deploy"]["environment"]["name"] == "production"
    # Exactly one job uses the environment, so a single approval covers the whole deployment.
    assert [n for n, j in jobs.items() if "environment" in j] == ["deploy"]


def test_the_deploy_workflow_only_runs_from_main_and_only_for_commits_on_main(
    deploy: dict[Any, Any],
) -> None:
    text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    assert "refs/heads/main" in text
    assert "merge-base --is-ancestor" in text


def test_user_input_reaches_the_shell_only_through_an_environment_variable() -> None:
    text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    uses = [line.strip() for line in text.splitlines() if "${{ inputs." in line]
    assert uses, "expected the ref input to be used"
    assert all(line.startswith("INPUT_REF: ${{ inputs.ref }}") for line in uses), uses


def test_deployment_secrets_exist_only_in_the_deploy_workflow() -> None:
    expected = {
        "RENDER_DEPLOY_HOOK_URL",
        "CLOUDFLARE_API_TOKEN",
        "CLOUDFLARE_ACCOUNT_ID",
        "MIGRATION_DATABASE_URL",
    }
    deploy_text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    assert expected <= set(re.findall(r"secrets\.([A-Z_]+)", deploy_text))
    for workflow in WORKFLOWS.glob("*.yml"):
        if workflow.name == "deploy.yml":
            continue
        text = workflow.read_text(encoding="utf-8")
        assert "secrets." not in text.replace("secrets.GITHUB_TOKEN", ""), workflow.name
        assert "environment:" not in text, workflow.name


def test_the_deploy_hook_url_is_never_hard_coded_or_echoed() -> None:
    deploy_text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    assert "api.render.com/deploy" not in deploy_text
    assert not re.search(r"echo[^\n]*RENDER_DEPLOY_HOOK_URL", deploy_text)
    assert not re.search(r"echo[^\n]*CLOUDFLARE_API_TOKEN", deploy_text)


def test_the_deploy_pins_the_api_deploy_to_the_commit_and_proves_it() -> None:
    text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    assert "&ref=${SHA}" in text
    assert "--expect-commit" in text


# --- identity and database (ADR-0013) ----------------------------------------------------


def test_the_database_is_migrated_before_the_new_api_is_deployed() -> None:
    text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    assert text.index("alembic upgrade head") < text.index("-X POST")
    assert "alembic downgrade" not in text


def test_migrations_never_run_when_the_api_starts() -> None:
    for name in ("Dockerfile", "gunicorn.conf.py"):
        text = (ROOT / "backend" / name).read_text(encoding="utf-8")
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        assert "alembic upgrade" not in code, name


def test_only_a_publishable_key_may_be_built_into_the_frontend() -> None:
    text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    assert "sb_publishable_*" in text
    assert "service_role" not in text
    assert "sb_secret" not in text


def test_the_runtime_database_role_cannot_change_the_schema() -> None:
    sql = (ROOT / "backend" / "sql" / "runtime_role.sql").read_text(encoding="utf-8")
    statements = "\n".join(line for line in sql.splitlines() if not line.startswith("--")).lower()
    assert "grant select, insert, update on app.users to cae_app" in statements
    for forbidden in ("all privileges", "grant all", "superuser", "create on schema"):
        assert forbidden not in statements
    # Look at the privilege list of each grant: a column such as deleted_at may be named after it.
    granted = re.findall(r"\bgrant\s+(.*?)\s+on\s", statements, flags=re.DOTALL)
    assert granted
    for privileges in granted:
        words = set(re.findall(r"[a-z]+", re.sub(r"\(.*?\)", "", privileges)))
        assert words <= {"select", "insert", "update", "usage"}, privileges


# --- CI ----------------------------------------------------------------------------------


def test_ci_can_be_called_but_never_deploys() -> None:
    ci_text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    ci = _yaml(WORKFLOWS / "ci.yml")
    assert {"push", "pull_request", "workflow_call"} <= _triggers(ci)
    assert ci["permissions"] == {"contents": "read"}
    assert "RENDER_DEPLOY_HOOK" not in ci_text
    assert "wrangler deploy" not in ci_text.replace("wrangler deploy --dry-run", "")


def test_no_workflow_other_than_deploy_can_start_a_deployment() -> None:
    for workflow in WORKFLOWS.glob("*.yml"):
        data = _yaml(workflow)
        triggers = _triggers(data)
        assert "pull_request_target" not in triggers, workflow.name
        if workflow.name != "deploy.yml":
            assert "workflow_run" not in triggers, workflow.name


# --- Cloudflare --------------------------------------------------------------------------


def test_the_frontend_is_assets_only_with_spa_routing_and_no_account_baked_in() -> None:
    config = _jsonc(ROOT / "frontend" / "wrangler.jsonc")
    assert config["assets"] == {
        "directory": "./dist",
        "not_found_handling": "single-page-application",
    }
    assert "main" not in config, "no Worker script: assets only (D-030)"
    assert "account_id" not in config, "the account comes from CLOUDFLARE_ACCOUNT_ID"
    assert "routes" not in config


def test_the_static_headers_file_sets_the_baseline_security_headers() -> None:
    headers = (ROOT / "frontend" / "public" / "_headers").read_text(encoding="utf-8")
    assert "X-Content-Type-Options: nosniff" in headers
    assert "X-Frame-Options: DENY" in headers
    assert "Referrer-Policy:" in headers
    assert "/assets/*" in headers
    assert "immutable" in headers


def test_wrangler_is_a_locked_exact_version() -> None:
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    version = package["devDependencies"]["wrangler"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
    assert lock["packages"]["node_modules/wrangler"]["version"] == version


# --- container and templates -------------------------------------------------------------


def test_the_container_runs_gunicorn_from_its_config_as_a_non_root_user() -> None:
    dockerfile = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "gunicorn.conf.py" in dockerfile
    assert '"--config", "gunicorn.conf.py"' in dockerfile
    assert re.search(r"^USER\s+(?!root)\S+", dockerfile, flags=re.MULTILINE)


def test_local_and_deploy_only_files_stay_out_of_git() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", ".wrangler/", ".dev.vars", "node_modules/"):
        assert pattern in ignored, pattern


def test_every_setting_in_the_env_template_is_a_real_setting() -> None:
    fields = set(Settings.model_fields)
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    keys = set(re.findall(r"^#?\s*(CAE_[A-Z_]+)=", template, flags=re.MULTILINE))
    assert keys, "expected CAE_ settings in .env.example"
    for key in keys:
        assert key.removeprefix("CAE_").lower() in fields, key


def test_the_env_template_defaults_are_the_safe_ones() -> None:
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"^CAE_TRUSTED_PROXY_COUNT=0$", template, flags=re.MULTILINE)
    assert re.search(r"^CAE_LOG_FORWARDED_HEADERS=false$", template, flags=re.MULTILINE)
    assert not re.search(r"^CAE_CORS_ALLOWED_ORIGINS=", template, flags=re.MULTILINE)


def test_proxy_procedure_outputs_cannot_be_committed_or_shipped() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "probe-*.json" in ignored
    assert "render-logs*" in ignored


def test_ci_fails_when_the_container_logs_an_error() -> None:
    # The image's user has no home directory; gunicorn once logged an ERROR about it at every start
    # (control socket, ADR-0010) and only a container-level check can see that.
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert "docker logs cae-api" in text
    assert "\\[ERROR\\]" in text
    assert "Control server error" in text
