"""
MLflow Tracking Server Setup for NovaSRE

This module configures MLflow for local experiment tracking.

Usage:
    Run MLflow UI locally:
        mlflow ui --port 5050
    
    Open in browser:
        http://localhost:5050
    
    All model experiments and runs will be logged here.

Configuration:
    - MLFLOW_TRACKING_URI: ./mlruns (local file-based tracking)
    - All metrics, parameters, and artifacts stored locally
    - No remote server required for development

Example experiment tracking:
    import mlflow
    import mlflow.sklearn
    
    with mlflow.start_run():
        mlflow.log_param("alpha", 0.5)
        mlflow.log_metric("accuracy", 0.95)
        mlflow.sklearn.log_model(model, "model")
"""

import os
from pathlib import Path
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configure MLflow to use local file store
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "./mlruns")

# Ensure tracking directory exists
Path(MLFLOW_TRACKING_URI).mkdir(parents=True, exist_ok=True)

# Set MLflow tracking URI
os.environ["MLFLOW_TRACKING_URI"] = MLFLOW_TRACKING_URI

logger.info(f"MLflow tracking URI set to: {MLFLOW_TRACKING_URI}")
logger.info(f"Directory exists: {Path(MLFLOW_TRACKING_URI).exists()}")


def start_tracking_server():
    """
    Initialize MLflow tracking server (for local development).
    
    Run this once, then access the UI at http://localhost:5050
    
    Command:
        mlflow ui --port 5050 --backend-store-uri ./mlruns
    """
    logger.info("=" * 80)
    logger.info("MLFLOW TRACKING SERVER SETUP")
    logger.info("=" * 80)
    logger.info(f"\nTracking URI: {MLFLOW_TRACKING_URI}")
    logger.info(f"\nTo start MLflow UI locally, run:")
    logger.info(f"\n  mlflow ui --port 5050")
    logger.info(f"\nThen open in your browser:")
    logger.info(f"\n  http://localhost:5050")
    logger.info(f"\nAll experiments, runs, models, and metrics will be stored in:")
    logger.info(f"\n  {Path(MLFLOW_TRACKING_URI).absolute()}")
    logger.info("\n" + "=" * 80)


if __name__ == "__main__":
    start_tracking_server()
