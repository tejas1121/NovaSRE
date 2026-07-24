import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score, confusion_matrix, accuracy_score, precision_score, recall_score, f1_score
import mlflow
import mlflow.sklearn
import joblib
import os
import logging
from datetime import datetime
from pathlib import Path
from typing import Tuple, Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Config section
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data" / "sample_data" / "metrics.csv"
MODEL_OUTPUT_DIR = Path(__file__).resolve().parent / "saved"
CONTAMINATION = 0.05
RANDOM_STATE = 42
FEATURE_COLUMNS = ["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
MLFLOW_EXPERIMENT_NAME = "novasre-anomaly-detection"

def load_and_preprocess_data(data_path: Path) -> Tuple[pd.DataFrame, pd.Series, StandardScaler]:
    """
    Load data from metrics.csv, drop missing values, split features and labels,
    normalize latency, and fit a StandardScaler on the features.
    
    Args:
        data_path: Path to the metrics.csv file.
        
    Returns:
        A tuple of (X_scaled_df, y, fitted_scaler) where X_scaled_df is a DataFrame
        containing the scaled features, y is the Series of labels, and fitted_scaler
        is the StandardScaler trained on the entire feature set (before split, or we fit on train).
        Wait, we will return the raw preprocessed X and y, and fit the scaler during train/test split.
    """
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found at {data_path}")
        
    logger.info(f"Loading dataset from {data_path}")
    df = pd.read_csv(data_path)
    
    # Drop missing values in feature or label columns
    cols_to_check = FEATURE_COLUMNS + ["is_anomaly"]
    initial_len = len(df)
    df = df.dropna(subset=cols_to_check)
    dropped_count = initial_len - len(df)
    if dropped_count > 0:
        logger.warning(f"Dropped {dropped_count} rows with missing values.")
        
    X = df[FEATURE_COLUMNS].copy()
    y = df["is_anomaly"].copy()
    
    # Normalize latency (divide by 5000 max as specified)
    logger.info("Normalizing latency_ms by dividing by 5000")
    X["latency_ms"] = X["latency_ms"] / 5000.0
    
    return X, y

def train_isolation_forest(X_train: np.ndarray, contamination: float, random_state: int) -> IsolationForest:
    """
    Train an Isolation Forest model on the training features.
    
    Args:
        X_train: Scaled training features.
        contamination: The proportion of outliers in the data set.
        random_state: Random state seed.
        
    Returns:
        Trained IsolationForest model.
    """
    logger.info(f"Training Isolation Forest with contamination={contamination}, random_state={random_state}")
    model = IsolationForest(
        n_estimators=100,
        contamination=contamination,
        random_state=random_state,
        n_jobs=-1
    )
    model.fit(X_train)
    return model

def evaluate_model(model: IsolationForest, X_test: np.ndarray, y_test: pd.Series) -> Dict[str, Any]:
    """
    Evaluate the trained Isolation Forest model on test features and labels.
    
    Args:
        model: Trained Isolation Forest model.
        X_test: Scaled test features.
        y_test: True labels.
        
    Returns:
        Dictionary of calculated metrics.
    """
    # model.predict returns -1 for anomaly, 1 for normal
    raw_preds = model.predict(X_test)
    y_pred = np.where(raw_preds == -1, 1, 0)
    
    accuracy = accuracy_score(y_test, y_pred)
    precision = precision_score(y_test, y_pred, zero_division=0)
    recall = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    
    # Isolation forest anomaly score (more negative = more anomalous)
    # The decision function returns negative values for anomalies, positive for normal
    # We can use the negative decision function or prediction probability for ROC-AUC
    # Let's use the negative decision function values (higher value = more anomalous)
    scores = -model.decision_function(X_test)
    try:
        roc_auc = roc_auc_score(y_test, scores)
    except Exception as e:
        logger.warning(f"Failed to calculate decision-score ROC AUC ({e}). Using binary predictions.")
        roc_auc = roc_auc_score(y_test, y_pred)
        
    clf_report = classification_report(y_test, y_pred, output_dict=False)
    conf_matrix = confusion_matrix(y_test, y_pred)
    
    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "roc_auc": roc_auc,
        "classification_report": clf_report,
        "confusion_matrix": conf_matrix
    }

def main() -> None:
    """Main training flow with MLflow tracking and local artifact saving."""
    logger.info("Starting Isolation Forest training for NovaSRE...")
    
    try:
        # Load and preprocess
        X, y = load_and_preprocess_data(DATA_PATH)
        
        # Train/test split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
        )
        logger.info(f"Dataset split: Train set size = {len(X_train)}, Test set size = {len(X_test)}")
        
        # Fit scaler on training set, then transform both train and test
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        # MLflow setup
        mlflow.set_experiment(MLFLOW_EXPERIMENT_NAME)
        
        run_name = f"isolation_forest_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        with mlflow.start_run(run_name=run_name) as run:
            logger.info(f"MLflow Run Active: {run.info.run_id}")
            
            # Log parameters
            mlflow.log_param("model_type", "IsolationForest")
            mlflow.log_param("contamination", CONTAMINATION)
            mlflow.log_param("n_estimators", 100)
            mlflow.log_param("random_state", RANDOM_STATE)
            mlflow.log_param("features", FEATURE_COLUMNS)
            mlflow.log_param("dataset_size", len(X))
            mlflow.log_param("train_size", len(X_train))
            mlflow.log_param("test_size", len(X_test))
            
            # Train
            model = train_isolation_forest(X_train_scaled, CONTAMINATION, RANDOM_STATE)
            
            # Evaluate
            metrics = evaluate_model(model, X_test_scaled, y_test)
            
            # Log metrics
            mlflow.log_metric("accuracy", metrics["accuracy"])
            mlflow.log_metric("precision", metrics["precision"])
            mlflow.log_metric("recall", metrics["recall"])
            mlflow.log_metric("f1_score", metrics["f1"])
            mlflow.log_metric("roc_auc", metrics["roc_auc"])
            
            # Log model to MLflow
            mlflow.sklearn.log_model(
                sk_model=model,
                artifact_path="isolation_forest_model",
                registered_model_name="NovaSRE-IsolationForest"
            )
            
            # Save locally
            MODEL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            model_path = MODEL_OUTPUT_DIR / "isolation_forest.pkl"
            scaler_path = MODEL_OUTPUT_DIR / "scaler.pkl"
            
            joblib.dump(model, model_path)
            joblib.dump(scaler, scaler_path)
            
            logger.info(f"Model saved locally to {model_path}")
            logger.info(f"Scaler saved locally to {scaler_path}")
            
            # Console outputs
            print("\n" + "="*50)
            print("TRAINING SUMMARY")
            print("="*50)
            print(f"MLflow Run ID: {run.info.run_id}")
            print(f"Accuracy:      {metrics['accuracy']:.4f}")
            print(f"Precision:     {metrics['precision']:.4f}")
            print(f"Recall:        {metrics['recall']:.4f}")
            print(f"F1 Score:      {metrics['f1']:.4f}")
            print(f"ROC-AUC:       {metrics['roc_auc']:.4f}")
            print("\nClassification Report:")
            print(metrics["classification_report"])
            print("Confusion Matrix:")
            print(metrics["confusion_matrix"])
            print("="*50)
            
    except Exception as e:
        logger.error(f"Error during training process: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    main()
