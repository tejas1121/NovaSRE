import os
import json
import logging
import hashlib
import time
import requests
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import SystemMessage
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Import all tools
from tools.k8s_tools import (
    get_pod_logs, get_pod_events, get_pod_status,
    restart_pod, scale_deployment, get_all_pods_status
)
from tools.prometheus_tools import (
    get_cpu_history, get_memory_history, get_error_rate_history
)
from tools.loki_tools import get_recent_logs, search_logs_for_errors

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
DASHBOARD_API_URL = os.getenv(
    "DASHBOARD_API_URL",
    "http://localhost:5001/api"
)
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.85"))
CACHE_DURATION_MIN = int(os.getenv("CACHE_DURATION_MIN", "5"))
MAX_TOKENS = 800   # Keep costs low — gpt-4o-mini
MOCK_MODE = os.getenv("K8S_MOCK_MODE", "true").lower() == "true"

# ── Simple in-memory cache ─────────────────────────────────────────────────
# Prevents duplicate LLM calls for same pod+anomaly_type within 5 min
_cache: Dict[str, Dict] = {}


def _get_cache_key(pod: str, anomaly_type: str) -> str:
    return hashlib.md5(f"{pod}:{anomaly_type}".encode()).hexdigest()


def _is_cached(pod: str, anomaly_type: str) -> Optional[Dict]:
    key = _get_cache_key(pod, anomaly_type)
    if key in _cache:
        cached = _cache[key]
        age_min = (time.time() - cached["timestamp"]) / 60
        if age_min < CACHE_DURATION_MIN:
            logger.info(f"Cache hit for {pod}:{anomaly_type} "
                        f"(age: {age_min:.1f}min)")
            return cached["result"]
    return None


def _set_cache(pod: str, anomaly_type: str, result: Dict):
    key = _get_cache_key(pod, anomaly_type)
    _cache[key] = {"timestamp": time.time(), "result": result}


# ── Rule-based fallback ────────────────────────────────────────────────────
# Used when confidence < threshold or LLM is unavailable
def _rule_based_diagnosis(alert: Dict) -> Dict:
    anomaly_type = alert.get("anomaly_type", "unknown")
    pod = alert.get("pod", "unknown")
    service = pod.split("-")[0] + "-service" if "-" in pod else pod
    confidence = alert.get("confidence", 0)

    rules = {
        "memory_spike": {
            "root_cause": (
                f"Memory usage on {pod} exceeded safe threshold. "
                f"Likely causes: memory leak, insufficient memory limit, "
                f"or traffic spike causing high in-memory data retention."
            ),
            "action_taken": "Pod restarted to clear memory",
            "safe_to_autofix": True,
            "fix_action": ("restart_pod", pod)
        },
        "cpu_spike": {
            "root_cause": (
                f"CPU usage on {pod} spiked above 80%. "
                f"Likely causes: traffic spike or CPU-intensive request."
            ),
            "action_taken": "Deployment scaled to 3 replicas",
            "safe_to_autofix": True,
            "fix_action": ("scale_deployment", service, 3)
        },
        "high_latency": {
            "root_cause": (
                f"Response latency on {service} exceeded 1000ms. "
                f"Possible downstream slowness or resource contention."
            ),
            "action_taken": "Deployment scaled to 3 replicas",
            "safe_to_autofix": True,
            "fix_action": ("scale_deployment", service, 3)
        },
        "high_error_rate": {
            "root_cause": (
                f"Error rate on {service} elevated. "
                f"Possible downstream dependency failure."
            ),
            "action_taken": "Pod restarted to reset connections",
            "safe_to_autofix": True,
            "fix_action": ("restart_pod", pod)
        }
    }

    rule = rules.get(anomaly_type, {
        "root_cause": (
            f"Unknown anomaly type '{anomaly_type}' detected on {pod}. "
            f"Manual investigation required."
        ),
        "action_taken": "Escalated to human engineer",
        "safe_to_autofix": False,
        "fix_action": None
    })

    return {
        "root_cause": rule["root_cause"],
        "action_taken": rule["action_taken"],
        "safe_to_autofix": rule["safe_to_autofix"],
        "fix_action": rule.get("fix_action"),
        "diagnosis_method": "rule_based",
        "confidence": confidence
    }


