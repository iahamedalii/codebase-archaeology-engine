# ADR-0012: One manual deployment pipeline, approval gate and rollback

- **Status:** Accepted (approved by the user 2026-12-05 as D-033)
- **Date:** 2026-12-05
- **Phase:** 2
- **Approval:** required and given
- **Related:** D-033; Doc 03 s18; Doc 07 s4 step 9, s8; ADR-0010, ADR-0011

## Context
The owner wants one coherent deployment process that cannot accidentally deploy twice (for example through a provider's Git integration and GitHub Actions at the same time), with a human approval gate, and a verified description of what GitHub's free plan allows.

## Decision
**One mechanism.** `.github/workflows/deploy.yml`, trigger `workflow_dispatch` only. Nothing else deploys:
- Render: `autoDeployTrigger: "off"` in `render.yaml`; the service is deployed only through its **deploy hook**, always with `ref=<commit>`. (Render creates the service with an initial deploy of `main`; that one is expected.)
- Cloudflare: no Git integration ("Workers Builds") is connected; deployment is `wrangler deploy` from the workflow.
- Guard tests (`tests/test_deployment_config.py`) fail if the Render trigger changes, if the deploy workflow gains another trigger, if a secret appears outside it, or if the hook URL is echoed or committed. Mutation-tested (TE-025).

**Job order.** `resolve` (must run from `main`; the commit must be a full 40-hex SHA that is an ancestor of `origin/main`; the optional input passes through an environment variable, never interpolated into a script) then `ci` (the same `ci.yml`, via `workflow_call`, on that exact commit) then `deploy`, which waits for approval of the `production` Environment and then: checks the environment is configured; triggers the Render hook with `ref`; waits until `/api/v1/health` reports that commit (`smoke_test.py --api-only`); builds the frontend with `VITE_API_BASE_URL` and `VITE_HOSTING_TIER`; runs `wrangler deploy --tag --message`; runs the full smoke test. The API deploys first, so a failed API deploy leaves the frontend untouched; API changes must stay backward compatible (`/api/v1`).

**Approval gate, verified against GitHub's documentation.** Environments, required reviewers and environment secrets are available on GitHub Free **for public repositories only**. If the repository ever becomes private on the Free plan, the protection rules and environment secrets stop working and the deploy would fail (a paid GitHub plan would then be needed, which requires approval, D-029). The repository is public (owner's confirmation, 2026-12-05). Settings: required reviewer = the owner; **"Prevent self-review" must stay off** (the owner is the only reviewer, otherwise nobody could approve); deployment branches limited to `main`; secrets and variables stored on the Environment. Because one person both starts and approves, the approval is a deliberate second confirmation, not separation of duties. Its real value is that the Environment's secrets are released only after approval and only to runs from `main`, and CI runs before the approval is requested.

**Rollback.** Run the workflow again with an earlier commit of `main` as input. This redeploys the API at that commit (hook `ref`), proves it with the smoke test, rebuilds and redeploys the frontend from that commit. Faster provider-side options: Render's dashboard rollback (to a recent previous deploy) and Cloudflare's dashboard rollback for the Worker; these were **not** exercised. Limits: commits from before this phase cannot be deployed with this workflow (no `commit` in `/health`, no Wrangler config).

## Alternatives considered
Provider Git integrations (Render auto-deploy, Cloudflare Workers Builds, Vercel Git): rejected, they deploy on push and bypass CI and approval. `cloudflare/wrangler-action`: rejected to avoid a third-party action holding the token; the locked, pinned Wrangler in `package-lock.json` is used instead. One environment-protected job per provider: rejected, it would need two approvals per deployment.

## Consequences
Slower and more manual than auto-deploy by design. A free Render build plus cold start can take many minutes (the API wait is 15 minutes). Secrets: `RENDER_DEPLOY_HOOK_URL`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`; variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`. The Cloudflare token should be scoped to this account and given an expiry; rotation steps are in the runbook. Workflow action versions (`@v7`) were verified on 2026-12-03 and are not pinned to SHAs (hardening in Phase 13).

## Verification
`actionlint` (with shellcheck) clean on both workflows; guard tests; mutation tests; every script the workflow calls was run locally. **Not run (as of the original decision):** GitHub Actions execution, the approval gate, the Render hook, `wrangler deploy` against Cloudflare.

**Update 2026-12-07 (owner's reports, TE-033 to TE-036):** all of these ran. The workflow was dispatched on `main`, CI passed, the `production` approval was requested and granted, the Render hook deployed commit `615e080e045a5a8007487fd60cc72d15fadadba7` (proven by `/health`), `wrangler deploy` published the Worker, and the final smoke step ran. That step failed 4 of 13 checks because the script's default client identity was rejected by Cloudflare (KI-16, D-039); the pipeline's ordering, approval and API proof worked as designed. Rollback has not been rehearsed. The owner performs and reports these (`docs/setup/DEPLOYMENT.md`, `PHASE_2_VERIFICATION.md`).

## Affected artifacts
`.github/workflows/deploy.yml`, `.github/workflows/ci.yml`, `render.yaml`, `scripts/smoke_test.py`, `backend/tests/test_deployment_config.py`.
