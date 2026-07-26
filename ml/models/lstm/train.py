import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import (classification_report, confusion_matrix,
                             accuracy_score, precision_score,
                             recall_score, f1_score)
import mlflow
import joblib
import json
import os
import logging
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = os.getenv(
    "DATA_PATH",
    str(BASE_DIR / "data" / "sample_data" / "metrics.csv")
)
MODEL_OUTPUT_DIR = Path(__file__).resolve().parent / "saved"
SEQUENCE_LENGTH = 30
FEATURES = ["cpu_usage", "memory_usage", "latency_ms", "error_rate"]
N_FEATURES = len(FEATURES)
THRESHOLD_STD_MULTIPLIER = 2.5
EPOCHS = 30
BATCH_SIZE = 16
LSTM_UNITS_1 = 32
LSTM_UNITS_2 = 16
DROPOUT_RATE = 0.2
LEARNING_RATE = 0.001
PATIENCE = 5
EXPERIMENT_NAME = "novasre-anomaly-detection"
DEVICE = torch.device("cpu")  # Free tier — CPU only

# ── PyTorch LSTM Model ─────────────────────────────────────────────────────
class LSTMAnomalyDetector(nn.Module):
    """
    LSTM-based anomaly detector.
    Takes a sequence of metrics and predicts the next timestep.
    High reconstruction error = anomaly.
    """
    def __init__(self, n_features, hidden1=32, hidden2=16, dropout=0.2):
        super(LSTMAnomalyDetector, self).__init__()
        self.lstm1 = nn.LSTM(
            input_size=n_features,
            hidden_size=hidden1,
            num_layers=1,
            batch_first=True
        )
        self.dropout1 = nn.Dropout(dropout)
        self.lstm2 = nn.LSTM(
            input_size=hidden1,
            hidden_size=hidden2,
            num_layers=1,
            batch_first=True
        )
        self.dropout2 = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden2, n_features)

    def forward(self, x):
        # x shape: (batch, seq_len, n_features)
        out, _ = self.lstm1(x)          # (batch, seq_len, hidden1)
        out = self.dropout1(out)
        out, _ = self.lstm2(out)        # (batch, seq_len, hidden2)
        out = self.dropout2(out)
        out = out[:, -1, :]             # take last timestep (batch, hidden2)
        out = self.fc(out)              # (batch, n_features)
        return out


# ── Data functions ─────────────────────────────────────────────────────────
def load_and_preprocess(data_path):
    logger.info(f"Loading data from: {data_path}")
    df = pd.read_csv(data_path)

    # Sort by timestamp if it exists
    if "timestamp" in df.columns:
        df = df.sort_values("timestamp").reset_index(drop=True)

    # Normalize latency to 0-1 range
    max_latency = df["latency_ms"].max()
    df["latency_ms"] = df["latency_ms"] / max_latency

    # Fit MinMaxScaler on features
    scaler = MinMaxScaler()
    scaled = scaler.fit_transform(df[FEATURES])

    logger.info(f"Loaded {len(df)} rows. Anomaly rate: "
                f"{df['is_anomaly'].mean()*100:.1f}%")
    return scaled, scaler, df, max_latency


def create_sequences(data, seq_length):
    X, y = [], []
    for i in range(len(data) - seq_length):
        X.append(data[i : i + seq_length])
        y.append(data[i + seq_length])
    X = np.array(X, dtype=np.float32)
    y = np.array(y, dtype=np.float32)
    logger.info(f"Created {len(X)} sequences of length {seq_length}")
    return X, y


def calculate_threshold(model, X_train_tensor, y_train_tensor):
    model.eval()
    with torch.no_grad():
        predictions = model(X_train_tensor)

    # MSE per sample
    errors = torch.mean(
        (y_train_tensor - predictions) ** 2, dim=1
    ).numpy()

    threshold = float(errors.mean() + THRESHOLD_STD_MULTIPLIER * errors.std())
    logger.info(f"Anomaly threshold: {threshold:.8f} "
                f"(mean={errors.mean():.6f}, std={errors.std():.6f})")
    return threshold, errors


