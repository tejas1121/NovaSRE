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
from prometheus_client import Counter, Gauge
from prometheus_flask_exporter import PrometheusMetrics

PORT = int(os.getenv("PORT", "5003"))
SERVICE_NAME = os.getenv("SERVICE_NAME", "product-service")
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
products_viewed_total = Counter("products_viewed_total", "Total product views", ["product_id"])
inventory_level = Gauge("inventory_level", "Inventory level for product", ["product_id"])

products = [
    {"id": 1, "name": "Laptop Pro", "price": 75000, "stock": 15, "category": "electronics"},
    {"id": 2, "name": "4K Monitor", "price": 25000, "stock": 8, "category": "electronics"},
    {"id": 3, "name": "Mechanical Keyboard", "price": 3500, "stock": 42, "category": "accessories"},
    {"id": 4, "name": "Wireless Mouse", "price": 1500, "stock": 60, "category": "accessories"},
    {"id": 5, "name": "USB-C Hub", "price": 2500, "stock": 25, "category": "accessories"},
]

for product in products:
    inventory_level.labels(product_id=str(product["id"])).set(random.randint(0, 100))


def log_request(response):
    duration = time.time() - getattr(g, "start_time", time.time())
    if not request.path.startswith("/metrics"):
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


@app.route("/api/products", methods=["GET"])
def get_products():
    try:
        for product in products:
            products_viewed_total.labels(product_id=str(product["id"])).inc()
        return jsonify(products), 200
    except Exception:
        app.logger.exception("Failed to fetch products")
        return jsonify({"error": "Unable to fetch products"}), 500


@app.route("/api/products/<int:product_id>", methods=["GET"])
def get_product(product_id):
    try:
        product = next((product for product in products if product["id"] == product_id), None)
        if product is None:
            return jsonify({"error": "Product not found"}), 404
        products_viewed_total.labels(product_id=str(product_id)).inc()
        return jsonify(product), 200
    except Exception:
        app.logger.exception("Failed to fetch product %s", product_id)
        return jsonify({"error": "Unable to fetch product"}), 500


@app.route("/api/products", methods=["POST"])
def create_product():
    try:
        payload = request.get_json(silent=True)
        if not payload:
            return jsonify({"error": "JSON body is required"}), 400

        name = payload.get("name")
        price = payload.get("price")
        stock = payload.get("stock")
        category = payload.get("category")

        if not name or price is None or stock is None or not category:
            return jsonify({"error": "name, price, stock, and category are required"}), 400

        new_id = max((product["id"] for product in products), default=0) + 1
        new_product = {
            "id": new_id,
            "name": name,
            "price": price,
            "stock": stock,
            "category": category,
        }
        products.append(new_product)
        inventory_level.labels(product_id=str(new_id)).set(stock)
        return jsonify(new_product), 201
    except Exception:
        app.logger.exception("Failed to create product")
        return jsonify({"error": "Unable to create product"}), 500


@app.route("/api/products/<int:product_id>/stock", methods=["PATCH"])
def update_product_stock(product_id):
    try:
        payload = request.get_json(silent=True)
        if not payload:
            return jsonify({"error": "JSON body is required"}), 400

        stock = payload.get("stock")
        if stock is None:
            return jsonify({"error": "stock field is required"}), 400

        product = next((product for product in products if product["id"] == product_id), None)
        if product is None:
            return jsonify({"error": "Product not found"}), 404

        product["stock"] = stock
        inventory_level.labels(product_id=str(product_id)).set(stock)
        return jsonify(product), 200
    except Exception:
        app.logger.exception("Failed to update stock for product %s", product_id)
        return jsonify({"error": "Unable to update stock"}), 500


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
