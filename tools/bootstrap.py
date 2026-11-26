"""Create local synthetic-demo settings without overwriting existing secrets."""

import argparse
import os
import secrets
from pathlib import Path


def write_environment(root: Path) -> bool:
    password = secrets.token_urlsafe(24)
    values = {
        "POSTGRES_DB": "heat_dispatcher",
        "POSTGRES_USER": "heat",
        "POSTGRES_PASSWORD": password,
        "POSTGRES_PORT": "55432",
        "REDIS_PORT": "16379",
        "DATABASE_URL": f"postgresql://heat:{password}@127.0.0.1:55432/heat_dispatcher",
        "REDIS_URL": "redis://127.0.0.1:16379/0",
        "REPORT_TRUSTED_PROXIES": "172.30.0.10/32",
        "NGINX_PROXY_IP": "172.30.0.10",
        "COMPOSE_NETWORK_SUBNET": "172.30.0.0/24",
        "DADATA_SEARCH_IP_LIMIT": "30",
        "DADATA_SEARCH_SESSION_LIMIT": "20",
        "DADATA_SEARCH_RATE_WINDOW_SECONDS": "60",
        "DADATA_RESOLVE_IP_LIMIT": "10",
        "DADATA_RESOLVE_SESSION_LIMIT": "5",
        "DADATA_RESOLVE_RATE_WINDOW_SECONDS": "600",
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(48),
        "DJANGO_DEBUG": "0",
        "DJANGO_COOKIE_SECURE": "0",
        "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost,web,testserver",
        "DJANGO_CSRF_TRUSTED_ORIGINS": (
            "http://127.0.0.1:5173,http://localhost:5173,"
            "http://127.0.0.1:8080,http://localhost:8080"
        ),
        "DEMO_DISPATCHER1_USERNAME": "dispatcher_one",
        "DEMO_DISPATCHER1_PASSWORD": secrets.token_urlsafe(24),
        "DEMO_DISPATCHER2_USERNAME": "dispatcher_two",
        "DEMO_DISPATCHER2_PASSWORD": secrets.token_urlsafe(24),
    }
    try:
        descriptor = os.open(root / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write("".join(f"{key}={value}\n" for key, value in values.items()))
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    args = parser.parse_args()
    created = write_environment(args.root.resolve())
    print(
        "Created .env with random secrets." if created else "Existing .env preserved."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
