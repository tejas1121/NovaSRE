"""
NovaSRE - Isolation Forest Training

Trains an Isolation Forest model on Kubernetes metrics and logs the
training process to MLflow.

Run:
    python ml/models/isolation_forest/train.py

View MLflow:
    mlflow ui --port 5050
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(name)s:%(message)s",
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = BASE_DIR / "data" / "sample_data" / "metrics.csv"

MODEL_OUTPUT_DIR = (
    BASE_DIR
    / "models"
    / "isolation_forest"
    / "saved"
)

# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

FEATURE_COLUMNS = [
    "cpu_usage",
    "memory_usage",
    "latency_ms",
    "error_rate",
]

TARGET_COLUMN = "is_anomaly"

CONTAMINATION = 0.05
RANDOM_STATE = 42
TEST_SIZE = 0.20

MLFLOW_EXPERIMENT_NAME = "novasre-anomaly-detection"

# ---------------------------------------------------------------------
# Data Loading
# ---------------------------------------------------------------------


def load_and_preprocess():
    """
    Load metrics dataset and preprocess features.

    Returns
    -------
    X : pd.DataFrame
        Feature matrix.

    y : pd.Series
        Labels.

    scaler : StandardScaler
        Fitted scaler.
    """

    logger.info(f"Loading data from {DATA_PATH}")

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found:\n{DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    logger.info("Loaded %d rows", len(df))

    df = df.dropna(
        subset=FEATURE_COLUMNS + [TARGET_COLUMN]
    )

    logger.info(
        "Rows after dropping missing values: %d",
        len(df),
    )

    X = df[FEATURE_COLUMNS].copy()
    y = df[TARGET_COLUMN].copy()

    logger.info(
        "Label distribution: %s",
        y.value_counts().to_dict(),
    )

    # Normalize latency
    X["latency_ms"] = X["latency_ms"] / 5000.0

    scaler = StandardScaler()

    X_scaled = scaler.fit_transform(X)

    X_scaled = pd.DataFrame(
        X_scaled,
        columns=FEATURE_COLUMNS,
    )

    logger.info(
        "Feature matrix shape: %s",
        X_scaled.shape,
    )

    return X_scaled, y, scaler


# ---------------------------------------------------------------------
# Model Training
# ---------------------------------------------------------------------


def train_isolation_forest(
    X_train: pd.DataFrame,
) -> IsolationForest:
    """
    Train Isolation Forest.
    """

    logger.info(
        "Training Isolation Forest..."
    )

    model = IsolationForest(
        n_estimators=100,
        contamination=CONTAMINATION,
        random_state=RANDOM_STATE,
        max_samples="auto",
        n_jobs=-1,
        verbose=1,
    )

    model.fit(X_train)

    logger.info("Training complete")

    return model


# ---------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------


def evaluate_model(
    model: IsolationForest,
    X_test: pd.DataFrame,
    y_test: pd.Series,
):
    """
    Evaluate model performance.
    """

    logger.info("Evaluating model...")

    predictions = model.predict(X_test)

    y_pred = np.where(
        predictions == -1,
        1,
        0,
    )

    accuracy = accuracy_score(
        y_test,
        y_pred,
    )

    precision = precision_score(
        y_test,
        y_pred,
        zero_division=0,
    )

    recall = recall_score(
        y_test,
        y_pred,
        zero_division=0,
    )

    f1 = f1_score(
        y_test,
        y_pred,
        zero_division=0,
    )

    anomaly_scores = -model.decision_function(
        X_test
    )

    roc_auc = roc_auc_score(
        y_test,
        anomaly_scores,
    )

    cm = confusion_matrix(
        y_test,
        y_pred,
    )

    logger.info("\n%s", "=" * 80)
    logger.info("CLASSIFICATION REPORT")
    logger.info("\n%s", classification_report(
        y_test,
        y_pred,
    ))

    logger.info("CONFUSION MATRIX")
    logger.info("\n%s", cm)

    logger.info(
        "TN=%d FP=%d",
        cm[0, 0],
        cm[0, 1],
    )

    logger.info(
        "FN=%d TP=%d",
        cm[1, 0],
        cm[1, 1],
    )

    logger.info("%s\n", "=" * 80)

    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "roc_auc": roc_auc,
    }
# ---------------------------------------------------------------------
# Main Training Pipeline
# ---------------------------------------------------------------------


def main() -> None:
    """Main training pipeline."""

    logger.info("\n" + "=" * 80)
    logger.info("NovaSRE ISOLATION FOREST TRAINING")
    logger.info("=" * 80)
    logger.info("MLflow UI: mlflow ui --port 5050\n")

    try:
        # -----------------------------------------------------------------
        # Load dataset
        # -----------------------------------------------------------------

        X, y, scaler = load_and_preprocess()

        X_train, X_test, y_train, y_test = train_test_split(
            X,
            y,
            test_size=TEST_SIZE,
            random_state=RANDOM_STATE,
            stratify=y,
        )

        logger.info(
            "Train samples: %d | Test samples: %d",
            len(X_train),
            len(X_test),
        )

        # -----------------------------------------------------------------
        # MLflow
        # -----------------------------------------------------------------

        mlflow.set_experiment(MLFLOW_EXPERIMENT_NAME)

        run_name = (
            f"isolation_forest_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )

        with mlflow.start_run(run_name=run_name):

            # -------------------------------------------------------------
            # Parameters
            # -------------------------------------------------------------

            logger.info("Logging parameters to MLflow...")

            mlflow.log_params(
                {
                    "model_type": "IsolationForest",
                    "n_estimators": 100,
                    "contamination": CONTAMINATION,
                    "random_state": RANDOM_STATE,
                    "test_size": TEST_SIZE,
                    "features": ",".join(FEATURE_COLUMNS),
                    "training_samples": len(X_train),
                    "testing_samples": len(X_test),
                }
            )

            # -------------------------------------------------------------
            # Train
            # -------------------------------------------------------------

            model = train_isolation_forest(X_train)

            # -------------------------------------------------------------
            # Evaluate
            # -------------------------------------------------------------

            metrics = evaluate_model(
                model,
                X_test,
                y_test,
            )

            # -------------------------------------------------------------
            # Metrics
            # -------------------------------------------------------------

            logger.info("Logging metrics to MLflow...")

            mlflow.log_metrics(
                {
                    "accuracy": metrics["accuracy"],
                    "precision": metrics["precision"],
                    "recall": metrics["recall"],
                    "f1_score": metrics["f1"],
                    "roc_auc": metrics["roc_auc"],
                }
            )

            # -------------------------------------------------------------
            # Save Local Model
            # -------------------------------------------------------------

            MODEL_OUTPUT_DIR.mkdir(
                parents=True,
                exist_ok=True,
            )

            model_path = (
                MODEL_OUTPUT_DIR
                / "isolation_forest.pkl"
            )

            scaler_path = (
                MODEL_OUTPUT_DIR
                / "scaler.pkl"
            )

            joblib.dump(
                model,
                model_path,
            )

            joblib.dump(
                scaler,
                scaler_path,
            )

            logger.info(
                "Model saved to %s",
                model_path,
            )

            logger.info(
                "Scaler saved to %s",
                scaler_path,
            )

            # -------------------------------------------------------------
            # Log Model to MLflow
            # -------------------------------------------------------------

            logger.info("Registering model in MLflow...")

            mlflow.sklearn.log_model(
                sk_model=model,
                artifact_path="model",
                registered_model_name="NovaSRE-IsolationForest",
            )

            # -------------------------------------------------------------
            # Summary
            # -------------------------------------------------------------

            run_id = mlflow.active_run().info.run_id

            logger.info("\n" + "=" * 80)
            logger.info("TRAINING SUMMARY")
            logger.info("=" * 80)

            logger.info("Run ID     : %s", run_id)
            logger.info("Model Path : %s", model_path)
            logger.info("Scaler Path: %s", scaler_path)

            logger.info(
                "Accuracy   : %.4f",
                metrics["accuracy"],
            )

            logger.info(
                "Precision  : %.4f",
                metrics["precision"],
            )

            logger.info(
                "Recall     : %.4f",
                metrics["recall"],
            )

            logger.info(
                "F1 Score   : %.4f",
                metrics["f1"],
            )

            logger.info(
                "ROC-AUC    : %.4f",
                metrics["roc_auc"],
            )

            logger.info("=" * 80)

    except Exception as exc:
        logger.exception(
            "Training failed: %s",
            exc,
        )
        raise


# ---------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------

if __name__ == "__main__":
    main()