# NovaSRE SRE Agent

LLM-powered autonomous Site Reliability Engineer for the NovaSRE platform. When the ML API detects an anomaly (Isolation Forest / LSTM), it POSTs an alert to this agent. The agent investigates pod logs, Kubernetes events, Prometheus metrics, and Loki logs, then either auto-remediates (restart / scale up) or escalates to a human — and always posts an incident to the MERN dashboard.

It is designed for low cost: `gpt-4o-mini` only, max ~800 tokens per run, 5-minute cache for repeated pod+anomaly pairs, and a full **rule-based fallback** so the agent still works with no OpenAI key. Safe actions (pod restart, scale up) can run automatically; unsafe ones (rollback, scale down) are escalated.

---

## Quick start

```bash
cd agent

# 1. Create venv and install deps
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
# source venv/bin/activate

pip install -r requirements.txt

# 2. Copy env template (optional — works without OpenAI key)
copy .env.example .env        # Windows
# cp .env.example .env        # Linux/macOS

# 3. Start the agent (port 9000)
python sre_agent.py
```

Health check:

```bash
curl http://localhost:9000/health
```

---

## Test without OpenAI key (rule-based mode)

Leave `OPENAI_API_KEY` empty (or omit it). With `K8S_MOCK_MODE=true` (default), no kubectl / Prometheus / Loki is needed.

```bash
curl -X POST http://localhost:9000/test
```

Expected flow:

1. Detects simulated `memory_spike` on `user-service-test-pod`
2. Rule-based diagnosis (OOM / memory)
3. Mock pod restart
4. Returns incident JSON with `diagnosis_method: "rule_based"` and `status: "resolved"`

---

## Test with OpenAI key (LLM mode)

1. Get an API key at [platform.openai.com](https://platform.openai.com/api-keys)
2. Put it in `.env`:

```env
OPENAI_API_KEY=sk-...
K8S_MOCK_MODE=true
CONFIDENCE_THRESHOLD=0.85
```

3. Restart the agent and run:

```bash
curl -X POST http://localhost:9000/test
```

With confidence ≥ 0.85 the agent uses LangChain + `gpt-4o-mini`, calls mock tools (logs → events → metrics), then returns a JSON diagnosis. Cost stays low (~$0.001 per incident).

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check, LLM/mock status |
| `POST` | `/analyze` | Main entry — ML API sends anomaly alerts |
| `POST` | `/test` | Simulated OOMKill investigation |
| `GET` | `/stats` | Alert / resolve / escalate / cache counters |
| `GET` | `/docs` | Swagger UI |

### `/analyze` request body

```json
{
  "pod": "user-service-abc123",
  "anomaly": true,
  "confidence": 0.93,
  "anomaly_type": "memory_spike",
  "cpu": 0.45,
  "memory": 0.91,
  "latency_ms": 1240,
  "error_rate": 0.05
}
```

### Incident posted to dashboard

```
POST {DASHBOARD_API_URL}/incidents
```

```json
{
  "service": "user-service",
  "anomaly_type": "memory_spike",
  "root_cause": "...",
  "action_taken": "Pod restarted to clear memory",
  "status": "resolved",
  "mttr_seconds": 88,
  "confidence": 0.93,
  "severity": "high"
}
```

---

## How MOCK_MODE works

`K8S_MOCK_MODE=true` (default for local dev):

| Tool source | Behavior |
|-------------|----------|
| Kubernetes (`k8s_tools`) | Returns simulated OOMKill logs/events; restart/scale are no-ops that return success messages |
| Prometheus (`prometheus_tools`) | Returns fake metric history with a spike in the last 3 minutes |
| Loki (`loki_tools`) | Returns simulated error/OOM log lines |

Set `K8S_MOCK_MODE=false` in the EKS pod so tools call real `kubectl`, Prometheus, and Loki.

---

## Decision flow

```
Alert received
    │
    ├─ Cache hit (same pod + type < 5 min)? → return cached result
    │
    ├─ confidence < 0.85 OR no OPENAI_API_KEY?
    │       → rule-based diagnosis
    │
    └─ else → gpt-4o-mini investigation (max 5 tool iterations)
            │
            ├─ safe_to_autofix → restart_pod / scale_deployment
            └─ unsafe → escalate (status: escalated)
                    │
                    └─ POST incident to MERN dashboard
```

### Safe vs unsafe actions

| Safe (auto) | Unsafe (escalate) |
|-------------|-------------------|
| Restart pod | Rollback deployment |
| Scale UP (max 5 replicas) | Scale DOWN |
| | Config / memory limit changes |

---

## Runbooks

Markdown playbooks the team (and future RAG) can use:

- `runbooks/oom_kill.md`
- `runbooks/crash_loop.md`
- `runbooks/high_cpu.md`
- `runbooks/high_latency.md`
- `runbooks/network_error.md`

---

## Cost estimate

| Item | Cost |
|------|------|
| Model | `gpt-4o-mini` |
| Price | ~$0.00015 / 1K input tokens |
| Cap | `max_tokens=800` per run |
| Cache | Same pod + anomaly_type reused for 5 minutes |
| Threshold | LLM only if `confidence ≥ 0.85` |
| **Per incident** | **~$0.001** |

Without an API key, cost is **$0** (rule-based only).

---

## Docker

```bash
cd agent
docker build -t novasre-sre-agent .
docker run -p 9000:9000 \
  -e OPENAI_API_KEY=sk-... \
  -e K8S_MOCK_MODE=true \
  -e DASHBOARD_API_URL=http://host.docker.internal:5000/api \
  novasre-sre-agent
```

On EKS, set `K8S_MOCK_MODE=false` and point `PROMETHEUS_URL` / `LOKI_URL` / `DASHBOARD_API_URL` at in-cluster services.

---

## Environment variables

See `.env.example`:

| Variable | Default | Purpose |
|----------|---------|---------|
| `OPENAI_API_KEY` | _(empty)_ | Enables LLM path |
| `DASHBOARD_API_URL` | `http://localhost:5000/api` | MERN backend |
| `PROMETHEUS_URL` | `http://localhost:9090` | Metrics |
| `LOKI_URL` | `http://localhost:3100` | Logs |
| `K8S_NAMESPACE` | `default` | kubectl namespace |
| `K8S_MOCK_MODE` | `true` | Mock tools for local dev |
| `CONFIDENCE_THRESHOLD` | `0.85` | Min confidence for LLM |
| `CACHE_DURATION_MIN` | `5` | Dedup window |
