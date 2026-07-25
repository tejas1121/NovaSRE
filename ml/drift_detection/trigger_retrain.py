import os
import json
import requests
import logging
from datetime import datetime
from typing import Dict, Any, Optional

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def trigger_retrain(drift_report: Optional[Dict[str, Any]] = None, dry_run: bool = False) -> Dict[str, Any]:
    """
    Trigger GitHub Actions retraining workflow dispatch (ml-pipeline.yml).
    Supports dry_run mode when GITHUB_TOKEN is not present.
    """
    github_token = os.getenv("GITHUB_TOKEN", "")
    github_repo = os.getenv("GITHUB_REPO", "tejas1121/NovaSRE")

    if not github_token:
        print("⚠️  GITHUB_TOKEN not set — running in dry-run mode")
        dry_run = True

    payload = {
        "ref": "main",
        "inputs": {
            "reason": "drift_detected",
            "triggered_by": "psi_detector",
            "max_psi": str(drift_report.get("max_psi", "unknown")) if drift_report else "manual",
            "drifted_features": str(drift_report.get("drifted_features", [])) if drift_report else "[]",
            "triggered_at": datetime.now().isoformat()
        }
    }

    if dry_run:
        print("🔄 DRY RUN — Would trigger GitHub Actions with:")
        print(json.dumps(payload, indent=2))
        print("✅ Set GITHUB_TOKEN env var to enable real triggering")
        return {"status": "dry_run", "payload": payload}

    url = f"https://api.github.com/repos/{github_repo}/actions/workflows/ml-pipeline.yml/dispatches"
    headers = {
        "Authorization": f"Bearer {github_token}",
        "Accept": "application/vnd.github.v3+json",
        "Content-Type": "application/json",
        "User-Agent": "NovaSRE-RetrainTrigger"
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        if response.status_code == 204:
            print("✅ Retraining pipeline triggered successfully!")
            print(f"   Repo: {github_repo}")
            print(f"   Reason: drift_detected")
            return {"status": "triggered", "repo": github_repo}
        else:
            print(f"❌ Failed to trigger: {response.status_code} - {response.text}")
            return {"status": "failed", "error": response.text}
    except Exception as e:
        print(f"❌ Error triggering retrain: {e}")
        return {"status": "error", "error": str(e)}

if __name__ == "__main__":
    print("Testing trigger (dry run)...")
    result = trigger_retrain(
        drift_report={"max_psi": 0.28, "drifted_features": ["cpu_usage"]},
        dry_run=True
    )
    print(result)
