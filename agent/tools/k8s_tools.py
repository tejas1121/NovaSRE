import subprocess
import json
import logging
import os
from datetime import datetime
from typing import Dict, List, Optional
from langchain.tools import tool

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Namespace where NovaSRE microservices run
K8S_NAMESPACE = os.getenv("K8S_NAMESPACE", "default")
# Set to True in local dev to use mock data instead of real kubectl
MOCK_MODE = os.getenv("K8S_MOCK_MODE", "true").lower() == "true"


def _run_kubectl(command: List[str]) -> Dict:
    """Run kubectl command and return parsed output."""
    try:
        result = subprocess.run(
            ["kubectl"] + command,
            capture_output=True,
            text=True,
            timeout=30
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "stdout": "",
                "stderr": "kubectl command timed out", "returncode": -1}
    except FileNotFoundError:
        return {"success": False, "stdout": "",
                "stderr": "kubectl not found", "returncode": -1}


def _mock_pod_logs(pod_name: str) -> str:
    """Return realistic mock logs for local development."""
    return f"""
2026-07-25 10:23:41 INFO  Starting user-service v1.0.0
2026-07-25 10:23:42 INFO  Connected to database
2026-07-25 10:25:10 INFO  GET /api/users 200 45ms
2026-07-25 10:26:33 WARN  Memory usage at 78% - monitoring
2026-07-25 10:27:01 ERROR Memory usage at 91% - critical
2026-07-25 10:27:15 ERROR OOMKilled: container exceeded memory limit 256Mi
2026-07-25 10:27:15 FATAL Process terminated by kernel OOM killer
Container {pod_name} exited with code 137 (OOMKilled)
"""


def _mock_pod_events(pod_name: str) -> str:
    """Return realistic mock events for local development."""
    return f"""
LAST SEEN   TYPE      REASON      OBJECT          MESSAGE
2m          Warning   OOMKilling  pod/{pod_name}  Memory limit exceeded
2m          Normal    Killing     pod/{pod_name}  Stopping container
1m          Normal    Pulled      pod/{pod_name}  Image pulled successfully
1m          Normal    Created     pod/{pod_name}  Created container
1m          Normal    Started     pod/{pod_name}  Started container user-service
"""


@tool
def get_pod_logs(pod_name: str, tail_lines: int = 50) -> str:
    """
    Get the last N log lines from a Kubernetes pod.
    Use this to understand what happened before the anomaly.

    Args:
        pod_name: Name of the pod (e.g. 'user-service-abc123')
        tail_lines: Number of log lines to retrieve (default 50)

    Returns:
        String containing the pod logs
    """
    logger.info(f"Fetching logs for pod: {pod_name}")

    if MOCK_MODE:
        logger.info("MOCK MODE: returning simulated logs")
        return _mock_pod_logs(pod_name)

    result = _run_kubectl([
        "logs", pod_name,
        "-n", K8S_NAMESPACE,
        f"--tail={tail_lines}",
        "--timestamps=true"
    ])

    if result["success"] and result["stdout"]:
        return result["stdout"]

    # Try previous container if current has no logs
    result = _run_kubectl([
        "logs", pod_name,
        "-n", K8S_NAMESPACE,
        "-p",  # previous container
        f"--tail={tail_lines}",
        "--timestamps=true"
    ])

    return result["stdout"] or f"No logs found for pod {pod_name}"


@tool
def get_pod_events(pod_name: str) -> str:
    """
    Get Kubernetes events for a specific pod.
    Events show OOMKill, CrashLoop, scheduling issues etc.

    Args:
        pod_name: Name of the pod

    Returns:
        String containing pod events
    """
    logger.info(f"Fetching events for pod: {pod_name}")

    if MOCK_MODE:
        return _mock_pod_events(pod_name)

    result = _run_kubectl([
        "describe", "pod", pod_name,
        "-n", K8S_NAMESPACE
    ])

    if result["success"]:
        # Extract just the Events section
        output = result["stdout"]
        if "Events:" in output:
            return output[output.index("Events:"):]
        return output

    return f"Could not get events for {pod_name}: {result['stderr']}"