def evaluate_on_labeled_data(model, df, scaler, threshold, max_latency):
    """Compare model anomaly flags with ground truth is_anomaly column."""
    df_eval = df.copy()
    df_eval["latency_ms"] = df_eval["latency_ms"] * max_latency
    # re-normalize
    df_eval["latency_ms"] = df_eval["latency_ms"] / max_latency

    scaled = scaler.transform(df_eval[FEATURES])
    X, y = create_sequences(scaled, SEQUENCE_LENGTH)

    X_tensor = torch.tensor(X, dtype=torch.float32)
    y_tensor = torch.tensor(y, dtype=torch.float32)

    model.eval()
    with torch.no_grad():
        preds = model(X_tensor)

    errors = torch.mean((y_tensor - preds) ** 2, dim=1).numpy()
    predicted_anomaly = (errors > threshold).astype(int)

    # Ground truth — align with sequences (skip first seq_length rows)
    true_labels = df["is_anomaly"].values[SEQUENCE_LENGTH:]

    # Truncate to same length
    min_len = min(len(predicted_anomaly), len(true_labels))
    predicted_anomaly = predicted_anomaly[:min_len]
    true_labels = true_labels[:min_len]

    acc  = accuracy_score(true_labels, predicted_anomaly)
    prec = precision_score(true_labels, predicted_anomaly, zero_division=0)
    rec  = recall_score(true_labels, predicted_anomaly, zero_division=0)
    f1   = f1_score(true_labels, predicted_anomaly, zero_division=0)

    print("\n" + "="*50)
    print("LSTM EVALUATION ON LABELED DATA")
    print("="*50)
    print(classification_report(true_labels, predicted_anomaly,
                                target_names=["Normal", "Anomaly"]))

    return {
        "accuracy":  round(float(acc),  4),
        "precision": round(float(prec), 4),
        "recall":    round(float(rec),  4),
        "f1":        round(float(f1),   4)
    }


# ── Training loop ──────────────────────────────────────────────────────────
def train_model(model, train_loader, val_loader):
    criterion = nn.MSELoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='min', factor=0.5, patience=3, verbose=True
    )

    best_val_loss = float('inf')
    patience_counter = 0
    history = {"loss": [], "val_loss": []}

    logger.info(f"Starting training for up to {EPOCHS} epochs...")

    for epoch in range(EPOCHS):
        # ── Train ──────────────────────────────────────────────────────
        model.train()
        train_losses = []
        for X_batch, y_batch in train_loader:
            optimizer.zero_grad()
            output = model(X_batch)
            loss = criterion(output, y_batch)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            train_losses.append(loss.item())

        # ── Validate ───────────────────────────────────────────────────
        model.eval()
        val_losses = []
        with torch.no_grad():
            for X_batch, y_batch in val_loader:
                output = model(X_batch)
                loss = criterion(output, y_batch)
                val_losses.append(loss.item())

        train_loss = np.mean(train_losses)
        val_loss   = np.mean(val_losses)
        history["loss"].append(train_loss)
        history["val_loss"].append(val_loss)

        scheduler.step(val_loss)

        if (epoch + 1) % 5 == 0 or epoch == 0:
            logger.info(f"Epoch {epoch+1:3d}/{EPOCHS} | "
                        f"train_loss: {train_loss:.6f} | "
                        f"val_loss: {val_loss:.6f}")

        # ── Early stopping ─────────────────────────────────────────────
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            patience_counter = 0
            # Save best model weights
            torch.save(model.state_dict(),
                       MODEL_OUTPUT_DIR / "lstm_best_weights.pt")
        else:
            patience_counter += 1
            if patience_counter >= PATIENCE:
                logger.info(f"Early stopping at epoch {epoch+1} "
                            f"(patience={PATIENCE})")
                break

    # Load best weights back
    model.load_state_dict(
        torch.load(MODEL_OUTPUT_DIR / "lstm_best_weights.pt",
                   map_location=DEVICE)
    )
    logger.info(f"Best val_loss: {best_val_loss:.6f}")
    return model, history, best_val_loss


