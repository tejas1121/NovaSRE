import logging
from pathlib import Path
from contextlib import asynccontextmanager
import pandas as pd
import numpy as np
from fastapi import FastAPI, HTTPException, status

# Import schemas and model loader using flexible package imports
try:
    from ml.api.schemas import PredictionRequest, PredictionResponse
    from ml.api.model_loader import ModelLoader
except ImportError:
    from schemas import PredictionRequest, PredictionResponse
    from model_loader import ModelLoader

# Configure logger
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI Lifespan Context Manager.
    Loads and caches model artifacts once at application startup.
    """
    logger.info("Application startup: Initializing ModelLoader and caching artifacts...")
    try:
        ModelLoader.load_artifacts()
        logger.info("Application startup completed successfully.")
    except FileNotFoundError as e:
        logger.error(f"Startup warning: Model artifacts missing - {e}")
    except Exception as e:
        logger.error(f"Startup failure: Failed to load model artifacts - {e}", exc_info=True)
    yield
    logger.info("Application shutdown: Cleaning up resources...")


app = FastAPI(
    title="NovaSRE Anomaly Detection API",
    description="Inference service for Isolation Forest anomaly detection",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/", status_code=status.HTTP_200_OK)
def root():
    """
    Root endpoint returning service status.
    """
    return {
        "service": "NovaSRE Anomaly Detection API",
        "status": "running"
    }


@app.get("/health", status_code=status.HTTP_200_OK)
def health_check():
    """
    Health check endpoint verifying model artifact availability.
    """
    try:
        model = ModelLoader.get_model()
        scaler = ModelLoader.get_scaler()
        if model is None or scaler is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model artifacts are not currently loaded."
            )
        return {"status": "healthy"}
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Health check failed - Artifacts missing: {e}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Health check error: {e}"
        )


@app.post("/predict", response_model=PredictionResponse, status_code=status.HTTP_200_OK)
def predict(request: PredictionRequest):
    """
    Inference endpoint for telemetry anomaly detection.
    
    Workflow:
    1. Parse and log request data.
    2. Convert percentage inputs (0-100) to decimal (0-1) if applicable.
    3. Apply latency_ms normalization (latency_ms / 5000).
    4. Construct pandas DataFrame matching exact feature column order.
    5. Scale input using loaded StandardScaler.
    6. Execute model.predict() and model.decision_function().
    7. Formulate and return PredictionResponse.
    """
    logger.info(f"Received prediction request: {request.model_dump()}")

    try:
        model = ModelLoader.get_model()
        scaler = ModelLoader.get_scaler()
    except FileNotFoundError as e:
        logger.error(f"Prediction request failed - Model missing: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Model artifacts not found: {e}"
        )
    except Exception as e:
        logger.error(f"Prediction request failed - Model load error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to access model artifacts: {e}"
        )

    try:
        # Normalize inputs: percentage values (e.g. 92.5) are converted to decimal (0.925)
        cpu = request.cpu_usage / 100.0 if request.cpu_usage > 1.0 else request.cpu_usage
        mem = request.memory_usage / 100.0 if request.memory_usage > 1.0 else request.memory_usage
        err = request.error_rate / 100.0 if request.error_rate > 1.0 else request.error_rate
        
        # Latency normalization: latency_ms / 5000 as done during training
        latency_norm = request.latency_ms / 5000.0

        # Construct DataFrame with exact column names and feature order
        feature_df = pd.DataFrame(
            [[cpu, mem, latency_norm, err]],
            columns=["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
        )

        # Scale features using loaded StandardScaler
        scaled_array = scaler.transform(feature_df)
        scaled_features_df = pd.DataFrame(
            scaled_array,
            columns=["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
        )

        # Model evaluation
        # predict() returns -1 for anomaly, 1 for normal
        raw_pred = model.predict(scaled_features_df)[0]
        raw_decision_score = float(model.decision_function(scaled_features_df)[0])

        if raw_pred == -1:
            prediction_label = "anomaly"
            is_anomaly = True
            # For anomalies, present positive magnitude score for intuitive presentation
            anomaly_score = abs(round(raw_decision_score, 4))
        else:
            prediction_label = "normal"
            is_anomaly = False
            anomaly_score = round(raw_decision_score, 4)

        response = PredictionResponse(
            prediction=prediction_label,
            is_anomaly=is_anomaly,
            anomaly_score=anomaly_score
        )

        logger.info(f"Prediction response: {response.model_dump()}")
        return response

    except Exception as e:
        logger.error(f"Error during prediction execution: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal prediction error: {str(e)}"
        )
