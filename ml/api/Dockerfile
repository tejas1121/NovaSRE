# Free tier optimised — smaller image
FROM python:3.11-slim

WORKDIR /app

# Install dependencies first (Docker layer caching)
COPY ml/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy ML code
COPY ml/api/ ./api/
COPY ml/models/ ./models/

WORKDIR /app/api

EXPOSE 8000

ENV IF_MODEL_PATH="../models/isolation_forest/saved/isolation_forest.pkl"
ENV IF_SCALER_PATH="../models/isolation_forest/saved/scaler.pkl"
ENV LSTM_MODEL_PATH="../models/lstm/saved/lstm_model.keras"
ENV LSTM_SCALER_PATH="../models/lstm/saved/lstm_scaler.pkl"
ENV LSTM_THRESHOLD_PATH="../models/lstm/saved/threshold.npy"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
