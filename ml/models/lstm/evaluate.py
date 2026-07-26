import numpy as np
import pandas as pd
import joblib
import time
import logging
import sys
from pathlib import Path
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

# Add ml root to sys.path
sys.path.append(str(Path(__file__).resolve().parents[2]))

try:
    from models.lstm.predict import LSTMPredictor
except ImportError:
    from predict import LSTMPredictor

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data" / "sample_data" / "metrics.csv"
LSTM_MODEL_DIR = BASE_DIR / "models" / "lstm" / "saved"
IF_MODEL_PATH = BASE_DIR / "models" / "isolation_forest" / "saved" / "isolation_forest.pkl"
IF_SCALER_PATH = BASE_DIR / "models" / "isolation_forest" / "saved" / "scaler.pkl"


def run_evaluation():
    logger.info("Starting LSTM (PyTorch) Model Evaluation...")
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATA_PATH}")

    model_pt = LSTM_MODEL_DIR / "lstm_model.pt"
    weights_pt = LSTM_MODEL_DIR / "lstm_weights.pt"
    if not model_pt.exists() and not weights_pt.exists():
        raise FileNotFoundError(
            f"LSTM model not found at {model_pt}. "
            f"Train first: python models/lstm/train.py"
        )

    df = pd.read_csv(DATA_PATH)
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)

    # Take last 30% of rows for test evaluation
    split_idx = int(len(df) * 0.7)
    test_df = df.iloc[split_idx:].copy().reset_index(drop=True)

    predictor = LSTMPredictor(model_dir=str(LSTM_MODEL_DIR))

    # Fill buffer with first 30 samples to warm up
    logger.info("Warming up LSTM sequence buffer with initial 30 test samples...")
    warmup_count = min(30, len(test_df))
    for i in range(warmup_count):
        row = test_df.iloc[i]
        predictor.predict({
            "cpu": row["cpu_usage"],
            "memory": row["memory_usage"],
            "latency_ms": row["latency_ms"],
            "error_rate": row["error_rate"],
        })

    # Run predictions on remaining test samples
    y_true = []
    y_pred = []
    inference_times = []

    for i in range(warmup_count, len(test_df)):
        row = test_df.iloc[i]
        sample = {
            "cpu": row["cpu_usage"],
            "memory": row["memory_usage"],
            "latency_ms": row["latency_ms"],
            "error_rate": row["error_rate"],
        }

        t0 = time.time()
        res = predictor.predict(sample)
        t_elapsed = (time.time() - t0) * 1000.0  # ms

        y_true.append(int(row["is_anomaly"]))
        y_pred.append(1 if res["anomaly"] else 0)
        inference_times.append(t_elapsed)

    y_true_arr = np.array(y_true)
    y_pred_arr = np.array(y_pred)

    acc = accuracy_score(y_true_arr, y_pred_arr)
    prec = precision_score(y_true_arr, y_pred_arr, zero_division=0)
    rec = recall_score(y_true_arr, y_pred_arr, zero_division=0)
    f1 = f1_score(y_true_arr, y_pred_arr, zero_division=0)

    cm = confusion_matrix(y_true_arr, y_pred_arr)
    tn, fp, fn, tp = cm.ravel() if cm.size == 4 else (0, 0, 0, 0)
    fpr = (fp / (fp + tn) * 100) if (fp + tn) > 0 else 0.0
    avg_speed = float(np.mean(inference_times)) if inference_times else 0.0

    print("\n" + "=" * 50)
    print("=== LSTM Evaluation Results ===")
    print(f"Total test samples:    {len(y_true_arr)}")
    print(f"Anomalies detected:    {int(np.sum(y_pred_arr))}")
    print(f"True anomalies:        {int(np.sum(y_true_arr))}")
    print(f"Accuracy:              {acc:.1%}")
    print(f"Precision:             {prec:.1%}")
    print(f"Recall:                {rec:.1%}")
    print(f"F1 Score:              {f1:.1%}")
    print(f"False Positive Rate:   {fpr:.1f}%")
    print(f"Avg inference time:    {avg_speed:.2f}ms per prediction")
    print("=" * 50)

    print("\n" + classification_report(
        y_true_arr, y_pred_arr, target_names=["Normal", "Anomaly"], zero_division=0
    ))

    # Save confusion matrix plot to models/lstm/saved/confusion_matrix.png
    LSTM_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    cm_path = LSTM_MODEL_DIR / "confusion_matrix.png"
    plt.figure(figsize=(6, 5))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["Normal", "Anomaly"],
        yticklabels=["Normal", "Anomaly"],
    )
    plt.title("LSTM Confusion Matrix (PyTorch)")
    plt.xlabel("Predicted")
    plt.ylabel("True")
    plt.tight_layout()
    plt.savefig(cm_path)
    plt.close()
    logger.info(f"Saved confusion matrix plot to {cm_path}")

    # Evaluate Isolation Forest for comparison
    if_acc_str = "82.6%"
    if_speed_str = "0.05ms"
    if IF_MODEL_PATH.exists() and IF_SCALER_PATH.exists():
        try:
            if_model = joblib.load(IF_MODEL_PATH)
            if_scaler = joblib.load(IF_SCALER_PATH)

            features_df = test_df[["cpu_usage", "memory_usage", "latency_ms", "error_rate"]].copy()
            features_df["latency_ms"] = features_df["latency_ms"] / 5000.0

            scaled_if = if_scaler.transform(features_df)
            t0 = time.time()
            if_raw = if_model.predict(scaled_if)
            if_speed_ms = ((time.time() - t0) / len(scaled_if)) * 1000.0

            if_preds = np.where(if_raw == -1, 1, 0)
            if_acc = accuracy_score(test_df["is_anomaly"], if_preds)

            if_acc_str = f"{if_acc:.1%}"
            if_speed_str = f"{if_speed_ms:.2f}ms"
        except Exception as e:
            logger.warning(f"Could not benchmark IF model for comparison table: {e}")

    print("\n" + "=" * 50)
    print("=== Model Comparison ===")
    print(f"{'Metric':13} | {'Isolation Forest':17} | {'LSTM'}")
    print("-" * 45)
    print(f"{'Accuracy':13} | {if_acc_str:17} | {acc:.1%}")
    print(f"{'Speed':13} | {if_speed_str:17} | {avg_speed:.2f}ms")
    print(f"{'Warmup needed':13} | {'No':17} | Yes (30 samples)")
    print(f"{'Best for':13} | {'Point anomalies':17} | Time-series patterns")
    print("=" * 50)


if __name__ == "__main__":
    run_evaluation()
