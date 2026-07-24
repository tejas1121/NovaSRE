# NovaSRE ML Development Environment

This folder contains all machine learning code for NovaSRE:
- **Data collection** from Prometheus or synthetic generation
- **Exploratory data analysis** (EDA) notebook
- **Model training** and experiment tracking with MLflow
- **Model serving** APIs (coming soon)

## Quick Start

### 1. Setup

```bash
# Create Python virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Generate Training Data

```bash
# Collect metrics from Prometheus or generate synthetic data
python ml/data/collect_metrics.py

# Output: ml/data/sample_data/metrics_YYYYMMDD_HHMMSS.csv
```

If Prometheus is not running, the script will automatically generate 30 days of realistic synthetic data including:
- **CPU usage**: 20-60% normal, spikes to 85-95%
- **Memory usage**: 30-70% normal, jumps to 90%+
- **Request latency**: 50-200ms normal, 2000ms+ spikes
- **Error rates**: ~0.5% normal, 5-15% during anomalies
- **Anomaly rate**: 5% of all records labeled as anomalies

### 3. Exploratory Data Analysis

```bash
# Launch Jupyter and open notebooks/eda.ipynb
jupyter notebook

# Inside notebook:
# - Load and explore metrics data
# - Plot time series, distributions, correlations
# - Understand anomaly patterns
# - Generate statistics for model training
```

### 4. MLflow Experiment Tracking

```bash
# Start MLflow UI locally
mlflow ui --port 5050

# Open browser: http://localhost:5050
# All model runs, metrics, and artifacts appear here
```

### 5. Environment Configuration

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

Edit `.env`:
```
PROMETHEUS_URL=http://localhost:9090
MLFLOW_TRACKING_URI=./mlruns
MODEL_SERVING_PORT=8000
ENVIRONMENT=development
LOG_LEVEL=INFO
```

## Directory Structure

```
ml/
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment template
├── data/
│   ├── collect_metrics.py         # Prometheus query + synthetic data generator
│   └── sample_data/               # Generated CSV files
├── notebooks/
│   └── eda.ipynb                  # Exploratory data analysis
├── mlflow/
│   ├── tracking_server.py         # MLflow setup
│   ├── __init__.py
│   └── mlruns/                    # MLflow experiment storage (auto-created)
├── models/                         # Trained model artifacts (coming soon)
└── src/                           # Model training code (coming soon)
```

## Dataset Format

The generated CSV has columns:
- **timestamp**: ISO format datetime
- **metric_type**: cpu_usage_percent, memory_usage_percent, request_latency_ms, etc.
- **value**: The metric value (float)
- **is_anomaly**: 0 (normal) or 1 (anomaly)
- **pod** or **service**: Which pod/service emitted the metric

Example rows:
```
timestamp,pod,metric_type,value,is_anomaly
2026-07-23 10:00:00,user-service-0,cpu_usage_percent,45.2,0
2026-07-23 10:00:00,user-service-0,memory_usage_percent,52.1,0
2026-07-23 10:01:00,user-service-0,cpu_usage_percent,92.8,1
```

## Anomaly Detection Models (Next Steps)

Examples you can train:

1. **Isolation Forest** (scikit-learn)
   - Fast unsupervised anomaly detection
   - Works well with mixed metric types

2. **Local Outlier Factor (LOF)**
   - Density-based anomaly detection
   - Good for point anomalies

3. **Autoencoder (TensorFlow)**
   - Neural network for reconstruction-based detection
   - Can learn complex patterns

4. **Isolation Forest + Ensemble**
   - Combine multiple models for robustness

## Model Training Workflow

```python
# Import tracking
import mlflow
import mlflow.sklearn

# Load data
import pandas as pd
from pathlib import Path

csv_files = sorted(Path('ml/data/sample_data').glob('metrics_*.csv'))
df = pd.read_csv(csv_files[-1])

# Start MLflow run
with mlflow.start_run(run_name="isolation_forest_v1"):
    # Log parameters
    mlflow.log_param("contamination", 0.05)
    
    # Train model
    from sklearn.ensemble import IsolationForest
    model = IsolationForest(contamination=0.05, random_state=42)
    predictions = model.fit_predict(df[['value']])
    
    # Log metrics
    from sklearn.metrics import precision_score, recall_score, f1_score
    mlflow.log_metric("precision", precision_score(df['is_anomaly'], predictions))
    mlflow.log_metric("recall", recall_score(df['is_anomaly'], predictions))
    mlflow.log_metric("f1", f1_score(df['is_anomaly'], predictions))
    
    # Log model
    mlflow.sklearn.log_model(model, "model")
```

## Troubleshooting

### No metrics CSV found
```
Run: python ml/data/collect_metrics.py
```

### Prometheus unreachable
```
The script will automatically generate synthetic data.
No manual action needed.
```

### MLflow UI not opening
```
Check if port 5050 is in use:
- Windows: netstat -ano | findstr :5050
- Linux/Mac: lsof -i :5050

Kill the process or use a different port:
mlflow ui --port 5051
```

## Next Steps

1. **Train anomaly detection model** using the collected data
2. **Evaluate** model on held-out test set
3. **Deploy** model as FastAPI service on port 8000
4. **Integrate** with Kubernetes for serving predictions
5. **Monitor** model performance and retrain regularly

## References

- [MLflow Documentation](https://mlflow.org/docs/latest/)
- [Scikit-learn Anomaly Detection](https://scikit-learn.org/stable/modules/outlier_detection.html)
- [Prometheus Metrics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
