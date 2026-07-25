import numpy as np
import pandas as pd
import os
import sys

print("Python:", sys.executable)
print("Working directory:", os.getcwd())
print("PATH:", os.environ.get("PATH", "")[:500])  # first 500 chars
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout, Input
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, precision_score, recall_score, f1_score
import mlflow
import joblib
import json
import os
import logging
from datetime import datetime
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Config at top
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = os.getenv("DATA_PATH", str(BASE_DIR / "data" / "sample_data" / "metrics.csv"))
MODEL_OUTPUT_DIR = os.getenv("MODEL_OUTPUT_DIR", str(Path(__file__).resolve().parent / "saved"))
SEQUENCE_LENGTH = 30
FEATURES = ["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
THRESHOLD_STD_MULTIPLIER = 2.5
EPOCHS = 30
BATCH_SIZE = 16
LSTM_UNITS_1 = 32
LSTM_UNITS_2 = 16
DROPOUT_RATE = 0.2
EXPERIMENT_NAME = "novasre-anomaly-detection"

def load_and_preprocess(data_path: str):
    """
    Load CSV dataset, sort by timestamp if present, extract features,
    normalize latency_ms by dividing by 5000 (or max), and fit a MinMaxScaler.
    """
    path = Path(data_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found at {path}")
        
    logger.info(f"Loading telemetry data from {path}")
    df = pd.read_csv(path)
    
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        
    df = df.dropna(subset=FEATURES).reset_index(drop=True)
    
    max_lat = max(5000.0, float(df["latency_ms"].max()))
    logger.info(f"Normalizing latency_ms by dividing by {max_lat}")
    
    feature_df = df[FEATURES].copy()
    feature_df["latency_ms"] = feature_df["latency_ms"] / max_lat
    
    scaler = MinMaxScaler()
    scaled_data = scaler.fit_transform(feature_df)
    
    return scaled_data, scaler, df

def create_sequences(data: np.ndarray, seq_length: int):
    """
    Generate sliding window sequences for sequence-to-one auto-regressive prediction.
    X[i] = data[i : i + seq_length]  shape: (seq_length, n_features)
    y[i] = data[i + seq_length]      shape: (n_features,)
    """
    X, y = [], []
    for i in range(len(data) - seq_length):
        X.append(data[i : i + seq_length])
        y.append(data[i + seq_length])
        
    X_arr = np.array(X)
    y_arr = np.array(y)
    print(f"Created {len(X_arr)} sequences of length {seq_length}")
    return X_arr, y_arr

def build_model(seq_length: int, n_features: int) -> Sequential:
    """
    Build and compile a lightweight CPU-optimized Sequential LSTM model.
    """
    logger.info(f"Building LSTM model: Input shape=({seq_length}, {n_features})")
    model = Sequential([
        Input(shape=(seq_length, n_features)),
        LSTM(LSTM_UNITS_1, return_sequences=True),
        Dropout(DROPOUT_RATE),
        LSTM(LSTM_UNITS_2, return_sequences=False),
        Dropout(DROPOUT_RATE),
        Dense(n_features)
    ])
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=0.001),
        loss="mse",
        metrics=["mae"]
    )
    model.summary()
    return model

def calculate_threshold(model: Sequential, X_train: np.ndarray, y_train: np.ndarray) -> float:
    """
    Compute reconstruction MSE error on training samples and calculate threshold:
    threshold = mean_error + (THRESHOLD_STD_MULTIPLIER * std_error)
    """
    logger.info("Computing reconstruction MSE error threshold on training sequences...")
    predictions = model.predict(X_train, verbose=0)
    mse = np.mean((y_train - predictions) ** 2, axis=1)
    mean_error = np.mean(mse)
    std_error = np.std(mse)
    threshold = mean_error + (THRESHOLD_STD_MULTIPLIER * std_error)
    print(f"Anomaly threshold set to: {threshold:.8f}")
    return float(threshold)

def evaluate_on_labeled_data(model: Sequential, df: pd.DataFrame, scaler: MinMaxScaler, threshold: float):
    """
    Evaluate trained LSTM model against ground-truth is_anomaly labels.
    """
    if "is_anomaly" not in df.columns:
        logger.warning("No 'is_anomaly' column found in DataFrame. Skipping ground truth evaluation.")
        return {}
        
    feature_df = df[FEATURES].copy()
    max_lat = max(5000.0, float(df["latency_ms"].max()))
    feature_df["latency_ms"] = feature_df["latency_ms"] / max_lat
    scaled_data = scaler.transform(feature_df)
    
    X_seq, y_seq = create_sequences(scaled_data, SEQUENCE_LENGTH)
    ground_truth = df["is_anomaly"].values[SEQUENCE_LENGTH:]
    
    predictions = model.predict(X_seq, verbose=0)
    mse = np.mean((y_seq - predictions) ** 2, axis=1)
    y_pred = np.where(mse > threshold, 1, 0)
    
    acc = accuracy_score(ground_truth, y_pred)
    prec = precision_score(ground_truth, y_pred, zero_division=0)
    rec = recall_score(ground_truth, y_pred, zero_division=0)
    f1 = f1_score(ground_truth, y_pred, zero_division=0)
    
    print("\n--- Evaluation on Labeled Test Data ---")
    print(classification_report(ground_truth, y_pred, zero_division=0))
    print("Confusion Matrix:")
    print(confusion_matrix(ground_truth, y_pred))
    
    return {
        "accuracy": acc,
        "precision": prec,
        "recall": rec,
        "f1": f1
    }

