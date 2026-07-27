import requests
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, List
from langchain.tools import tool

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
MOCK_MODE = os.getenv("K8S_MOCK_MODE", "true").lower() == "true"


def _query_prometheus(query: str, start_time: str = None,
                      end_time: str = None, step: str = "60s") -> Dict:
    """Execute a PromQL query against Prometheus."""
    try:
        if start_time and end_time:
            url = f"{PROMETHEUS_URL}/api/v1/query_range"
            params = {
                "query": query,
                "start": start_time,
                "end": end_time,
                "step": step
            }
        else:
            url = f"{PROMETHEUS_URL}/api/v1/query"
            params = {"query": query}

        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectionError:
        return {"status": "error",
                "error": "Cannot connect to Prometheus"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def _mock_metric_history(metric_name: str, pod_name: str) -> str:
    """Return mock metric history for local development."""
    import random

    readings = []
    base = {"cpu": 0.35, "memory": 0.45,
            "latency": 120, "error": 0.01}

    for i in range(10):
        if i >= 7:  # Spike in last 3 readings
            readings.append({
                "time": f"-{10-i}min",
                "value": round(base.get(metric_name, 0.5) * 2.5, 3)
            })
        else:
            readings.append({
                "time": f"-{10-i}min",
                "value": round(base.get(metric_name, 0.5)
                               + random.uniform(-0.05, 0.05), 3)
            })

    return (f"Metric '{metric_name}' for pod '{pod_name}' "
            f"(last 10 min):\n" + "\n".join(
                [f"  {r['time']}: {r['value']}" for r in readings]
            ) + "\n  ⚠️  Spike detected in last 3 minutes!")


@tool
def get_cpu_history(pod_name: str, minutes: int = 10) -> str:
    """
    Get CPU usage history for a pod over the last N minutes.
    Use to understand if CPU was trending up before the anomaly.

    Args:
        pod_name: Name of the pod
        minutes: How many minutes of history to retrieve

    Returns:
        CPU usage readings over time
    """
    logger.info(f"Querying CPU history for {pod_name}")

    if MOCK_MODE:
        return _mock_metric_history("cpu", pod_name)

    end_time = datetime.utcnow().isoformat() + "Z"
    start_time = (datetime.utcnow() - timedelta(minutes=minutes)
                  ).isoformat() + "Z"

    query = (f'rate(container_cpu_usage_seconds_total'
             f'{{pod="{pod_name}"}}[2m])')

    result = _query_prometheus(query, start_time, end_time)

    if result.get("status") == "success":
        data = result["data"]["result"]
        if data:
            values = data[0].get("values", [])
            readings = [
                f"  {datetime.fromtimestamp(float(t)).strftime('%H:%M:%S')}"
                f": {round(float(v)*100, 1)}%"
                for t, v in values[-10:]
            ]
            return f"CPU history for {pod_name}:\n" + "\n".join(readings)

    return f"Could not query CPU for {pod_name}: {result.get('error')}"


@tool
def get_memory_history(pod_name: str, minutes: int = 10) -> str:
    """
    Get memory usage history for a pod over the last N minutes.
    Use to confirm OOMKill or memory leak pattern.

    Args:
        pod_name: Name of the pod
        minutes: How many minutes of history to retrieve

    Returns:
        Memory usage readings over time
    """
    logger.info(f"Querying memory history for {pod_name}")

    if MOCK_MODE:
        return _mock_metric_history("memory", pod_name)

    end_time = datetime.utcnow().isoformat() + "Z"
    start_time = (datetime.utcnow() - timedelta(minutes=minutes)
                  ).isoformat() + "Z"

    query = (f'container_memory_working_set_bytes'
             f'{{pod="{pod_name}"}}')

    result = _query_prometheus(query, start_time, end_time)

    if result.get("status") == "success":
        data = result["data"]["result"]
        if data:
            values = data[0].get("values", [])
            readings = [
                f"  {datetime.fromtimestamp(float(t)).strftime('%H:%M:%S')}"
                f": {round(float(v)/1024/1024, 1)}MB"
                for t, v in values[-10:]
            ]
            return f"Memory history for {pod_name}:\n" + "\n".join(readings)

    return f"Could not query memory for {pod_name}: {result.get('error')}"


@tool
def get_error_rate_history(service_name: str, minutes: int = 10) -> str:
    """
    Get HTTP error rate for a service over the last N minutes.
    Use to check if errors started before or after the anomaly.

    Args:
        service_name: Service name (e.g. 'user-service')
        minutes: History duration in minutes

    Returns:
        Error rate readings over time
    """
    logger.info(f"Querying error rate for {service_name}")

    if MOCK_MODE:
        return _mock_metric_history("error", service_name)

    end_time = datetime.utcnow().isoformat() + "Z"
    start_time = (datetime.utcnow() - timedelta(minutes=minutes)
                  ).isoformat() + "Z"

    query = (f'rate(http_requests_total{{service="{service_name}",'
             f'status=~"5.."}}[2m]) / '
             f'rate(http_requests_total{{service="{service_name}"}}[2m])')

    result = _query_prometheus(query, start_time, end_time)

    if result.get("status") == "success":
        data = result["data"]["result"]
        if data:
            values = data[0].get("values", [])
            readings = [
                f"  {datetime.fromtimestamp(float(t)).strftime('%H:%M:%S')}"
                f": {round(float(v)*100, 2)}%"
                for t, v in values[-10:]
            ]
            return (f"Error rate for {service_name}:\n"
                    + "\n".join(readings))

    return f"No error rate data for {service_name}"
