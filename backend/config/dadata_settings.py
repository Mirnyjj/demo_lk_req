import os

DADATA_RATE_LIMITS = {
    "search": (
        int(os.environ.get("DADATA_SEARCH_IP_LIMIT", 30)),
        int(os.environ.get("DADATA_SEARCH_SESSION_LIMIT", 20)),
        int(os.environ.get("DADATA_SEARCH_RATE_WINDOW_SECONDS", 60)),
    ),
    "resolve": (
        int(os.environ.get("DADATA_RESOLVE_IP_LIMIT", 10)),
        int(os.environ.get("DADATA_RESOLVE_SESSION_LIMIT", 5)),
        int(os.environ.get("DADATA_RESOLVE_RATE_WINDOW_SECONDS", 600)),
    ),
}


def load():
    return (
        os.environ.get("DADATA_API_KEY", "").strip(),
        os.environ.get("DADATA_SEARCH_CITY", "").strip() or "Самара",
        DADATA_RATE_LIMITS,
    )
