import numpy as np
import joblib
import json
import os
import logging
import pandas as pd
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Safe TensorFlow import
try:
    import tensorflow as tf
    TENSORFLOW_AVAILABLE = True
except ImportError as e:
    logger.warning(f"TensorFlow not available on host system: {e}")
    TENSORFLOW_AVAILABLE = False
    tf = None


class LSTMPredictor:
    """
    Sequence-based anomaly predictor using a trained LSTM Autoencoder model.
    Maintains a rolling buffer of 30 samples to predict next-step telemetry values
    and detect anomalies via reconstruction error thresholding.
    """
    
    def __init__(self, model_dir: str = "models/lstm/saved/"):
        """
        Initialize the predictor by loading model artifacts, configuration, and MinMaxScaler.
        """
        base_dir = Path(__file__).resolve().parents[2]
        model_path = Path(model_dir)
        if not model_path.is_absolute():
            model_path = base_dir / model_dir
            
        self.model_dir = model_path
        self.config_path = self.model_dir / "config.json"
        self.model_file = self.model_dir / "lstm_model.keras"
        self.scaler_file = self.model_dir / "lstm_scaler.pkl"
        
        self.config = {}
        self.sequence_length = 30
        self.features = ["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
        self.threshold = 0.005
        self.prediction_count = 0
        
        self.model = None
        self.scaler = None
        
        self._load_artifacts()
        self.buffer = deque(maxlen=self.sequence_length)
        
    def _load_artifacts(self) -> None:
        """Load config, Keras model, and scaler from disk."""
        if not self.config_path.exists():
            logger.warning(f"LSTM config file not found at {self.config_path}")
            return
            
        try:
            with open(self.config_path, "r") as f:
                self.config = json.load(f)
                
            self.sequence_length = int(self.config.get("sequence_length", 30))
            self.features = self.config.get("features", ["cpu_usage", "memory_usage", "latency_ms", "error_rate"])
            self.threshold = float(self.config.get("threshold", 0.005))
            
            if self.scaler_file.exists():
                self.scaler = joblib.load(self.scaler_file)
                
            if TENSORFLOW_AVAILABLE and self.model_file.exists():
                try:
                    self.model = tf.keras.models.load_model(str(self.model_file))
                    logger.info(f"LSTM loaded. Threshold: {self.threshold:.8f}, Sequence: {self.sequence_length}")
                except Exception as e:
                    logger.warning(f"Could not load Keras model from {self.model_file}: {e}")
                    self.model = None
            else:
                self.model = None
                
        except Exception as e:
            logger.warning(f"Error loading LSTM artifacts: {e}")

    def _metrics_to_df(self, metrics_dict: Dict[str, float]) -> pd.DataFrame:
        """
        Convert input metrics dict into a pandas DataFrame matching feature column names.
        Normalize latency_ms by dividing by 5000.
        """
        cpu = float(metrics_dict.get("cpu", metrics_dict.get("cpu_usage", 0.0)))
        memory = float(metrics_dict.get("memory", metrics_dict.get("memory_usage", 0.0)))
        latency = float(metrics_dict.get("latency_ms", 0.0)) / 5000.0
        error_rate = float(metrics_dict.get("error_rate", 0.0))
        
        return pd.DataFrame(
            [[cpu, memory, latency, error_rate]],
            columns=self.features
        )

    def add_to_buffer(self, metrics_dict: Dict[str, float]) -> int:
        """
        Convert metrics to scaled array, append to sequence buffer, and return buffer size.
        """
        df_feat = self._metrics_to_df(metrics_dict)
        if self.scaler is not None:
            scaled = self.scaler.transform(df_feat)[0]
        else:
            scaled = df_feat.values[0]
            
        self.buffer.append(scaled)
        return len(self.buffer)

    def _determine_anomaly_type(self, metrics_dict: Dict[str, float]) -> str:
        """
        Determine anomaly signature based on feature threshold breaches.
        """
        cpu = float(metrics_dict.get("cpu", metrics_dict.get("cpu_usage", 0.0)))
        memory = float(metrics_dict.get("memory", metrics_dict.get("memory_usage", 0.0)))
        latency = float(metrics_dict.get("latency_ms", 0.0))
        error_rate = float(metrics_dict.get("error_rate", 0.0))
        
        if cpu > 0.80:
            return "cpu_spike"
        elif memory > 0.85:
            return "memory_spike"
        elif latency > 1000.0:
            return "high_latency"
        elif error_rate > 0.10:
            return "high_error_rate"
        else:
            return "multi_metric_anomaly"

    def predict(self, metrics_dict: Dict[str, float]) -> Dict[str, Any]:
        """
        Add sample to rolling sequence buffer and calculate reconstruction error anomaly.
        """
        buffer_size = self.add_to_buffer(metrics_dict)
        self.prediction_count += 1
        
        if not TENSORFLOW_AVAILABLE or self.model is None or self.scaler is None:
            return {
                "anomaly": False,
                "confidence": 0.0,
                "anomaly_type": "model_unavailable",
                "model_used": "lstm",
                "buffer_fill": f"{buffer_size}/{self.sequence_length}",
                "message": "LSTM TensorFlow model unavailable",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        if buffer_size < self.sequence_length:
            return {
                "anomaly": False,
                "confidence": 0.0,
                "anomaly_type": "insufficient_data",
                "model_used": "lstm",
                "buffer_fill": f"{buffer_size}/{self.sequence_length}",
                "message": f"Warming up: {buffer_size}/{self.sequence_length} samples collected",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        # Predict next step from 30-sample rolling sequence buffer
        sequence = np.array(list(self.buffer)).reshape(1, self.sequence_length, len(self.features))
        prediction = self.model.predict(sequence, verbose=0)
        
        df_next = self._metrics_to_df(metrics_dict)
        actual_scaled = self.scaler.transform(df_next)[0]
        
        # Reconstruction error (MSE)
        mse = float(np.mean((actual_scaled - prediction[0]) ** 2))
        is_anomaly = bool(mse > self.threshold)
        
        if is_anomaly:
            confidence = min(mse / self.threshold, 1.0)
        else:
            confidence = max(1.0 - (mse / self.threshold), 0.0)
            
        return {
            "anomaly": is_anomaly,
            "confidence": round(confidence, 4),
            "anomaly_type": self._determine_anomaly_type(metrics_dict) if is_anomaly else "none",
            "reconstruction_error": round(mse, 8),
            "threshold": round(self.threshold, 8),
            "model_used": "lstm",
            "buffer_fill": f"{buffer_size}/{self.sequence_length}",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def is_ready(self) -> bool:
        """Check if buffer has accumulated enough samples to execute predictions."""
        return self.model is not None and len(self.buffer) >= self.sequence_length


if __name__ == "__main__":
    try:
        predictor = LSTMPredictor()
        
        print("Filling buffer with normal data...")
        for i in range(35):
            result = predictor.predict({
                "cpu": 0.30 + (i * 0.005),
                "memory": 0.40,
                "latency_ms": 100,
                "error_rate": 0.01
            })
            if i % 10 == 0:
                print(f"  Step {i}: {result.get('message', result.get('anomaly'))}")
                
        print("\nTesting anomaly detection...")
        anomaly_result = predictor.predict({
            "cpu": 0.95,
            "memory": 0.93,
            "latency_ms": 3500,
            "error_rate": 0.20
        })
        print(f"Anomaly test result: {anomaly_result}")
    except Exception as e:
        logger.error(f"Error testing LSTMPredictor: {e}")