def main():
    logger.info("Starting LSTM training pipeline...")
    os.makedirs(MODEL_OUTPUT_DIR, exist_ok=True)
    
    scaled_data, scaler, df = load_and_preprocess(DATA_PATH)
    X, y = create_sequences(scaled_data, SEQUENCE_LENGTH)
    
    # 80/20 train/validation split for sequence data
    split_idx = int(len(X) * 0.8)
    X_train, X_val = X[:split_idx], X[split_idx:]
    y_train, y_val = y[:split_idx], y[split_idx:]
    
    model = build_model(SEQUENCE_LENGTH, len(FEATURES))
    
    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name=f"lstm_{datetime.now().strftime('%Y%m%d_%H%M%S')}") as run:
        logger.info(f"MLflow Run ID: {run.info.run_id}")
        
        mlflow.log_params({
            "model_type": "LSTM",
            "sequence_length": SEQUENCE_LENGTH,
            "lstm_units_1": LSTM_UNITS_1,
            "lstm_units_2": LSTM_UNITS_2,
            "dropout_rate": DROPOUT_RATE,
            "epochs": EPOCHS,
            "batch_size": BATCH_SIZE,
            "threshold_std_multiplier": THRESHOLD_STD_MULTIPLIER,
            "n_features": len(FEATURES),
            "features": str(FEATURES)
        })
        
        best_model_path = os.path.join(MODEL_OUTPUT_DIR, "lstm_best.keras")
        callbacks = [
            EarlyStopping(
                monitor="val_loss",
                patience=5,
                restore_best_weights=True,
                verbose=1
            ),
            ModelCheckpoint(
                best_model_path,
                monitor="val_loss",
                save_best_only=True,
                verbose=1
            ),
            ReduceLROnPlateau(
                monitor="val_loss",
                factor=0.5,
                patience=3,
                verbose=1
            )
        ]
        
        history = model.fit(
            X_train, y_train,
            epochs=EPOCHS,
            batch_size=BATCH_SIZE,
            validation_data=(X_val, y_val),
            callbacks=callbacks,
            verbose=1
        )
        
        threshold = calculate_threshold(model, X_train, y_train)
        eval_metrics = evaluate_on_labeled_data(model, df, scaler, threshold)
        
        mlflow.log_metrics({
            "final_train_loss": float(history.history["loss"][-1]),
            "final_val_loss": float(history.history["val_loss"][-1]),
            "best_val_loss": float(min(history.history["val_loss"])),
            "epochs_trained": len(history.history["loss"]),
            "anomaly_threshold": float(threshold),
            "accuracy": float(eval_metrics.get("accuracy", 0)),
            "precision": float(eval_metrics.get("precision", 0)),
            "recall": float(eval_metrics.get("recall", 0)),
            "f1_score": float(eval_metrics.get("f1", 0))
        })
        
        # Save model, scaler, threshold, config
        model_save_path = os.path.join(MODEL_OUTPUT_DIR, "lstm_model.keras")
        scaler_save_path = os.path.join(MODEL_OUTPUT_DIR, "lstm_scaler.pkl")
        threshold_save_path = os.path.join(MODEL_OUTPUT_DIR, "threshold.npy")
        config_save_path = os.path.join(MODEL_OUTPUT_DIR, "config.json")
        
        model.save(model_save_path)
        joblib.dump(scaler, scaler_save_path)
        np.save(threshold_save_path, np.array([threshold]))
        
        config = {
            "sequence_length": SEQUENCE_LENGTH,
            "features": FEATURES,
            "threshold": float(threshold),
            "trained_at": datetime.now().isoformat(),
            "best_val_loss": float(min(history.history["val_loss"])),
            "epochs_trained": len(history.history["loss"])
        }
        with open(config_save_path, "w") as f:
            json.dump(config, f, indent=2)
            
        try:
            import mlflow.tensorflow
            mlflow.tensorflow.log_model(
                model,
                "lstm_model",
                registered_model_name="NovaSRE-LSTM"
            )
        except Exception as e:
            logger.warning(f"Could not register model in MLflow: {e}")
            
        print("\n" + "="*50)
        print("LSTM TRAINING COMPLETE")
        print("="*50)
        print(f"Best val_loss:    {min(history.history['val_loss']):.6f}")
        print(f"Epochs trained:   {len(history.history['loss'])}")
        print(f"Threshold:        {threshold:.8f}")
        print(f"Accuracy:         {eval_metrics.get('accuracy', 0):.3f}")
        print(f"Model saved to:   {MODEL_OUTPUT_DIR}")
        print(f"View in MLflow:   mlflow ui --port 5050")
        print("="*50)

if __name__ == "__main__":
    main()
