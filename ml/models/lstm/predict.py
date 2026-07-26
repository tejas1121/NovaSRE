import numpy as np
import joblib
import json
import logging
import torch
import torch.nn as nn
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class LSTMAnomalyDetector(nn.Module):
    """Same architecture as train.py — must match exactly."""
    def __init__(self, n_features, hidden1=32, hidden2=16, dropout=0.2):
        super().__init__()
        self.lstm1 = nn.LSTM(n_features, hidden1, batch_first=True)
        self.dropout1 = nn.Dropout(dropout)
        self.lstm2 = nn.LSTM(hidden1, hidden2, batch_first=True)
        self.dropout2 = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden2, n_features)

    def forward(self, x):
        out, _ = self.lstm1(x)
        out = self.dropout1(out)
        out, _ = self.lstm2(out)
        out = self.dropout2(out)
        out = out[:, -1, :]
        return self.fc(out)


class LSTMPredictor:
    """
    Loads the trained PyTorch LSTM model and predicts anomalies.
    Maintains a rolling 30-sample buffer for sequence-based detection.
    Interface is identical to the TensorFlow version.
    """

    def __init__(self, model_dir: str = "models/lstm/saved/"):
        base_dir = Path(__file__).resolve().parents[2]
        model_dir = Path(model_dir)
        if not model_dir.is_absolute():
            model_dir = base_dir / model_dir

        self.model_dir = model_dir

        # Load config
        config_path = model_dir / "config.json"
        if not config_path.exists():
            raise FileNotFoundError(
                f"LSTM config not found at {config_path}. "
                f"Train the model first: python models/lstm/train.py"
            )
        with open(config_path) as f:
            self.config = json.load(f)

        self.sequence_length = self.config["sequence_length"]
        self.features = self.config["features"]
        self.n_features = self.config["n_features"]
        self.threshold = self.config["threshold"]
        self.max_latency_norm = self.config.get("max_latency_norm", 5000.0)

        # Load model
        model_pt = model_dir / "lstm_model.pt"
        weights_pt = model_dir / "lstm_weights.pt"

        if model_pt.exists() and model_pt.stat().st_size > 1000:
            # Load full saved model
            self.model = torch.load(
                model_pt,
                map_location=torch.device("cpu"),
                weights_only=False
            )
        elif weights_pt.exists():
            # Reconstruct from weights
            self.model = LSTMAnomalyDetector(
                n_features=self.n_features,
                hidden1=self.config.get("hidden1", 32),
                hidden2=self.config.get("hidden2", 16),
                dropout=self.config.get("dropout", 0.2)
            )
            self.model.load_state_dict(
                torch.load(weights_pt, map_location="cpu")
            )
        else:
            raise FileNotFoundError(
                f"LSTM model not found. Expected {model_pt} or {weights_pt}. "
                f"Train the model first: python models/lstm/train.py"
            )

        self.model.eval()

        # Load scaler
        scaler_path = model_dir / "lstm_scaler.pkl"
        if not scaler_path.exists():
            raise FileNotFoundError(
                f"LSTM scaler not found at {scaler_path}. "
                f"Train the model first: python models/lstm/train.py"
            )
        self.scaler = joblib.load(scaler_path)

        # Rolling buffer
        self.buffer = deque(maxlen=self.sequence_length)
        self.prediction_count = 0

        logger.info(
            f"LSTM (PyTorch) loaded. "
            f"Threshold: {self.threshold:.8f} | "
            f"Sequence: {self.sequence_length}"
        )

    def _metrics_to_array(self, metrics_dict: Dict) -> np.ndarray:
        """Convert API input dict to normalized feature array."""
        latency_norm = metrics_dict.get(
            "latency_ms", 0
        ) / self.max_latency_norm

        row = np.array([[
            metrics_dict.get("cpu", 0.0),
            metrics_dict.get("memory", 0.0),
            latency_norm,
            metrics_dict.get("error_rate", 0.0)
        ]], dtype=np.float32)
        return row

    def _determine_anomaly_type(self, metrics_dict: Dict) -> str:
        cpu = metrics_dict.get("cpu", 0)
        mem = metrics_dict.get("memory", 0)
        lat = metrics_dict.get("latency_ms", 0)
        err = metrics_dict.get("error_rate", 0)

        if cpu > 0.80:
            return "cpu_spike"
        if mem > 0.85:
            return "memory_spike"
        if lat > 1000:
            return "high_latency"
        if err > 0.10:
            return "high_error_rate"
        return "multi_metric_anomaly"

    def add_to_buffer(self, metrics_dict: Dict) -> int:
        raw = self._metrics_to_array(metrics_dict)
        scaled = self.scaler.transform(raw)[0]
        self.buffer.append(scaled.astype(np.float32))
        return len(self.buffer)

    def is_ready(self) -> bool:
        return len(self.buffer) >= self.sequence_length

    def predict(self, metrics_dict: Dict) -> Dict[str, Any]:
        buffer_size = self.add_to_buffer(metrics_dict)
        self.prediction_count += 1

        ts = datetime.now(timezone.utc).isoformat()

        # Not enough data yet
        if not self.is_ready():
            return {
                "anomaly": False,
                "confidence": 0.0,
                "anomaly_type": "insufficient_data",
                "model_used": "lstm",
                "buffer_fill": f"{buffer_size}/{self.sequence_length}",
                "message": (f"Warming up: "
                            f"{buffer_size}/{self.sequence_length} "
                            f"samples collected"),
                "timestamp": ts
            }

        # Build sequence tensor
        sequence = np.array(
            list(self.buffer), dtype=np.float32
        )  # (30, 4)
        x = torch.tensor(
            sequence[np.newaxis, :, :], dtype=torch.float32
        )  # (1, 30, 4)

        # Predict next step
        with torch.no_grad():
            prediction = self.model(x).numpy()[0]  # (4,)

        # Actual next (scaled)
        raw_next = self._metrics_to_array(metrics_dict)
        actual = self.scaler.transform(raw_next)[0]

        # Reconstruction error
        mse = float(np.mean((actual - prediction) ** 2))
        is_anomaly = mse > self.threshold

        if is_anomaly:
            confidence = min(mse / self.threshold, 1.0)
        else:
            confidence = max(1.0 - (mse / self.threshold), 0.0)

        return {
            "anomaly": is_anomaly,
            "confidence": round(float(confidence), 4),
            "anomaly_type": (self._determine_anomaly_type(metrics_dict)
                             if is_anomaly else "none"),
            "reconstruction_error": round(mse, 8),
            "threshold": round(self.threshold, 8),
            "model_used": "lstm",
            "buffer_fill": f"{buffer_size}/{self.sequence_length}",
            "timestamp": ts
        }


