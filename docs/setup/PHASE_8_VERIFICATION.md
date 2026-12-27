# Phase 8 verification (your machine)

About 30 to 45 minutes. Needs Docker Desktop, with about 1 GB more memory free for Neo4j (an
estimate). Nothing to sign up for and nothing paid. PowerShell, from the repository folder.

## 1. Update the folder
Copy the snapshot over your folder as before, then:
```powershell
python scripts/snapshot.py verify   # before editing anything
python scripts/dev.py setup         # installs neo4j 6.4.1 and pytz
python scripts/dev.py db
python scripts/dev.py redis
python scripts/dev.py migrate       # to 0007
```

## 2. Start Neo4j
Add to `.env` (the password is yours: at least 8 characters, local only):
```
CAE_NEO4J_URI=bolt://127.0.0.1:17687
CAE_NEO4J_PASSWORD=choose-something-local
```
```powershell
python scripts/dev.py graph
```
Expected: the image downloads once, the container becomes healthy, then
`Graph constraints and indexes are in place.`
Errors: a port refused by Windows: set `CAE_LOCAL_NEO4J_PORT` / `CAE_LOCAL_NEO4J_HTTP_PORT` (and the
port in `CAE_NEO4J_URI`). "Neo4j did not answer" after changing the password: the old one is stored in
the volume; `docker compose rm -sf neo4j` then `docker volume rm <project>_cae-neo4j`.

## 3. All checks (the gate tests run here)
```powershell
python scripts/dev.py check
python scripts/verify_phase0.py
```
Expected: the line `Graph tests will use the local Neo4j at bolt://127.0.0.1:17687`, then backend
**874 passed, 4 skipped** (878 tests; the 4 are the Windows-only skips you saw before), frontend
**79 passed**. No graph test is skipped.
**This is the first time the queries run against a real Neo4j.** If anything in
`test_graph_store_contract.py`, `test_graph_jobs.py` or `test_api_graph.py` fails on `[neo4j]`,
send the output.

## 4. A real repository
Terminals: `dev.py worker`, `dev.py api`, `dev.py web`. Restart any that were already running.
1. Open a completed run from before (for example `curl/curl`): within about a minute of the worker
   starting, "Dependency graph" should go to **Built** (backfill, without re-fetching the repository).
2. Submit `numpy/numpy`. The run completes first; the graph line then shows waiting, being built,
   **Built**. Note roughly how long the graph took.
3. In the Neo4j Browser (<http://127.0.0.1:17474>, user `neo4j`, your password):
   ```cypher
   MATCH (p:Projection) RETURN p.analysis_id, p.nodes, p.edges;
   MATCH (a:File)-[r:IMPORTS]->(b:File) RETURN a, r, b LIMIT 25;
   ```
   Nodes show ids and kinds only, never names or code.
4. The API (take `<run>` from the page address, `<token>` from your browser's network tab; do not
   paste the token anywhere else):
   ```powershell
   $h = @{ Authorization = "Bearer <token>" }
   $g = Invoke-RestMethod -Headers $h "http://127.0.0.1:5000/api/v1/analyses/<run>/graph?limit=5"
   $g.nodes | Format-Table path, imports
   $id = $g.nodes[0].id
   (Invoke-RestMethod -Headers $h "http://127.0.0.1:5000/api/v1/analyses/<run>/graph/expand?node_id=$id&direction=in&types=IMPORTS").nodes | Format-Table path
   ```
   Expected: the most imported files by name; then the files that import the first one. Spot-check one
   against the file's import list on the page.

## 5. Failure, rebuild, deletion
1. `docker compose stop neo4j`. Submit a small repository (`pallets/click`). It
   **completes** normally; the graph line waits, then says it could not be built. Usage shows the run
   charged once.
2. `python scripts/dev.py graph`. Within about two minutes the sweeper rebuilds it (or press
   **Retry graph**). No repository is fetched again.
3. Wipe: `docker compose rm -sf neo4j`, `docker volume rm <project>_cae-neo4j`
   (`docker volume ls` shows the name), `python scripts/dev.py graph`. Within about 7 minutes built
   runs return to **Built** by themselves (a built graph is rechecked every 5 minutes).
4. Delete one run on its page. After a few seconds, in the Browser:
   `MATCH (n:CodeNode {analysis_id: '<run>'}) RETURN count(n);` returns 0.

## 6. Without Neo4j (how production behaves)
Comment out `CAE_NEO4J_URI`, restart worker and API, submit a small repository: it completes, the graph
line says **Not built**, `/graph` answers 503 with `not_configured`. Restore the line afterwards: the
run is then built by itself.

## 7. Commit, push, deploy
CI's backend job now starts Neo4j and fails if a graph test is skipped. Deploy as usual (migration
`0007`; no new variables). Live smoke test as usual; submission stays off.

## What to send back
`dev.py check` summary (passed/skipped), the graph time for numpy, the results of section 5, and CI's
result.
