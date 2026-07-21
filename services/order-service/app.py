import logging
import os
import random
import time
from datetime import datetime
from flask import Flask, jsonify, g, request
from flask_cors import CORS
import requests
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import Counter, Histogram
from prometheus_flask_exporter import PrometheusMetrics

PORT = int(os.getenv("PORT", "5002"))
SERVICE_NAME = os.getenv("SERVICE_NAME", "order-service")
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:5001")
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
orders_total = Counter("orders_total", "Total orders events", ["status"])
order_processing_duration_seconds = Histogram("order_processing_duration_seconds", "Order processing request duration in seconds", ["endpoint"])

orders = [
    {"id": 1, "user_id": 1, "product": "Laptop", "amount": 75000, "status": "delivered"},
    {"id": 2, "user_id": 2, "product": "Monitor", "amount": 25000, "status": "processing"},
    {"id": 3, "user_id": 1, "product": "Keyboard", "amount": 3500, "status": "pending"}
]


def log_request(response):
    duration = time.time() - getattr(g, "start_time", time.time())
    if not request.path.startswith("/metrics"):
        order_processing_duration_seconds.labels(endpoint=request.path).observe(duration)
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


def validate_user(user_id):
    try:
        response = requests.get(f"{USER_SERVICE_URL}/api/users/{user_id}", timeout=5)
        if response.status_code == 200:
            return True
        return False
    except requests.RequestException:
        app.logger.exception("Failed to contact user service while validating user %s", user_id)
        return False


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "service": SERVICE_NAME, "version": "1.0.0"}), 200


@app.route("/api/orders", methods=["GET"])
def get_orders():
    try:
        return jsonify(orders), 200
    except Exception:
        app.logger.exception("Failed to fetch orders")
        return jsonify({"error": "Unable to fetch orders"}), 500


@app.route("/api/orders/<int:order_id>", methods=["GET"])
def get_order(order_id):
    try:
        order = next((order for order in orders if order["id"] == order_id), None)
        if order is None:
            return jsonify({"error": "Order not found"}), 404
        return jsonify(order), 200
    except Exception:
        app.logger.exception("Failed to fetch order %s", order_id)
        return jsonify({"error": "Unable to fetch order"}), 500


@app.route("/api/orders", methods=["POST"])
def create_order():
    try:
        payload = request.get_json(silent=True)
        if not payload:
            return jsonify({"error": "JSON body is required"}), 400

        user_id = payload.get("user_id")
        product = payload.get("product")
        amount = payload.get("amount")

        if user_id is None or not product or amount is None:
            return jsonify({"error": "user_id, product, and amount are required"}), 400

        if not validate_user(user_id):
            return jsonify({"error": "User not found"}), 400

        new_id = max((order["id"] for order in orders), default=0) + 1
        new_order = {
            "id": new_id,
            "user_id": user_id,
            "product": product,
            "amount": amount,
            "status": "processing",
        }
        orders.append(new_order)
        orders_total.labels(status="processing").inc()
        return jsonify(new_order), 201
    except Exception:
        app.logger.exception("Failed to create order")
        return jsonify({"error": "Unable to create order"}), 500


@app.route("/api/orders/<int:order_id>/status", methods=["PATCH"])
def update_order_status(order_id):
    try:
        payload = request.get_json(silent=True)
        if not payload:
            return jsonify({"error": "JSON body is required"}), 400

        status = payload.get("status")
        if not status:
            return jsonify({"error": "status field is required"}), 400

        order = next((order for order in orders if order["id"] == order_id), None)
        if order is None:
            return jsonify({"error": "Order not found"}), 404

        order["status"] = status
        orders_total.labels(status=status).inc()
        return jsonify(order), 200
    except Exception:
        app.logger.exception("Failed to update order status %s", order_id)
        return jsonify({"error": "Unable to update order status"}), 500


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


@app.route("/simulate/cascade", methods=["GET"])
def simulate_cascade():
    try:
        response = requests.get(f"{USER_SERVICE_URL}/simulate/error", timeout=6)
        if response.status_code >= 500:
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Cascade failure from user-service",
                        "user_service_status": response.status_code,
                    }
                ),
                502,
            )
        return jsonify({"status": "ok", "user_service_response": response.json()}), 200
    except requests.RequestException:
        app.logger.exception("Failed to contact user service during cascade simulation")
        return jsonify({"error": "Unable to reach user-service"}), 502
    except Exception:
        app.logger.exception("Failed to simulate cascade failure")
        return jsonify({"error": "Unable to simulate cascade failure"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
