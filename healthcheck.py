import os
import sys

try:
    import redis
except Exception:  # pragma: no cover
    redis = None


def main() -> int:
    url = os.getenv("REDIS_URL")
    if url and redis is None:
        return 1
    if url and redis is not None:
        try:
            client = redis.from_url(url)
            client.ping()
        except Exception:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
