import math


def p95(values: list[float]) -> float:
    if not values:
        raise ValueError("No measurements")
    return sorted(values)[math.ceil(len(values) * 0.95) - 1]


def summarize(
    search_ms: list[float], post_ms: list[float], processing_seconds: list
) -> dict:
    if not processing_seconds:
        raise ValueError("No processing measurements")
    search = p95(search_ms)
    post = p95(post_ms)
    completed = sum(value is not None and value <= 5 for value in processing_seconds)
    fraction = completed / len(processing_seconds)
    processing = p95(
        [value if value is not None else math.inf for value in processing_seconds]
    )
    return {
        "search_p95_ms": round(search, 3),
        "post_p95_ms": round(post, 3),
        "processing_p95_seconds": round(processing, 3)
        if math.isfinite(processing)
        else None,
        "processed_within_5s_fraction": fraction,
        "targets_met": search <= 500 and post <= 800 and fraction >= 0.95,
    }
