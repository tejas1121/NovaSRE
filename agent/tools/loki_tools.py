import requests
import logging
import os
from datetime import datetime, timedelta
from langchain.tools import tool

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

LOKI_URL = os.getenv("LOKI_URL", "http://loki:3100")
MOCK_MODE = os.getenv("K8S_MOCK_MODE", "true").lower() == "true"


def _mock_logs(service: str, keyword: str = "") -> str:
    base_logs = f"""
2026-07-25 10:24:01 INFO  {service}: Processing request GET /api/users
2026-07-25 10:24:45 INFO  {service}: Memory usage 65% - normal
2026-07-25 10:25:30 WARN  {service}: Memory usage 79% - elevated
2026-07-25 10:26:10 WARN  {service}: Memory usage 88% - high
2026-07-25 10:26:45 ERROR {service}: Memory usage 94% - critical!
2026-07-25 10:27:00 ERROR {service}: GC overhead limit exceeded
2026-07-25 10:27:10 FATAL {service}: java.lang.OutOfMemoryError
2026-07-25 10:27:15 ERROR {service}: Container killed by OOM killer (exit 137)
"""
    if keyword:
        lines = [l for l in base_logs.split("\n") if keyword.lower() in l.lower()]
        return "\n".join(lines) or f"No logs matching '{keyword}'"
    return base_logs


@tool
def get_recent_logs(service_name: str, minutes: int = 5) -> str:
    """
    Fetch recent logs for a service from Loki log aggregation.
    Use to see what errors appeared before the anomaly.

    Args:
        service_name: Service name (e.g. 'user-service')
        minutes: How many minutes back to search

    Returns:
        Recent log lines from the service
    """
    logger.info(f"Fetching Loki logs for {service_name}")

    if MOCK_MODE:
        return _mock_logs(service_name)

    end_ns = int(datetime.utcnow().timestamp() * 1e9)
    start_ns = int((datetime.utcnow() - timedelta(minutes=minutes)
                    ).timestamp() * 1e9)

    try:
        response = requests.get(
            f"{LOKI_URL}/loki/api/v1/query_range",
            params={
                "query": f'{{app="{service_name}"}}',
                "start": start_ns,
                "end": end_ns,
                "limit": 50,
                "direction": "backward"
            },
            timeout=10
        )
        response.raise_for_status()
        data = response.json()

        logs = []
        for stream in data.get("data", {}).get("result", []):
            for ts, line in stream.get("values", []):
                t = datetime.fromtimestamp(int(ts) / 1e9)
                logs.append(f"{t.strftime('%H:%M:%S')} {line}")

        return "\n".join(logs[-30:]) if logs else f"No logs for {service_name}"
    except Exception as e:
        return f"Loki unavailable: {e}"


@tool
def search_logs_for_errors(service_name: str, keyword: str) -> str:
    """
    Search logs for a specific keyword or error pattern.
    Use to find specific error messages like OOMKill, Exception, Error.

    Args:
        service_name: Service to search logs for
        keyword: Error keyword to search for (e.g. 'OOMKill', 'Exception')

    Returns:
        Matching log lines containing the keyword
    """
    logger.info(f"Searching {service_name} logs for: {keyword}")

    if MOCK_MODE:
        return _mock_logs(service_name, keyword)

    end_ns = int(datetime.utcnow().timestamp() * 1e9)
    start_ns = int((datetime.utcnow() - timedelta(minutes=15)
                    ).timestamp() * 1e9)

    try:
        response = requests.get(
            f"{LOKI_URL}/loki/api/v1/query_range",
            params={
                "query": f'{{app="{service_name}"}} |= "{keyword}"',
                "start": start_ns,
                "end": end_ns,
                "limit": 20,
                "direction": "backward"
            },
            timeout=10
        )
        response.raise_for_status()
        data = response.json()

        logs = []
        for stream in data.get("data", {}).get("result", []):
            for ts, line in stream.get("values", []):
                logs.append(line)

        return ("\n".join(logs) if logs
                else f"No '{keyword}' found in {service_name} logs")
    except Exception as e:
        return f"Log search failed: {e}"
