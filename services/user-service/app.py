import logging
import os
import random
import time
from datetime import datetime
from flask import Flask, jsonify, g, request
from flask_cors import CORS
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import Counter, Histogram
from prometheus_flask_exporter import PrometheusMetrics

PORT = int(os.getenv("PORT", "5001"))
SERVICE_NAME = os.getenv("SERVICE_NAME", "user-service")
OTEL_EXPORTER_OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317")

app = Flask(__name__)
CORS(app)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app.logger.setLevel(logging.INFO)

resource = Resource.create({"service.name": SERVICE_NAME})
tracer_provider = TracerProvider(resource=resource)
otlp_exporter = OTLPSpanExporter(endpoint=OTEL_EXPORTER_OTLP_ENDPOINT, insecure=True)
tracer_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
trace.set_tracer_provider(tracer_provider)
FlaskInstrumentor().instrument_app(app)
tracer = trace.get_tracer(__name__)

metrics = PrometheusMetrics(app)
metrics.info("app_info", "Service information", version="1.0.0", service=SERVICE_NAME)
user_requests_total = Counter("user_requests_total", "Total number of user requests", ["method", "endpoint", "status"])
user_request_duration_seconds = Histogram("user_request_duration_seconds", "User request duration in seconds", ["endpoint"])

users = [
    {"id": 1, "name": "Tejas Burkul", "email": "tejas@novasre.com", "role": "admin"},
    {"id": 2, "name": "ML Partner", "email": "ml@novasre.com", "role": "engineer"},
    {"id": 3, "name": "MERN Partner", "email": "mern@novasre.com", "role": "engineer"}
]


def log_request(response):
    duration = time.time() - getattr(g, "start_time", time.time())
    if not request.path.startswith("/metrics"):
        user_requests_total.labels(
            method=request.method,
            endpoint=request.path,
            status=str(response.status_code),
        ).inc()
        user_request_duration_seconds.labels(endpoint=request.path).observe(duration)
    app.logger.info(
        "%s %s %s %s %.2fms",
        datetime.utcnow().isoformat() + "Z",
        request.method,
        request.path,
        response.status_code,
        duration * 1000,
    )
    return response


@app.before_request
def before_request():
    g.start_time = time.time()


@app.after_request
def after_request(response):
    return log_request(response)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "service": SERVICE_NAME, "version": "1.0.0"}), 200


@app.route("/api/users", methods=["GET"])
def get_users():
    try:
        time.sleep(random.uniform(0.01, 0.1))
        return jsonify(users), 200
    except Exception:
        app.logger.exception("Failed to fetch users")
        return jsonify({"error": "Unable to fetch users"}), 500


@app.route("/api/users/<int:user_id>", methods=["GET"])
def get_user(user_id):
    try:
        user = next((user for user in users if user["id"] == user_id), None)
        if user is None:
            return jsonify({"error": "User not found"}), 404
        return jsonify(user), 200
    except Exception:
        app.logger.exception("Failed to fetch user %s", user_id)
        return jsonify({"error": "Unable to fetch user"}), 500


@app.route("/api/users", methods=["POST"])
def create_user():
    try:
        payload = request.get_json(silent=True)
        if not payload:
            return jsonify({"error": "JSON body is required"}), 400

        name = payload.get("name")
        email = payload.get("email")
        role = payload.get("role")
        if not name or not email or not role:
            return jsonify({"error": "name, email, and role are required"}), 400

        new_id = max((user["id"] for user in users), default=0) + 1
        new_user = {"id": new_id, "name": name, "email": email, "role": role}
        users.append(new_user)
        return jsonify(new_user), 201
    except Exception:
        app.logger.exception("Failed to create user")
        return jsonify({"error": "Unable to create user"}), 500


@app.route("/api/users/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    try:
        index = next((index for index, user in enumerate(users) if user["id"] == user_id), None)
        if index is None:
            return jsonify({"error": "User not found"}), 404
        deleted_user = users.pop(index)
        return jsonify({"status": "deleted", "user": deleted_user}), 200
    except Exception:
        app.logger.exception("Failed to delete user %s", user_id)
        return jsonify({"error": "Unable to delete user"}), 500


@app.route("/simulate/error", methods=["GET"])
def simulate_error():
    try:
        if random.random() < 0.2:
            return jsonify({"status": "error", "message": "Simulated failure"}), 500
        return jsonify({"status": "ok", "message": "Simulated healthy response"}), 200
    except Exception:
        app.logger.exception("Failed to simulate error")
        return jsonify({"error": "Unable to simulate error"}), 500


@app.route("/simulate/slow", methods=["GET"])
def simulate_slow():
    try:
        sleep_seconds = random.uniform(2.0, 5.0)
        time.sleep(sleep_seconds)
        return jsonify({"status": "ok", "message": "Simulated slow response", "delay_seconds": round(sleep_seconds, 2)}), 200
    except Exception:
        app.logger.exception("Failed to simulate slow response")
        return jsonify({"error": "Unable to simulate slow response"}), 500


@app.route("/simulate/memory", methods=["GET"])
def simulate_memory():
    try:
        large_data = [0] * 5_000_000
        allocated = len(large_data)
        del large_data
        return jsonify({"status": "ok", "message": "Simulated memory allocation", "allocated_items": allocated}), 200
    except Exception:
        app.logger.exception("Failed to simulate memory allocation")
        return jsonify({"error": "Unable to simulate memory allocation"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