# ── LLM Agent setup ────────────────────────────────────────────────────────
ALL_TOOLS = [
    get_pod_logs, get_pod_events, get_pod_status,
    restart_pod, scale_deployment, get_all_pods_status,
    get_cpu_history, get_memory_history, get_error_rate_history,
    get_recent_logs, search_logs_for_errors
]

SYSTEM_PROMPT = """You are an expert Site Reliability Engineer (SRE) for NovaSRE.
Your job is to investigate Kubernetes anomalies and fix them autonomously.

INVESTIGATION STEPS (always follow this order):
1. Get pod logs to see what happened
2. Get pod events to check for OOMKill/CrashLoop
3. Get metric history (CPU/memory) to understand the trend
4. Search logs for specific error keywords
5. Determine root cause clearly

DECISION RULES:
- SAFE to auto-fix: pod restart, scale UP (never scale down)
- UNSAFE (escalate): rollback, scale down, config changes
- Only execute ONE fix action

RESPONSE FORMAT — always return valid JSON:
{
  "root_cause": "Clear explanation in 2-3 sentences what happened and why",
  "action_taken": "Exactly what action you took or recommended",
  "safe_to_autofix": true or false,
  "severity": "low" or "medium" or "high",
  "fix_executed": true or false,
  "escalation_reason": "Why human is needed (if safe_to_autofix is false)"
}

COST AWARENESS:
- Use minimum tool calls needed (max 4 tool calls)
- Get logs first — they usually tell you everything
- Only call prometheus tools if logs are not conclusive"""


def _build_agent() -> Optional[AgentExecutor]:
    """Build the LangChain agent. Returns None if no API key."""
    if not OPENAI_API_KEY:
        logger.warning("No OPENAI_API_KEY — using rule-based fallback")
        return None

    try:
        llm = ChatOpenAI(
            model="llama-3.3-70b-versatile",
            temperature=0,
            max_tokens=MAX_TOKENS,
            api_key=OPENAI_API_KEY
        )

        prompt = ChatPromptTemplate.from_messages([
            SystemMessage(content=SYSTEM_PROMPT),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad")
        ])

        agent = create_openai_functions_agent(llm, ALL_TOOLS, prompt)
        executor = AgentExecutor(
            agent=agent,
            tools=ALL_TOOLS,
            verbose=True,
            max_iterations=5,
            handle_parsing_errors=True
        )
        logger.info("LangChain agent built with gpt-4o-mini")
        return executor
    except Exception as e:
        logger.error(f"Failed to build agent: {e}")
        return None


