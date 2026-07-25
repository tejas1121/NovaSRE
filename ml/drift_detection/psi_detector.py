# Population Stability Index (PSI)
# PSI < 0.10    → No significant drift (stable)
# PSI 0.10-0.20 → Moderate drift (monitor closely)
# PSI > 0.20    → Significant drift (trigger retraining!)
# Formula: PSI = Σ (Actual% - Expected%) × ln(Actual% / Expected%)

import numpy as np
import pandas as pd
import json
import os
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_REF_PATH = BASE_DIR / "data" / "sample_data" / "metrics.csv"
REPORTS_DIR = BASE_DIR / "drift_detection" / "reports"

FEATURES = ["cpu_usage", "memory_usage", "latency_ms", "error_rate"]

def calculate_psi(reference_data: np.ndarray, current_data: np.ndarray, bins: int = 10) -> float:
    """
    Calculate Population Stability Index (PSI) between reference and current feature distributions.
    Uses percentile-based binning on the reference dataset.
    """
    ref = np.asarray(reference_data, dtype=float)
    cur = np.asarray(current_data, dtype=float)
    
    if len(ref) == 0 or len(cur) == 0:
        return 0.0
        
    percentiles = np.linspace(0, 100, bins + 1)
    bin_edges = np.percentile(ref, percentiles)
    bin_edges = np.unique(bin_edges)
    
    if len(bin_edges) < 2:
        return 0.0
        
    bin_edges[0] = -np.inf
    bin_edges[-1] = np.inf
    
    ref_counts, _ = np.histogram(ref, bins=bin_edges)
    cur_counts, _ = np.histogram(cur, bins=bin_edges)
    
    ref_pct = ref_counts / len(ref)
    cur_pct = cur_counts / len(cur)
    
    # Add epsilon to prevent log(0) or division by 0
    eps = 1e-4
    ref_pct = np.where(ref_pct == 0, eps, ref_pct)
    cur_pct = np.where(cur_pct == 0, eps, cur_pct)
    
    ref_pct /= ref_pct.sum()
    cur_pct /= cur_pct.sum()
    
    psi = np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct))
    return float(psi)

def check_all_features(reference_df: pd.DataFrame, current_df: pd.DataFrame, threshold: float = 0.20) -> Dict[str, Any]:
    """
    Compute PSI for all features, classify stability, and recommend actions.
    """
    psi_scores = {}
    drifted = []
    
    for feature in FEATURES:
        if feature in reference_df.columns and feature in current_df.columns:
            ref_vals = reference_df[feature].dropna().values
            cur_vals = current_df[feature].dropna().values
            psi = calculate_psi(ref_vals, cur_vals)
            psi_scores[feature] = round(psi, 4)
            if psi > threshold:
                drifted.append(feature)
        else:
            psi_scores[feature] = 0.0

    max_psi = max(psi_scores.values()) if psi_scores else 0.0

    if max_psi < 0.10:
        recommendation = "stable"
        action = "No action needed"
    elif max_psi < 0.20:
        recommendation = "monitor"
        action = "Increase monitoring frequency"
    else:
        recommendation = "retrain"
        action = "Trigger model retraining immediately"

    return {
        "drift_detected": max_psi >= threshold,
        "psi_scores": psi_scores,
        "max_psi": round(max_psi, 4),
        "drifted_features": drifted,
        "recommendation": recommendation,
        "action": action,
        "checked_at": datetime.now().isoformat(),
        "reference_samples": len(reference_df),
        "current_samples": len(current_df)
    }

def run_drift_check(reference_path: str = None) -> Dict[str, Any]:
    """
    Run automated telemetry drift check comparing reference training dataset
    against recent production telemetry (simulated with drift for testing).
    """
    if reference_path is None:
        ref_path = DEFAULT_REF_PATH
    else:
        ref_path = Path(reference_path)
        if not ref_path.is_absolute():
            ref_path = BASE_DIR / reference_path

    if not ref_path.exists():
        raise FileNotFoundError(f"Reference dataset not found at {ref_path}")

    reference_df = pd.read_csv(ref_path)
    
    # Simulate current production data (last 500 rows with injected CPU drift)
    np.random.seed(42)
    sample_size = min(500, len(reference_df))
    current_df = reference_df.tail(sample_size).copy().reset_index(drop=True)
    
    # Inject synthetic drift on cpu_usage and latency_ms
    current_df["cpu_usage"] = (current_df["cpu_usage"] + np.random.normal(0.18, 0.05, len(current_df))).clip(0, 1)
    current_df["latency_ms"] = current_df["latency_ms"] * np.random.uniform(1.2, 1.8, len(current_df))
    
    report = check_all_features(reference_df, current_df, threshold=0.20)
    
    # Save report
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = REPORTS_DIR / f"drift_{date_str}.json"
    
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)
        
    logger.info(f"Saved drift check report to {report_file}")
    
    # Formatted ASCII console display
    timestamp = report["checked_at"]
    print("+------------------------------------------+")
    print("|      NovaSRE Drift Detection Report      |")
    print("+------------------------------------------+")
    print(f"Checked at:        {timestamp}")
    print(f"Reference samples: {report['reference_samples']}")
    print(f"Current samples:   {report['current_samples']}\n")
    print("PSI Scores:")
    
    for feat, score in report["psi_scores"].items():
        if score < 0.10:
            status_flag = "[OK - STABLE]"
        elif score < 0.20:
            status_flag = "[WARN - MONITOR]"
        else:
            status_flag = "[ALERT - DRIFTED]"
        print(f"  {feat:15}: {score:.4f} {status_flag}")
        
    print(f"\nMax PSI:        {report['max_psi']}")
    print(f"Recommendation: {report['recommendation'].upper()}")
    print(f"Action:         {report['action']}\n")
    
    if report["drift_detected"]:
        try:
            from drift_detection.trigger_retrain import trigger_retrain
            trigger_retrain(drift_report=report)
        except ImportError:
            try:
                from trigger_retrain import trigger_retrain
                trigger_retrain(drift_report=report)
            except Exception as e:
                logger.error(f"Could not trigger retrain: {e}")
                
    return report

if __name__ == "__main__":
    run_drift_check()
