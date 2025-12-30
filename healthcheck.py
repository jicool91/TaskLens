import os
import sys
import time

import requests

try:
    import redis
except Exception:  # pragma: no cover
    redis = None


def main() -> int:
    url = os.getenv("REDIS_URL")
    timeout = float(os.getenv("HEALTHCHECK_TIMEOUT_SECONDS", "1.5"))
    check_url = os.getenv("HEALTHCHECK_URL", "https://api.telegram.org")
    last_ok_path = os.getenv("HEALTHCHECK_LAST_OK_PATH")
    if url and redis is None:
        return 1
    if url and redis is not None:
        try:
            client = redis.from_url(url)
            client.ping()
        except Exception:
            return 1
    if check_url:
        try:
            resp = requests.get(check_url, timeout=timeout)
            if resp.status_code >= 400:
                return 1
            if last_ok_path:
                try:
                    with open(last_ok_path, "w", encoding="utf-8") as handle:
                        handle.write(str(int(time.time())))
                except Exception:
                    pass
        except Exception:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
