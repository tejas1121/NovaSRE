# NovaSRE

![Build](https://img.shields.io/badge/build-passing-brightgreen) ![License](https://img.shields.io/badge/license-MIT-blue) ![Stars](https://img.shields.io/badge/stars-0%2F100-lightgrey)

NovaSRE is an Autonomous Cloud Observability and Self-Healing Platform designed for B.Tech final year implementation. It combines observability, machine learning, LLM-driven diagnosis, and GitOps-based remediation for a 3-service microservices application running on AWS EKS.

## 🧭 Architecture Overview

```text
+----------------+      +------------------+      +-------------------+
| 1. Observe     | ---> | 2. Detect        | ---> | 3. Diagnose       |
| OpenTelemetry  |      | ML Anomaly Engine|      | LLM SRE Agent     |
| Prometheus     |      | Isolation Forest |      | LangChain         |
| Loki/Grafana   |      | LSTM             |      | Runbooks + Tools  |
+----------------+      +------------------+      +-------------------+
        |                         |                          |
        v                         v                          v
+----------------+      +------------------+      +-------------------+
| Microservices  |      | Incident Store   |      | 4. Remediate      |
| user/order/prod| <--- | MongoDB + Socket | <--- | Kubernetes + ArgoCD|
| Flask services |      | MERN Dashboard   |      | Auto-restart/scale |
+----------------+      +------------------+      +-------------------+
```

## ✨ Key Features

- Autonomous observability across logs, metrics, and traces
- ML-based anomaly detection using Isolation Forest and LSTM
- LLM-driven root cause analysis with LangChain
- Real-time dashboard powered by React, Node.js, Socket.IO, and MongoDB
- Self-healing actions such as pod restart, service scaling, and rollback
- Drift detection and model retraining automation via GitHub Actions
- GitOps deployment flow using ArgoCD and Terraform-based AWS provisioning

## 🛠️ Tech Stack

| Category | Technologies |
| --- | --- |
| Cloud | AWS EKS, ECR, EC2, S3, IAM, VPC, CloudWatch, Lambda |
| DevOps | Terraform, Docker, Kubernetes, Helm, GitHub Actions, ArgoCD |
| Observability | OpenTelemetry, Prometheus, Grafana, Loki |
| ML | Python, Scikit-learn, TensorFlow/Keras, MLflow, FastAPI |
| Backend | Node.js, Express.js, MongoDB, Socket.IO |
| Frontend | React.js, Recharts, Tailwind CSS |
| Microservices | Python Flask |

## 👥 Team & Module Ownership

| Team Member | Responsibility |
| --- | --- |
| Tejas | Cloud infrastructure, Kubernetes, Terraform, CI/CD, observability |
| Friend 1 | ML anomaly engine and LLM SRE agent |
| Friend 2 | MERN dashboard, REST API, WebSocket feed |

## 🏗️ System Architecture

NovaSRE follows a four-stage pipeline:

1. Observe
   - OpenTelemetry collects traces from Flask services
   - Prometheus scrapes metrics and Grafana visualizes them
   - Loki stores logs for incident correlation
2. Detect
   - Isolation Forest identifies unusual behavior in system metrics
   - LSTM learns time-series patterns to forecast abnormal spikes
3. Diagnose
   - The LangChain-based SRE agent pulls context from Prometheus and Loki
   - Runbooks provide incident-specific guidance for OOM, crash loop, and latency
4. Remediate
   - Kubernetes actions, rollbacks, and scaling are executed automatically
   - ArgoCD syncs desired state from Git and the dashboard exposes the incident feed

## ✅ Prerequisites

Before starting, install:

- Docker Desktop or Docker Engine
- kubectl
- Helm
- Terraform
- Node.js 18+
- Python 3.10+
- AWS CLI
- Git
- An AWS account with EKS access
- An OpenAI API key or AWS Bedrock access

## 🚀 Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/tejas1121/NovaSRE.git
cd NovaSRE
```

### 2. Configure AWS credentials

```bash
aws configure
export AWS_REGION=ap-south-1
```

### 3. Provision infrastructure with Terraform

```bash
cd infra
terraform init
terraform plan
terraform apply -auto-approve
```

### 4. Deploy services to Kubernetes

```bash
kubectl apply -f k8s/base
kubectl apply -f k8s/monitoring
kubectl apply -f k8s/argocd
```

### 5. Run the ML pipeline

```bash
cd ml/api
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 6. Start the dashboard backend and frontend

```bash
cd dashboard/backend
npm install
npm run dev

cd ../frontend
npm install
npm run dev
```

## 🔄 How It Works

The flow is end-to-end:

1. The Flask microservices emit telemetry to OpenTelemetry collectors.
2. Prometheus stores metrics, Loki stores logs, and Grafana visualizes them.
3. The anomaly engine scans incoming data for deviations.
4. When an anomaly is detected, the SRE agent gathers context from Prometheus and Loki.
5. The agent consults runbooks and decides whether to remediate automatically or request approval.
6. Kubernetes actions or rollbacks are executed and the dashboard updates in real time.

## 📡 API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | /api/incidents | Fetch all incidents |
| GET | /api/incidents/:id | Get a single incident |
| POST | /api/incidents | Create or ingest an incident |
| GET | /api/deployments | Fetch ArgoCD deployment history |
| GET | /api/metrics | Retrieve metric summaries |

## 🤖 ML Models

### Isolation Forest
- Detects rare or anomalous system behavior from multivariate telemetry signals
- Useful for identifying unusual CPU, memory, latency, or saturation patterns
- Trained on historical healthy metric windows

### LSTM
- Learns temporal dependencies in time-series telemetry
- Detects short-term spikes and drift patterns in resource usage
- Retrained when drift is detected using the ML pipeline

## 🧠 LLM SRE Agent

The SRE agent is powered by LangChain and uses:

- Prometheus tools for metric context
- Loki tools for recent logs
- Kubernetes tools for restart, scale, and rollback actions
- A runbook knowledge base for OOM, crash loop, and latency incidents

Decision logic:
- Low severity issues may be logged and shown in the dashboard
- Medium severity issues may recommend remediation steps
- High severity issues may trigger autoremmediation if confidence is high

## 🔁 CI/CD Pipeline

### GitHub Actions
- CI pipeline builds and tests the services
- Docker images are built and pushed to ECR
- ML retraining is triggered on drift detection

### ArgoCD GitOps
- ArgoCD watches the Git repository for desired Kubernetes state
- Changes to manifests are synchronized to EKS automatically
- Rollbacks are possible through Git-based deployment history

## ⚗️ Chaos Engineering

Use the provided manifests to simulate common incidents:

```bash
kubectl apply -f chaos/oom_kill_test.yaml
kubectl apply -f chaos/crash_loop_test.yaml
kubectl apply -f chaos/high_cpu_test.yaml
```

These exercises help validate self-healing behavior and incident response procedures.

## 📈 Results & Metrics

Planned outcomes:

- MTTR reduction from 45 min to under 10 min
- Anomaly detection accuracy target: 90%+
- Dashboard latency under 2 seconds for live event feed
- 95%+ automated remediation success for known incidents

## 🌳 Project Structure

```text
NovaSRE/
├── README.md
├── .github/
│   └── workflows/
│       ├── ci-pipeline.yml
│       ├── cd-pipeline.yml
│       └── ml-pipeline.yml
├── infra/
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── provider.tf
│   └── modules/
│       ├── eks/
│       ├── vpc/
│       ├── ecr/
│       └── monitoring/
├── k8s/
│   ├── base/
│   │   ├── user-service/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── configmap.yaml
│   │   ├── order-service/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── configmap.yaml
│   │   └── product-service/
│   │       ├── deployment.yaml
│   │       ├── service.yaml
│   │       └── configmap.yaml
│   ├── monitoring/
│   │   ├── prometheus-values.yaml
│   │   ├── grafana-values.yaml
│   │   └── loki-values.yaml
│   └── argocd/
│       ├── app-user-service.yaml
│       ├── app-order-service.yaml
│       └── app-product-service.yaml
├── services/
│   ├── user-service/
│   │   ├── app.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   ├── order-service/
│   │   ├── app.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   └── product-service/
│       ├── app.py
│       ├── Dockerfile
│       └── requirements.txt
├── ml/
│   ├── data/
│   │   ├── collect_metrics.py
│   │   └── sample_data/
│   ├── models/
│   │   ├── isolation_forest/
│   │   │   ├── train.py
│   │   │   ├── predict.py
│   │   │   └── evaluate.py
│   │   └── lstm/
│   │       ├── train.py
│   │       ├── predict.py
│   │       └── evaluate.py
│   ├── drift_detection/
│   │   ├── psi_detector.py
│   │   └── trigger_retrain.py
│   ├── mlflow/
│   │   └── tracking_server.py
│   ├── api/
│   │   ├── main.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   └── notebooks/
│       ├── eda.ipynb
│       └── model_experiments.ipynb
├── agent/
│   ├── sre_agent.py
│   ├── tools/
│   │   ├── k8s_tools.py
│   │   ├── prometheus_tools.py
│   │   └── loki_tools.py
│   ├── runbooks/
│   │   ├── oom_kill.md
│   │   ├── crash_loop.md
│   │   └── high_latency.md
│   ├── Dockerfile
│   └── requirements.txt
├── dashboard/
│   ├── backend/
│   │   ├── src/
│   │   │   ├── app.js
│   │   │   ├── routes/
│   │   │   │   ├── incidents.js
│   │   │   │   ├── deployments.js
│   │   │   │   └── metrics.js
│   │   │   ├── models/
│   │   │   │   ├── Incident.js
│   │   │   │   └── Deployment.js
│   │   │   └── sockets/
│   │   │       └── incidentSocket.js
│   │   ├── Dockerfile
│   │   └── package.json
│   └── frontend/
│       ├── src/
│       │   ├── App.jsx
│       │   ├── pages/
│       │   │   ├── Dashboard.jsx
│       │   │   ├── Incidents.jsx
│       │   │   ├── Models.jsx
│       │   │   └── Deployments.jsx
│       │   ├── components/
│       │   │   ├── IncidentCard.jsx
│       │   │   ├── MetricChart.jsx
│       │   │   ├── LiveFeed.jsx
│       │   │   └── GrafanaEmbed.jsx
│       │   └── api/
│       │       └── axios.js
│       ├── Dockerfile
│       └── package.json
├── chaos/
│   ├── oom_kill_test.yaml
│   ├── crash_loop_test.yaml
│   └── high_cpu_test.yaml
├── docs/
│   ├── architecture.md
│   ├── architecture-diagram.png
│   ├── api-reference.md
│   ├── setup-guide.md
│   └── paper/
│       ├── abstract.md
│       └── references.md
└── scripts/
    ├── bootstrap.sh
    ├── destroy.sh
    └── load_test.sh
```

## 🤝 Contributing Guide

- Create a feature branch using the format `feature/<short-name>`
- Keep commits descriptive and focused
- Open a pull request with screenshots or demo notes when relevant
- Review changes before merge to the main branch

## ✅ Current Project Status

### Phase 1 - Infrastructure (Completed)

- ✅ Custom AWS VPC
- ✅ Public Subnets
- ✅ Internet Gateway
- ✅ IAM Roles
- ✅ Amazon EKS Cluster
- ✅ Managed EKS Node Group
- ✅ 2 Kubernetes Worker Nodes
- ✅ Amazon ECR Repositories

Phase 2 will focus on deploying the microservices, observability stack (Prometheus, Grafana, Loki), and GitOps pipeline.

## 📄 License

This project is licensed under the MIT License.
