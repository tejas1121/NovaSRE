import joblib
import numpy as np
import pandas as pd
import logging
from pathlib import Path
from typing import Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class IsolationForestPredictor:
    """
    Predictor class for loading, preprocessing, and querying the Isolation Forest anomaly detection model.
    """
    
    def __init__(self, model_path: Path, scaler_path: Path) -> None:
        """
        Initialize the predictor by loading the saved model and scaler.
        
        Args:
            model_path: Path to the saved IsolationForest pkl file.
            scaler_path: Path to the saved StandardScaler pkl file.
        """
        self.model_path = Path(model_path)
        self.scaler_path = Path(scaler_path)
        self.model = None
        self.scaler = None
        self._load_artifacts()
        
    def _load_artifacts(self) -> None:
        """Load model and scaler from local path with error handling."""
        try:
            if not self.model_path.exists():
                raise FileNotFoundError(f"Model file not found at {self.model_path}")
            if not self.scaler_path.exists():
                raise FileNotFoundError(f"Scaler file not found at {self.scaler_path}")
                
            self.model = joblib.load(self.model_path)
            self.scaler = joblib.load(self.scaler_path)
            logger.info("Isolation Forest model and scaler loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load model or scaler artifacts: {e}", exc_info=True)
            raise

    def preprocess(self, metrics_dict: Dict[str, float]) -> np.ndarray:
        """
        Preprocess input dictionary by extracting features, normalizing latency,
        and scaling the feature array.
        
        Args:
            metrics_dict: Input dictionary containing 'cpu', 'memory', 'latency_ms', and 'error_rate'.
            
        Returns:
            Scaled numpy array of shape (1, 4).
        """
        try:
            # Extract inputs in standard order: cpu_usage, memory_usage, latency_ms, error_rate
            cpu = float(metrics_dict["cpu"])
            memory = float(metrics_dict["memory"])
            latency = float(metrics_dict["latency_ms"])
            error_rate = float(metrics_dict["error_rate"])
            
            # Normalize latency_ms by dividing by 5000 max
            latency_normalized = latency / 5000.0
            
            # Create a DataFrame with matching column names to avoid feature name UserWarnings
            features_df = pd.DataFrame(
                [[cpu, memory, latency_normalized, error_rate]],
                columns=["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
            )
            
            # Scale features
            scaled_features = self.scaler.transform(features_df)
            return scaled_features
        except KeyError as e:
            logger.error(f"Missing required metric key: {e}")
            raise ValueError(f"Input dict missing required key: {e}")
        except Exception as e:
            logger.error(f"Error during feature preprocessing: {e}")
            raise

    def predict(self, metrics_dict: Dict[str, float]) -> Dict[str, Any]:
        """
        Predict if the given metrics indicate an anomaly and return prediction details.
        
        Args:
            metrics_dict: Input dictionary containing 'cpu', 'memory', 'latency_ms', and 'error_rate'.
            
        Returns:
            Dictionary containing prediction results:
            - anomaly (bool)
            - confidence (float)
            - anomaly_score (float)
            - anomaly_type (str)
            - model_used (str)
        """
        if self.model is None or self.scaler is None:
            raise RuntimeError("Predictor artifacts are not loaded properly.")
            
        try:
            # Preprocess
            scaled_features = self.preprocess(metrics_dict)
            
            # Run model predictions
            # predict() returns 1 for inliers (normal) and -1 for outliers (anomalies)
            raw_pred = self.model.predict(scaled_features)[0]
            anomaly = bool(raw_pred == -1)
            
            # score_samples() returns the anomaly score. More negative = more anomalous.
            # Scikit-learn offset_ is the decision threshold (typically around -0.5)
            raw_score = float(self.model.score_samples(scaled_features)[0])
            threshold = getattr(self.model, "offset_", -0.5)
            
            # Compute confidence score in [0.5, 1.0] based on distance from threshold
            if anomaly:
                min_score = -1.0
                val = (threshold - raw_score) / (threshold - min_score) if threshold > min_score else 0.0
                confidence = 0.5 + 0.5 * min(1.0, max(0.0, val))
            else:
                max_score = 0.0
                val = (raw_score - threshold) / (max_score - threshold) if max_score > threshold else 0.0
                confidence = 0.5 + 0.5 * min(1.0, max(0.0, val))
                
            # Classify anomaly type if anomaly is True
            anomaly_type = "none"
            if anomaly:
                cpu = metrics_dict.get("cpu", 0.0)
                memory = metrics_dict.get("memory", 0.0)
                latency = metrics_dict.get("latency_ms", 0.0)
                error_rate = metrics_dict.get("error_rate", 0.0)
                
                # Check metrics against specified thresholds
                if cpu > 0.80:
                    anomaly_type = "cpu_spike"
                elif memory > 0.85:
                    anomaly_type = "memory_spike"
                elif latency > 1000.0:
                    anomaly_type = "high_latency"
                elif error_rate > 0.10:
                    anomaly_type = "high_error_rate"
                else:
                    anomaly_type = "unknown"
                    
            return {
                "anomaly": anomaly,
                "confidence": round(confidence, 4),
                "anomaly_score": round(raw_score, 4),
                "anomaly_type": anomaly_type,
                "model_used": "isolation_forest"
            }
            
        except Exception as e:
            logger.error(f"Error running prediction: {e}", exc_info=True)
            raise

if __name__ == "__main__":
    # Standalone test block
    logger.info("Running standalone test block for IsolationForestPredictor...")
    
    # Path configuration pointing to saved local artifacts
    model_path = Path(__file__).resolve().parent / "saved" / "isolation_forest.pkl"
    scaler_path = Path(__file__).resolve().parent / "saved" / "scaler.pkl"
    
    try:
        predictor = IsolationForestPredictor(model_path, scaler_path)
        
        # Test 1: Normal metrics
        normal_metrics = {
            "cpu": 0.35,
            "memory": 0.45,
            "latency_ms": 120.0,
            "error_rate": 0.01
        }
        normal_result = predictor.predict(normal_metrics)
        print("\n--- Normal Metrics Test ---")
        print(f"Input:  {normal_metrics}")
        print(f"Output: {normal_result}")
        
        # Test 2: Multi-dimensional anomaly (multiple features spike, matching training patterns)
        anomaly_multi = {
            "cpu": 0.92,
            "memory": 0.91,
            "latency_ms": 3200.0,
            "error_rate": 0.12
        }
        anomaly_multi_result = predictor.predict(anomaly_multi)
        print("\n--- Multi-Dimensional Anomaly Test ---")
        print(f"Input:  {anomaly_multi}")
        print(f"Output: {anomaly_multi_result}")
        
        # Test 3: Single-metric anomaly (CPU spike only)
        anomaly_cpu = {
            "cpu": 0.95,
            "memory": 0.50,
            "latency_ms": 150.0,
            "error_rate": 0.02
        }
        anomaly_cpu_result = predictor.predict(anomaly_cpu)
        print("\n--- CPU Spike Anomaly Test (Single Feature) ---")
        print(f"Input:  {anomaly_cpu}")
        print(f"Output: {anomaly_cpu_result}")
        
        # Test 4: Single-metric anomaly (Latency spike only)
        anomaly_latency = {
            "cpu": 0.40,
            "memory": 0.45,
            "latency_ms": 3200.0,
            "error_rate": 0.01
        }
        anomaly_latency_result = predictor.predict(anomaly_latency)
        print("\n--- High Latency Anomaly Test (Single Feature) ---")
        print(f"Input:  {anomaly_latency}")
        print(f"Output: {anomaly_latency_result}")
        
    except FileNotFoundError:
        logger.warning(
            "Saved model and scaler files not found in the default directory. "
            "Please train the model first by running train.py."
        )
    except Exception as e:
        logger.error(f"Error during standalone test execution: {e}")