# ── Main ───────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "="*55)
    print("  NovaSRE — LSTM Anomaly Detector Training (PyTorch)")
    print("="*55)
    print(f"  Device:          {DEVICE}")
    print(f"  Sequence length: {SEQUENCE_LENGTH}")
    print(f"  Epochs (max):    {EPOCHS}")
    print(f"  Early stopping:  patience={PATIENCE}")
    print("="*55 + "\n")

    # ── 1. Load data ───────────────────────────────────────────────────
    scaled, scaler, df, max_latency = load_and_preprocess(DATA_PATH)
    X, y = create_sequences(scaled, SEQUENCE_LENGTH)

    # ── 2. Train / val split ───────────────────────────────────────────
    split = int(len(X) * 0.8)
    X_train, X_val = X[:split], X[split:]
    y_train, y_val = y[:split], y[split:]

    X_train_t = torch.tensor(X_train, dtype=torch.float32)
    y_train_t = torch.tensor(y_train, dtype=torch.float32)
    X_val_t   = torch.tensor(X_val,   dtype=torch.float32)
    y_val_t   = torch.tensor(y_val,   dtype=torch.float32)

    train_ds = TensorDataset(X_train_t, y_train_t)
    val_ds   = TensorDataset(X_val_t,   y_val_t)
    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=False)
    val_loader   = DataLoader(val_ds,   batch_size=BATCH_SIZE, shuffle=False)

    logger.info(f"Train sequences: {len(X_train)} | Val: {len(X_val)}")

    # ── 3. Build model ─────────────────────────────────────────────────
    MODEL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    model = LSTMAnomalyDetector(
        n_features=N_FEATURES,
        hidden1=LSTM_UNITS_1,
        hidden2=LSTM_UNITS_2,
        dropout=DROPOUT_RATE
    ).to(DEVICE)

    total_params = sum(p.numel() for p in model.parameters())
    logger.info(f"Model parameters: {total_params:,}")

    # ── 4. Train ───────────────────────────────────────────────────────
    mlflow.set_experiment(EXPERIMENT_NAME)
    run_name = f"lstm_pytorch_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    with mlflow.start_run(run_name=run_name):
        mlflow.log_params({
            "model_type":               "LSTM_PyTorch",
            "framework":                "PyTorch",
            "sequence_length":          SEQUENCE_LENGTH,
            "lstm_units_1":             LSTM_UNITS_1,
            "lstm_units_2":             LSTM_UNITS_2,
            "dropout_rate":             DROPOUT_RATE,
            "learning_rate":            LEARNING_RATE,
            "epochs":                   EPOCHS,
            "batch_size":               BATCH_SIZE,
            "threshold_std_multiplier": THRESHOLD_STD_MULTIPLIER,
            "n_features":               N_FEATURES,
            "features":                 str(FEATURES),
            "total_params":             total_params
        })

        # Train
        model, history, best_val_loss = train_model(
            model, train_loader, val_loader
        )

        # ── 5. Calculate threshold ─────────────────────────────────────
        threshold, train_errors = calculate_threshold(
            model, X_train_t, y_train_t
        )

        # ── 6. Evaluate on labeled data ────────────────────────────────
        eval_metrics = evaluate_on_labeled_data(
            model, df, scaler, threshold, max_latency
        )

        # ── 7. Log metrics ─────────────────────────────────────────────
        mlflow.log_metrics({
            "final_train_loss": history["loss"][-1],
            "final_val_loss":   history["val_loss"][-1],
            "best_val_loss":    best_val_loss,
            "epochs_trained":   len(history["loss"]),
            "anomaly_threshold":float(threshold),
            "accuracy":         eval_metrics["accuracy"],
            "precision":        eval_metrics["precision"],
            "recall":           eval_metrics["recall"],
            "f1_score":         eval_metrics["f1"]
        })

        # ── 8. Save artifacts ──────────────────────────────────────────
        # Save PyTorch model (full model, not just weights)
        torch.save(model, MODEL_OUTPUT_DIR / "lstm_model.pt")

        # Save weights separately (lighter, for deployment)
        torch.save(model.state_dict(),
                   MODEL_OUTPUT_DIR / "lstm_weights.pt")

        # Save scaler
        joblib.dump(scaler, MODEL_OUTPUT_DIR / "lstm_scaler.pkl")

        # Save threshold
        np.save(MODEL_OUTPUT_DIR / "threshold.npy",
                np.array([threshold]))

        # Save config (predict.py reads this)
        config = {
            "sequence_length":   SEQUENCE_LENGTH,
            "features":          FEATURES,
            "n_features":        N_FEATURES,
            "threshold":         float(threshold),
            "framework":         "pytorch",
            "hidden1":           LSTM_UNITS_1,
            "hidden2":           LSTM_UNITS_2,
            "dropout":           DROPOUT_RATE,
            "max_latency_norm":  float(max_latency),
            "trained_at":        datetime.now().isoformat(),
            "best_val_loss":     float(best_val_loss),
            "epochs_trained":    len(history["loss"]),
            "accuracy":          eval_metrics["accuracy"],
            "precision":         eval_metrics["precision"],
            "recall":            eval_metrics["recall"],
            "f1":                eval_metrics["f1"]
        }
        with open(MODEL_OUTPUT_DIR / "config.json", "w") as f:
            json.dump(config, f, indent=2)

        # Log artifacts to MLflow
        mlflow.log_artifact(str(MODEL_OUTPUT_DIR / "config.json"))

        # ── 9. Print summary ───────────────────────────────────────────
        run_id = mlflow.active_run().info.run_id

        print("\n" + "="*55)
        print("  LSTM TRAINING COMPLETE ✅")
        print("="*55)
        print(f"  Framework:      PyTorch (no TensorFlow DLL issues)")
        print(f"  Best val_loss:  {best_val_loss:.6f}")
        print(f"  Epochs trained: {len(history['loss'])}")
        print(f"  Threshold:      {threshold:.8f}")
        print(f"  Accuracy:       {eval_metrics['accuracy']*100:.1f}%")
        print(f"  Precision:      {eval_metrics['precision']*100:.1f}%")
        print(f"  Recall:         {eval_metrics['recall']*100:.1f}%")
        print(f"  F1 Score:       {eval_metrics['f1']*100:.1f}%")
        print(f"  MLflow run ID:  {run_id}")
        print(f"  Model saved:    {MODEL_OUTPUT_DIR}/lstm_model.pt")
        print("="*55)
        print("\nNext step:")
        print("  python models/lstm/predict.py   (test predictions)")
        print("  uvicorn api.app:app --port 8000 (start API)")
        print("  mlflow ui --port 5050           (view in MLflow)")
