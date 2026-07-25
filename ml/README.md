# NovaSRE — ML Anomaly Detection Engine

This module serves as the complete machine learning backend for **NovaSRE** — an Autonomous Cloud Observability and Self-Healing Platform (B.Tech Final Year Project). 

It implements a hybrid anomaly detection engine utilizing an **unsupervised Isolation Forest** model for swift static thresholding and a **temporal LSTM Autoencoder** model to capture complex time-series telemetry patterns. Together, they form an ensemble model capable of detecting and classifying performance spikes, connection drops, memory leaks, and other microservice anomalies.

---

## Directory Structure

```
ml/
├── api/
│   ├── main.py                     # FastAPI model serving endpoints
│   ├── Dockerfile                  # Slim production deployment container
│   └── requirements.txt            # serving dependencies
├── data/
│   ├── collect_metrics.py          # Prometheus telemetry query & synthetic generator
│   └── sample_data/
│       └── metrics.csv             # 30-day wide-format metrics dataset
├── drift_detection/
│   ├── psi_detector.py             # PSI drift computation engine
│   └── trigger_retrain.py          # GitHub Actions workflow dispatch retraining trigger
├── mlflow/
│   └── tracking_server.py          # Local MLflow UI configurations
├── models/
│   ├── isolation_forest/
│   │   ├── train.py                # Isolation Forest training script
│   │   ├── predict.py              # serving predictor class
│   │   └── evaluate.py             # Performance evaluation & plots generator
│   └── lstm/
│       ├── train.py                # Keras LSTM training script
│       ├── predict.py              # Sequence-based serving predictor class
│       └── evaluate.py             # Sequence evaluations and training curves
├── notebooks/
│   ├── eda.ipynb                   # Exploratory Data Analysis notebook
│   └── model_experiments.ipynb     # Model experiments and comparison studies
└── requirements.txt                # Development environment dependencies
```

---

## Dataset Format

The training dataset `ml/data/sample_data/metrics.csv` has the following wide-format columns:
- **timestamp**: ISO-8601 datetime string.
- **pod_name**: Unique identifier of the Kubernetes pod (e.g. `user-service-abc123`).
- **service**: The parent service name (`user-service`, `order-service`, `product-service`).
- **cpu_usage**: CPU utilization percentage as decimal (`0.0` to `1.0`).
- **memory_usage**: Working set memory utilization percentage as decimal (`0.0` to `1.0`).
- **latency_ms**: Request duration latency in milliseconds.
- **error_rate**: Ratio of failed requests as decimal (`0.0` to `1.0`).
- **is_anomaly**: Ground truth label (`0` = normal, `1` = anomaly).

---

## Quick Start

### Step 1: Environment Setup
Ensure you are inside the `ml/` folder:
```bash
cd ml/
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Step 2: Generate Training Data
Collect metrics from a live Prometheus instance or generate 30 days of realistic synthetic wide-format data:
```bash
python data/collect_metrics.py
# If metrics.csv is missing, run pivot_metrics.py or copy the generated CSV to:
# ml/data/sample_data/metrics.csv
```

### Step 3: Train Isolation Forest
Train the unsupervised Isolation Forest model:
```bash
python models/isolation_forest/train.py
```
*To inspect logs and parameters in the browser, run: `mlflow ui --port 5050`.*

### Step 4: Train LSTM
Train the sequence-based LSTM Autoencoder:
```bash
python models/lstm/train.py
```

### Step 5: Evaluate Both Models
Validate performance metrics (Accuracy, Precision, Recall, F1, ROC-AUC) and export curves to `saved/` directories:
```bash
python models/isolation_forest/evaluate.py
python models/lstm/evaluate.py
```

### Step 6: Start the API Server
Launch the FastAPI prediction endpoints:
```bash
python api/main.py
```
Or run with uvicorn directly:
```bash
uvicorn api.main:app --reload --port 8000
```
#### Querying Predictions via Curl:
```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"pod":"user-service-xyz","cpu":0.92,"memory":0.88,"latency_ms":2100,"error_rate":0.15}'
```

### Step 7: Run Drift Detection
Check for data distribution shifts between production metrics and baseline data:
```bash
python drift_detection/psi_detector.py
```

---

## API Endpoints Table

| Method | Endpoint       | Description                                                 |
|--------|----------------|-------------------------------------------------------------|
| GET    | `/health`      | Health check and model load status checks.                  |
| GET    | `/metrics`     | Prediction stats (number of predictions, anomalies flagged). |
| POST   | `/predict`     | Performs real-time anomaly detection (ensemble/warmup).     |
| POST   | `/predict/batch`| Evaluates a batch of telemetry inputs (max 100 items).       |
| GET    | `/models/status`| Returns loaded model versions and last training dates.     |

---

## Expected Accuracy Targets

- **Isolation Forest**: $> 82\%$ accuracy, $> 0.80$ ROC-AUC.
- **LSTM**: $> 84\%$ accuracy on temporal time-series patterns.
- **Ensemble**: $> 86\%$ accuracy when combining predictions.
