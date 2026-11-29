"""Read-only smoke checks for the deployed HTTP application."""

import argparse
import json
import sys
import urllib.error
import urllib.request


class SmokeFailure(RuntimeError):
    pass


def check_endpoint(base: str, path: str, expected: int = 200) -> dict:
    request = urllib.request.Request(base.rstrip("/") + path)
    try:
        response = urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    except (urllib.error.URLError, TimeoutError) as error:
        raise SmokeFailure(f"Connection failed: {path}") from error
    with response:
        if response.status != expected:
            raise SmokeFailure(f"{path}: HTTP {response.status}, expected {expected}")
        try:
            payload = json.load(response)
        except (ValueError, UnicodeError) as error:
            raise SmokeFailure(f"{path}: invalid JSON response") from error
    if not isinstance(payload, dict):
        raise SmokeFailure(f"{path}: expected JSON object")
    return payload


def check_security_headers(base: str, path: str) -> None:
    request = urllib.request.Request(base.rstrip("/") + path)
    try:
        response = urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    except (urllib.error.URLError, TimeoutError) as error:
        raise SmokeFailure(f"Connection failed: {path}") from error
    with response:
        if response.status != 200:
            raise SmokeFailure(f"{path}: HTTP {response.status}, expected 200")
        required = {
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
        }
        missing = [
            name for name, value in required.items()
            if response.headers.get(name) != value
        ]
        if missing:
            raise SmokeFailure(f"{path}: required security headers are missing")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    endpoints = (
        ("/api/v1/health/live", 200),
        ("/api/v1/health/ready", 200),
        ("/api/v1/public/session", 200),
        ("/api/v1/dispatch/incidents", 401),
        ("/api/v1/public/reports/invalid/status", 404),
        ("/api/v1/public/addresses?q=a", 400),
    )
    for path, status in endpoints:
        try:
            check_endpoint(args.base_url, path, status)
        except SmokeFailure as error:
            print(f"FAIL {error}", file=sys.stderr)
            return 1
        print(f"PASS {path}: {status}")
    for path in ("/", "/report/security-check"):
        try:
            check_security_headers(args.base_url, path)
        except SmokeFailure as error:
            print(f"FAIL {error}", file=sys.stderr)
            return 1
        print(f"PASS security headers {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
