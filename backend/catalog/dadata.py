import json
import logging
import os
from time import sleep
from urllib import request
from urllib.error import HTTPError, URLError

logger = logging.getLogger(__name__)
SUGGESTION_URL = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/suggest/address"


class AddressProviderUnavailable(Exception):
    pass


class DaData:
    def __init__(self, key, city, fetch):
        self.key = key
        self.city = city
        self.fetch = fetch

    def search(self, query, count):
        if not self.key:
            return []
        upstream = request.Request(
            SUGGESTION_URL,
            data=json.dumps(
                {
                    "query": query,
                    "count": count,
                    "locations": [{"city": self.city}],
                    "from_bound": {"value": "house"},
                    "to_bound": {"value": "house"},
                }
            ).encode(),
            headers={
                "Authorization": f"Token {self.key}",
                "Accept": "application/json",
                "Content-Type": "application/json; charset=utf-8",
            },
        )
        for attempt in range(2):
            try:
                with self.fetch(upstream, timeout=2.5) as response:
                    payload = json.load(response)
                suggestions = (
                    payload.get("suggestions") if isinstance(payload, dict) else None
                )
                if not isinstance(suggestions, list):
                    raise ValueError("Invalid suggestions")
                return [item for item in suggestions if isinstance(item, dict)]
            except HTTPError as error:
                logger.warning("DaData returned HTTP %s", error.code)
                if error.code < 500:
                    break
            except (URLError, TimeoutError) as error:
                logger.warning("DaData failed: %s", type(error).__name__)
            except ValueError:
                logger.warning("DaData returned an invalid response")
                break
            if attempt == 0:
                sleep(0.25)
        raise AddressProviderUnavailable


def address_provider():
    return DaData(
        os.environ.get("DADATA_API_KEY", "").strip(),
        os.environ.get("DADATA_SEARCH_CITY", "Самара").strip() or "Самара",
        request.urlopen,
    )