# ── Core diagnosis function ────────────────────────────────────────────────
def diagnose_and_fix(alert: Dict) -> Dict:
    """
    Main entry point. Diagnoses an anomaly and executes safe fixes.

    Flow:
    1. Check cache (avoid duplicate LLM calls)
    2. If low confidence → rule-based only
    3. If LLM available → LLM investigation
    4. Execute safe fix
    5. Post incident to MERN dashboard

    Returns incident report dict.
    """
    start_time = time.time()
    pod = alert.get("pod", "unknown-pod")
    anomaly_type = alert.get("anomaly_type", "unknown")
    confidence = float(alert.get("confidence", 0))
    service = pod.split("-")[0] + "-service" if "-" in pod else pod

    logger.info(f"\n{'='*55}")
    logger.info(f"  ANOMALY DETECTED")
    logger.info(f"  Pod:          {pod}")
    logger.info(f"  Type:         {anomaly_type}")
    logger.info(f"  Confidence:   {confidence:.2%}")
    logger.info(f"{'='*55}")

    # ── 1. Check cache ─────────────────────────────────────────────────
    cached = _is_cached(pod, anomaly_type)
    if cached:
        logger.info("Returning cached diagnosis")
        _stats["cache_hits"] += 1
        return cached

    # ── 2. Determine diagnosis method ──────────────────────────────────
    agent = _build_agent()
    use_llm = (agent is not None and confidence >= CONFIDENCE_THRESHOLD)

    diagnosis = {}

    if use_llm:
        # ── 3a. LLM investigation ──────────────────────────────────────
        logger.info("Using LLM for investigation...")

        user_message = f"""
Investigate this Kubernetes anomaly:

Pod: {pod}
Service: {service}
Anomaly Type: {anomaly_type}
ML Confidence: {confidence:.2%}
Current Metrics:
  - CPU: {alert.get('cpu', 'N/A')}
  - Memory: {alert.get('memory', 'N/A')}
  - Latency: {alert.get('latency_ms', 'N/A')}ms
  - Error Rate: {alert.get('error_rate', 'N/A')}

Use your tools to investigate. Start with get_pod_logs.
Return your findings as JSON.
"""
        try:
            result = agent.invoke({"input": user_message})
            raw_out = result.get("output", "{}")

            # Parse JSON from LLM output
            if "```json" in raw_out:
                raw_out = raw_out.split("```json")[1].split("```")[0]
            elif "```" in raw_out:
                raw_out = raw_out.split("```")[1].split("```")[0]

            diagnosis = json.loads(raw_out.strip())
            diagnosis["diagnosis_method"] = "llm"
            diagnosis["confidence"] = confidence

        except json.JSONDecodeError:
            logger.warning("LLM returned non-JSON — using rule-based")
            diagnosis = _rule_based_diagnosis(alert)
        except Exception as e:
            logger.error(f"LLM agent error: {e} — using rule-based")
            diagnosis = _rule_based_diagnosis(alert)
    else:
        # ── 3b. Rule-based fallback ────────────────────────────────────
        reason = ("LLM unavailable" if not agent
                  else f"Low confidence ({confidence:.2%})")
        logger.info(f"Using rule-based diagnosis ({reason})")
        diagnosis = _rule_based_diagnosis(alert)

    # ── 4. Execute safe fix ────────────────────────────────────────────
    fix_executed = False

    if diagnosis.get("safe_to_autofix", False):
        fix_action = diagnosis.get("fix_action")

        # Rule-based path has fix_action; LLM path may not —
        # map common anomaly types to safe fixes when missing
        if not fix_action:
            diagnosis_with_fix = _rule_based_diagnosis(alert)
            if diagnosis_with_fix.get("safe_to_autofix"):
                fix_action = diagnosis_with_fix.get("fix_action")

        if fix_action:
            action_name = fix_action[0]
            try:
                if action_name == "restart_pod" and len(fix_action) > 1:
                    result_msg = restart_pod.invoke({"pod_name": fix_action[1]})
                    logger.info(f"Fix result: {result_msg}")
                    fix_executed = True

                elif action_name == "scale_deployment" and len(fix_action) > 2:
                    result_msg = scale_deployment.invoke({
                        "service_name": fix_action[1],
                        "replicas": fix_action[2]
                    })
                    logger.info(f"Fix result: {result_msg}")
                    fix_executed = True

            except Exception as e:
                logger.error(f"Fix execution failed: {e}")
                diagnosis["action_taken"] += f" (Fix failed: {e})"
    else:
        logger.warning(
            f"ESCALATING TO HUMAN: "
            f"{diagnosis.get('escalation_reason', 'Unsafe fix')}"
        )

    # ── 5. Build incident report ───────────────────────────────────────
    mttr = int(time.time() - start_time)

    severity_map = {
        "memory_spike": "high",
        "cpu_spike": "medium",
        "high_latency": "medium",
        "high_error_rate": "high"
    }
    severity = diagnosis.get(
        "severity",
        severity_map.get(anomaly_type, "medium")
    )

    incident = {
        "service": service,
        "anomaly_type": anomaly_type,
        "root_cause": diagnosis.get("root_cause", "Unknown"),
        "action_taken": diagnosis.get("action_taken", "Investigation completed"),
        "status": "resolved" if fix_executed else "escalated",
        "mttr_seconds": mttr,
        "confidence": confidence,
        "severity": severity,
        "fix_executed": fix_executed,
        "diagnosis_method": diagnosis.get("diagnosis_method", "rule_based")
    }

    # ── 6. Post to MERN dashboard ──────────────────────────────────────
    try:
        response = requests.post(
            f"{DASHBOARD_API_URL}/incidents",
            json=incident,
            timeout=5
        )
        if response.status_code in (200, 201):
            logger.info("✅ Incident posted to dashboard")
        else:
            logger.warning(f"Dashboard returned {response.status_code}")
    except Exception as e:
        logger.warning(f"Could not post to dashboard: {e}")

    # ── 7. Cache result ────────────────────────────────────────────────
    _set_cache(pod, anomaly_type, incident)

    # ── 8. Print summary ───────────────────────────────────────────────
    status_emoji = "✅" if fix_executed else "⚠️ "
    logger.info(f"\n{'='*55}")
    logger.info(f"  INCIDENT RESOLVED {status_emoji}")
    logger.info(f"  Root cause: {incident['root_cause'][:80]}...")
    logger.info(f"  Action:     {incident['action_taken']}")
    logger.info(f"  Status:     {incident['status']}")
    logger.info(f"  MTTR:       {mttr}s")
    logger.info(f"  Method:     {incident['diagnosis_method']}")
    logger.info(f"{'='*55}\n")

    return incident


