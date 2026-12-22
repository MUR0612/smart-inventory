"""Container health check: ready means HTTP 200 from the health endpoint."""

import http.client
import os
import sys


def main() -> int:
    host = f"127.0.0.1:{os.environ.get('DCMS_PUBLIC_PORT', '8080')}"  # the only Host values accepted
    connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=4)
    try:
        connection.request("GET", "/api/v1/system/health", headers={"Host": host})
        return 0 if connection.getresponse().status == 200 else 1
    except OSError:
        return 1
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(main())
