import http.cookiejar
import json
import time
import urllib.parse
import urllib.request
import uuid


def user_requests(index: int, base_url: str, searches: int) -> tuple:
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )

    def request(path, data=None, headers=None):
        body = json.dumps(data).encode() if data is not None else None
        request_headers = {"Accept": "application/json", **(headers or {})}
        if body is not None:
            request_headers["Content-Type"] = "application/json"
        call = urllib.request.Request(
            base_url.rstrip("/") + path, data=body, headers=request_headers
        )
        started = time.perf_counter()
        with opener.open(call, timeout=10) as response:
            payload = json.load(response)
            status = response.status
        return payload, (time.perf_counter() - started) * 1000, status

    session, _, _ = request("/api/v1/public/session")
    search_times = []
    for _ in range(searches):
        houses, elapsed, _ = request(
            "/api/v1/public/addresses?" + urllib.parse.urlencode({"q": "Солнечная"})
        )
        if not houses:
            raise RuntimeError("Load scenario needs seeded Солнечная addresses")
        search_times.append(elapsed)
    key = str(uuid.uuid4())
    _, post_time, status = request(
        "/api/v1/public/reports",
        {
            "building_id": houses[index % len(houses)]["id"],
            "description": "Батареи холодные. Нагрузочная проверка.",
            "service": "HEATING",
            "service_choice_confirmed": False,
        },
        {"X-CSRFToken": session["csrf_token"], "Idempotency-Key": key},
    )
    if status != 201:
        raise RuntimeError(f"Expected a new report, received HTTP {status}")
    return search_times, post_time, key
