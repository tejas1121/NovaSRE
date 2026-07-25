import joblib
import logging
from pathlib import Path
from typing import Tuple, Any

# Configure logger
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Base directory setup: ml/api/model_loader.py -> parents[1] is ml/
BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = BASE_DIR / "models" / "isolation_forest" / "saved" / "isolation_forest.pkl"
DEFAULT_SCALER_PATH = BASE_DIR / "models" / "isolation_forest" / "saved" / "scaler.pkl"


class ModelLoader:
    """
    Singleton model loader class designed to load and cache the Isolation Forest model
    and StandardScaler artifacts once at application startup.
    """
    _model: Any = None
    _scaler: Any = None

    @classmethod
    def load_artifacts(
        cls, 
        model_path: Path = DEFAULT_MODEL_PATH, 
        scaler_path: Path = DEFAULT_SCALER_PATH
    ) -> Tuple[Any, Any]:
        """
        Load model and scaler from disk if not already cached.
        
        Args:
            model_path: Path object pointing to isolation_forest.pkl
            scaler_path: Path object pointing to scaler.pkl
            
        Returns:
            Tuple of (model, scaler)
            
        Raises:
            FileNotFoundError: If model or scaler files are missing on disk.
            RuntimeError: If joblib fails to load the artifact files.
        """
        if cls._model is not None and cls._scaler is not None:
            logger.info("Returning cached Isolation Forest model and scaler.")
            return cls._model, cls._scaler

        model_path = Path(model_path)
        scaler_path = Path(scaler_path)

        logger.info(f"Loading Isolation Forest model from {model_path}")
        if not model_path.exists():
            err_msg = f"Isolation Forest model artifact missing at path: {model_path}"
            logger.error(err_msg)
            raise FileNotFoundError(err_msg)

        logger.info(f"Loading StandardScaler from {scaler_path}")
        if not scaler_path.exists():
            err_msg = f"StandardScaler artifact missing at path: {scaler_path}"
            logger.error(err_msg)
            raise FileNotFoundError(err_msg)

        try:
            cls._model = joblib.load(model_path)
            cls._scaler = joblib.load(scaler_path)
            logger.info("Isolation Forest model and StandardScaler successfully loaded and cached.")
            return cls._model, cls._scaler
        except Exception as e:
            err_msg = f"Failed to load machine learning artifacts: {e}"
            logger.error(err_msg, exc_info=True)
            raise RuntimeError(err_msg) from e

    @classmethod
    def get_model(cls) -> Any:
        """
        Retrieve cached model instance.
        """
        if cls._model is None:
            cls.load_artifacts()
        return cls._model

    @classmethod
    def get_scaler(cls) -> Any:
        """
        Retrieve cached scaler instance.
        """
        if cls._scaler is None:
            cls.load_artifacts()
        return cls._scaler
