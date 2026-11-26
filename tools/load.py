"""Measure the demo HTTP profile against actual PostgreSQL processing marks."""

import argparse
import json
import platform
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import UTC, datetime
from pathlib import Path

from load_http import user_requests
from load_metrics import summarize
from load_observe import dataset_counts, initialize_database, wait_for_processing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--users", type=int, default=20)
    parser.add_argument("--searches-per-user", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path("docs/performance.json"))
    args = parser.parse_args()
    if args.users < 1 or args.searches_per_user < 1:
        parser.error("users and searches-per-user must be positive")
    initialize_database()
    counts = dataset_counts()
    if counts["buildings"] < 500 or counts["reports"] < 10000:
        parser.error(
            "Run seed_demo and seed_load before measuring the acceptance profile"
        )
    start_barrier = Barrier(args.users)
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        outcomes = list(
            pool.map(
                lambda index: user_requests(
                    index, args.base_url, args.searches_per_user, start_barrier
                ),
                range(args.users),
            )
        )
    processing, states = wait_for_processing([item[2] for item in outcomes])
    result = {
        "measured_at": datetime.now(UTC).isoformat(),
        "environment": {
            "platform": platform.platform(),
            "observer_python": platform.python_version(),
        },
        "profile": {
            "users": args.users,
            "search_requests": args.users * args.searches_per_user,
            "new_reports": args.users,
            "dataset_before": counts,
            "method": "HTTP round trip; nearest-rank p95; received_at to atomic processed_at",
        },
        "states_after_processing": states,
        **summarize(
            [value for item in outcomes for value in item[0]],
            [item[1] for item in outcomes],
            processing,
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["targets_met"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
