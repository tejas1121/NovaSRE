FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ./
EXPOSE 5003
ENV PORT=5003 SERVICE_NAME=product-service
CMD ["gunicorn", "--bind", "0.0.0.0:5003", "--workers", "2", "app:app"]
