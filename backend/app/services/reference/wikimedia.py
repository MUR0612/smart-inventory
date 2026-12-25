"""The only outbound HTTP client used by reference lookups."""

import http.client
import json
import threading
import time
from contextlib import closing
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit

from .cache import JSON_LIMIT

WIKIDATA = "www.wikidata.org"
COMMONS = "commons.wikimedia.org"
QID = r"^Q[1-9][0-9]{0,19}$"
USER_AGENT = "DCMS-SmartCatalog/1.1 (personal local collection tool)"
_HOSTS = {WIKIDATA, COMMONS, "upload.wikimedia.org", "thumb.wikimedia.org"}
_REDIRECTS = {301, 302, 303, 307, 308}
_TIMEOUT = 8


class Unavailable(Exception):
    """The lookup could not be completed. Deliberately carries no request data."""


class Wikimedia:
    def __init__(self):
        self._lock = threading.Lock()
        self._next_request = 0.0

    def api(self, host: str, **params: str) -> dict[str, Any]:
        query = urlencode({"format": "json", "formatversion": "2", **params})
        data, mime = self.get(f"https://{host}/w/api.php?{query}", JSON_LIMIT)
        try:
            result = json.loads(data)
        except (ValueError, RecursionError):
            raise Unavailable from None
        if mime != "application/json" or not isinstance(result, dict) or "error" in result or "errors" in result:
            raise Unavailable
        return result

    def get(self, url: str, limit: int) -> tuple[bytes, str]:
        # Core routes share the worker pool. A busy lookup may fail without queuing more workers.
        if not self._lock.acquire(blocking=False):
            raise Unavailable
        try:
            for _ in range(4):
                target = urlsplit(url)
                host = target.netloc.lower()
                if target.scheme != "https" or host not in _HOSTS or any(ord(char) < 32 for char in url):
                    raise Unavailable
                path = target.path or "/"
                if target.query:
                    path += "?" + target.query
                time.sleep(max(0, self._next_request - time.monotonic()))
                self._next_request = time.monotonic() + 1
                with closing(http.client.HTTPSConnection(host, timeout=_TIMEOUT)) as connection:
                    connection.request("GET", path, headers={"User-Agent": USER_AGENT})
                    with connection.getresponse() as response:
                        if response.status in _REDIRECTS:
                            location = response.getheader("Location")
                            if not location:
                                raise Unavailable
                            url = urljoin(url, location)
                            continue
                        if response.status != 200 or response.getheader("Content-Encoding", "identity") != "identity":
                            raise Unavailable
                        if response.length is not None and response.length > limit:
                            raise Unavailable
                        data = response.read(limit + 1)
                        if len(data) > limit or response.length:
                            raise Unavailable
                        return data, response.headers.get_content_type()
            raise Unavailable
        except (OSError, http.client.HTTPException, ValueError):
            raise Unavailable from None
        finally:
            self._lock.release()