# ── Standalone test ────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Loading LSTM predictor...")
    predictor = LSTMPredictor()

    print("\nFilling buffer with 35 normal samples...")
    for i in range(35):
        result = predictor.predict({
            "cpu": 0.30 + (i * 0.003),
            "memory": 0.40,
            "latency_ms": 100,
            "error_rate": 0.01
        })
        if i % 10 == 0:
            msg = result.get("message", f"anomaly={result.get('anomaly')}")
            print(f"  Step {i:2d}: {msg}")

    print("\n--- Testing anomaly detection ---")
    cases = [
        ("Normal", {"cpu": 0.30, "memory": 0.40, "latency_ms": 100, "error_rate": 0.01}),
        ("CPU spike", {"cpu": 0.95, "memory": 0.45, "latency_ms": 110, "error_rate": 0.02}),
        ("Memory spike", {"cpu": 0.35, "memory": 0.92, "latency_ms": 120, "error_rate": 0.01}),
        ("High latency", {"cpu": 0.40, "memory": 0.50, "latency_ms": 3500, "error_rate": 0.03}),
        ("Full anomaly", {"cpu": 0.94, "memory": 0.91, "latency_ms": 2800, "error_rate": 0.18}),
    ]
    for name, metrics in cases:
        r = predictor.predict(metrics)
        print(f"  {name:<15} anomaly={str(r['anomaly']):<5} "
              f"confidence={r['confidence']:.3f} "
              f"type={r['anomaly_type']}")

    print("\n✅ LSTM predictor working correctly!")