# ── FastAPI server ─────────────────────────────────────────────────────────
# The agent runs as a microservice that receives alerts from ML API

app = FastAPI(
    title="NovaSRE SRE Agent",
    description="LLM-powered autonomous incident remediation",
    version="1.0.0"
)
app.add_middleware(CORSMiddleware, allow_origins=["*"])


class AlertInput(BaseModel):
    pod: str
    anomaly: bool
    confidence: float
    anomaly_type: str
    cpu: float = 0.0
    memory: float = 0.0
    latency_ms: float = 0.0
    error_rate: float = 0.0


class AgentStats(BaseModel):
    total_alerts: int
    incidents_created: int
    auto_resolved: int
    escalated: int
    cache_hits: int


# In-memory stats
_stats = {
    "total_alerts": 0,
    "incidents_created": 0,
    "auto_resolved": 0,
    "escalated": 0,
    "cache_hits": 0
}


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "agent": "NovaSRE SRE Agent",
        "llm_available": bool(OPENAI_API_KEY),
        "mock_mode": MOCK_MODE,
        "model": "gpt-4o-mini",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.post("/analyze")
async def analyze(alert: AlertInput):
    """
    Main endpoint called by ML API when anomaly confidence > 0.85.
    Investigates, diagnoses, fixes, and posts to dashboard.
    """
    if not alert.anomaly:
        return {"message": "No anomaly — skipping investigation"}

    _stats["total_alerts"] += 1

    try:
        incident = diagnose_and_fix(alert.model_dump())
        _stats["incidents_created"] += 1

        if incident.get("status") == "resolved":
            _stats["auto_resolved"] += 1
        else:
            _stats["escalated"] += 1

        return incident
    except Exception as e:
        logger.error(f"Agent error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_stats():
    return _stats


@app.post("/test")
async def test_agent():
    """
    Test endpoint — triggers a simulated OOMKill investigation.
    Use this to verify the agent works before connecting to ML API.
    """
    test_alert = {
        "pod": "user-service-test-pod",
        "anomaly": True,
        "confidence": 0.93,
        "anomaly_type": "memory_spike",
        "cpu": 0.45,
        "memory": 0.91,
        "latency_ms": 1240,
        "error_rate": 0.03
    }
    result = diagnose_and_fix(test_alert)
    return {"test_alert": test_alert, "result": result}


if __name__ == "__main__":
    print("\n" + "="*55)
    print("  NovaSRE SRE Agent Starting")
    print("="*55)
    print(f"  LLM:         gpt-4o-mini")
    print(f"  LLM enabled: {bool(OPENAI_API_KEY)}")
    print(f"  Mock mode:   {MOCK_MODE}")
    print(f"  Threshold:   {CONFIDENCE_THRESHOLD}")
    print(f"  Dashboard:   {DASHBOARD_API_URL}")
    print("="*55)
    print("\nEndpoints:")
    print("  POST /analyze  ← receives alerts from ML API")
    print("  POST /test     ← test with simulated OOMKill")
    print("  GET  /health   ← health check")
    print("  GET  /stats    ← agent statistics")
    print("  GET  /docs     ← Swagger UI")
    print("="*55 + "\n")

    uvicorn.run("sre_agent:app", host="0.0.0.0", port=9000, reload=False)
