import pandas as pd
import numpy as np
import joblib
import logging
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_curve,
    auc,
    roc_auc_score
)
import matplotlib
matplotlib.use('Agg')  # Set backend to avoid window displays in headless run
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Paths setup
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data" / "sample_data" / "metrics.csv"
MODEL_DIR = Path(__file__).resolve().parent / "saved"
MODEL_PATH = MODEL_DIR / "isolation_forest.pkl"
SCALER_PATH = MODEL_DIR / "scaler.pkl"

FEATURE_COLUMNS = ["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
RANDOM_STATE = 42

def load_data_and_artifacts() -> tuple:
    """
    Load metrics dataset and split to retrieve the test subset matching train.py.
    Also load the saved model and scaler.
    
    Returns:
        tuple of (X_test_scaled, y_test, model, scaler)
    """
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATA_PATH}")
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model file not found at {MODEL_PATH}")
    if not SCALER_PATH.exists():
        raise FileNotFoundError(f"Scaler file not found at {SCALER_PATH}")
        
    logger.info("Loading dataset and test split...")
    df = pd.read_csv(DATA_PATH)
    
    # Preprocess matching train.py exactly
    cols_to_check = FEATURE_COLUMNS + ["is_anomaly"]
    df = df.dropna(subset=cols_to_check)
    
    X = df[FEATURE_COLUMNS].copy()
    y = df["is_anomaly"].copy()
    
    X["latency_ms"] = X["latency_ms"] / 5000.0
    
    # Train/test split matching train.py
    _, X_test, _, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )
    
    logger.info("Loading model and scaler artifacts...")
    model = joblib.load(MODEL_PATH)
    scaler = joblib.load(SCALER_PATH)
    
    # Scale features
    X_test_scaled = scaler.transform(X_test)
    
    return X_test_scaled, y_test, model, scaler

def generate_plots(
    y_test: pd.Series,
    y_pred: np.ndarray,
    anomaly_scores: np.ndarray,
    output_dir: Path
) -> None:
    """
    Generate and save ROC curve and Confusion Matrix heatmap.
    
    Args:
        y_test: True anomaly labels.
        y_pred: Predicted anomaly labels (0 or 1).
        anomaly_scores: Outlier scores from decision function.
        output_dir: Path to save the PNG plots.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Generate ROC Curve
    fpr, tpr, _ = roc_curve(y_test, anomaly_scores)
    roc_auc = auc(fpr, tpr)
    
    plt.figure(figsize=(8, 6))
    plt.plot(fpr, tpr, color='darkorange', lw=2, label=f'ROC curve (area = {roc_auc:.4f})')
    plt.plot([0, 1], [0, 1], color='navy', lw=2, linestyle='--')
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.xlabel('False Positive Rate')
    plt.ylabel('True Positive Rate')
    plt.title('Receiver Operating Characteristic (ROC) - Isolation Forest')
    plt.legend(loc="lower right")
    plt.grid(True, alpha=0.3)
    
    roc_path = output_dir / "roc_curve.png"
    plt.savefig(roc_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"ROC Curve plot saved to {roc_path}")
    
    # 2. Generate Confusion Matrix Heatmap
    cm = confusion_matrix(y_test, y_pred)
    
    plt.figure(figsize=(7, 5))
    sns.heatmap(
        cm,
        annot=True,
        fmt='d',
        cmap='Blues',
        xticklabels=['Normal', 'Anomaly'],
        yticklabels=['Normal', 'Anomaly']
    )
    plt.ylabel('True label')
    plt.xlabel('Predicted label')
    plt.title('Confusion Matrix - Isolation Forest')
    
    cm_path = output_dir / "confusion_matrix.png"
    plt.savefig(cm_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"Confusion Matrix plot saved to {cm_path}")

def run_evaluation() -> None:
    """Perform model evaluation on test set, compute metrics, print summary, and save plots."""
    logger.info("Starting Isolation Forest model evaluation...")
    try:
        X_test_scaled, y_test, model, scaler = load_data_and_artifacts()
        
        # Predictions: predict returns -1 for anomalies and 1 for normal values
        raw_preds = model.predict(X_test_scaled)
        y_pred = np.where(raw_preds == -1, 1, 0)
        
        # Anomaly scores: decision_function returns negative values for outliers,
        # so negative decision_function is more positive for outliers.
        anomaly_scores = -model.decision_function(X_test_scaled)
        
        # Calculate Metrics
        accuracy = accuracy_score(y_test, y_pred)
        precision = precision_score(y_test, y_pred, zero_division=0)
        recall = recall_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)
        
        try:
            roc_auc = roc_auc_score(y_test, anomaly_scores)
        except Exception as e:
            logger.warning(f"Failed to calculate decision score ROC AUC ({e}). Fallback to prediction labels.")
            roc_auc = roc_auc_score(y_test, y_pred)
            
        clf_report = classification_report(y_test, y_pred, zero_division=0)
        cm = confusion_matrix(y_test, y_pred)
        
        # Generate & save visual assets
        generate_plots(y_test, y_pred, anomaly_scores, MODEL_DIR)
        
        # Print summary report
        print("\n" + "="*60)
        print("ISOLATION FOREST EVALUATION SUMMARY")
        print("="*60)
        print(f"Accuracy:            {accuracy:.2%}")
        print(f"Precision:           {precision:.2%}")
        print(f"Recall:              {recall:.2%}")
        print(f"F1 Score:            {f1:.2%}")
        print(f"ROC-AUC:             {roc_auc:.4f}")
        print("\nConfusion Matrix:")
        print(f"  True Negatives (Normal correctly flagged):   {cm[0][0]}")
        print(f"  False Positives (Normal falsely flagged):    {cm[0][1]}")
        print(f"  False Negatives (Anomaly missed):            {cm[1][0]}")
        print(f"  True Positives (Anomaly correctly flagged):  {cm[1][1]}")
        print("\nClassification Report:")
        print(clf_report)
        print("="*60)
        
    except Exception as e:
        logger.error(f"Error during evaluation process: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    run_evaluation()
