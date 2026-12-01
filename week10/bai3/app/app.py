"""Bài 3 — Flask API lộ RED metrics qua prometheus_flask_exporter.

/metrics tự sinh: flask_http_request_total (Rate, Errors) và
flask_http_request_duration_seconds_bucket (Duration, đơn vị giây).
"""
import random
import time
from itertools import count

from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint",
                            buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5))
metrics.info("app_info", "Application info", version="1.0.0")

orders = {}
ids = count(1)


@app.post("/api/orders")
def create_order():
    time.sleep(random.uniform(0.01, 0.08))
    body = request.get_json(silent=True) or {}
    oid = next(ids)
    orders[oid] = {"id": oid, "item": body.get("item", "unknown")}
    return jsonify(orders[oid]), 201


@app.get("/api/orders/<int:oid>")
def get_order(oid):
    time.sleep(random.uniform(0.005, 0.03))
    if oid not in orders:
        return jsonify(error="not found"), 404
    return jsonify(orders[oid])


@app.get("/api/report")
def report():
    """Endpoint chậm và thỉnh thoảng lỗi — để dashboard có Duration/Errors đáng xem."""
    time.sleep(random.uniform(0.2, 1.5))
    if random.random() < 0.15:
        return jsonify(error="report backend timeout"), 500
    return jsonify(rows=random.randint(1, 100))


@app.get("/health")
@metrics.do_not_track()
def health():
    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
