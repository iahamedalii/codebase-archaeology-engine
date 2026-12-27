"""``python -m app.workers.graph setup``: create Neo4j's constraints and indexes (ADR-0019).

A deliberate step, like a database migration, and safe to repeat. Run it once for a new graph
database, and again after removing its data. ``python scripts/dev.py graph`` does this for the
local one.
"""

import argparse
import sys
import time

from app.application.graph_store import GraphStoreError
from app.composition import build_graph_store
from app.config import load_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.workers.graph")
    parser.add_argument("command", choices=["setup"])
    parser.add_argument(
        "--wait", type=int, default=60, help="seconds to wait for the database to answer"
    )
    args = parser.parse_args(argv)
    store = build_graph_store(load_settings())
    if store is None:
        print("No graph database configured: set CAE_NEO4J_URI and CAE_NEO4J_PASSWORD.")
        return 1
    deadline = time.monotonic() + args.wait
    try:
        while True:
            try:
                store.ensure_schema()
                break
            except GraphStoreError:
                if time.monotonic() >= deadline:
                    print(
                        "Neo4j did not answer. Is it running, and is the password the one it was "
                        "first started with?"
                    )
                    return 1
                time.sleep(2)
    finally:
        store.close()
    print("Graph constraints and indexes are in place.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