@tool
def get_pod_status(pod_name: str) -> str:
    """
    Get current status and resource usage of a pod.

    Args:
        pod_name: Name of the pod

    Returns:
        JSON string with pod status details
    """
    logger.info(f"Getting status for pod: {pod_name}")

    if MOCK_MODE:
        return json.dumps({
            "pod": pod_name,
            "status": "Running",
            "restarts": 2,
            "age": "45m",
            "node": "ip-10-0-1-100.ap-south-1.compute.internal",
            "memory_limit": "256Mi",
            "cpu_limit": "250m"
        }, indent=2)

    result = _run_kubectl([
        "get", "pod", pod_name,
        "-n", K8S_NAMESPACE,
        "-o", "json"
    ])

    if result["success"]:
        try:
            pod_json = json.loads(result["stdout"])
            status = pod_json.get("status", {})
            container = pod_json.get("spec", {}).get("containers", [{}])[0]

            return json.dumps({
                "pod": pod_name,
                "phase": status.get("phase", "Unknown"),
                "restarts": status.get("containerStatuses", [{}])[0]
                           .get("restartCount", 0),
                "conditions": [c["type"] for c in
                               status.get("conditions", [])
                               if c.get("status") == "True"],
                "memory_limit": (container.get("resources", {})
                                 .get("limits", {}).get("memory", "N/A")),
                "cpu_limit": (container.get("resources", {})
                              .get("limits", {}).get("cpu", "N/A"))
            }, indent=2)
        except Exception:
            return result["stdout"]

    return f"Pod {pod_name} not found"


@tool
def restart_pod(pod_name: str) -> str:
    """
    Restart a pod by deleting it (Kubernetes will recreate it automatically).
    SAFE action — use for OOMKill and crash recovery.
    The deployment ensures a new pod starts immediately.

    Args:
        pod_name: Name of the pod to restart

    Returns:
        String confirming the restart action
    """
    logger.info(f"SAFE ACTION: Restarting pod {pod_name}")

    if MOCK_MODE:
        return (f"✅ Pod {pod_name} deleted successfully. "
                f"Kubernetes is creating a new pod. "
                f"New pod will be ready in ~30 seconds.")

    result = _run_kubectl([
        "delete", "pod", pod_name,
        "-n", K8S_NAMESPACE,
        "--grace-period=5"
    ])

    if result["success"]:
        return (f"✅ Pod {pod_name} restarted successfully. "
                f"New pod will be ready in ~30 seconds.")

    return f"❌ Failed to restart pod: {result['stderr']}"


@tool
def scale_deployment(service_name: str, replicas: int) -> str:
    """
    Scale a deployment to a specific number of replicas.
    Use to scale UP when pod is overloaded (high CPU/memory).
    Only scale DOWN with human approval.

    Args:
        service_name: Deployment name (e.g. 'user-service')
        replicas: Target number of replicas (1-5)

    Returns:
        String confirming the scale action
    """
    # Safety guard — never scale below 1
    if replicas < 1:
        return "❌ Cannot scale below 1 replica — rejected for safety"
    if replicas > 5:
        return "❌ Cannot scale above 5 on free tier — rejected for cost"

    logger.info(f"SAFE ACTION: Scaling {service_name} to {replicas} replicas")

    if MOCK_MODE:
        return (f"✅ Deployment {service_name} scaled to {replicas} replicas. "
                f"Additional pods will be ready in ~45 seconds.")

    result = _run_kubectl([
        "scale", "deployment", service_name,
        "-n", K8S_NAMESPACE,
        f"--replicas={replicas}"
    ])

    if result["success"]:
        return (f"✅ Scaled {service_name} to {replicas} replicas. "
                f"Pods starting up.")

    return f"❌ Scale failed: {result['stderr']}"


@tool
def rollback_deployment(service_name: str) -> str:
    """
    Rollback a deployment to the previous version.
    UNSAFE — requires human confirmation before calling.
    Use when a bad deployment caused the anomaly.

    Args:
        service_name: Deployment name to rollback

    Returns:
        String confirming rollback or rejection
    """
    logger.warning(
        f"UNSAFE ACTION requested: rollback {service_name} — "
        f"this should only be called after human approval"
    )

    if MOCK_MODE:
        return (f"⚠️  ROLLBACK: {service_name} rolled back to previous version. "
                f"Previous deployment restored.")

    result = _run_kubectl([
        "rollout", "undo",
        f"deployment/{service_name}",
        "-n", K8S_NAMESPACE
    ])

    if result["success"]:
        return f"✅ Rolled back {service_name} to previous version"

    return f"❌ Rollback failed: {result['stderr']}"


@tool
def get_all_pods_status() -> str:
    """
    Get status of all NovaSRE pods in the cluster.
    Use to understand overall system health during investigation.

    Returns:
        Table of all pods with status and restarts
    """
    logger.info("Getting status of all pods")

    if MOCK_MODE:
        return """
NAME                              READY  STATUS   RESTARTS  AGE
user-service-7d9f8b6c4-xk2p9     1/1    Running  2         45m
order-service-5c8d9f7b3-mn4q1    1/1    Running  0         45m
product-service-6b7c8d9e2-pq5r2  1/1    Running  0         45m
ml-api-4f5g6h7i8-st6u3           1/1    Running  0         30m
"""

    result = _run_kubectl([
        "get", "pods",
        "-n", K8S_NAMESPACE,
        "--no-headers"
    ])

    return result["stdout"] or "Could not get pod list"
